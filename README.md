# Twiggy Genie

An AI-powered food-ordering platform built with **FastAPI**, **LangGraph**, **LangChain**, **Groq**, **MCP (Model Context Protocol)**, and **React + Vite**.

Twiggy Genie pairs a conversational food-ordering agent with strict backend enforcement for dietary preferences (`veg`, `jain`, `eggetarian`, `nonveg`), allergen exclusions, budget checks, and human-in-the-loop order confirmation.

---

## Features

- **Chat-first AI assistant (`POST /api/chat` & `POST /api/chat/stream`)**: Natural-language restaurant discovery, dish search, menu exploration, cart management, order previews, tracking, and cancellation with SSE token streaming.
- **MCP-backed tool execution**: Dynamically discovers tools from the FastAPI-mounted MCP server via `langchain.mcp.MCPAdapter` while keeping the MCP session alive across tool calls.
- **Backend-enforced safety**:
  - Dietary and allergen restrictions validated in backend services (`cart_service`, `dish_service`, `preview_order_service`, `place_order_service`), not just via prompts.
  - Prompt-injection resilience: catalog text is treated as untrusted data, and `place_order` is excluded from the LLM's discovered tools.
  - Authenticated identity propagated via JWT (`ContextVar`), never from LLM arguments.
- **Trusted two-step order confirmation**: The agent calls `preview_order` to generate a short-lived `confirmation_id` (5-minute expiry, one-time-use, user-owned); only an explicit user action in the UI (`POST /api/orders/place` with `approved: true`) places the order.
- **Persistent conversation memory**: User-scoped LangGraph checkpointing (`AsyncSqliteSaver`) and conversation ownership (`SqliteConversationStore`) survive server restarts, with replaceable interfaces (`InMemorySaver` / `InMemoryConversationStore` for tests).
- **Modern React + Vite frontend (`frontend/`)**: Chat-first interface alongside restaurant/menu browsing, dish cards, live cart sidebar, checkout confirmation modal, order status tracker, and dietary profile editor.

---

## Tech Stack

- **Backend**: Python 3.12+, FastAPI, SQLAlchemy (async) + `aiosqlite`, Alembic, Pydantic v2, PyJWT, Argon2 (`pwdlib`)
- **AI & MCP**: LangGraph, LangChain (`langchain[mcp]`), `langchain-groq`, `langgraph-checkpoint-sqlite`, FastMCP / `mcp`
- **Frontend**: React 19, TypeScript, Vite, `lucide-react` (plus a lightweight built-in static UI at `/ui/`)
- **Testing**: `pytest`, `pytest-asyncio`, `httpx`

---

## Project Structure

```text
twiggy-genie/
├── backend/
│   ├── alembic/                 # Database migrations
│   ├── app/
│   │   ├── agent/               # LangGraph agent, MCPAdapter client, persistence, prompts, chat service
│   │   ├── core/                # JWT security & FastAPI auth dependencies
│   │   ├── db/                  # SQLAlchemy async engine & Base
│   │   ├── mcp_server/          # FastMCP server, JWT middleware, & MCP tools
│   │   ├── models/              # SQLAlchemy ORM models
│   │   ├── routers/             # REST & SSE API routes (/api/*)
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── services/            # Business logic (auth, catalog, cart, orders, geocoding/routing)
│   │   ├── static/              # Built-in static chat UI served at /ui/
│   │   ├── utils/               # Shared helpers (delivery fee, dietary/allergen validation)
│   │   ├── config.py            # Environment settings
│   │   └── main.py              # FastAPI app, lifespan, CORS, & MCP mount
│   ├── evals/                   # Agent evaluation runner & metrics
│   ├── scripts/                 # Database seeding scripts
│   └── tests/                   # Automated pytest suites
├── frontend/                    # React + Vite + TypeScript frontend
│   ├── src/
│   │   ├── components/          # ChatPanel, ExplorePanel, DishCard, CartSidebar, CheckoutModal, OrderTracker, ProfilePanel, AuthModal
│   │   ├── services/            # Typed API service layer
│   │   ├── styles/              # Light/dark responsive CSS
│   │   └── types/               # TypeScript API types
│   └── vite.config.ts           # Vite dev server & /api proxy
├── data/raw/                    # Seed datasets (restaurants, dishes, intents)
├── pyproject.toml               # Python dependencies & tool config
├── README.md
└── ARCHITECTURE.md
```

---

## Prerequisites

- **Python 3.12+** (managed via `uv` or `.venv`)
- **Node.js 20+** and `npm` (for `frontend/`)
- A **Groq API key** (`GROQ_API_KEY`)

---

## Configuration

### Backend (`.env` at repository root)

```env
DATABASE_URL=sqlite+aiosqlite:///./twiggy.db
SECRET_KEY=your-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
GROQ_API_KEY=your-groq-api-key
GROQ_MODEL=openai/gpt-oss-20b
MCP_SERVER_URL=http://127.0.0.1:8000/mcp
AGENT_CHECKPOINT_DB_PATH=twiggy_checkpoints.db
```

Optional: `CORS_ORIGINS` defaults to `["http://localhost:5173", "http://127.0.0.1:5173"]`.

### Frontend (`frontend/.env`)

Copy `frontend/.env.example` to `frontend/.env`:

```env
VITE_BACKEND_URL=http://127.0.0.1:8000
VITE_API_BASE_URL=
```

Leave `VITE_API_BASE_URL` empty in local development to use Vite's `/api` proxy, or set it to your backend origin (for example `http://127.0.0.1:8000`) when using CORS directly.

---

## Running Locally

### 1. Start the Backend

```sh
# Install Python dependencies (if not already installed)
uv sync

# Run database migrations (if needed)
alembic upgrade head

# Start FastAPI + MCP server
PYTHONPATH=backend .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Health check: `GET http://127.0.0.1:8000/health`
- API docs: `http://127.0.0.1:8000/docs`
- Built-in static UI: `http://127.0.0.1:8000/ui/`

### 2. Start the React Frontend

```sh
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`**.

---

## API Endpoints Overview

- **Auth**: `POST /api/auth/signup`, `POST /api/auth/login`
- **Profile**: `GET /api/users/me/profile`, `PUT /api/users/me/profile`, `DELETE /api/users/me/profile`
- **Catalog**: `GET /api/restaurants`, `GET /api/restaurants/{id}`, `GET /api/restaurants/{id}/menu`, `GET /api/dishes`, `GET /api/dishes/{id}`
- **Cart**: `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{item_id}`, `DELETE /api/cart/items/{item_id}`, `DELETE /api/cart`
- **Orders**: `POST /api/orders/preview`, `POST /api/orders/place`, `GET /api/orders/{order_id}`, `POST /api/orders/{order_id}/cancel`, `POST /api/orders/{order_id}/simulate-next`
- **Chat**: `POST /api/chat`, `POST /api/chat/stream` (SSE)
- **MCP**: `/mcp` (Streamable HTTP, protected by JWT bearer auth)

---

## Registered MCP Tools

| Tool | Purpose | Exposed to Agent |
| :--- | :--- | :--- |
| `search_restaurants` | Search restaurants by city, cuisine, rating, price band, open status | Yes |
| `search_dishes` | Search dishes joined with restaurants; enforces user diet & allergens | Yes |
| `get_menu` | Retrieve a restaurant's menu with optional veg/Jain filters | Yes |
| `get_my_profile` | Read the authenticated user's profile | Yes |
| `update_my_profile` | Create/update city, diet, allergens, budget, and delivery address | Yes |
| `add_to_cart` | Add a dish to the active cart (enforces single restaurant & profile safety) | Yes |
| `view_cart` | View active cart items and subtotal | Yes |
| `clear_cart` | Clear the active cart | Yes |
| `preview_order` | Validate constraints, compute delivery fee/ETA, create `confirmation_id` | Yes |
| `track_order` | Track an order owned by the authenticated user | Yes |
| `cancel_order` | Cancel an eligible (`PLACED` / `ACCEPTED`) order | Yes |
| `place_order` | Finalize an order from `confirmation_id` | **No** (frontend action only) |

---

## Testing & Verification

Run the full backend test suite (79+ tests covering agent, MCP, chat, safety, persistence, streaming, catalog, cart, and UI/CORS):

```sh
PYTHONPATH=backend .venv/bin/pytest backend/tests/ -v
```

Build the React frontend:

```sh
cd frontend && npm run build
```
