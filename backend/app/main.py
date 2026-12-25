from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db.database import engine
from app.routers import (
    restaurant_router,
    dish_router,
    auth_router,
    user_router,
    cart_router,
    order_router
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Twiggy Genie backend starting...")

    yield

    await engine.dispose()

    print("Twiggy Genie backend stopped.")


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0",
    lifespan=lifespan
)

# Register routers
app.include_router(auth_router)
app.include_router(restaurant_router)
app.include_router(dish_router)
app.include_router(user_router)
app.include_router(cart_router)
app.include_router(order_router)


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