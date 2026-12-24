"""Student profile service with RBAC, PII masking, versioning, and audit."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from app.extensions import db
from app.models.student import Student
from app.modules.students.repository import StudentRepository
from app.security.permissions import (
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLE_STUDENT,
    ForbiddenError,
    require_owner_or_roles,
    require_roles,
)
from app.services.audit import record_audit_event
from app.services.restore import restore_entity
from app.services.soft_delete import soft_delete_entity
from app.services.unit_of_work import bump_version
from app.services.versioning import build_snapshot, record_version

STUDENT_SELF_EDITABLE_FIELDS = frozenset({"phone_number", "address"})
MANAGER_EDITABLE_FIELDS = frozenset({"student_code", "full_name", "cccd", "phone_number", "address", "gender", "faculty", "class_name", "academic_year"})


class StudentService:
    """Business logic for Student profile CRUD, search, soft delete, and restore."""

    def __init__(self, repo: StudentRepository | None = None, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session
        self.repo = repo if repo is not None else StudentRepository(session=self.session)

    def create_student(self, *, actor: dict[str, Any] | None, data: dict[str, Any]) -> Student:
        require_roles(actor, {ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT})
        student_code = (data.get("student_code") or "").strip()
        full_name = (data.get("full_name") or "").strip()
        cccd = (data.get("cccd") or "").strip()
        if not student_code or not full_name or not cccd:
            raise ValueError("student_code, full_name, and cccd are required")

        if self.repo.get_by_student_code(student_code) is not None:
            raise ValueError("student_code already exists")
        if self.repo.get_by_national_id(cccd) is not None:
            raise ValueError("cccd already exists")

        user_id = (
            actor["id"] if actor["role"] == ROLE_STUDENT else data.get("user_id")
        )
        if not user_id:
            raise ValueError("user_id is required")

        date_of_birth = data.get("date_of_birth")
        if isinstance(date_of_birth, str):
            try:
                date_of_birth = date.fromisoformat(date_of_birth)
            except ValueError:
                raise ValueError("date_of_birth must be a valid ISO date") from None
        if not isinstance(date_of_birth, date):
            raise ValueError("date_of_birth is required")

        profile_fields = {
            "gender": 16,
            "faculty": 120,
            "class_name": 80,
            "academic_year": 32,
        }
        profile = {}
        for field, max_length in profile_fields.items():
            value = data.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} is required")
            value = value.strip()
            if len(value) > max_length:
                raise ValueError(f"{field} must be at most {max_length} characters")
            profile[field] = value

        student = Student(
            id=uuid.uuid4(),
            user_id=user_id,
            student_code=student_code,
            full_name=full_name,
            cccd=cccd,
            date_of_birth=date_of_birth,
            gender=profile["gender"],
            phone_number=data.get("phone_number") or "",
            address=data.get("address") or "",
            faculty=profile["faculty"],
            class_name=profile["class_name"],
            academic_year=profile["academic_year"],
            version_id=1,
            is_deleted=False,
        )
        self.repo.save_student(student)
        record_version(
            session=self.session,
            entity_type="STUDENT",
            entity_id=student.id,
            version_no=1,
            snapshot=build_snapshot(student),
            actor_id=actor["id"],
            reason="create student profile",
        )
        record_audit_event(
            session=self.session,
            actor_id=actor["id"],
            action="CREATE",
            entity_type="STUDENT",
            record_id=student.id,
            previous_version=None,
            new_version=1,
        )
        return student

    def list_students(self, *, actor: dict[str, Any] | None, search: str | None = None, page: int = 1, page_size: int = 20):
        require_roles(actor, {ROLE_ADMIN, ROLE_MANAGER})
        return self.repo.list_students(search=search, page=page, page_size=page_size)

    def get_student(self, *, actor: dict[str, Any] | None, student_id: Any) -> Student:
        student = self.repo.get_by_id(student_id)
        if student is None or student.is_deleted:
            raise LookupError("Student not found")
        require_owner_or_roles(actor, student.user_id, {ROLE_ADMIN, ROLE_MANAGER})
        return student

    def get_own_student(self, *, actor: dict[str, Any] | None) -> Student:
        verified = require_roles(actor, {ROLE_STUDENT})
        student = self.repo.get_by_user_id(verified["id"])
        if student is None:
            raise LookupError("Student profile not found")
        return student

    def update_student(
        self,
        *,
        actor: dict[str, Any] | None,
        student_id: Any,
        expected_version: int,
        data: dict[str, Any],
        reason: str | None = None,
    ) -> Student:
        student = self.repo.get_by_id(student_id)
        if student is None or student.is_deleted:
            raise LookupError("Student not found")
        require_owner_or_roles(actor, student.user_id, {ROLE_ADMIN, ROLE_MANAGER})

        allowed_fields = (
            STUDENT_SELF_EDITABLE_FIELDS if actor["role"] == ROLE_STUDENT else MANAGER_EDITABLE_FIELDS
        )
        forbidden = set(data.keys()) - allowed_fields
        if forbidden:
            raise ForbiddenError(f"Cannot edit restricted fields: {', '.join(sorted(forbidden))}")

        prev_version = student.version_id
        new_version = bump_version(student, expected_version)
        for key, value in data.items():
            setattr(student, key, value)

        record_version(
            session=self.session,
            entity_type="STUDENT",
            entity_id=student.id,
            version_no=new_version,
            snapshot=build_snapshot(student),
            actor_id=actor["id"],
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=actor["id"],
            action="UPDATE",
            entity_type="STUDENT",
            record_id=student.id,
            previous_version=prev_version,
            new_version=new_version,
            reason=reason,
        )
        return student

    def delete_student(
        self,
        *,
        actor: dict[str, Any] | None,
        student_id: Any,
        expected_version: int,
        reason: str | None = None,
    ) -> Student:
        require_roles(actor, {ROLE_ADMIN, ROLE_MANAGER})
        student = self.repo.get_by_id(student_id)
        if student is None:
            raise LookupError("Student not found")
        return soft_delete_entity(
            session=self.session,
            entity=student,
            entity_type="STUDENT",
            actor_id=actor["id"],
            expected_version=expected_version,
            reason=reason,
            has_active_children=self.repo.has_active_contract(student.id),
            children_error="Cannot delete student with active contract",
        )

    def restore_student(
        self,
        *,
        actor: dict[str, Any] | None,
        student_id: Any,
        expected_version: int,
        reason: str | None = None,
    ) -> Student:
        require_roles(actor, {ROLE_ADMIN, ROLE_MANAGER})
        student = self.repo.get_by_id(student_id)
        if student is None:
            raise LookupError("Student not found")
        has_conflict = (
            self.repo.get_by_student_code(student.student_code) is not None
            or self.repo.get_by_national_id(student.cccd) is not None
        )
        return restore_entity(
            session=self.session,
            entity=student,
            entity_type="STUDENT",
            actor_id=actor["id"],
            expected_version=expected_version,
            reason=reason,
            has_unique_conflict=has_conflict,
        )
