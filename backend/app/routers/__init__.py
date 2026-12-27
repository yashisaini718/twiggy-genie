
from app.routers.restaurant import router as restaurant_router
from app.routers.dish import router as dish_router
from app.routers.auth import router as auth_router
from app.routers.user import router as user_router
from app.routers.cart import router as cart_router
from app.routers.order import router as order_router
from app.routers.chat import router as chat_router
from app.routers.eval import router as eval_router

__all__ = [
    "restaurant_router",
    "dish_router",
    "auth_router",
    "user_router",
    "cart_router",
    "order_router",
    "chat_router",
    "eval_router"
]
