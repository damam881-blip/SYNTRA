"""TASK-08 AI Gateway HTTP adapter.

Read-only: the endpoint resolves one consistent project/simulation context when
the request needs it, ends the database read transaction, then calls the pure
AIGateway. GENERAL requests do not access project or simulation state at all.

The endpoint never requires ``If-Match`` and never mutates project state.
``UNAVAILABLE`` is a structured AI outcome (FR-046), not an HTTP failure, so it
is returned with 200 and an explicit ``status`` field.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.api.v1.common import meta_for, project_etag
from app.api.v1.schemas import ApiEnvelope, ApiMeta
from app.modules.ai.context import build_context
from app.modules.ai.contracts import (
    AIContextScope,
    AIRequest,
    AIResponse,
)
from app.modules.ai.gateway import AIGateway
from app.modules.ai.runtime import DeterministicTemplateRuntime

logger = logging.getLogger("network_simulator")

router = APIRouter(prefix="/ai-requests", tags=["AI"])

AIResponseEnvelope = ApiEnvelope[AIResponse]

_DEFAULT_GATEWAY = AIGateway(DeterministicTemplateRuntime())


def get_ai_gateway(request: Request) -> AIGateway:
    """Return the configured gateway, or the deterministic TASK-08 default."""
    return getattr(request.app.state, "ai_gateway", _DEFAULT_GATEWAY)


@router.post("", response_model=AIResponseEnvelope, operation_id="createAIRequest")
def create_ai_request_endpoint(
    payload: AIRequest,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_db_session)],
    gateway: Annotated[AIGateway, Depends(get_ai_gateway)],
) -> AIResponseEnvelope:
    context = build_context(session, payload)
    if context.scope is not AIContextScope.GENERAL:
        # Release the consistent-read lock before any slow TASK-09 inference call.
        session.commit()

    ai_response = gateway.respond(payload, context)

    if context.scope is AIContextScope.GENERAL:
        meta = meta_for(request)
    else:
        project_id = context.project_id
        state_revision = context.project_state_revision
        if project_id is None or state_revision is None:
            raise RuntimeError("project context is missing project identity or revision")
        response.headers["ETag"] = project_etag(project_id, state_revision)
        if context.scope is AIContextScope.SIMULATION and context.simulation is not None:
            meta = ApiMeta.for_ping(
                base_simulation_revision=context.simulation.base_simulation_revision,
                current_simulation_revision=context.simulation.current_simulation_revision,
                request_id=getattr(request.state, "request_id", None),
                command_id=context.simulation.test_id,
            )
        else:
            meta = meta_for(request)

    # Never log question, conversation or answer content: only routing data.
    logger.info(
        "ai_request request_id=%s task=%s scope=%s status=%s",
        payload.request_id,
        payload.task_type.value,
        payload.context_scope.value,
        ai_response.status.value,
    )
    return AIResponseEnvelope(data=ai_response, meta=meta)
