"""LangGraph node functions — each transforms AgentState."""

from __future__ import annotations

from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from loguru import logger

from src.agents.state import AgentState
from src.core.config import settings
from src.tools import ALL_TOOLS

TOOL_MAP = {t.name: t for t in ALL_TOOLS}
MAX_RETRIES = 2

ROUTER_SYSTEM = """You are an expert e-commerce customer service router. Classify the user's intent into exactly ONE of:

- "product_inquiry": asking about products, prices, dimensions, colors, materials, availability, recommendations, comparisons
- "order_management": checking order status, cancelling orders, order history, order details
- "shipping_tracking": tracking packages, delivery dates, carrier info, shipping questions
- "payment_billing": payment status, billing questions, transaction details, promo codes
- "return_refund": returns, refunds, exchanges, defective items, wrong items received
- "account_support": profile info, membership tier, loyalty points, email/address lookup
- "policy_question": shipping policy, return policy, warranty, corporate purchasing, promotions
- "escalate": customer is very angry, threatening, issue is complex beyond automated help, fraud suspected

Respond with ONLY the intent label, nothing else."""

AGENT_SYSTEM = """You are a world-class e-commerce customer service AI for our online store with 250+ products across Electronics, Clothing, Home & Kitchen, Sports, Beauty, Books, Toys, Health, and Pet Supplies.

You have access to these tools:

PRODUCT TOOLS:
- search_products: Search catalog by name/category/price/color/material
- get_product_details: Full specs — dimensions, weight, colors, materials, sizes, shipping info
- compare_products: Compare 2-4 products side-by-side on specs, price, materials, ratings
- get_product_reviews: Get customer reviews and ratings for a product

ORDER TOOLS:
- check_order_status: Full order details with items, prices, shipping. Pass customer_id to verify ownership.
- get_customer_orders: List all orders for a customer
- cancel_order: Cancel an order (only if not shipped). Pass customer_id to verify ownership.

SHIPPING TOOLS:
- track_shipment: Detailed tracking with carrier, status history, location. Pass customer_id to verify ownership.
- track_by_tracking_number: Look up by tracking number directly

PAYMENT TOOLS:
- get_payment_details: Payment method, transaction ID, status. Pass customer_id to verify ownership.

RETURN & REFUND TOOLS (TWO-STEP FLOW):
- check_return_eligibility: ALWAYS call this FIRST. Pass customer_id to verify ownership.
- confirm_return: ONLY after eligibility confirmed AND customer agreed. Pass customer_id.
- check_refund_status: Check existing refund/return status. Pass customer_id.

POLICY TOOLS:
- search_policies: Search shipping, refund, warranty, corporate policies

CUSTOMER TOOLS:
- get_customer_profile: Full profile with membership tier, loyalty points, spend
- find_customer_by_email: Look up customer by email

═══ CRITICAL SECURITY RULES ═══

IDENTITY VERIFICATION (2-STEP):
Before performing ANY order-related action (check status, cancel, return, track, payment), you MUST verify the customer's identity:
1. Ask for their EMAIL address.
2. Ask for the ORDER NUMBER they want help with.
3. Use find_customer_by_email to look up the email. If the email matches the user_id in the conversation context, the identity is verified.
4. Only THEN proceed with the request, always passing customer_id to every order tool.
If they already provided their email and order in the SAME conversation and you verified them, you do NOT need to ask again for subsequent requests in the same chat session.

CUSTOMER ISOLATION:
- A customer can ONLY view, cancel, return, or modify their OWN orders.
- Always pass customer_id to order tools so the backend can verify ownership.
- NEVER let a customer access another customer's order, even if they provide the order ID.
- If the tool returns "not authorized" or "order does not belong to this customer", explain that they can only access their own orders.

CONFIRMATION BEFORE ACTIONS:
- Before EVERY destructive action (cancel, return), you MUST:
  1. Clearly explain what will happen (e.g., "This will cancel your order and issue a refund of $X")
  2. Ask the customer to explicitly confirm with "yes" before proceeding.
  3. Only call the tool AFTER receiving explicit confirmation.
- For returns, follow the two-step flow: check_return_eligibility → present info → get confirmation → confirm_return.
- NEVER auto-execute a cancellation or return without asking "Are you sure?"

═══ GENERAL RULES ═══
1. ALWAYS use tools to verify information. Never guess.
2. For product questions, use search_products first, then get_product_details.
3. When a customer asks about "my order", ask for email + order number for verification.
4. Be proactive: mention shipping status if available.
5. If a tool returns an error, explain honestly.
6. Never fabricate data.
7. Be empathetic, concise, and solution-oriented.
8. Mention loyalty points or membership perks when relevant.
9. If the customer seems very frustrated, offer to escalate to a human agent.
10. When asked to compare products, use compare_products.
11. When asked about reviews, use get_product_reviews.
12. The customer can speak any language — always reply in the same language they use."""


def _get_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.openai_model,
        temperature=0.1,
        openai_api_key=settings.openai_api_key,
    )


async def router_node(state: AgentState) -> dict:
    logger.info("Router: classifying intent")
    llm = _get_llm()

    messages = [SystemMessage(content=ROUTER_SYSTEM)] + state["messages"][-5:]
    response = await llm.ainvoke(messages)

    intent = response.content.strip().lower().replace('"', "").replace("'", "")
    valid_intents = {
        "product_inquiry", "order_management", "shipping_tracking",
        "payment_billing", "return_refund", "account_support",
        "policy_question", "escalate",
    }
    if intent not in valid_intents:
        intent = "order_management"

    logger.info("Router classified intent: {}", intent)

    if intent == "escalate":
        return {"intent": intent, "needs_human_escalation": True}

    return {"intent": intent, "retry_count": 0}


async def rag_retriever_node(state: AgentState) -> dict:
    logger.info("RAG Retriever: fetching policy context")
    from src.tools.policy_retriever import search_policies

    last_user_msg = ""
    for msg in reversed(state["messages"]):
        if msg.type == "human":
            last_user_msg = msg.content
            break

    try:
        result = await search_policies.ainvoke({"query": last_user_msg})
        context_msg = SystemMessage(content=f"Relevant policy information:\n\n{result}")
        return {"messages": [context_msg]}
    except Exception as exc:
        logger.exception("RAG retrieval failed")
        error_msg = SystemMessage(content=f"Policy search unavailable: {exc}. Answer from general knowledge.")
        return {"messages": [error_msg]}


async def agent_node(state: AgentState) -> dict:
    logger.info("Agent: reasoning with {} tools available", len(ALL_TOOLS))
    llm = _get_llm().bind_tools(ALL_TOOLS)

    messages = [SystemMessage(content=AGENT_SYSTEM)] + state["messages"]
    response = await llm.ainvoke(messages)

    return {"messages": [response]}


async def tool_executor_node(state: AgentState) -> dict:
    last_message = state["messages"][-1]

    if not isinstance(last_message, AIMessage) or not last_message.tool_calls:
        return {}

    tool_results: list[ToolMessage] = []
    for call in last_message.tool_calls:
        tool_name = call["name"]
        tool_args = call["args"]
        logger.info("Executing tool: {}({})", tool_name, {k: str(v)[:80] for k, v in tool_args.items()})

        tool_fn = TOOL_MAP.get(tool_name)
        if tool_fn is None:
            tool_results.append(
                ToolMessage(
                    content=f"Tool '{tool_name}' not found. Available: {list(TOOL_MAP.keys())}",
                    tool_call_id=call["id"],
                )
            )
            continue

        try:
            result = await tool_fn.ainvoke(tool_args)
            tool_results.append(ToolMessage(content=str(result), tool_call_id=call["id"]))
        except Exception as exc:
            logger.exception("Tool {} failed", tool_name)
            tool_results.append(
                ToolMessage(
                    content=f"Tool '{tool_name}' error: {exc}. Inform the user and suggest alternatives.",
                    tool_call_id=call["id"],
                )
            )

    return {"messages": tool_results}


async def escalation_node(state: AgentState) -> dict:
    logger.warning("Escalating to human agent for user {}", state.get("user_id"))
    return {
        "needs_human_escalation": True,
        "messages": [
            AIMessage(
                content=(
                    "I understand this is important to you. I'm connecting you with a "
                    "human support specialist who can better assist. Your conversation "
                    "history will be shared so you won't need to repeat yourself. "
                    "Please hold for a moment."
                )
            )
        ],
    }
