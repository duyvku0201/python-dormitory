"""Manager-confirmed checkout and refund calculations."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.extensions import db
from app.modules.auth.service import ConflictError
from app.modules.contracts.repository import ContractRepository
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, require_roles
from app.services.audit import record_audit_event
from app.services.financial_adjustments import create_financial_adjustment
from app.services.unit_of_work import bump_version
from app.services.versioning import build_snapshot, record_version


_MANAGER_ROLES = {ROLE_ADMIN, ROLE_MANAGER}


class CheckoutService:
    """Confirm in-person checkout, close room occupancy, and record rent refund."""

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

    def checkout(
        self,
        *,
        actor: dict[str, Any] | None,
        contract_id: Any,
        expected_version: int,
        effective_on: date,
        closing_meter_kwh: int,
        reason: str,
    ) -> tuple[Any, Any]:
        verified = require_roles(actor, _MANAGER_ROLES)
        reason = self._reason(reason)
        if isinstance(closing_meter_kwh, bool) or not isinstance(closing_meter_kwh, int):
            raise ValueError("closing_meter_kwh must be a non-negative integer")
        if closing_meter_kwh < 0:
            raise ValueError("closing_meter_kwh must be a non-negative integer")
        if not isinstance(effective_on, date):
            raise ValueError("effective_on must be an ISO date")
        if effective_on > date.today():
            raise ConflictError("Checkout date cannot be in the future")

        contract = self.repo.get_contract_for_update(contract_id)
        if contract is None:
            raise LookupError("Contract not found")
        if contract.status != "ACTIVE":
            raise ConflictError("Only active contracts can be checked out")
        room_stay = self.repo.get_active_room_stay_for_update(contract.id)
        if room_stay is None or room_stay.status != "OCCUPIED":
            raise ConflictError("Contract has no occupied room assignment")
        period = self.repo.get_period(contract.stay_period_id)
        if period is None:
            raise LookupError("Stay period not found")
        if effective_on <= room_stay.starts_on:
            raise ConflictError("Checkout date must be after the active stay start")
        if effective_on >= period.ends_on:
            raise ConflictError("Use contract termination to confirm checkout at period end")
        if effective_on < contract.starts_on:
            raise ConflictError("Checkout date cannot precede the contract start")
        billing_month = effective_on.replace(day=1)
        latest_reading = self.repo.get_latest_meter_reading(
            room_stay.room_id,
            through_billing_month=billing_month,
        )
        if latest_reading is not None:
            minimum_reading = (
                latest_reading.start_kwh
                if latest_reading.billing_month == billing_month
                else latest_reading.end_kwh
            )
            if closing_meter_kwh < minimum_reading:
                raise ConflictError("Closing meter cannot be lower than the latest meter reading")
        total_days = (period.ends_on - contract.starts_on).days
        remaining_days = (period.ends_on - effective_on).days
        if total_days <= 0:
            raise ConflictError("Contract has an invalid stay-period duration")

        invoices = self.repo.list_contract_invoices(contract.id)
        rent_paid = sum(
            (invoice.amount for invoice in invoices if invoice.type == "RENT" and invoice.status == "PAID"),
            Decimal("0.00"),
        )
        refund = (
            rent_paid * Decimal(remaining_days) / Decimal(total_days)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        previous_version = contract.version_id
        bump_version(contract, expected_version)
        contract.status = "COMPLETED"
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
            action="EARLY_CHECKOUT",
            entity_type="CONTRACT",
            record_id=contract.id,
            previous_version=previous_version,
            new_version=contract.version_id,
            reason=reason,
            change_details={
                "effective_on": effective_on.isoformat(),
                "closing_meter_kwh": closing_meter_kwh,
                "rent_paid": str(rent_paid),
                "refund": str(refund),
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
        adjustment = create_financial_adjustment(
            session=self.session,
            contract_id=contract.id,
            actor_id=verified["id"],
            kind="REFUND",
            amount=refund,
            reason=reason,
        )
        return contract, adjustment
