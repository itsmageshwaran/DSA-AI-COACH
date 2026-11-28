"""Safe study note & problem statement upload handling, sanitization, and RAG indexing."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config.settings import settings
from src.domain.learning.models import StudyImport
from src.infrastructure.ai.guardrails.input_guard import input_guardrail
from src.infrastructure.vector.schemas import VectorDocument
from src.infrastructure.vector.store import vector_store

ALLOWED_EXTENSIONS = {".md", ".txt", ".json"}
ALLOWED_CONTENT_TYPES = {
    "text/plain",
    "text/markdown",
    "text/x-markdown",
    "application/json",
    "application/octet-stream",
    "",
}


class ProblemImportSchema(BaseModel):
    """Validated JSON schema for imported problem statements."""

    title: str = Field(..., min_length=2, max_length=200)
    instructions: str = Field(..., min_length=10, max_length=20000)
    concept: str = Field(default="Custom Import", max_length=120)
    difficulty: str = Field(default="medium", max_length=40)


def _sanitize_filename(filename: str) -> tuple[str, str]:
    base = Path(filename or "note.txt").name
    ext = Path(base).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext or 'none'}'. Allowed: .md, .txt, .json",
        )
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", base)[:120] or f"import{ext}"
    return safe_name, ext


def _chunk_text(text: str, chunk_size: int = 800) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    buf = ""
    for para in paragraphs:
        if len(buf) + len(para) + 2 <= chunk_size:
            buf = f"{buf}\n\n{para}".strip()
        else:
            if buf:
                chunks.append(buf)
            buf = para[:chunk_size]
    if buf:
        chunks.append(buf)
    return chunks or [text[:chunk_size]]


class StudyUploadService:
    """Service enforcing upload limits, untrusted-input scanning, safe disk storage, and RAG indexing."""

    @staticmethod
    def _extract_and_validate_text(
        raw_bytes: bytes, ext: str, safe_name: str, import_kind: str
    ) -> tuple[str, str, str, str]:
        if b"\x00" in raw_bytes:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Binary files are not permitted.")

        try:
            decoded_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File must be valid UTF-8 text.",
            ) from exc

        parsed_title = Path(safe_name).stem
        parsed_concept = "User Study Notes"
        index_text = decoded_text.strip()
        if not index_text:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File contains no readable text.")

        if ext == ".json":
            try:
                raw_json = json.loads(index_text)
                validated = ProblemImportSchema.model_validate(raw_json)
            except (json.JSONDecodeError, ValidationError) as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid problem JSON format: {exc}",
                ) from exc
            parsed_title = validated.title
            parsed_concept = validated.concept
            index_text = f"{validated.title} ({validated.difficulty} - {validated.concept})\n\n{validated.instructions}"
            import_kind = "problem_statement"

        return index_text, parsed_title, parsed_concept, import_kind

    async def upload_study_file(
        self,
        session: AsyncSession,
        user_id: str,
        file: UploadFile,
        import_kind: str = "study_note",
    ) -> dict[str, Any]:
        """Validate, scan, store, and vector-index an uploaded study note or problem JSON."""
        safe_name, ext = _sanitize_filename(file.filename or "")
        content_type = (file.content_type or "").split(";")[0].strip().lower()
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported content type '{content_type}'.",
            )

        raw_bytes = await file.read(settings.max_upload_size_bytes + 1)
        if not raw_bytes:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
        if len(raw_bytes) > settings.max_upload_size_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds maximum limit of {settings.max_upload_size_bytes // 1024} KB.",
            )

        index_text, parsed_title, parsed_concept, import_kind = self._extract_and_validate_text(
            raw_bytes=raw_bytes,
            ext=ext,
            safe_name=safe_name,
            import_kind=import_kind,
        )

        # Treat uploaded content as untrusted: scan each segment for adversarial instructions
        chunks = _chunk_text(index_text)
        for chunk in chunks:
            guard = input_guardrail.validate(chunk[:1900], is_code=False)
            if not guard.is_safe:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Uploaded content rejected by safety guardrails: {'; '.join(guard.flagged_reasons)}",
                )

        # Safe storage under user-scoped directory with generated UUID key (never client path)
        import_id = str(uuid.uuid4())
        storage_root = Path(settings.upload_storage_dir).resolve()
        storage_dir = (storage_root / user_id).resolve()
        if not storage_dir.is_relative_to(storage_root):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload user path.")
        storage_dir.mkdir(parents=True, exist_ok=True)
        storage_path = (storage_dir / f"{import_id}{ext}").resolve()
        storage_path.write_text(index_text, encoding="utf-8")

        # Index chunks into vector store scoped by owner_user_id
        docs = [
            VectorDocument(
                id=f"upload_{import_id}_{idx}",
                text=chunk,
                metadata={
                    "topic": parsed_concept,
                    "title": parsed_title,
                    "source": "user_upload",
                    "owner_user_id": user_id,
                    "import_id": import_id,
                },
            )
            for idx, chunk in enumerate(chunks)
        ]
        await vector_store.add_documents(docs)

        record = StudyImport(
            id=import_id,
            user_id=user_id,
            original_filename=safe_name,
            storage_key=str(storage_path),
            content_type=content_type or "text/plain",
            file_size_bytes=len(raw_bytes),
            import_kind=import_kind,
            status="indexed",
            parsed_title=parsed_title,
            chunk_count=len(docs),
            excerpt=index_text[:280],
        )
        session.add(record)
        await session.commit()
        await session.refresh(record)

        return self._serialize(record)

    @staticmethod
    def _serialize(rec: StudyImport) -> dict[str, Any]:
        return {
            "id": rec.id,
            "original_filename": rec.original_filename,
            "content_type": rec.content_type,
            "file_size_bytes": rec.file_size_bytes,
            "import_kind": rec.import_kind,
            "status": rec.status,
            "parsed_title": rec.parsed_title,
            "chunk_count": rec.chunk_count,
            "excerpt": rec.excerpt,
            "created_at": rec.created_at.isoformat() if rec.created_at else None,
        }

    async def list_uploads(self, session: AsyncSession, user_id: str) -> list[dict[str, Any]]:
        """List study imports belonging to the authenticated user."""
        stmt = select(StudyImport).where(StudyImport.user_id == user_id).order_by(desc(StudyImport.created_at))
        rows = list((await session.execute(stmt)).scalars().all())
        return [self._serialize(r) for r in rows]

    async def delete_upload(self, session: AsyncSession, user_id: str, import_id: str) -> dict[str, str]:
        """Delete an owned study import file, DB row, and vector chunks."""
        stmt = select(StudyImport).where(StudyImport.id == import_id)
        rec = (await session.execute(stmt)).scalar_one_or_none()
        if not rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study import not found")
        if rec.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this import")

        storage_root = Path(settings.upload_storage_dir).resolve()
        path = Path(rec.storage_key).resolve()
        if path.is_relative_to(storage_root) and path.exists() and path.is_file():
            path.unlink()

        vector_store.delete_documents([f"upload_{rec.id}_{idx}" for idx in range(rec.chunk_count)])

        await session.delete(rec)
        await session.commit()
        return {"status": "deleted", "id": import_id}

    async def search_user_notes(self, user_id: str, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        """Search canonical DSA docs plus only the authenticated user's uploaded study notes."""
        results = await vector_store.search(
            query=query,
            top_k=top_k,
            owner_user_id=user_id,
            include_user_uploads=True,
        )
        return [
            {
                "id": r.document.id,
                "text": r.document.text,
                "score": r.score,
                "metadata": r.document.metadata,
            }
            for r in results
        ]


study_upload_service = StudyUploadService()
