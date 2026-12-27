from contextlib import asynccontextmanager

import asyncio
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings

from app.db.database import engine
from app.routers import (
    restaurant_router,
    dish_router,
    auth_router,
    user_router,
    cart_router,
    order_router,
    chat_router,
    eval_router
)

from app.services.order_service.order_worker import (
    order_status_worker,
)

from app.agent.persistence import agent_persistence_lifespan
from app.mcp_server.server import mcp
from app.mcp_server.auth import MCPAuthMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Twiggy Genie backend starting...")

    worker_task = asyncio.create_task(order_status_worker())

    try:
        # MCP needs its session manager running
        # while the application is serving requests.
        async with mcp.session_manager.run():
            async with agent_persistence_lifespan():
                yield

    finally:
        worker_task.cancel()

        try:
            await worker_task
        except asyncio.CancelledError:
            print("Order worker stopped.")

        await engine.dispose()

        print("Twiggy Genie backend stopped.")


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0",
    lifespan=lifespan
)
app.add_middleware(MCPAuthMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register routers
app.include_router(auth_router)
app.include_router(restaurant_router)
app.include_router(dish_router)
app.include_router(user_router)
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(chat_router)
app.include_router(eval_router)

STATIC_DIR = Path(__file__).resolve().parent / "static"


@app.middleware("http")
async def ui_security_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/ui"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "connect-src 'self'; "
            "img-src 'self' data:; "
            "frame-ancestors 'none'; "
            "base-uri 'none'; "
            "object-src 'none'"
        )
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/")
async def root():

    return {
        "message": "Welcome to Twiggy Genie API"
    }


@app.get("/health")
async def health():

    return {
        "status": "healthy"
    }


app.mount("/ui", StaticFiles(directory=STATIC_DIR, html=True), name="ui")
app.mount("/", mcp.streamable_http_app())