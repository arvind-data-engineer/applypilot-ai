"""Persistence and lookup for user-confirmed application answers."""

from __future__ import annotations

import hashlib
import re

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.answers import AnswerMemory
from app.models.profile import LOCAL_OWNER_KEY, utcnow
from app.schemas.answers import AnswerMemoryCreate, AnswerMemoryResponse

MAX_ANSWER_RESULTS = 500


def normalize_question(question: str) -> str:
    """Normalize punctuation and spacing for stable exact-question reuse."""
    return re.sub(r"[^a-z0-9]+", " ", question.casefold()).strip()


def question_hash(question: str) -> str:
    return hashlib.sha256(normalize_question(question).encode("utf-8")).hexdigest()


def list_answers(
    session: Session,
    *,
    search: str | None = None,
    owner_key: str = LOCAL_OWNER_KEY,
) -> list[AnswerMemoryResponse]:
    statement = select(AnswerMemory).where(AnswerMemory.owner_key == owner_key)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        statement = statement.where(
            or_(AnswerMemory.question.ilike(pattern), AnswerMemory.answer.ilike(pattern))
        )
    rows = session.scalars(
        statement.order_by(AnswerMemory.updated_at.desc(), AnswerMemory.id.desc()).limit(
            MAX_ANSWER_RESULTS
        )
    )
    return [AnswerMemoryResponse.model_validate(row) for row in rows]


def remember_answer(
    session: Session,
    payload: AnswerMemoryCreate,
    *,
    owner_key: str = LOCAL_OWNER_KEY,
) -> AnswerMemoryResponse:
    normalized = normalize_question(payload.question)
    if len(normalized) < 2:
        raise AppError("Question must contain at least two letters or numbers.", code="validation_error", status_code=400)

    row = session.scalar(
        select(AnswerMemory).where(
            AnswerMemory.owner_key == owner_key,
            AnswerMemory.question_hash == question_hash(payload.question),
        )
    )
    if row is None:
        row = AnswerMemory(
            owner_key=owner_key,
            question_hash=question_hash(payload.question),
            normalized_question=normalized,
            question=payload.question,
            answer=payload.answer,
            category=payload.category,
        )
        session.add(row)
    else:
        row.question = payload.question
        row.normalized_question = normalized
        row.answer = payload.answer
        row.category = payload.category
        row.updated_at = utcnow()
    session.commit()
    session.refresh(row)
    return AnswerMemoryResponse.model_validate(row)


def record_answer_use(
    session: Session,
    answer_id: int,
    *,
    owner_key: str = LOCAL_OWNER_KEY,
) -> AnswerMemoryResponse:
    row = session.scalar(
        select(AnswerMemory).where(
            AnswerMemory.id == answer_id, AnswerMemory.owner_key == owner_key
        )
    )
    if row is None:
        raise AppError("Saved answer not found.", code="answer_not_found", status_code=404)
    row.use_count += 1
    row.last_used_at = utcnow()
    session.commit()
    session.refresh(row)
    return AnswerMemoryResponse.model_validate(row)


def delete_answer(
    session: Session,
    answer_id: int,
    *,
    owner_key: str = LOCAL_OWNER_KEY,
) -> None:
    row = session.scalar(
        select(AnswerMemory).where(
            AnswerMemory.id == answer_id, AnswerMemory.owner_key == owner_key
        )
    )
    if row is None:
        raise AppError("Saved answer not found.", code="answer_not_found", status_code=404)
    session.delete(row)
    session.commit()
