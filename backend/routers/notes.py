from __future__ import annotations

from fastapi import APIRouter

from data.schemas import NoteRequest, NoteResponse
from services.notes import generate_note

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post("/generate", response_model=NoteResponse)
async def generate(request: NoteRequest) -> NoteResponse:
    return generate_note(request.session_id, request.patient_id, request.note_type, request.user_role)
