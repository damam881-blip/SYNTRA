"""The TASK-08 AI Gateway: the controlled integration boundary.

The Gateway is pure: it receives an already-validated request and a detached,
read-only context, builds the instruction packet, calls a replaceable runtime,
attaches backend-derived grounding, and validates the result.  It performs no
database access and no external I/O.
"""

from __future__ import annotations

import logging

from pydantic import ValidationError

from app.modules.ai.contracts import (
    AIContext,
    AIRequest,
    AIResponse,
    AIRuntimeDescriptor,
)
from app.modules.ai.instructions import build_instruction_packet
from app.modules.ai.runtime import (
    InferenceRuntime,
    RuntimeTimeoutError,
    RuntimeUnavailableError,
)
from app.modules.ai.validation import (
    AIResponseValidationError,
    build_grounding,
    unavailable_response,
    validate_response,
)

logger = logging.getLogger("network_simulator")


class AIGateway:
    """Orchestrate one AI request without owning simulation or project state."""

    def __init__(self, runtime: InferenceRuntime) -> None:
        self._runtime = runtime

    def respond(self, request: AIRequest, context: AIContext) -> AIResponse:
        packet = build_instruction_packet(request, context)
        try:
            output = self._runtime.generate(packet)
        except RuntimeTimeoutError:
            logger.warning("ai_runtime_timeout request_id=%s", request.request_id)
            return unavailable_response(request, context, "RUNTIME_TIMEOUT")
        except RuntimeUnavailableError:
            logger.warning("ai_runtime_unavailable request_id=%s", request.request_id)
            return unavailable_response(request, context, "RUNTIME_UNAVAILABLE")
        except Exception:
            # FR-046: any runtime failure must become a structured AI outcome,
            # never an unhandled backend error or a changed simulation result.
            logger.exception("ai_runtime_error request_id=%s", request.request_id)
            return unavailable_response(request, context, "RUNTIME_UNAVAILABLE")

        try:
            response = AIResponse(
                request_id=request.request_id,
                task_type=request.task_type,
                context_scope=request.context_scope,
                status=output.status,
                answer=output.answer,
                explanation=output.explanation,
                troubleshooting_steps=output.troubleshooting_steps,
                practice_questions=output.practice_questions,
                grounding=build_grounding(context),
                runtime=AIRuntimeDescriptor(),
                refusal_reason=output.refusal_reason,
                unavailable_reason=output.unavailable_reason,
                notice=output.notice,
            )
            validate_response(response, request, context)
        except (ValidationError, AIResponseValidationError):
            logger.warning("ai_response_validation_failed request_id=%s", request.request_id)
            return unavailable_response(request, context, "RESPONSE_VALIDATION_FAILED")
        return response
