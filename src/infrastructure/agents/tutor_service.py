"""Tutor Service for Multi-Agent Socratic Guidance."""

from __future__ import annotations

import json
import asyncio
import uuid
from collections.abc import AsyncGenerator
from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.ai.gateway import ai_gateway
from src.infrastructure.ai.schemas import LLMMessage, TaskType
from src.domain.learning.models import TutorSession
from src.infrastructure.database.session import AsyncSessionFactory


class TutorService:
    """Coordinates multi-agent Socratic guidance over streaming connections."""

    def __init__(self) -> None:
        self.gateway = ai_gateway
        self._locks: dict[str, asyncio.Lock] = {}

    def _get_lock(self, session_id: str) -> asyncio.Lock:
        if session_id not in self._locks:
            self._locks[session_id] = asyncio.Lock()
        return self._locks[session_id]

    async def get_or_create_session(self, db_session: AsyncSession, session_id: str | None, user_id: str, exercise_id: str | None = None) -> TutorSession:
        if session_id:
            # Check if session exists at all first to enforce ownership explicitly
            stmt_exists = select(TutorSession).where(TutorSession.id == session_id)
            result_exists = await db_session.execute(stmt_exists)
            existing_session = result_exists.scalars().first()
            
            if existing_session:
                if existing_session.user_id != user_id:
                    raise PermissionError(f"Session {session_id} does not belong to user {user_id}")
                
                if not existing_session.expires_at.tzinfo:
                    existing_session.expires_at = existing_session.expires_at.replace(tzinfo=timezone.utc)
                if existing_session.expires_at > datetime.now(timezone.utc):
                    return existing_session
                else:
                    # Expired session but belongs to user, let it fall through and create a new session
                    # We will regenerate the session_id to avoid conflict on PK, or just reset it.
                    # Actually, since ID is PK, we can't create a new one with same ID. We must return error or update.
                    raise PermissionError(f"Session {session_id} is expired.")
                    
        # Create new
        new_session = TutorSession(
            id=session_id or str(uuid.uuid4()),
            user_id=user_id,
            exercise_id=exercise_id,
            messages_json="[]",
            expires_at=datetime.utcnow() + timedelta(hours=24)
        )
        db_session.add(new_session)
        await db_session.commit()
        await db_session.refresh(new_session)
        return new_session

    async def _append_message(self, session_id: str, role: str, content: str) -> None:
        lock = self._get_lock(session_id)
        async with lock:
            # We need a new session context to not block the stream
            async with AsyncSessionFactory() as db:
                for attempt in range(3):
                    try:
                        stmt = select(TutorSession).where(TutorSession.id == session_id)
                        result = await db.execute(stmt)
                        tutor_session = result.scalars().first()
                        if not tutor_session:
                            return

                        messages = json.loads(tutor_session.messages_json)
                        messages.append({"role": role, "content": content})
                        
                        # Context window limit
                        if len(messages) > 20:
                            messages = messages[-20:]

                        tutor_session.messages_json = json.dumps(messages)
                        tutor_session.updated_at = datetime.now(timezone.utc)
                        await db.commit()
                        break
                    except Exception as e:
                        await db.rollback()
                        if attempt == 2:
                            raise e
                        await asyncio.sleep(0.1)

    async def _stream_agent_response(
        self,
        session_id: str,
        user_id: str,
        system_prompt: str,
        user_prompt: str,
        context: dict | None = None
    ) -> AsyncGenerator[str, None]:
        
        # Load conversation history
        async with AsyncSessionFactory() as db:
            tutor_session = await self.get_or_create_session(db, session_id, user_id)
            history = json.loads(tutor_session.messages_json)
        
        if context:
            system_prompt += f"\nContext:\n{json.dumps(context, indent=2)}"
            
        messages = [LLMMessage(role="system", content=system_prompt)]
        
        for msg in history:
            messages.append(LLMMessage(**msg))
            
        messages.append(LLMMessage(role="user", content=user_prompt))

        # We append user message to db before generating
        await self._append_message(session_id, "user", user_prompt)

        full_response = ""
        async for chunk in self.gateway.generate_stream(
            messages=messages,
            task_type=TaskType.SOCRATIC_TUTOR,
        ):
            full_response += chunk
            yield chunk

        # Append assistant message
        await self._append_message(session_id, "assistant", full_response)


    async def socratic_guide_stream(
        self, session_id: str, user_id: str, code: str, execution_result: dict | None, ast_analysis: dict | None, context: dict | None = None
    ) -> AsyncGenerator[str, None]:
        """Socratic Guide Agent: Asks focused, low cognitive load diagnostic counter-questions."""
        system_prompt = (
            "You are the Socratic DSA Coach. Your mission is to help the student solve algorithmic problems "
            "themselves with maximum clarity and MINIMAL cognitive load.\n\n"
            "CRITICAL RULES:\n"
            "1. NEVER output internal monologues, preamble ('We need to...', 'Let me think...'), or restate the full problem.\n"
            "2. DO NOT write the complete solution or full code.\n"
            "3. Keep your total response under 100 words. Be encouraging, concise, and punchy.\n"
            "4. Structure your response in exactly 3 clean visual blocks:\n"
            "   - ?? **Observation**: 1 punchy sentence about where they currently are or what the code is doing.\n"
            "   - ?? **Key Question**: 1 single, thought-provoking question to unlock the next logical step.\n"
            "   - ? **Hint**: 1 small hint (e.g., mention a data structure, lookup technique, or edge case)."
        )
        user_prompt = f"Student's Current Code:\n```python\n{code}\n```\n"
        if execution_result:
            user_prompt += f"Execution Feedback: {json.dumps(execution_result.get('status') or execution_result.get('error') or 'Tested')}\n"
        if ast_analysis:
            user_prompt += f"AST Complexity Estimate: {json.dumps(ast_analysis)}\n"

        async for chunk in self._stream_agent_response(session_id, user_id, system_prompt, user_prompt, context):
            yield chunk

    async def code_auditor_stream(
        self, session_id: str, user_id: str, code: str, ast_analysis: dict | None, context: dict | None = None
    ) -> AsyncGenerator[str, None]:
        """Code Auditor Agent: Evaluates code structure and edge cases cleanly."""
        system_prompt = (
            "You are the Code Auditor Agent. Spot structural flaws and edge cases with minimal cognitive load.\n\n"
            "CRITICAL RULES:\n"
            "1. NO internal reasoning or meta-commentary.\n"
            "2. Keep the answer under 90 words.\n"
            "3. Structure with 2 bullet points:\n"
            "   - ?? **Vulnerability / Inefficiency**: Point out 1 potential bug or bottleneck.\n"
            "   - ??? **Edge Case to Check**: Name 1 specific input to test (e.g., negative numbers, empty input)."
        )
        user_prompt = f"Code:\n```python\n{code}\n```\n"
        if ast_analysis:
            user_prompt += f"AST Findings: {json.dumps(ast_analysis)}\n"

        async for chunk in self._stream_agent_response(session_id, user_id, system_prompt, user_prompt, context):
            yield chunk

    async def complexity_analyst_stream(
        self, session_id: str, user_id: str, code: str, context: dict | None = None
    ) -> AsyncGenerator[str, None]:
        """Complexity Analyst Agent: Analyzes time/space complexity concisely."""
        system_prompt = (
            "You are the Complexity Analyst Agent. Give instant, crystal-clear Big-O complexity feedback.\n\n"
            "CRITICAL RULES:\n"
            "1. NO internal monologue.\n"
            "2. Format strictly as:\n"
            "   - ?? **Time Complexity**: Big-O with 1 short sentence explaining why.\n"
            "   - ?? **Space Complexity**: Big-O with 1 short sentence explaining why.\n"
            "   - ?? **Target Optimal**: What Big-O is expected for top tech interviews on this problem."
        )
        user_prompt = f"Code:\n```python\n{code}\n```\n"

        async for chunk in self._stream_agent_response(session_id, user_id, system_prompt, user_prompt, context):
            yield chunk


tutor_service = TutorService()
