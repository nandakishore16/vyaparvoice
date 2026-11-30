from fastapi import APIRouter

from app.api import health, business, agent, voice

api_router = APIRouter()

api_router.include_router(
    health.router, tags=["health"]
)

api_router.include_router(
    business.router, tags=["business"]
)

api_router.include_router(
    agent.router, tags=["agent"]
)

api_router.include_router(
    voice.router, tags=["voice"]
)
