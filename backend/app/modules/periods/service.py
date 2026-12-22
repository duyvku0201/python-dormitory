"""Stay-period, fixed-rate, and effective electricity-tariff rules."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from app.extensions import db
from app.models.period import ElectricityTariff, StayPeriod
from app.modules.auth.service import ConflictError
from app.modules.periods.repository import PeriodRepository
from app.modules.periods.schemas import validate_period_payload, validate_tariff_payload
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, ROLE_STUDENT, require_roles
from app.services.audit import record_audit_event


_PERIOD_ROLES = {ROLE_ADMIN, ROLE_MANAGER}


class PeriodService:
    """Business rules for stay-period registration and period-wide tariffs."""

    def __init__(
        self,
        repo: PeriodRepository | None = None,
        session: Any | None = None,
    ) -> None:
        self.session = session if session is not None else db.session
        self.repo = repo if repo is not None else PeriodRepository(session=self.session)

    @staticmethod
    def _actor(actor: dict[str, Any] | None) -> dict[str, Any]:
        return require_roles(actor, _PERIOD_ROLES)

    @staticmethod
    def _reason(reason: str | None) -> str:
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason is required for period changes")
        return reason.strip()

    @staticmethod
    def _require_period(period: StayPeriod | None) -> StayPeriod:
        if period is None:
            raise LookupError("Stay period not found")
        return period

    def _audit(
        self,
        *,
        actor_id: Any,
        action: str,
        entity_type: str,
        entity_id: Any,
        reason: str | None = None,
    ) -> None:
        record_audit_event(
            session=self.session,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            record_id=entity_id,
            reason=reason,
        )

    def create_period(
        self,
        *,
        actor: dict[str, Any] | None,
        data: dict[str, Any],
    ) -> StayPeriod:
        verified = self._actor(actor)
        values = validate_period_payload(data)
        if values["ends_on"] <= values["starts_on"]:
            raise ValueError("ends_on must be after starts_on")
        period = StayPeriod(
            id=uuid.uuid4(),
            created_by=verified["id"],
            **values,
        )
        self.repo.save_period(period)
        self._audit(
            actor_id=verified["id"],
            action="CREATE",
            entity_type="STAY_PERIOD",
            entity_id=period.id,
        )
        return period

    def list_periods(
        self,
        *,
        actor: dict[str, Any] | None,
        search: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[StayPeriod], int]:
        self._actor(actor)
        if status is not None:
            status = status.strip().upper()
            if status not in {"DRAFT", "OPEN", "CLOSED"}:
                raise ValueError("status must be DRAFT, OPEN, or CLOSED")
        return self.repo.list_periods(
            search=search, status=status, page=page, page_size=page_size
        )

    def get_period(
        self,
        *,
        actor: dict[str, Any] | None,
        period_id: Any,
    ) -> StayPeriod:
        self._actor(actor)
        return self._require_period(self.repo.get_period(period_id))

    def list_registration_open(
        self, *, actor: dict[str, Any] | None, page: int, page_size: int, eligible: bool = False
    ) -> tuple[list[StayPeriod], int]:
        verified = require_roles(actor, {ROLE_STUDENT})
        if eligible:
            return self.repo.list_registration_open(
                page=page, page_size=page_size, eligible_user_id=uuid.UUID(str(verified["id"]))
            )
        return self.repo.list_registration_open(page=page, page_size=page_size)

    def update_period(
        self,
        *,
        actor: dict[str, Any] | None,
        period_id: Any,
        data: dict[str, Any],
        reason: str | None = None,
    ) -> StayPeriod:
        verified = self._actor(actor)
        reason = self._reason(reason)
        period = self._require_period(self.repo.get_period(period_id))
        values = validate_period_payload(data, partial=True)
        if not values:
            raise ValueError("At least one period field is required")
        prospective = {
            "starts_on": values.get("starts_on", period.starts_on),
            "ends_on": values.get("ends_on", period.ends_on),
        }
        if prospective["ends_on"] <= prospective["starts_on"]:
            raise ValueError("ends_on must be after starts_on")

        rates_changed = any(
            field in values and values[field] != getattr(period, field)
            for field in ("room_total_price", "water_fee_per_student")
        )
        dates_changed = any(
            field in values and values[field] != getattr(period, field)
            for field in ("starts_on", "ends_on")
        )
        if rates_changed and self.repo.has_issued_invoices(period.id):
            raise ConflictError("Cannot change period rates after invoices have been issued")
        if rates_changed and period.status != "DRAFT":
            raise ConflictError("Room and water rates are fixed after the period opens")
        if dates_changed and period.status != "DRAFT":
            raise ConflictError("Period dates cannot change after the period opens")
        if "status" in values:
            allowed_transitions = {
                "DRAFT": {"OPEN", "CLOSED"},
                "OPEN": {"CLOSED"},
                "CLOSED": set(),
            }
            if values["status"] != period.status and values["status"] not in allowed_transitions[period.status]:
                raise ConflictError("Invalid stay-period status transition")

        for field, value in values.items():
            setattr(period, field, value)
        self._audit(
            actor_id=verified["id"],
            action="UPDATE",
            entity_type="STAY_PERIOD",
            entity_id=period.id,
            reason=reason,
        )
        return period

    @staticmethod
    def is_registration_open(period: StayPeriod, on_date: date | None = None) -> bool:
        current_date = on_date or date.today()
        return (
            period.status == "OPEN"
            and period.starts_on <= current_date <= period.ends_on
        )

    def create_tariff(
        self,
        *,
        actor: dict[str, Any] | None,
        period_id: Any,
        data: dict[str, Any],
    ) -> ElectricityTariff:
        verified = self._actor(actor)
        period = self._require_period(self.repo.get_period(period_id))
        values = validate_tariff_payload(data)
        current_month = date.today().replace(day=1)
        if values["effective_month"] <= current_month:
            raise ConflictError("New electricity tariffs must take effect next month or later")
        if self.repo.get_tariff(period.id, values["effective_month"]) is not None:
            raise ConflictError("A tariff already exists for this period and month")
        tariff = ElectricityTariff(
            id=uuid.uuid4(),
            stay_period_id=period.id,
            created_by=verified["id"],
            **values,
        )
        self.repo.save_tariff(tariff)
        self._audit(
            actor_id=verified["id"],
            action="CREATE",
            entity_type="ELECTRICITY_TARIFF",
            entity_id=tariff.id,
        )
        return tariff

    def list_tariffs(
        self,
        *,
        actor: dict[str, Any] | None,
        period_id: Any,
        page: int | None = None,
        page_size: int = 20,
    ) -> list[ElectricityTariff] | tuple[list[ElectricityTariff], int]:
        self._actor(actor)
        period = self._require_period(self.repo.get_period(period_id))
        if page is None:
            return self.repo.list_tariffs(period.id)
        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("page must be positive and page_size must be between 1 and 100")
        return self.repo.list_tariffs(period.id, page=page, page_size=page_size)

    def tariff_for_month(
        self,
        *,
        actor: dict[str, Any] | None,
        period_id: Any,
        billing_month: date,
    ) -> ElectricityTariff | None:
        self._actor(actor)
        period = self._require_period(self.repo.get_period(period_id))
        month = billing_month.replace(day=1)
        return self.repo.get_effective_tariff(period.id, month)
