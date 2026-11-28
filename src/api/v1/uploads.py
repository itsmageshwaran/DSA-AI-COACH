"""FastAPI router for authenticated study note & problem statement imports."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.auth.models import User
from src.infrastructure.database.dependencies import get_db_session
from src.modules.auth.dependencies import get_current_active_user
from src.modules.billing.rate_limit import rate_limit
from src.modules.uploads.service import study_upload_service

router = APIRouter(prefix="/uploads", tags=["Study Imports"])


class PersonalSearchRequest(BaseModel):
    """Query schema for searching canonical and personal study imports."""

    query: str = Field(..., min_length=1, max_length=300)
    top_k: int = Field(default=3, ge=1, le=10)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit(requests=20, window=60, policy="user_or_ip", scope="study_upload"))],
)
async def upload_study_note(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    file: UploadFile = File(...),
    import_kind: str = Form(default="study_note"),
) -> dict[str, Any]:
    """Upload and index a .md, .txt, or .json study note / problem statement."""
    return await study_upload_service.upload_study_file(
        session=db,
        user_id=current_user.id,
        file=file,
        import_kind=import_kind,
    )


@router.get("", status_code=status.HTTP_200_OK)
async def list_study_imports(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[dict[str, Any]]:
    """List study notes and problems imported by the authenticated user."""
    return await study_upload_service.list_uploads(session=db, user_id=current_user.id)


@router.delete("/{import_id}", status_code=status.HTTP_200_OK)
async def delete_study_import(
    import_id: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, str]:
    """Delete an imported study note (owner only)."""
    return await study_upload_service.delete_upload(session=db, user_id=current_user.id, import_id=import_id)


@router.post("/search", status_code=status.HTTP_200_OK)
async def search_personal_knowledge(
    payload: PersonalSearchRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> list[dict[str, Any]]:
    """Search canonical knowledge plus the authenticated user's own imported notes."""
    return await study_upload_service.search_user_notes(
        user_id=current_user.id,
        query=payload.query,
        top_k=payload.top_k,
    )
