"""Schemas, PII masking, and validation for Student endpoints."""

from __future__ import annotations

from typing import Any


def mask_national_id(national_id: str | None) -> str | None:
    """Mask CCCD/national ID so only the last 4 digits are visible."""
    if not national_id:
        return national_id
    if len(national_id) <= 4:
        return national_id
    return "*" * (len(national_id) - 4) + national_id[-4:]


def serialize_student(student: Any, *, mask_pii: bool = True) -> dict[str, Any]:
    cccd = mask_national_id(student.cccd) if mask_pii else student.cccd
    return {
        "id": str(student.id),
        "user_id": str(student.user_id),
        "student_code": student.student_code,
        "full_name": student.full_name,
        "cccd": cccd,
        "phone_number": getattr(student, "phone_number", None),
        "address": getattr(student, "address", None),
        "version_id": getattr(student, "version_id", 1),
        "is_deleted": bool(getattr(student, "is_deleted", False)),
    }
