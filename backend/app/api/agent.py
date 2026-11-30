from __future__ import annotations

import logging
from contextlib import nullcontext
from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.workflow import run_workflow
from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter()
logger = logging.getLogger(__name__)


class AgentRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/agent/interpret")
def interpret(
    request: AgentRequest,
    db: Session = Depends(get_db),
):
    settings = get_settings()

    if not settings.gemini_api_key.strip():
        raise HTTPException(
            503, "Gemini is not configured. Open Manual sandbox to record transactions without API keys."
        )

    started = perf_counter()
    context = nullcontext()

    if (
        settings.langfuse_public_key
        and settings.langfuse_secret_key
    ):
        try:
            from langfuse import get_client

            context = get_client().start_as_current_observation(
                name="vyaparvoice-agent-workflow",
                as_type="span",
                input={"instruction_length": len(request.text)},
            )
        except Exception:
            logger.warning("Observability initialization failed")

    try:
        with context as observation:
            result = run_workflow(request.text, db)

            latency = round(
                (perf_counter() - started) * 1000, 2
            )

            if observation is not None:
                try:
                    observation.update(output={
                        "status": result["status"],
                        "workflow_steps": result["workflow_steps"],
                        "latency_ms": latency,
                    })
                except Exception:
                    logger.warning("Observability update failed")

            return {
                **result,
                "latency_ms": latency,
            }

    except Exception as exc:
        db.rollback()
        logger.warning(
            "Agent workflow failed: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            502,
            "AI interpretation failed. No transaction was executed.",
        ) from None

