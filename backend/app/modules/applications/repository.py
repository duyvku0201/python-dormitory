"""Persistence queries for applications and approval-created records."""

from __future__ import annotations

from typing import Any

from app.extensions import db
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.invoice import Invoice
from app.models.payment import RegistrationRestriction
from app.models.period import StayPeriod
from app.models.student import Student


class ApplicationRepository:
    """Data access for applications, students, periods, and approval records."""

    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_student_by_user_id(self, user_id: Any) -> Student | None:
        return (
            self.session.query(Student)
            .filter(Student.user_id == user_id, Student.is_deleted.is_(False))
            .first()
        )

    def get_student(self, student_id: Any) -> Student | None:
        return self.session.get(Student, student_id)

    def get_period(self, period_id: Any) -> StayPeriod | None:
        return self.session.get(StayPeriod, period_id)

    def has_active_application(self, student_id: Any, period_id: Any) -> bool:
        return (
            self.session.query(Application.id)
            .filter(
                Application.student_id == student_id,
                Application.stay_period_id == period_id,
                Application.status.in_(("PENDING", "UNDER_REVIEW", "APPROVED")),
            )
            .first()
            is not None
        )

    def has_active_restriction(self, student_id: Any) -> bool:
        return (
            self.session.query(RegistrationRestriction.id)
            .filter(
                RegistrationRestriction.student_id == student_id,
                RegistrationRestriction.status == "ACTIVE",
            )
            .first()
            is not None
        )

    def save_application(self, application: Application) -> Application:
        self.session.add(application)
        return application

    def get_application(self, application_id: Any) -> Application | None:
        return self.session.get(Application, application_id)

    def get_application_for_update(self, application_id: Any) -> Application | None:
        return (
            self.session.query(Application)
            .filter(Application.id == application_id)
            .with_for_update()
            .first()
        )

    def list_applications(
        self,
        *,
        student_id: Any | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Application], int]:
        query = self.session.query(Application)
        if student_id is not None:
            query = query.filter(Application.student_id == student_id)
        if status:
            query = query.filter(Application.status == status)
        total = query.count()
        items = (
            query.order_by(Application.submitted_at.desc(), Application.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return items, total

    def save_contract(self, contract: Contract) -> Contract:
        self.session.add(contract)
        return contract

    def save_room_stay(self, room_stay: RoomStay) -> RoomStay:
        self.session.add(room_stay)
        return room_stay

    def save_invoice(self, invoice: Invoice) -> Invoice:
        self.session.add(invoice)
        return invoice
