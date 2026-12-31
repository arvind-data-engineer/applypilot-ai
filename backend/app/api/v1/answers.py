"""Manage saved answers for recurring application questions."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.answers import AnswerMemoryCreate, AnswerMemoryResponse
from app.services import answer_service

router = APIRouter(prefix="/answers", tags=["answer memory"])
SessionDep = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[AnswerMemoryResponse], summary="List saved application answers")
def list_answers(
    session: SessionDep,
    search: str | None = Query(default=None, max_length=200),
) -> list[AnswerMemoryResponse]:
    return answer_service.list_answers(session, search=search)


@router.post("", response_model=AnswerMemoryResponse, summary="Save or update an answer for reuse")
def remember_answer(
    payload: AnswerMemoryCreate,
    session: SessionDep,
) -> AnswerMemoryResponse:
    return answer_service.remember_answer(session, payload)


@router.post(
    "/{answer_id}/use",
    response_model=AnswerMemoryResponse,
    summary="Record that a saved answer was used",
)
def record_answer_use(answer_id: int, session: SessionDep) -> AnswerMemoryResponse:
    return answer_service.record_answer_use(session, answer_id)


@router.delete("/{answer_id}", status_code=204, summary="Delete a saved answer")
def delete_answer(answer_id: int, session: SessionDep) -> Response:
    answer_service.delete_answer(session, answer_id)
    return Response(status_code=204)
