# Twiggy Genie — System Architecture

## 1. High-Level Overview

Twiggy Genie separates **conversational reasoning** (LangGraph + Groq), **tool transport** (MCP over Streamable HTTP), **business & safety enforcement** (FastAPI services + SQLAlchemy), and **trusted order execution** (explicit frontend action).

```mermaid
flowchart LR
    UI["React + Vite Frontend (frontend/)"] -->|"REST + SSE (/api/*)"| API["FastAPI App (main.py)"]
    StaticUI["Static UI (/ui/)"] -->|"REST + SSE (/api/*)"| API

    subgraph Backend["FastAPI Process"]
        API --> CORS["CORSMiddleware"]
        CORS --> MCPAuth["MCPAuthMiddleware (JWT -> ContextVar)"]
        API --> Routers["REST & Chat Routers (/api/*)"]
        Routers --> Agent["LangGraph Agent (backend/app/agent/)"]
        Agent -->|"ChatGroq"| Groq["Groq LLM API"]
        Agent -->|"MCPAdapter + Bearer JWT"| MCP["FastMCP Server (/mcp)"]
        Agent <-->|"User-namespaced thread_id"| Checkpoint["AsyncSqliteSaver + SqliteConversationStore"]
        MCP --> Services["Domain Services (catalog, cart, order, user)"]
        Routers --> Services
        Services --> DB[("SQLite / SQLAlchemy (twiggy.db)")]
        Worker["order_status_worker"] --> DB
    end
```

---

## 2. Core Components

### A. FastAPI Application & Middleware ([main.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/main.py))

- **Lifespan management**:
  1. Starts `order_status_worker()` as an `asyncio` background task to advance active order statuses.
  2. Runs `mcp.session_manager.run()` so the Streamable HTTP MCP server stays active for the lifetime of the server.
  3. Runs `agent_persistence_lifespan()` to initialize `AsyncSqliteSaver` and `SqliteConversationStore` backed by `AGENT_CHECKPOINT_DB_PATH` (`twiggy_checkpoints.db`).
- **Middleware stack**:
  - `CORSMiddleware` sits outermost so preflight `OPTIONS` requests and error responses include CORS headers for configured Vite origins (`CORS_ORIGINS`).
  - `MCPAuthMiddleware` ([auth.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/mcp_server/auth.py)) protects `/mcp` and `/mcp/`, validates the JWT, and binds `user_id` into a request-scoped `ContextVar` (always reset in `finally`).
  - `ui_security_headers` attaches `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `Referrer-Policy` on `/ui/*`.
- **Route ordering**: API routers and `/ui` are mounted **before** `app.mount("/", mcp.streamable_http_app())` so `/`, `/health`, `/api/*`, and `/ui/*` are never shadowed.

### B. LangGraph Agent & MCP Connectivity (`backend/app/agent/`)

- **[mcp_client.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/agent/mcp_client.py)**:
  - `build_mcp_client(access_token)` creates a `fastmcp.Client` pointing at `MCP_SERVER_URL` with the caller's exact JWT as `BearerAuth`.
  - `open_mcp_adapter(...)` keeps `async with MCPAdapter(client) as adapter:` open for the entire agent invocation so tool calls never hit a closed MCP session.
  - `discover_mcp_tools(adapter)` dynamically lists tools from the MCP server and filters out `BLOCKED_AGENT_TOOLS = {"place_order"}`.
- **[graph.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/agent/graph.py)**:
  - `get_llm()` instantiates `ChatGroq` using `GROQ_MODEL` and `GROQ_API_KEY` from `.env`.
  - `genie_agent_session(...)` opens the MCP adapter, discovers allowed tools, builds the LangGraph agent (`create_agent`) with `GENIE_SYSTEM_PROMPT` and the active checkpointer, and yields a `GenieAgentSession`.
- **[chat_service.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/agent/chat_service.py)**:
  - `run_chat_turn(...)` handles synchronous `POST /api/chat`.
  - `stream_chat_turn(...)` handles `POST /api/chat/stream`, emitting structured SSE events (`meta`, `tool_start`, `tool_end`, `token`, `done`, `error`).
  - `extract_pending_confirmation(...)` inspects only `ToolMessage` outputs emitted **after the latest `HumanMessage`** for a successful `preview_order` response, preventing stale previews from earlier turns from re-triggering checkout.

### C. Memory & Multi-User Isolation ([state.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/agent/state.py), [persistence.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/agent/persistence.py))

Conversation isolation uses two independent layers:

1. **Ownership registry (`ConversationStore` protocol)**:
   - Production: `SqliteConversationStore` atomically maps `conversation_id -> user_id` in `agent_conversations`. Cross-user access raises `PermissionError` → HTTP `403 Forbidden` (checked *before* starting SSE streams).
   - Development/Tests: `InMemoryConversationStore` provides the same interface with zero disk I/O.
2. **Namespaced LangGraph `thread_id`**:
   - Every checkpoint thread ID is formatted as `user:{user_id}:conv:{conversation_id}`, structurally isolating checkpoint state per user.

### D. Trusted Two-Step Order Confirmation Flow

The LLM can preview an order (`preview_order`) but **cannot** place it (`place_order` is excluded from discovered agent tools).

```mermaid
sequenceDiagram
    actor User
    participant UI as Frontend (React / /ui)
    participant Chat as POST /api/chat(/stream)
    participant Agent as LangGraph + Groq
    participant MCP as MCP Server (/mcp)
    participant Orders as POST /api/orders/place
    participant DB as SQLite DB

    User->>UI: "Preview my order"
    UI->>Chat: Message + JWT + conversation_id
    Chat->>Agent: Resolve user-scoped thread_id & open MCPAdapter
    Agent->>MCP: preview_order() (with user's JWT)
    MCP->>DB: Validate profile, diet, allergens, budget, route/fee
    DB-->>MCP: Create Confirmation (5-min expiry, cart_version)
    MCP-->>Agent: preview + confirmation_id
    Agent-->>Chat: Reply + current-turn pending_confirmation
    Chat-->>UI: SSE done / JSON response with pending_confirmation
    UI-->>User: Render Checkout Modal with exact items & total
    User->>UI: Clicks "Approve & Place Order"
    UI->>Orders: { confirmation_id, approved: true } + JWT
    Orders->>DB: Lock confirmation, verify owner/expiry/one-time-use/cart_version, create Order
    DB-->>Orders: Order #id (PLACED)
    Orders-->>UI: Order confirmation + tracking ID
```

### E. Business Logic & Safety Enforcement (`backend/app/services/`, `backend/app/utils/`)

- **Dietary & allergen enforcement ([order_helper.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/utils/order_helper.py))**:
  - `validate_dish_for_profile(dish, profile)` enforces `veg`, `jain`, `eggetarian`, and `nonveg` rules plus case-insensitive allergen intersections.
  - Invoked in `search_dishes_for_user` ([dish_service.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/services/dish_service.py)), `add_item_to_cart` ([cart_service.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/services/cart_service.py)), `preview_order` ([preview_order_service.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/services/order_service/preview_order_service.py)), and `place_order` ([place_order_service.py](file:///Users/yashisaini/Desktop/twiggy-genie/backend/app/services/order_service/place_order_service.py)).
- **Budget & delivery fee**:
  - `preview_order` and `place_order` geocode/route restaurant-to-user distance, calculate delivery fees (`₹40` up to `4.5 km` + `₹5/km` thereafter), and reject totals exceeding `profile.default_budget`.
- **Single-restaurant cart & optimistic versioning**:
  - `Cart.version` increments on every cart mutation; `place_order` rejects stale confirmations if the cart changed after `preview_order`.

### F. Frontend Architecture (`frontend/src/`)

- **Service layer (`frontend/src/services/`)**: Centralizes all HTTP/SSE communication (`apiClient.ts`, `authService.ts`, `profileService.ts`, `catalogService.ts`, `cartService.ts`, `orderService.ts`, `chatService.ts`) using `VITE_API_BASE_URL` / Vite dev proxy (`VITE_BACKEND_URL`).
- **Chat-first workspace (`frontend/src/components/`)**:
  - `ChatPanel` streams assistant responses and tool progress, rendering markdown safely via React elements (`SafeMarkdown`, no `innerHTML`).
  - `ExplorePanel` + `DishCard` provide direct catalog browsing, menu filtering, and cart additions.
  - `CartSidebar` + `CheckoutModal` + `OrderTracker` + `ProfilePanel` sync live backend state with explicit user confirmation.
