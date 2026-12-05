"""WebSocket Router for Real-Time Socratic Tutoring with Structured Outputs & Hardened Contracts."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from loguru import logger
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from src.core.config.settings import settings
from src.core.security.jwt import decode_token
from src.domain.auth.models import User
from src.domain.learning.models import Exercise
from src.infrastructure.agents.orchestrator import agent_orchestrator
from src.infrastructure.agents.state import AgentState
from src.infrastructure.agents.tutor_service import tutor_service
from src.infrastructure.ai.circuit_breaker import ProviderUnavailableException
from src.infrastructure.ai.gateway import ServiceUnavailableException, StreamInterruptedException
from src.infrastructure.ai.guardrails.input_guard import input_guardrail
from src.infrastructure.ai.structured_output import StructuredOutputValidationError
from src.infrastructure.database.session import AsyncSessionFactory
from src.infrastructure.database.unit_of_work import UnitOfWork
from src.infrastructure.repositories.user_repository import UserRepository
from src.modules.billing.entitlement_service import EntitlementService
from src.modules.billing.rate_limit import check_rate_limit_key
from src.modules.learning.walkthrough_context import FruitLearningContext

router = APIRouter()


class TutorClientMessage(BaseModel):
    """Incoming WebSocket message from frontend client."""

    action: str = Field(..., description="Coaching action: 'socratic_guide', 'code_auditor', or 'complexity_analyst'")
    code: str = Field(default="", max_length=15000, description="Student's source code submission")
    execution_result: dict[str, Any] | None = Field(default=None, description="Optional code execution output")
    ast_analysis: dict[str, Any] | None = Field(default=None, description="Optional AST static analysis facts")
    exercise_id: str | None = Field(default=None, max_length=36)
    session_id: str | None = Field(default=None, description="Tutor session UUID")
    difficulty: str | None = Field(default=None, description="Exercise difficulty tier")
    concept: str | None = Field(default=None, description="Concept topic name")
    require_live: bool = False
    learning_context: FruitLearningContext | None = None
    structured: bool = Field(default=False, description="Request strictly validated structured output schema")


class TutorConnectionManager:
    """Manages active WebSocket connections for the tutor."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        """Accept a new websocket connection."""
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a disconnected websocket."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def _handle_socratic_guide(
        self,
        websocket: WebSocket,
        msg: TutorClientMessage,
        user_id: str,
        code: str,
        context: dict[str, Any] | None,
    ) -> None:
        action = msg.action
        await websocket.send_json({"event": "stream_start", "action": action})
        session_id = msg.session_id or f"sess_{user_id}"

        if msg.structured or action == "socratic_coaching":
            coaching, retrieved_docs = await tutor_service.socratic_guide_structured(
                session_id=session_id,
                user_id=user_id,
                code=code,
                execution_result=msg.execution_result,
                ast_analysis=msg.ast_analysis,
                context=context,
                learning_query=msg.learning_context.student_query() if msg.learning_context else None,
            )
            await websocket.send_json(
                {
                    "event": "structured_coaching",
                    "action": action,
                    "data": coaching.model_dump(),
                    "sources": [d.document.id for d in retrieved_docs],
                }
            )
        else:
            async for chunk in tutor_service.socratic_guide_stream(
                session_id=session_id,
                user_id=user_id,
                code=code,
                execution_result=msg.execution_result,
                ast_analysis=msg.ast_analysis,
                context=context,
            ):
                await websocket.send_json({"event": "token", "chunk": chunk})

        await websocket.send_json({"event": "stream_end", "action": action})

    async def _handle_agent_coach(
        self,
        websocket: WebSocket,
        msg: TutorClientMessage,
        user_id: str,
        code: str,
        context: dict[str, Any] | None,
    ) -> None:
        action = msg.action
        await websocket.send_json({"event": "stream_start", "action": action})
        sess_id = msg.session_id or f"sess_{user_id}"
        async with AsyncSessionFactory() as db:
            await tutor_service.get_or_create_session(
                db, sess_id, user_id, exercise_id=(context or {}).get("exercise_id")
            )

        concept_label = (context or {}).get("current_concept", "DSA")
        difficulty_label = (context or {}).get("exercise_difficulty", "N/A")
        goal_prompt = (
            f"Analyze student code for concept '{concept_label}' "
            f"(difficulty: {difficulty_label}) using AST, execution, and RAG tools."
        )
        agent_state = AgentState(
            session_id=sess_id,
            task_prompt=goal_prompt,
            code=code,
            language=str((context or {}).get("preferred_language") or "python"),
            user_id=user_id,
            max_iterations=4,
        )
        final_state = await agent_orchestrator.run(agent_state, is_authenticated=True)
        await tutor_service.append_message(sess_id, "user", f"Tool-backed review requested: {code[:100]}...")
        await tutor_service.append_message(sess_id, "assistant", final_state.final_output)
        await websocket.send_json(
            {
                "event": "agent_coaching",
                "action": action,
                "session_id": sess_id,
                "data": {
                    "final_output": final_state.final_output,
                    "tool_trace": final_state.tool_trace,
                    "ast_analysis": final_state.ast_analysis,
                    "execution_result": final_state.execution_result,
                    "rag_sources": [r.get("id") for r in final_state.rag_context if isinstance(r, dict)],
                    "provider_supports_tools": final_state.provider_supports_tools,
                    "termination_reason": final_state.termination_reason,
                },
            }
        )
        await websocket.send_json({"event": "stream_end", "action": action})

    async def _dispatch_action(
        self,
        websocket: WebSocket,
        msg: TutorClientMessage,
        user_id: str,
        code: str,
        context: dict[str, Any] | None,
    ) -> None:
        action = msg.action
        session_id = msg.session_id or f"sess_{user_id}"
        if action in ("socratic_guide", "socratic_coaching"):
            await self._handle_socratic_guide(websocket, msg, user_id, code, context)
            return
        if action == "agent_coach":
            await self._handle_agent_coach(websocket, msg, user_id, code, context)
            return
        if action == "code_auditor":
            await websocket.send_json({"event": "stream_start", "action": action})
            async for chunk in tutor_service.code_auditor_stream(
                session_id=session_id,
                user_id=user_id,
                code=code,
                ast_analysis=msg.ast_analysis,
                context=context,
            ):
                await websocket.send_json({"event": "token", "chunk": chunk})
            await websocket.send_json({"event": "stream_end", "action": action})
            return
        if action == "complexity_analyst":
            await websocket.send_json({"event": "stream_start", "action": action})
            async for chunk in tutor_service.complexity_analyst_stream(
                session_id=session_id,
                user_id=user_id,
                code=code,
                context=context,
            ):
                await websocket.send_json({"event": "token", "chunk": chunk})
            await websocket.send_json({"event": "stream_end", "action": action})
            return
        await websocket.send_json({"error": f"Unknown action: {action}"})

    async def process_message(
        self,
        websocket: WebSocket,
        msg: TutorClientMessage,
        user_id: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        """Process incoming client message, dispatching structured or streaming response."""
        if msg.require_live or msg.learning_context:
            from src.modules.ai.byok_service import byok_service

            async with AsyncSessionFactory() as db:
                byok_cred = await byok_service.resolve_user_credential(db, user_id)
            if byok_cred is None and (
                tutor_service.gateway.default_provider_name == "mock"
                or not (settings.nim_api_key or settings.openai_api_key)
            ):
                await websocket.send_json({
                    "error": (
                        "AI coaching is unavailable. Configure your NVIDIA NIM or OpenAI API key in Settings. "
                        "The walkthrough remains usable."
                    ),
                    "code": "AI_COACH_UNAVAILABLE",
                })
                return
        action = msg.action
        code = msg.code
        if not code or not code.strip():
            code = "# No implementation written yet. Student is requesting starting guidance."

        # Input guardrail check
        guard_res = input_guardrail.validate(code, is_code=True)
        if not guard_res.is_safe:
            logger.warning(f"Guardrail flagged input from user {user_id}: {guard_res.flagged_reasons}")
            await websocket.send_json(
                {
                    "event": "guardrail_warning",
                    "message": "Input was flagged by safety guardrails and sanitized.",
                    "reasons": guard_res.flagged_reasons,
                }
            )
            code = guard_res.sanitized_prompt

        try:
            await self._dispatch_action(websocket, msg, user_id, code, context)
        except StructuredOutputValidationError as e:
            logger.warning(f"Structured output error for action '{action}': {e}")
            await websocket.send_json(
                {
                    "event": "structured_coaching_error",
                    "action": action,
                    "error": "The AI coach was unable to format structured feedback.",
                    "code": "STRUCTURED_COACHING_UNAVAILABLE",
                    "fallback_guidance": (
                        "Trace your base cases and loop termination manually while the coaching service recovers."
                    ),
                }
            )
            await websocket.send_json({"event": "stream_end", "action": action})
        except (ServiceUnavailableException, ProviderUnavailableException) as e:
            logger.warning(f"AI unavailable for action '{action}': {e}")
            await websocket.send_json(
                {
                    "error": "AI unavailable: the configured AI provider is unauthorized or unreachable.",
                    "code": "AI_UNAVAILABLE",
                }
            )
            await websocket.send_json({"event": "stream_end", "action": action})
        except StreamInterruptedException as e:
            logger.warning(f"Stream interrupted for action '{action}': {e}")
            await websocket.send_json(
                {
                    "error": "AI stream interrupted before completion. Reconnect or try again.",
                    "code": "STREAM_INTERRUPTED",
                }
            )
            await websocket.send_json({"event": "stream_end", "action": action})
        except Exception as e:
            logger.error(f"Error executing tutor action '{action}': {e}")
            # Sanitize client error: never expose raw provider exceptions, credentials, or tracebacks
            await websocket.send_json(
                {
                    "error": "An error occurred while generating tutoring feedback. Please try again.",
                    "code": "TUTOR_SERVICE_ERROR",
                }
            )
            await websocket.send_json({"event": "stream_end", "action": action})


manager = TutorConnectionManager()


async def get_ws_user(token: str, session: Any) -> User | None:
    """Authenticate WebSocket connection via Bearer token query parameter."""
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            return None
        user_id = payload.get("sub")
        if not user_id:
            return None
        repo = UserRepository(session)
        return await repo.get_by_id_with_role(user_id)
    except Exception as e:
        logger.debug(f"WebSocket token validation failed: {e}")
        return None


async def _prepare_ws_coaching_context(
    websocket: WebSocket,
    session: Any,
    user: User,
    raw_text: str,
) -> tuple[TutorClientMessage, dict[str, Any]] | None:
    """Validate incoming WS payload, enforce rate/quota limits, and build context."""
    raw_data = json.loads(raw_text)
    try:
        client_msg = TutorClientMessage.model_validate(raw_data)
    except ValidationError as val_err:
        err_details = [f"{e['loc']}: {e['msg']}" for e in val_err.errors()]
        await websocket.send_json({"error": f"Invalid message format: {'; '.join(err_details)}"})
        return None

    if client_msg.action in ("cancel", "interrupt"):
        return client_msg, {}

    if client_msg.exercise_id and not await session.scalar(
        select(Exercise.id).where(Exercise.id == client_msg.exercise_id)
    ):
        await websocket.send_json({"error": "Exercise unavailable.", "code": "EXERCISE_NOT_FOUND"})
        return None

    rl_res = await check_rate_limit_key(
        f"ws_tutor:{user.id}:{client_msg.action}",
        requests=20,
        window=60,
    )
    if not rl_res.allowed:
        await websocket.send_json(
            {
                "error": "Rate limit exceeded for coaching actions. Please wait before retrying.",
                "code": "RATE_LIMIT_EXCEEDED",
                "retry_after": rl_res.retry_after,
            }
        )
        return None

    uow = UnitOfWork(session=session)
    entitlement_service = EntitlementService(uow)
    try:
        await entitlement_service.consume_quota(
            user_id=user.id,
            resource="tutor_messages",
            amount=1,
            metadata_info={"action": client_msg.action},
        )
    except Exception as quota_err:
        await websocket.send_json({"error": str(quota_err)})
        return None

    profile = getattr(user, "profile", None)
    user_context = {
        "exercise_id": client_msg.exercise_id,
        "career_goal": profile.career_goal if profile else "General Software Engineering",
        "experience_level": profile.experience_level if profile else "Beginner",
        "preferred_language": profile.preferred_language if profile else "python",
        "exercise_difficulty": client_msg.difficulty or "N/A",
        "current_concept": client_msg.concept or "N/A",
    }
    return client_msg, user_context


async def _cancel_task(task: asyncio.Task[None] | None) -> None:
    """Cancel an active coaching task cleanly without propagating CancelledError."""
    if task is not None and not task.done():
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass


async def _run_ws_session_loop(websocket: WebSocket, session: Any, user: User) -> None:
    """Receive and dispatch WebSocket coaching messages until disconnect."""
    active_task: asyncio.Task[None] | None = None
    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                prepared = await _prepare_ws_coaching_context(websocket, session, user, raw_text)
                if prepared is None:
                    continue
                client_msg, user_context = prepared
                if client_msg.action in ("cancel", "interrupt"):
                    await _cancel_task(active_task)
                    active_task = None
                    await websocket.send_json({"event": "stream_cancelled", "action": client_msg.action})
                    await websocket.send_json({"event": "stream_end", "action": client_msg.action})
                    continue
                await _cancel_task(active_task)
                active_task = asyncio.create_task(
                    manager.process_message(websocket, client_msg, user.id, context=user_context)
                )
            except json.JSONDecodeError:
                await websocket.send_json({"error": "Invalid JSON format in payload."})
    except WebSocketDisconnect:
        await _cancel_task(active_task)
        manager.disconnect(websocket)
        logger.info(f"Disconnected WebSocket for user: {user.id}")


@router.websocket("")
async def websocket_tutor_endpoint(websocket: WebSocket) -> None:
    """WebSocket endpoint for real-time Socratic coaching and code intelligence."""
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008, reason="Missing token")
        return

    async with AsyncSessionFactory() as session:
        user = await get_ws_user(token, session)
        if not user or not user.is_active:
            logger.warning("Rejected WebSocket connection: unauthorized or inactive user.")
            await websocket.close(code=1008, reason="Unauthorized")
            return

        await manager.connect(websocket)
        logger.info(f"Accepted WebSocket connection for user: {user.id}")
        await _run_ws_session_loop(websocket, session, user)
