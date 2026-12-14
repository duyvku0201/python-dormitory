"""Repository for Student profile persistence."""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_

from app.extensions import db
from app.models.contract import Contract
from app.models.student import Student


class StudentRepository:
    """Data access for Student records."""

    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_by_id(self, student_id: Any) -> Student | None:
        return self.session.get(Student, student_id)

    def get_by_user_id(self, user_id: Any) -> Student | None:
        return (
            self.session.query(Student)
            .filter(Student.user_id == user_id, Student.is_deleted.is_(False))
            .first()
        )

    def get_by_student_code(self, code: str) -> Student | None:
        return (
            self.session.query(Student)
            .filter(Student.student_code == code, Student.is_deleted.is_(False))
            .first()
        )

    def get_by_national_id(self, cccd: str) -> Student | None:
        return (
            self.session.query(Student)
            .filter(Student.cccd == cccd, Student.is_deleted.is_(False))
            .first()
        )

    def has_active_contract(self, student_id: Any) -> bool:
        return (
            self.session.query(Contract.id)
            .filter(
                Contract.student_id == student_id,
                Contract.status.in_(("ACTIVE", "PENDING_CHECKIN")),
            )
            .first()
            is not None
        )

    def list_students(self, *, search: str | None = None, page: int = 1, page_size: int = 20):
        query = self.session.query(Student).filter(Student.is_deleted.is_(False))
        if search:
            pattern = f"%{search.strip()}%"
            query = query.filter(
                or_(Student.full_name.ilike(pattern), Student.student_code.ilike(pattern))
            )
        total = query.count()
        items = query.offset((page - 1) * page_size).limit(page_size).all()
        return items, total

    def save_student(self, student: Student) -> Student:
        self.session.add(student)
        return student
