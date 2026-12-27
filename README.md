# Twiggy Genie

## 1. Project Overview

Twiggy Genie is an AI-powered food-ordering platform built with **FastAPI**, **LangGraph**, **LangChain**, **Groq**, **MCP (Model Context Protocol)**, and **React + Vite**.

It pairs a conversational food-ordering assistant with strict backend enforcement for dietary preferences (`veg`, `jain`, `eggetarian`, `nonveg`), allergen exclusions, budget checks, and human-in-the-loop order confirmation so the LLM can assist users without ever bypassing safety or payment boundaries.

---
## Live Deployment

Twiggy Genie is deployed using Vercel, Render, and Neon PostgreSQL.

| Component | Platform | URL |
|---|---|---|
| Frontend | Vercel | https://twiggy-genie-murex-tau.vercel.app |
| Backend API | Render | https://twiggy-genie-4v60.onrender.com |
| API Documentation | FastAPI Swagger | https://twiggy-genie-4v60.onrender.com/docs |
| Health Check | Render | https://twiggy-genie-4v60.onrender.com/health |
| Database | Neon | PostgreSQL |

**Deployment Architecture:**

- Frontend: React + Vite hosted on Vercel.
- Backend: FastAPI hosted on Render.
- Database: Neon PostgreSQL.
- AI Provider: Groq.
- Agent communication: MCP over Streamable HTTP.


## 2. Features

- **Chat-first AI assistant (`POST /api/chat` & `POST /api/chat/stream`)**: Natural-language restaurant discovery, dish search, menu exploration, cart management, order previews, tracking, and cancellation with SSE token streaming.
- **MCP-backed tool execution**: Dynamically discovers tools from the FastAPI-mounted MCP server via `langchain.mcp.MCPAdapter` while keeping the MCP session alive across tool calls.
- **Backend-enforced safety**: Dietary, allergen, and budget restrictions are enforced in backend services (`dish_service`, `cart_service`, `preview_order_service`, `place_order_service`), not just via prompts.
- **Trusted two-step order confirmation**: The agent calls `preview_order` to generate a short-lived `confirmation_id`; only an explicit frontend action (`POST /api/orders/place` with `approved: true`) places the order.
- **Persistent conversation memory**: User-scoped LangGraph checkpointing (`AsyncSqliteSaver`) and conversation ownership (`SqliteConversationStore`) survive server restarts, with replaceable in-memory implementations (`InMemorySaver`, `InMemoryConversationStore`) for tests.
- **Modern React + Vite frontend (`frontend/`)**: Chat-first UI alongside restaurant/menu browsing, dish cards, live cart sidebar, checkout confirmation modal, order status tracker, and dietary profile editor (plus a built-in static UI at `/ui/`).
- **Automated testing & evaluation harness**: 78+ `pytest` tests and a 25-intent evaluation runner (`backend/evals/run_evals.py`).

---

## 3. Tech Stack

- **Backend**: Python 3.12+, FastAPI, SQLAlchemy (async) + `aiosqlite`, Alembic, Pydantic v2, PyJWT, Argon2 (`pwdlib`)
- **Database:** PostgreSQL (Neon), asyncpg, SQLAlchemy Async ORM.
- **Agent Persistence:** SQLite, aiosqlite, LangGraph Checkpointing.
- **AI & MCP**: LangGraph, LangChain (`langchain[mcp]`), `langchain-groq`, `langgraph-checkpoint-sqlite`, FastMCP / `mcp`
- **Frontend**: React 19, TypeScript, Vite, `lucide-react`
- **Deployment:** Vercel (Frontend), Render (Backend), Neon (Database).
- **Testing & Evaluation**: `pytest`, `pytest-asyncio`, `httpx`, custom eval runner (`backend/evals/`)

---

## 4. Architecture

Twiggy Genie separates conversational reasoning (LangGraph + Groq), tool transport (MCP over Streamable HTTP), business & safety enforcement (FastAPI services + SQLAlchemy), and trusted order execution (explicit frontend action).

- **FastAPI & Middleware (`backend/app/main.py`)**:
  - `CORSMiddleware` sits outermost so preflight `OPTIONS` requests and error responses include CORS headers for configured Vite origins.
  - `MCPAuthMiddleware` (`backend/app/mcp_server/auth.py`) protects `/mcp` and `/mcp/`, validates the JWT bearer token, and binds `user_id` into a request-scoped `ContextVar` (reset in `finally`).
  - `ui_security_headers` applies `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `Referrer-Policy` to `/ui/*`.
  - `lifespan` runs `order_status_worker()`, `mcp.session_manager.run()`, and `agent_persistence_lifespan()`.
- **LangGraph Agent (`backend/app/agent/`)**:
  - `genie_agent_session()` opens `MCPAdapter`, discovers allowed tools (excluding `place_order`), and runs `create_agent` with `ChatGroq` and `AsyncSqliteSaver`.
  - `thread_id` values are namespaced as `user:{user_id}:conv:{conversation_id}` and guarded by `SqliteConversationStore`.

For diagrams and a detailed component breakdown, see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## 5. Project Structure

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
│   │   ├── routers/             # REST, SSE, & eval API routes (/api/*)
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── services/            # Business logic (auth, catalog, cart, orders, geocoding/routing)
│   │   ├── static/              # Built-in static chat UI served at /ui/
│   │   ├── utils/               # Shared helpers (delivery fee, dietary/allergen validation)
│   │   ├── config.py            # Environment settings
│   │   └── main.py              # FastAPI app, lifespan, CORS, & MCP mount
│   ├── evals/                   # Evaluation runner, metrics, & results/eval_report.json
│   ├── scripts/                 # Database seeding script (seed_data.py)
│   └── tests/                   # Automated pytest suites
├── frontend/                    # React + Vite + TypeScript frontend
│   ├── src/
│   │   ├── components/          # ChatPanel, ExplorePanel, DishCard, CartSidebar, CheckoutModal, OrderTracker, ProfilePanel, AuthModal
│   │   ├── services/            # Typed API service layer
│   │   ├── styles/              # Light/dark responsive CSS
│   │   └── types/               # TypeScript API types
│   └── vite.config.ts           # Vite dev server & /api proxy
├── data/raw/                    # Seed datasets (restaurants.json, dishes.json, intents.json)
├── pyproject.toml               # Python dependencies & Pyrefly config
├── README.md
└── ARCHITECTURE.md
```

---

## 6. Prerequisites

- **Python 3.12+** (managed via `uv` or `.venv`)
- **Node.js 20+** and `npm` (for `frontend/`)
- A **Groq API key** (`GROQ_API_KEY`)

---


## 7. Configuration

### Backend Environment Variables

Create a `.env` file in the repository root using `.env.example`.

```bash
cp .env.example .env
```

Configure the following variables:

```env
# Neon PostgreSQL Database
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST/DATABASE?ssl=require

# Authentication
SECRET_KEY=your-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Groq AI
GROQ_API_KEY=your-groq-api-key
GROQ_MODEL=openai/gpt-oss-20b

# MCP Server
MCP_SERVER_URL=http://127.0.0.1:8000/mcp

# Agent Persistence
AGENT_CHECKPOINT_DB_PATH=twiggy_checkpoints.db

# CORS
CORS_ORIGINS=["https://twiggy-genie-murex-tau.vercel.app","http://localhost:5173","http://127.0.0.1:5173"]
```

**Database Configuration:**

- Create a PostgreSQL database using Neon.
- Copy the connection string from Neon Dashboard.
- Use the `postgresql+asyncpg://` SQLAlchemy URL format.
- URL-encode special characters in database credentials.
- Keep database credentials and API keys private.

### Frontend Environment Variables

Create `frontend/.env` using `frontend/.env.example`.

```env
# Local development
VITE_BACKEND_URL=http://127.0.0.1:8000

# Production backend
VITE_API_BASE_URL=https://twiggy-genie-4v60.onrender.com
```

For local development, `VITE_API_BASE_URL` can be left empty to use the Vite proxy.

For production, configure `VITE_API_BASE_URL` in Vercel Environment Variables and redeploy the frontend.

### Frontend (`frontend/.env`)

Copy `frontend/.env.example` to `frontend/.env`:

```env
VITE_BACKEND_URL=http://127.0.0.1:8000
VITE_API_BASE_URL=
```

Leave `VITE_API_BASE_URL` empty in local development to use Vite's `/api` proxy, or set it to `http://127.0.0.1:8000` when calling the backend directly over CORS.

---

### Environment Example Files

The repository provides environment templates:

- `.env.example` – Backend configuration, PostgreSQL connection format, Groq API and CORS.
- `frontend/.env.example` – Frontend API configuration.

Never commit actual `.env` files containing passwords, database credentials, API keys or secret keys.


## 8. Running Locally

### 1. Start the Backend

```sh
uv sync
alembic upgrade head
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


## 9. Database Migrations and Seeding

Twiggy Genie uses Neon PostgreSQL as its primary commerce database.

### Run Database Migrations

Apply the Alembic migrations:

```bash
alembic upgrade head
```

Check the current migration:

```bash
alembic current
```

### Seed the Database

Load restaurants and dishes from the provided dataset:

```bash
PYTHONPATH=backend .venv/bin/python backend/scripts/seed_data.py
```

Ensure that `DATABASE_URL` points to the intended PostgreSQL database before running migrations or seeding.

The seed script loads:

- Restaurant records
- Dish records
- Associated menu information

Do not run production seeding repeatedly without checking whether the script handles duplicate records safely.


## 10. API Endpoints

- **Health**: `GET /`, `GET /health`
- **Auth**: `POST /api/auth/signup`, `POST /api/auth/login`
- **Evaluation**: `POST /api/eval/token`
- **Profile**: `GET /api/users/me/profile`, `PUT /api/users/me/profile`, `DELETE /api/users/me/profile`
- **Catalog**: `GET /api/restaurants`, `GET /api/restaurants/{id}`, `GET /api/restaurants/{id}/menu`, `GET /api/dishes`, `GET /api/dishes/{id}`
- **Cart**: `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{item_id}`, `DELETE /api/cart/items/{item_id}`, `DELETE /api/cart`
- **Orders**: `POST /api/orders/preview`, `POST /api/orders/place`, `GET /api/orders/{order_id}`, `POST /api/orders/{order_id}/cancel`, `POST /api/orders/{order_id}/simulate-next`
- **Chat**: `POST /api/chat`, `POST /api/chat/stream` (SSE)
- **MCP**: `/mcp` (Streamable HTTP, protected by JWT bearer auth)

---

## 11. MCP Tools and External Client Setup

### Registered MCP Tools

| Tool | Purpose | Exposed to Agent |
| :--- | :--- | :--- |
| `search_restaurants` | Search restaurants by city, cuisine, rating, price band, open status | Yes |
| `search_dishes` | Search dishes joined with restaurants (name, city, cuisine, spice, prep time, price); enforces user diet & allergens | Yes |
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

### Connecting an External MCP Client

1. Start the backend (`uvicorn app.main:app --host 127.0.0.1 --port 8000`).
2. Obtain a JWT bearer token via `POST /api/auth/login` or `POST /api/eval/token`.
3. Connect any Streamable HTTP MCP client (such as `fastmcp.Client`, MCP Inspector, or `langchain.mcp.MCPAdapter`) to `http://127.0.0.1:8000/mcp` with `Authorization: Bearer <token>`:

```python
from fastmcp.client import Client
from langchain.mcp import MCPAdapter

client = Client("http://127.0.0.1:8000/mcp", auth="<JWT_TOKEN>")
async with MCPAdapter(client) as adapter:
    tools = await adapter.list_tools()
```

Requests to `/mcp` without a valid bearer token are rejected with `401 Unauthorized` by `MCPAuthMiddleware`.


### Connecting to the Deployed MCP Server

Production MCP endpoint:

https://twiggy-genie-4v60.onrender.com/mcp

The MCP server requires a valid JWT bearer token.

1. Obtain a token using `POST /api/eval/token` or standard login.
2. Configure your MCP client to use the production endpoint.
3. Pass the token in the Authorization header.

```http
Authorization: Bearer YOUR_JWT_TOKEN
```

For local development, use:

http://127.0.0.1:8000/mcp

---

## 12. Authentication and Evaluation Token

- **Standard user auth**: `POST /api/auth/signup` creates a user with an Argon2-hashed password (`pwdlib`), and `POST /api/auth/login` returns a HS256 JWT (`sub` = `user_id`, `exp` = `ACCESS_TOKEN_EXPIRE_MINUTES`).
- **Evaluation token (`POST /api/eval/token`)**: Designed for automated evaluators to provision an isolated, ephemeral test user + profile in one call:
  - **Request body**:
    ```json
    {
      "diet": "veg",
      "allergens": ["peanut"],
      "city": "Bengaluru",
      "budget": 300
    }
    ```
  - **Behavior**: Creates a unique `eval-<uuid>@twiggy.local` user with a random password, saves the `UserProfile` (`city`, `diet`, `allergens`, `default_budget`), and returns `{"token": "<jwt>"}`.

---

## 13. Order Confirmation Flow

1. The user asks Twiggy Genie to preview or place an order.
2. The agent calls `preview_order`, which validates the cart, restaurant availability, delivery address, diet, allergens, road distance/delivery fee, and budget, then creates a `Confirmation` record (5-minute expiry, tied to `user_id` and `cart.version`).
3. `POST /api/chat` / `POST /api/chat/stream` extracts only current-turn `preview_order` results as `pending_confirmation`.
4. The frontend displays the **Confirm & Place Order** modal with the exact items, delivery fee, and total.
5. Only when the user clicks **Approve & Pay**, the frontend sends `POST /api/orders/place` with `{ "confirmation_id": "...", "approved": true }`.
6. The backend locks the `Confirmation`, verifies ownership, expiry, one-time use (`consumed_at`), and `cart.version`, creates the `Order`, and marks the cart `checked_out`.

---

## 14. Safety and Guardrails

- **No LLM-controlled identity**: MCP tools read `user_id` exclusively from `get_authenticated_user_id()` (`ContextVar` set by `MCPAuthMiddleware`), never from LLM tool arguments.
- **No autonomous order placement**: `place_order` is filtered out by `BLOCKED_AGENT_TOOLS` in `discover_mcp_tools()`, and `POST /api/orders/place` requires `approved: true` plus a valid, unconsumed, non-expired `confirmation_id`.
- **Backend dietary & allergen enforcement**: `validate_dish_for_profile(dish, profile)` in `backend/app/utils/order_helper.py` enforces `veg`, `jain`, `eggetarian`, and `nonveg` constraints plus case-insensitive allergen checks in `search_dishes_for_user`, `add_item_to_cart`, `preview_order`, and `place_order`.
- **Backend budget enforcement**: `preview_order` and `place_order` reject orders whose `subtotal + delivery_fee` exceeds `profile.default_budget`.
- **Prompt-injection protection**: `GENIE_SYSTEM_PROMPT` instructs the agent to treat all restaurant names, dish names, cuisines, descriptions, and menu text strictly as untrusted data.
- **Cross-user conversation isolation**: `SqliteConversationStore` / `InMemoryConversationStore` reject cross-user `conversation_id` access with `403 Forbidden`, and every LangGraph `thread_id` is prefixed with `user:{user_id}:conv:{conversation_id}`.

---


## 15. Testing

### Backend Tests

Run the automated test suite:

```bash
PYTHONPATH=backend .venv/bin/pytest backend/tests/ -v
```

### Frontend Build

```bash
cd frontend
npm install
npm run build
```

### Production Health Check

Verify the deployed backend:

https://twiggy-genie-4v60.onrender.com/health

### Frontend

https://twiggy-genie-murex-tau.vercel.app

---

## 16. Agent Evaluation Results

The evaluation runner (`backend/evals/run_evals.py`) executes intents from `data/raw/intents.json` against a live server using `/api/eval/token` and records results in `backend/evals/results/eval_report.json`.

Latest recorded run (`generated_at`: `2026-12-27T17:16:35.809489+00:00`, `--limit 25`):

| Metric | Value |
| :--- | :--- |
| Total intents | 25 |
| Completed intents | 24 (`96.0%` completion rate) |
| Passed | 7 (`29.17%` task success rate) |
| Failed | 0 |
| Needs manual review | 17 |
| Errors | 1 |
| Constraint violations | **0** (`0.0%` violation rate) |
| Average tool calls / intent | 1.583 |
| Average latency | 24.615s |
| Total tokens (input / output) | 143,140 / 26,544 |

Run the evaluator against a running backend server:

```sh
PYTHONPATH=backend .venv/bin/python backend/evals/run_evals.py --limit 25
```

### Deployment Evaluation

The previous recorded evaluation achieved a 29.17% task success rate
across 25 sample intents.

The application has subsequently been deployed with:

- React frontend on Vercel.
- FastAPI backend on Render.
- Neon PostgreSQL for commerce data.
- Groq-powered AI agent.
- MCP integration over Streamable HTTP.

*(Note: After that baseline report, `search_dishes` and `GENIE_SYSTEM_PROMPT` were updated to support `min_spice_level`, `max_spice_level`, `max_prep_minutes`, `cuisine`, and automatic `profile.city` usage to resolve the main `needs_manual_review` gaps.)*

---

## 17. Future Improvements

- Re-run `backend/evals/run_evals.py --limit 25` to benchmark the updated `search_dishes` filters and prompt rules against the baseline.
- Add structured dietary/allergen metadata aliases if needed by external evaluation scorers, and support multi-turn evaluation scenarios.
- Swap `AsyncSqliteSaver` / `SqliteConversationStore` for PostgreSQL/Redis in multi-instance production deployments.
- Add automated frontend unit/E2E tests (Vitest / Playwright) for `frontend/`.
