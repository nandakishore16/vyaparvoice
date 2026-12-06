from fastapi import APIRouter

from app.api import health, business, agent, voice
from app.api import live

api_router = APIRouter()
api_router.include_router(live.router, tags=["voice"])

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
