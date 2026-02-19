"""Evaluation suite — runs golden dataset through the LangGraph agent and scores with Ragas.

Usage:
    python -m tests.evals.run_evals
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from loguru import logger
from ragas import evaluate
from ragas.dataset_schema import SingleTurnSample, EvaluationDataset
from ragas.metrics import (
    Faithfulness,
    ResponseRelevancy,
)

from src.agents.graph import build_graph_without_checkpointer
from src.core.config import settings

GOLDEN_PATH = Path(__file__).parent / "golden_dataset.json"
RESULTS_PATH = Path(__file__).parent / "eval_results.json"


def _enable_langsmith() -> None:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGCHAIN_PROJECT"] = f"{settings.langsmith_project}-evals"
    logger.info("LangSmith tracing enabled for evals")


def _load_golden_dataset() -> list[dict]:
    with open(GOLDEN_PATH) as f:
        return json.load(f)


async def _run_agent(compiled_graph, scenario: dict) -> str:
    """Run a single scenario through the graph and return the agent's answer."""
    input_state = {
        "messages": [HumanMessage(content=scenario["user_message"])],
        "user_id": "eval-user",
        "current_order": None,
        "needs_human_escalation": False,
        "intent": None,
        "retry_count": 0,
    }

    result = await compiled_graph.ainvoke(input_state)

    for msg in reversed(result["messages"]):
        if msg.type == "ai" and msg.content:
            return msg.content

    return "No response generated."


async def _collect_responses(scenarios: list[dict]) -> list[dict]:
    """Run all scenarios and collect agent responses."""
    graph = build_graph_without_checkpointer().compile()

    results = []
    for i, scenario in enumerate(scenarios):
        logger.info("[{}/{}] Running: {}", i + 1, len(scenarios), scenario["id"])
        try:
            answer = await _run_agent(graph, scenario)
        except Exception as exc:
            logger.exception("Scenario {} failed", scenario["id"])
            answer = f"ERROR: {exc}"

        results.append({
            "id": scenario["id"],
            "scenario": scenario["scenario"],
            "user_input": scenario["user_message"],
            "response": answer,
            "reference": scenario["ground_truth"],
            "retrieved_contexts": scenario.get("context", []),
            "expected_intent": scenario["expected_intent"],
        })
        logger.info("  -> Response length: {} chars", len(answer))

    return results


def _build_ragas_dataset(results: list[dict]) -> EvaluationDataset:
    """Convert collected results into a Ragas EvaluationDataset."""
    samples = []
    for r in results:
        samples.append(
            SingleTurnSample(
                user_input=r["user_input"],
                response=r["response"],
                reference=r["reference"],
                retrieved_contexts=r["retrieved_contexts"],
            )
        )
    return EvaluationDataset(samples=samples)


def _run_ragas_evaluation(dataset: EvaluationDataset) -> dict:
    """Score the dataset using Ragas Faithfulness and Answer Relevancy."""
    evaluator_llm = ChatOpenAI(
        model=settings.openai_model,
        openai_api_key=settings.openai_api_key,
    )
    evaluator_embeddings = OpenAIEmbeddings(
        model=settings.openai_embedding_model,
        openai_api_key=settings.openai_api_key,
    )

    metrics = [
        Faithfulness(llm=evaluator_llm),
        ResponseRelevancy(llm=evaluator_llm, embeddings=evaluator_embeddings),
    ]

    scores = evaluate(
        dataset=dataset,
        metrics=metrics,
    )

    return scores.to_pandas().to_dict(orient="records")


async def main() -> None:
    _enable_langsmith()
    logger.info("Loading golden dataset from {}", GOLDEN_PATH)
    scenarios = _load_golden_dataset()
    logger.info("Loaded {} scenarios", len(scenarios))

    logger.info("Running agent on all scenarios...")
    results = await _collect_responses(scenarios)

    logger.info("Building Ragas evaluation dataset...")
    dataset = _build_ragas_dataset(results)

    logger.info("Running Ragas evaluation (Faithfulness + Answer Relevancy)...")
    eval_scores = _run_ragas_evaluation(dataset)

    for i, (result, score) in enumerate(zip(results, eval_scores)):
        result["scores"] = score
        logger.info(
            "[{}] {} -> Faithfulness: {:.2f}, Relevancy: {:.2f}",
            result["id"],
            result["scenario"][:60],
            score.get("faithfulness", 0),
            score.get("answer_relevancy", 0),
        )

    with open(RESULTS_PATH, "w") as f:
        json.dump(results, f, indent=2, default=str)
    logger.info("Results saved to {}", RESULTS_PATH)

    avg_faith = sum(r["scores"].get("faithfulness", 0) for r in results) / len(results)
    avg_relevancy = sum(r["scores"].get("answer_relevancy", 0) for r in results) / len(results)
    logger.info("=== AGGREGATE SCORES ===")
    logger.info("  Faithfulness:      {:.3f}", avg_faith)
    logger.info("  Answer Relevancy:  {:.3f}", avg_relevancy)


if __name__ == "__main__":
    asyncio.run(main())
