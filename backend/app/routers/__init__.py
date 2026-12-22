
from app.routers.restaurant import router as restaurant_router
from app.routers.dish import router as dish_router
from app.routers.auth import router as auth_router

__all__ = [
    "restaurant_router",
    "dish_router",
    "auth_router"
]
