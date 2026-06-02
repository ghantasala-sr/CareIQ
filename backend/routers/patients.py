from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException

from data.schemas import Patient
from data.store import get_patient, patients

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("", response_model=List[Patient])
async def list_patients() -> List[Patient]:
    """All patients, used to populate the patient picker dropdown."""
    return patients()


@router.get("/{patient_id}", response_model=Patient)
async def patient_detail(patient_id: str) -> Patient:
    patient = get_patient(patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found")
    return patient
