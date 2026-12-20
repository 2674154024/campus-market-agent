from fastapi import APIRouter

from campus_market_backend.api.routes import (
    admin,
    agents,
    assistant,
    auth,
    categories,
    chats,
    credits,
    demands,
    health,
    items,
    matches,
    notifications,
    orders,
    reports,
    reviews,
    uploads,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(categories.router, prefix="/categories", tags=["categories"])
api_router.include_router(items.router, prefix="/items", tags=["items"])
api_router.include_router(demands.router, prefix="/demands", tags=["demands"])
api_router.include_router(matches.router, prefix="/matches", tags=["matches"])
api_router.include_router(orders.router, prefix="/orders", tags=["orders"])
api_router.include_router(chats.router, prefix="/chats", tags=["chats"])
api_router.include_router(
    notifications.router, prefix="/notifications", tags=["notifications"]
)
api_router.include_router(reviews.router, prefix="/reviews", tags=["reviews"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(credits.router, prefix="/credits", tags=["credits"])
api_router.include_router(assistant.router, prefix="/assistant", tags=["assistant"])
api_router.include_router(agents.router, prefix="/agents", tags=["agents"])
api_router.include_router(uploads.router, prefix="/uploads", tags=["uploads"])
