# Dash — E-Commerce AI Customer Service Agent

A production-ready AI-powered customer service platform for e-commerce, built with **FastAPI**, **LangGraph**, and **OpenAI**. Features a complete online store with 250+ products and an intelligent chatbot that handles order tracking, cancellations, returns, product inquiries, and more.

![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green.svg)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2+-purple.svg)

## Features

### AI Customer Service Agent
- **Order Management** — Check status, cancel orders, track shipping
- **Returns & Refunds** — Policy-aware two-step return flow with eligibility checks
- **Product Search** — Natural language search across 250+ products
- **Product Comparison** — Side-by-side comparison of specs, prices, and ratings
- **Payment Inquiries** — Transaction details and billing information
- **Policy Q&A** — RAG-powered answers from shipping, return, and warranty policies
- **Multi-language** — Responds in English, Spanish, Turkish, French, German

### Security & Verification
- **2-Step Identity Verification** — Email + order number verification before any account action
- **Customer Isolation** — Customers can only access their own orders
- **Confirmation Flow** — Explicit confirmation required before destructive actions (cancel, return)

### E-Commerce Frontend
- Apple-inspired responsive UI with dark mode
- Product catalog with filtering, sorting, and search autocomplete
- Shopping cart and checkout flow
- Wishlist and product reviews
- Customer profiles with order history
- Live order status dashboard (demo)
- Chat history per user session
- Quick action buttons for common requests

## Architecture

Built on **Hexagonal Architecture** (Ports & Adapters) for clean separation of concerns:

```
src/
├── agents/          # LangGraph AI agent (state, nodes, graph)
├── api/v1/          # FastAPI endpoints (chat, products, cart, auth, etc.)
├── core/            # Config, logging, security
├── repository/      # Database adapters (SQLAlchemy, ChromaDB)
├── services/        # Business logic (orders, refunds)
└── tools/           # LangChain tools (orders, shipping, returns, products)
static/              # Frontend (HTML, CSS, JS)
data/                # Seed scripts and data generation
tests/               # Evaluation suite
```

### Tech Stack
- **Backend**: FastAPI, SQLAlchemy (async), SQLite/PostgreSQL
- **AI**: LangGraph, LangChain, OpenAI GPT-4o-mini
- **RAG**: ChromaDB with OpenAI embeddings for policy documents
- **Frontend**: Vanilla HTML/CSS/JS with Apple-inspired design system

## Quick Start

### Prerequisites
- Python 3.11+
- OpenAI API key

### Installation

```bash
# Clone the repo
git clone https://github.com/mehmetalikosee/dash.git
cd dash

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows

# Install dependencies
pip install -e ".[dev]"

# Configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### Seed the Database

```bash
# Generate 250 products, 50 customers, 200+ orders
python data/generate_ecommerce.py

# Seed policy documents into ChromaDB
python data/seed_policies.py

# (Optional) Add extra pending orders for testing
python data/add_pending_orders.py
```

### Run

```bash
uvicorn src.api.app:create_app --factory --host 0.0.0.0 --port 8080 --reload
```

Open [http://localhost:8080](http://localhost:8080) to browse the store and chat with the AI assistant.

### Demo Account

- **Email**: james.smith@email.com
- **Password**: demo1234
- Visit the [Demo Dashboard](http://localhost:8080/demo) for test data (order IDs, tracking numbers, etc.)

## Docker

```bash
docker-compose up --build
```

This starts the app with PostgreSQL and ChromaDB services.

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v1/chat` | POST | Send message to AI agent |
| `/v1/products` | GET | List/search products |
| `/v1/products/{id}` | GET | Product details |
| `/v1/categories` | GET | Product categories |
| `/v1/cart` | GET/POST/PUT/DELETE | Shopping cart |
| `/v1/cart/checkout` | POST | Place order |
| `/v1/auth/login` | POST | Login |
| `/v1/auth/me` | GET | Current user |
| `/v1/account/orders` | GET | User's orders |
| `/v1/wishlist` | GET/POST/DELETE | Wishlist |
| `/v1/reviews` | GET/POST | Product reviews |
| `/v1/notifications` | GET | User notifications |

## AI Agent Tools

The LangGraph agent has access to 14 specialized tools:

| Tool | Description |
|------|-------------|
| `search_products` | Search catalog by name, category, price, color, material |
| `get_product_details` | Full product specs with dimensions, materials, shipping |
| `compare_products` | Side-by-side comparison of 2-4 products |
| `get_product_reviews` | Customer reviews and ratings |
| `check_order_status` | Order details with ownership verification |
| `get_customer_orders` | List all orders for a customer |
| `cancel_order` | Cancel order with ownership check |
| `track_shipment` | Shipping status and tracking info |
| `track_by_tracking_number` | Look up by tracking number |
| `get_payment_details` | Payment method and transaction info |
| `check_return_eligibility` | Policy-aware return eligibility check |
| `confirm_return` | Process return after confirmation |
| `check_refund_status` | Refund/return status |
| `search_policies` | RAG search over policy documents |

## Contact

- **WhatsApp**: +971 50 608 63 90
- **Email**: memetali159@gmail.com

## License

MIT
