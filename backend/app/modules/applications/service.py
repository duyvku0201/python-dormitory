"""Application lifecycle and atomic room approval workflow."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.extensions import db
from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.invoice import Invoice
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.applications.allocation import RoomAllocator
from app.modules.applications.repository import ApplicationRepository
from app.modules.applications.schemas import parse_due_at, validate_application_payload
from app.modules.auth.service import ConflictError
from app.modules.facilities.repository import FacilityRepository
from app.modules.periods.service import PeriodService
from app.security.permissions import (
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLE_STUDENT,
    require_owner_or_roles,
    require_roles,
)
from app.services.audit import record_audit_event
from app.services.unit_of_work import bump_version
from app.services.versioning import build_snapshot, record_version


_MANAGER_ROLES = {ROLE_ADMIN, ROLE_MANAGER}
_APPLICATION_ROLES = _MANAGER_ROLES | {ROLE_STUDENT}
_ACTIVE_STATUSES = {"PENDING", "UNDER_REVIEW", "APPROVED"}


class ApplicationService:
    """Create, review, allocate, and approve dormitory applications."""

    def __init__(
        self,
        repo: ApplicationRepository | None = None,
        facility_repo: FacilityRepository | None = None,
        session: Any | None = None,
    ) -> None:
        self.session = session if session is not None else db.session
        self.repo = repo if repo is not None else ApplicationRepository(session=self.session)
        self.facility_repo = (
            facility_repo
            if facility_repo is not None
            else FacilityRepository(session=self.session)
        )
        self.allocator = RoomAllocator(self.facility_repo)

    @staticmethod
    def _reason(reason: str | None) -> str:
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required")
        return reason.strip()

    def _application_for_update(self, application_id: Any) -> Application:
        application = self.repo.get_application_for_update(application_id)
        if application is None:
            raise LookupError("Application not found")
        return application

    def _student_for_application(self, application: Application):
        student = self.repo.get_student(application.student_id)
        if student is None or student.is_deleted:
            raise LookupError("Student not found")
        return student

    def _owned_application(self, actor: dict[str, Any], application: Application) -> None:
        student = self._student_for_application(application)
        require_owner_or_roles(actor, student.user_id, _MANAGER_ROLES)

    def _record_application_change(
        self,
        *,
        application: Application,
        actor_id: Any,
        previous_version: int,
        reason: str,
        action: str,
    ) -> None:
        record_version(
            session=self.session,
            entity_type="APPLICATION",
            entity_id=application.id,
            version_no=application.version_id,
            snapshot=build_snapshot(application),
            actor_id=actor_id,
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=actor_id,
            action=action,
            entity_type="APPLICATION",
            record_id=application.id,
            previous_version=previous_version,
            new_version=application.version_id,
            reason=reason,
        )

    def create_application(
        self,
        *,
        actor: dict[str, Any] | None,
        data: dict[str, Any],
    ) -> Application:
        verified = require_roles(actor, {ROLE_STUDENT})
        values = validate_application_payload(data)
        student = self.repo.get_student_by_user_id(verified["id"])
        if student is None or student.is_deleted:
            raise LookupError("Student profile not found")
        period = self.repo.get_period(values["stay_period_id"])
        if period is None:
            raise LookupError("Stay period not found")
        if not PeriodService.is_registration_open(period):
            raise ConflictError("Stay period is not open for registration")
        if self.repo.has_active_restriction(student.id):
            raise ConflictError("Student has an active registration restriction")
        if self.repo.has_active_application(student.id, period.id):
            raise ConflictError("Student already has an active application for this period")

        application = Application(
            id=uuid.uuid4(),
            student_id=student.id,
            stay_period_id=period.id,
            desired_capacity=values["desired_capacity"],
            status="PENDING",
            version_id=1,
            submitted_at=datetime.now(timezone.utc),
        )
        self.repo.save_application(application)
        record_version(
            session=self.session,
            entity_type="APPLICATION",
            entity_id=application.id,
            version_no=1,
            snapshot=build_snapshot(application),
            actor_id=verified["id"],
            reason="submit application",
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CREATE",
            entity_type="APPLICATION",
            record_id=application.id,
            new_version=1,
        )
        return application

    def list_applications(
        self,
        *,
        actor: dict[str, Any] | None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Application], int]:
        verified = require_roles(actor, _APPLICATION_ROLES)
        if status is not None:
            status = status.strip().upper()
            if status not in {"PENDING", "UNDER_REVIEW", "APPROVED", "REJECTED", "CANCELLED"}:
                raise ValueError("Unsupported application status")
        student_id = None
        if verified["role"] == ROLE_STUDENT:
            student = self.repo.get_student_by_user_id(verified["id"])
            if student is None or student.is_deleted:
                raise LookupError("Student profile not found")
            student_id = student.id
        return self.repo.list_applications(
            student_id=student_id,
            status=status,
            page=page,
            page_size=page_size,
        )

    def get_application(
        self,
        *,
        actor: dict[str, Any] | None,
        application_id: Any,
    ) -> Application:
        verified = require_roles(actor, _APPLICATION_ROLES)
        application = self.repo.get_application(application_id)
        if application is None:
            raise LookupError("Application not found")
        self._owned_application(verified, application)
        return application

    def period_names(self, applications: list[Application]) -> dict[Any, str]:
        period_ids = {application.stay_period_id for application in applications}
        if not period_ids:
            return {}
        return dict(
            self.session.query(StayPeriod.id, StayPeriod.name)
            .filter(StayPeriod.id.in_(period_ids))
            .all()
        )

    def student_summaries(self, applications: list[Application]) -> dict[Any, dict]:
        student_ids = {application.student_id for application in applications}
        if not student_ids:
            return {}
        rows = (
            self.session.query(Student.id, Student.student_code, Student.full_name, Student.gender)
            .filter(Student.id.in_(student_ids))
            .all()
        )
        return {
            row.id: {
                "student_code": row.student_code,
                "full_name": row.full_name,
                "gender": row.gender,
            }
            for row in rows
        }

    def review_application(
        self,
        *,
        actor: dict[str, Any] | None,
        application_id: Any,
        expected_version: int,
        reason: str,
    ) -> Application:
        verified = require_roles(actor, _MANAGER_ROLES)
        reason = self._reason(reason)
        application = self._application_for_update(application_id)
        if application.status != "PENDING":
            raise ConflictError("Only pending applications can enter review")
        previous_version = application.version_id
        bump_version(application, expected_version)
        application.status = "UNDER_REVIEW"
        application.reviewed_by = verified["id"]
        application.reviewed_at = datetime.now(timezone.utc)
        self._record_application_change(
            application=application,
            actor_id=verified["id"],
            previous_version=previous_version,
            reason=reason,
            action="REVIEW",
        )
        return application

    def reject_application(
        self,
        *,
        actor: dict[str, Any] | None,
        application_id: Any,
        expected_version: int,
        reason: str,
    ) -> Application:
        verified = require_roles(actor, _MANAGER_ROLES)
        reason = self._reason(reason)
        application = self._application_for_update(application_id)
        if application.status not in {"PENDING", "UNDER_REVIEW"}:
            raise ConflictError("Only pending or in-review applications can be rejected")
        previous_version = application.version_id
        bump_version(application, expected_version)
        application.status = "REJECTED"
        application.rejection_reason = reason
        application.reviewed_by = verified["id"]
        application.reviewed_at = datetime.now(timezone.utc)
        self._record_application_change(
            application=application,
            actor_id=verified["id"],
            previous_version=previous_version,
            reason=reason,
            action="REJECT",
        )
        return application

    def cancel_application(
        self,
        *,
        actor: dict[str, Any] | None,
        application_id: Any,
        expected_version: int,
        reason: str | None = None,
    ) -> Application:
        verified = require_roles(actor, {ROLE_STUDENT})
        reason = (reason or "cancelled by student").strip()
        application = self._application_for_update(application_id)
        if application.status not in {"PENDING", "UNDER_REVIEW"}:
            raise ConflictError("Only pre-approval applications can be cancelled")
        self._owned_application(verified, application)
        previous_version = application.version_id
        bump_version(application, expected_version)
        application.status = "CANCELLED"
        self._record_application_change(
            application=application,
            actor_id=verified["id"],
            previous_version=previous_version,
            reason=reason,
            action="CANCEL",
        )
        return application

    def room_options(
        self,
        *,
        actor: dict[str, Any] | None,
        application_id: Any,
        page: int | None = None,
        page_size: int = 20,
    ) -> list[Any] | tuple[list[Any], int]:
        require_roles(actor, _MANAGER_ROLES)
        application = self.repo.get_application(application_id)
        if application is None:
            raise LookupError("Application not found")
        if application.status not in {"PENDING", "UNDER_REVIEW"}:
            raise ConflictError("Room allocation is available only before approval")
        student = self._student_for_application(application)
        if page is not None:
            if page < 1 or not 1 <= page_size <= 100:
                raise ValueError("page must be positive and page_size must be between 1 and 100")
            return self.allocator.candidate_page(
                student_gender=student.gender,
                desired_capacity=application.desired_capacity,
                page=page,
                page_size=page_size,
            )
        return self.allocator.candidates(
            student_gender=student.gender,
            desired_capacity=application.desired_capacity,
        )

    def approve_application(
        self,
        *,
        actor: dict[str, Any] | None,
        application_id: Any,
        expected_version: int,
        room_id: Any,
        due_at: Any,
        reason: str,
    ) -> tuple[Application, Contract, list[Invoice]]:
        verified = require_roles(actor, _MANAGER_ROLES)
        reason = self._reason(reason)
        due_at = parse_due_at(due_at)
        application = self._application_for_update(application_id)
        if application.status != "UNDER_REVIEW":
            raise ConflictError("Only in-review applications can be approved")
        if application.version_id != expected_version:
            from app.services.unit_of_work import assert_expected_version

            assert_expected_version(application, expected_version)
        period = self.repo.get_period(application.stay_period_id)
        if period is None or not PeriodService.is_registration_open(period):
            raise ConflictError("Stay period is not open for approval")
        approval_date = date.today()
        if period.ends_on <= approval_date:
            raise ConflictError("Cannot approve an application on or after the period end")
        student = self._student_for_application(application)
        room = self.allocator.lock_room(
            room_id=room_id,
            student_gender=student.gender,
        )
        previous_version = application.version_id
        bump_version(application, expected_version)
        application.status = "APPROVED"
        application.reviewed_by = verified["id"]
        application.reviewed_at = datetime.now(timezone.utc)

        contract = Contract(
            id=uuid.uuid4(),
            application_id=application.id,
            student_id=student.id,
            stay_period_id=period.id,
            current_room_id=room.id,
            status="PENDING_PAYMENT",
            starts_on=approval_date,
            ends_on=period.ends_on,
            version_id=1,
        )
        room_stay = RoomStay(
            id=uuid.uuid4(),
            contract_id=contract.id,
            room_id=room.id,
            status="RESERVED",
            starts_on=approval_date,
            ends_on=None,
            created_by=verified["id"],
        )
        rent_amount = (period.room_total_price / Decimal(room.capacity)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        invoices = [
            Invoice(
                id=uuid.uuid4(),
                contract_id=contract.id,
                student_id=student.id,
                room_id=None,
                type=invoice_type,
                period_start=period.starts_on,
                period_end=period.ends_on,
                billing_month=None,
                amount=amount,
                status="UNPAID",
                due_at=due_at,
                paid_at=None,
                version_id=1,
            )
            for invoice_type, amount in (
                ("RENT", rent_amount),
                ("WATER", period.water_fee_per_student),
            )
        ]
        self.repo.save_application(application)
        self.repo.save_contract(contract)
        self.repo.save_room_stay(room_stay)
        for invoice in invoices:
            self.repo.save_invoice(invoice)

        self._record_application_change(
            application=application,
            actor_id=verified["id"],
            previous_version=previous_version,
            reason=reason,
            action="APPROVE",
        )
        record_version(
            session=self.session,
            entity_type="CONTRACT",
            entity_id=contract.id,
            version_no=1,
            snapshot=build_snapshot(contract),
            actor_id=verified["id"],
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CREATE",
            entity_type="CONTRACT",
            record_id=contract.id,
            new_version=1,
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="RESERVE",
            entity_type="ROOM_STAY",
            record_id=room_stay.id,
            reason=reason,
        )
        for invoice in invoices:
            record_version(
                session=self.session,
                entity_type="INVOICE",
                entity_id=invoice.id,
                version_no=1,
                snapshot=build_snapshot(invoice),
                actor_id=verified["id"],
                reason=reason,
            )
            record_audit_event(
                session=self.session,
                actor_id=verified["id"],
                action="CREATE",
                entity_type="INVOICE",
                record_id=invoice.id,
                new_version=1,
                reason=reason,
            )
        return application, contract, invoices
