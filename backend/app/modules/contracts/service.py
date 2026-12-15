"""Contract termination and unpaid cancellation workflows."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.extensions import db
from app.modules.auth.service import ConflictError
from app.modules.contracts.repository import ContractRepository
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT, require_roles
from app.services.audit import record_audit_event
from app.services.unit_of_work import bump_version
from app.services.versioning import build_snapshot, record_version


_MANAGER_ROLES = {ROLE_ADMIN, ROLE_MANAGER}


class ContractService:
    """Manager-controlled termination and unpaid contract cancellation."""

    def __init__(
        self,
        repo: ContractRepository | None = None,
        session: Any | None = None,
    ) -> None:
        self.session = session if session is not None else db.session
        self.repo = repo if repo is not None else ContractRepository(session=self.session)

    @staticmethod
    def _reason(reason: str | None) -> str:
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required")
        return reason.strip()

    def list_contracts(
        self, *, actor: dict[str, Any] | None, status: str | None, page: int, page_size: int
    ) -> tuple[list[Any], int]:
        verified = require_roles(actor, _MANAGER_ROLES | {ROLE_STUDENT})
        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("page must be positive and page_size must be between 1 and 100")
        if status is not None:
            status = status.strip().upper()
            if status not in {"PENDING_PAYMENT", "PENDING_CHECKIN", "ACTIVE", "COMPLETED", "TERMINATED", "CANCELLED"}:
                raise ValueError("Unsupported contract status")
        return self.repo.list_contracts(
            user_id=verified["id"] if verified["role"] == ROLE_STUDENT else None,
            status=status,
            page=page,
            page_size=page_size,
        )

    def terminate(
        self,
        *,
        actor: dict[str, Any] | None,
        contract_id: Any,
        expected_version: int,
        effective_on: date,
        termination_type: str,
        reason: str,
    ) -> Any:
        verified = require_roles(actor, _MANAGER_ROLES)
        reason = self._reason(reason)
        termination_type = termination_type.strip().upper() if isinstance(termination_type, str) else ""
        if termination_type not in {"EXPIRED", "VIOLATION"}:
            raise ValueError("termination_type must be EXPIRED or VIOLATION")
        if not isinstance(effective_on, date):
            raise ValueError("effective_on must be an ISO date")
        contract = self.repo.get_contract_for_update(contract_id)
        if contract is None:
            raise LookupError("Contract not found")
        if contract.status != "ACTIVE":
            raise ConflictError("Only active contracts can be terminated")
        room_stay = self.repo.get_active_room_stay_for_update(contract.id)
        if room_stay is None or room_stay.status != "OCCUPIED":
            raise ConflictError("Contract has no occupied room assignment")
        period = self.repo.get_period(contract.stay_period_id)
        if period is None:
            raise LookupError("Stay period not found")
        if termination_type == "EXPIRED":
            if date.today() < period.ends_on:
                raise ConflictError("Stay period has not ended")
            if effective_on < period.ends_on:
                raise ConflictError("Expired contracts can only end on or after the period end")
            effective_on = period.ends_on
        elif effective_on > date.today() or effective_on >= period.ends_on:
            raise ConflictError("Violation effective date must be current or before the period end")
        if effective_on <= room_stay.starts_on:
            raise ConflictError("Termination date must be after the active stay start")

        previous_version = contract.version_id
        bump_version(contract, expected_version)
        contract.status = "COMPLETED" if termination_type == "EXPIRED" else "TERMINATED"
        contract.ends_on = effective_on
        contract.end_reason = reason
        room_stay.status = "ENDED"
        room_stay.ends_on = effective_on
        room_stay.ended_by = verified["id"]
        self.repo.save_contract(contract)
        self.repo.save_room_stay(room_stay)
        record_version(
            session=self.session,
            entity_type="CONTRACT",
            entity_id=contract.id,
            version_no=contract.version_id,
            snapshot=build_snapshot(contract),
            actor_id=verified["id"],
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="TERMINATE",
            entity_type="CONTRACT",
            record_id=contract.id,
            previous_version=previous_version,
            new_version=contract.version_id,
            reason=reason,
            change_details={
                "termination_type": termination_type,
                "effective_on": effective_on.isoformat(),
            },
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="END",
            entity_type="ROOM_STAY",
            record_id=room_stay.id,
            reason=reason,
            change_details={"ends_on": effective_on.isoformat()},
        )
        return contract

    def confirm_unpaid_cancellation(
        self,
        *,
        actor: dict[str, Any] | None,
        contract_id: Any,
        expected_version: int,
        application_expected_version: int,
        reason: str,
    ) -> Any:
        verified = require_roles(actor, _MANAGER_ROLES)
        reason = self._reason(reason)
        contract = self.repo.get_contract_for_update(contract_id)
        if contract is None:
            raise LookupError("Contract not found")
        if contract.status != "PENDING_PAYMENT":
            raise ConflictError("Only pending-payment contracts can be cancelled")
        today = date.today()
        if today < contract.starts_on + timedelta(days=7):
            raise ConflictError("Unpaid cancellation is actionable only after seven days")
        invoices = self.repo.list_contract_invoices(contract.id)
        allowed_invoice_statuses = {"UNPAID", "OVERDUE", "PAID"}
        if (
            not invoices
            or not any(invoice.status in {"UNPAID", "OVERDUE"} for invoice in invoices)
            or any(invoice.status not in allowed_invoice_statuses for invoice in invoices)
        ):
            raise ConflictError("Cancellation requires at least one unpaid initial invoice")
        application = self.repo.get_application_for_update(contract.application_id)
        if application is None:
            raise LookupError("Application not found")
        if application.status != "APPROVED":
            raise ConflictError("Application is no longer approved")
        room_stay = self.repo.get_active_room_stay_for_update(contract.id)
        if room_stay is None or room_stay.status != "RESERVED":
            raise ConflictError("Contract has no reservation to release")
        period = self.repo.get_period(contract.stay_period_id)
        if period is None:
            raise LookupError("Stay period not found")
        effective_on = min(today, period.ends_on)
        if effective_on <= room_stay.starts_on:
            raise ConflictError("Cancellation date must be after the reservation start")

        previous_contract_version = contract.version_id
        previous_application_version = application.version_id
        bump_version(contract, expected_version)
        bump_version(application, application_expected_version)
        contract.status = "CANCELLED"
        contract.ends_on = effective_on
        contract.end_reason = reason
        application.status = "CANCELLED"
        room_stay.status = "ENDED"
        room_stay.ends_on = effective_on
        room_stay.ended_by = verified["id"]
        self.repo.save_contract(contract)
        self.repo.save_application(application)
        self.repo.save_room_stay(room_stay)
        record_version(
            session=self.session,
            entity_type="CONTRACT",
            entity_id=contract.id,
            version_no=contract.version_id,
            snapshot=build_snapshot(contract),
            actor_id=verified["id"],
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CONFIRM_CANCEL",
            entity_type="CONTRACT",
            record_id=contract.id,
            previous_version=previous_contract_version,
            new_version=contract.version_id,
            reason=reason,
        )
        record_version(
            session=self.session,
            entity_type="APPLICATION",
            entity_id=application.id,
            version_no=application.version_id,
            snapshot=build_snapshot(application),
            actor_id=verified["id"],
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="CANCEL",
            entity_type="APPLICATION",
            record_id=application.id,
            previous_version=previous_application_version,
            new_version=application.version_id,
            reason=reason,
        )
        record_audit_event(
            session=self.session,
            actor_id=verified["id"],
            action="END",
            entity_type="ROOM_STAY",
            record_id=room_stay.id,
            reason=reason,
            change_details={"ends_on": effective_on.isoformat()},
        )
        for invoice in invoices:
            if invoice.status == "PAID":
                continue
            previous_invoice_version = invoice.version_id
            bump_version(invoice, invoice.version_id)
            invoice.status = "VOID"
            self.repo.save_invoice(invoice)
            record_version(
                session=self.session,
                entity_type="INVOICE",
                entity_id=invoice.id,
                version_no=invoice.version_id,
                snapshot=build_snapshot(invoice),
                actor_id=verified["id"],
                reason=reason,
            )
            record_audit_event(
                session=self.session,
                actor_id=verified["id"],
                action="VOID",
                entity_type="INVOICE",
                record_id=invoice.id,
                previous_version=previous_invoice_version,
                new_version=invoice.version_id,
                reason=reason,
            )
        return contract
