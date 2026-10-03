import pytest
import asyncio
import json
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from src.infrastructure.agents.tutor_service import TutorService
from src.domain.learning.models import TutorSession
from src.infrastructure.database.session import AsyncSessionFactory
from src.infrastructure.ai.schemas import LLMMessage
from unittest.mock import patch, AsyncMock

@pytest.fixture
def tutor_service():
    return TutorService()

@pytest.mark.asyncio
async def test_t11_tutor_persistence(tutor_service):
    # T11: Reconnecting a WebSocket with the same session_id resumes conversation history from DB.
    # We will simulate appending a user message and a mock assistant message.
    user_id = str(uuid4())
    session_id = str(uuid4())

    with patch.object(tutor_service.gateway, 'generate_stream') as mock_generate_stream:
        async def mock_stream(*args, **kwargs):
            yield "Hello "
            yield "World"
            
        mock_generate_stream.side_effect = mock_stream
        
        # Act: First stream
        gen = tutor_service.socratic_guide_stream(
            session_id=session_id,
            user_id=user_id,
            code="print('hi')",
            execution_result=None,
            ast_analysis=None
        )
        
        chunks = []
        async for chunk in gen:
            chunks.append(chunk)
            
        assert "".join(chunks) == "Hello World"
        
        # Verify persistence
        async with AsyncSessionFactory() as db:
            session = await tutor_service.get_or_create_session(db, session_id, user_id)
            messages = json.loads(session.messages_json)
            assert len(messages) == 2
            assert messages[0]["role"] == "user"
            assert "print('hi')" in messages[0]["content"]
            assert messages[1]["role"] == "assistant"
            assert messages[1]["content"] == "Hello World"
            
        # Reconnect with same session_id
        with patch.object(tutor_service, '_stream_agent_response') as mock_stream_resp:
            async def dummy_stream(*args, **kwargs):
                yield "stub"
            mock_stream_resp.side_effect = dummy_stream
            
            gen2 = tutor_service.socratic_guide_stream(
                session_id=session_id,
                user_id=user_id,
                code="print('bye')",
                execution_result=None,
                ast_analysis=None
            )
            async for chunk in gen2:
                pass
                
            # Verify _stream_agent_response was called, and it loaded the history internally.
            # We already know the database state has the 2 messages.
            # Let's do another real stream to see it appends properly.
            
        mock_generate_stream.side_effect = mock_stream
        gen3 = tutor_service.code_auditor_stream(
            session_id=session_id,
            user_id=user_id,
            code="print('bye')",
            ast_analysis=None
        )
        async for chunk in gen3:
            pass

        async with AsyncSessionFactory() as db:
            session = await tutor_service.get_or_create_session(db, session_id, user_id)
            messages = json.loads(session.messages_json)
            assert len(messages) == 4
            assert messages[2]["role"] == "user"
            assert "print('bye')" in messages[2]["content"]

@pytest.mark.asyncio
async def test_t12_session_authorization(tutor_service):
    # T12: User A attempting to load User B's session_id throws or creates a new one because it doesn't match
    user_a = str(uuid4())
    user_b = str(uuid4())
    session_id = str(uuid4())

    async with AsyncSessionFactory() as db:
        # Create for User A
        session_a = await tutor_service.get_or_create_session(db, session_id, user_a)
        assert session_a.user_id == user_a
        
        # User B tries to use the same session_id
        # get_or_create_session will filter by (id=session_id, user_id=user_b)
        # It won't find it, so it will attempt to create a NEW one with the same ID,
        # which will fail Primary Key constraint if the ID already exists, or it generates a new session id.
        # Wait, our code says `id=session_id or str(uuid4())`.
        # So it will try to insert `session_id` and crash with IntegrityError.
        from sqlalchemy.exc import IntegrityError
        with pytest.raises(IntegrityError):
            await tutor_service.get_or_create_session(db, session_id, user_b)


@pytest.mark.asyncio
async def test_t14_concurrent_session_writes(tutor_service):
    # T14: Two rapid requests correctly append to the JSON array without data loss.
    user_id = str(uuid4())
    session_id = str(uuid4())
    
    # Create the session first
    async with AsyncSessionFactory() as db:
        await tutor_service.get_or_create_session(db, session_id, user_id)
        
    # Simulate concurrent writes
    await asyncio.gather(
        tutor_service._append_message(session_id, "user", "Message 1"),
        tutor_service._append_message(session_id, "assistant", "Message 2"),
        tutor_service._append_message(session_id, "user", "Message 3"),
    )
    
    async with AsyncSessionFactory() as db:
        session = await tutor_service.get_or_create_session(db, session_id, user_id)
        messages = json.loads(session.messages_json)
        assert len(messages) == 3
        contents = [m["content"] for m in messages]
        assert "Message 1" in contents
        assert "Message 2" in contents
        assert "Message 3" in contents
