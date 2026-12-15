"""Persistence queries for stay periods and electricity tariffs."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.extensions import db
from app.models.contract import Contract
from app.models.invoice import Invoice
from app.models.period import ElectricityTariff, StayPeriod


class PeriodRepository:
    """Data access for period configuration and effective monthly tariffs."""

    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_period(self, period_id: Any) -> StayPeriod | None:
        return self.session.get(StayPeriod, period_id)

    def list_periods(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[StayPeriod], int]:
        query = self.session.query(StayPeriod)
        if search:
            query = query.filter(StayPeriod.name.ilike(f"%{search.strip()}%"))
        if status:
            query = query.filter(StayPeriod.status == status)
        total = query.count()
        return query.order_by(StayPeriod.starts_on.desc()).offset(
            (page - 1) * page_size
        ).limit(page_size).all(), total

    def save_period(self, period: StayPeriod) -> StayPeriod:
        self.session.add(period)
        return period

    def list_registration_open(self, *, page: int, page_size: int) -> tuple[list[StayPeriod], int]:
        today = date.today()
        query = self.session.query(StayPeriod).filter(
            StayPeriod.status == "OPEN",
            StayPeriod.starts_on <= today,
            StayPeriod.ends_on >= today,
        )
        total = query.count()
        items = query.order_by(StayPeriod.starts_on.desc(), StayPeriod.id).offset(
            (page - 1) * page_size
        ).limit(page_size).all()
        return items, total

    def has_issued_invoices(self, period_id: Any) -> bool:
        return (
            self.session.query(Invoice.id)
            .join(Contract, Invoice.contract_id == Contract.id)
            .filter(Contract.stay_period_id == period_id)
            .first()
            is not None
        )

    def get_tariff(self, period_id: Any, effective_month: Any) -> ElectricityTariff | None:
        return (
            self.session.query(ElectricityTariff)
            .filter(
                ElectricityTariff.stay_period_id == period_id,
                ElectricityTariff.effective_month == effective_month,
            )
            .first()
        )

    def get_effective_tariff(self, period_id: Any, billing_month: Any) -> ElectricityTariff | None:
        return (
            self.session.query(ElectricityTariff)
            .filter(
                ElectricityTariff.stay_period_id == period_id,
                ElectricityTariff.effective_month <= billing_month,
            )
            .order_by(ElectricityTariff.effective_month.desc())
            .first()
        )

    def list_tariffs(self, period_id: Any) -> list[ElectricityTariff]:
        return (
            self.session.query(ElectricityTariff)
            .filter(ElectricityTariff.stay_period_id == period_id)
            .order_by(ElectricityTariff.effective_month)
            .all()
        )

    def save_tariff(self, tariff: ElectricityTariff) -> ElectricityTariff:
        self.session.add(tariff)
        return tariff
