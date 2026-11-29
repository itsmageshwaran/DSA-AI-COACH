"""Tutor sockets must require the same token type as HTTP authentication."""

from unittest.mock import AsyncMock, patch

import pytest

from src.api.v1.tutor import get_ws_user


@pytest.mark.asyncio
@pytest.mark.parametrize("token_type", ["refresh", None, "invalid"])
async def test_tutor_rejects_non_access_tokens_before_user_lookup(token_type: str | None) -> None:
    """Ensure non-access tokens are rejected immediately prior to repository queries."""
    with (
        patch("src.api.v1.tutor.decode_token", return_value={"sub": "user-1", "type": token_type}),
        patch("src.api.v1.tutor.UserRepository") as repository,
    ):
        assert await get_ws_user("signed-token", object()) is None
        repository.assert_not_called()


@pytest.mark.asyncio
async def test_tutor_accepts_access_token_and_loads_its_subject() -> None:
    """Ensure valid access tokens resolve and return the associated user model."""
    user = object()
    with (
        patch("src.api.v1.tutor.decode_token", return_value={"sub": "user-1", "type": "access"}),
        patch("src.api.v1.tutor.UserRepository") as repository,
    ):
        repository.return_value.get_by_id_with_role = AsyncMock(return_value=user)
        assert await get_ws_user("signed-token", object()) is user
        repository.return_value.get_by_id_with_role.assert_awaited_once_with("user-1")
