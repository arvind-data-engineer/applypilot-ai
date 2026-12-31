"""Locally saved answers to recurring application questions."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.profile import LOCAL_OWNER_KEY, utcnow


class AnswerMemory(Base):
    """One user-confirmed answer that can be suggested on future forms."""

    __tablename__ = "answer_memories"
    __table_args__ = (
        UniqueConstraint(
            "owner_key", "question_hash", name="uq_answer_memories_owner_question"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False, default=LOCAL_OWNER_KEY)
    question_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    normalized_question: Mapped[str] = mapped_column(Text, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(String(80))
    use_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
