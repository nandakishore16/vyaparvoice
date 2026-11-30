from fastapi import APIRouter

from app.api import health, business

api_router = APIRouter()

api_router.include_router(
    health.router, tags=["health"]
)

api_router.include_router(
    business.router, tags=["business"]
)
