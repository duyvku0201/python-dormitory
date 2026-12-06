import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.models.period import ElectricityTariff, StayPeriod
from app.modules.auth.service import ConflictError
from app.modules.periods.service import PeriodService


MANAGER = {"id": uuid.uuid4(), "role": "MANAGER"}


class _MemorySession:
    def __init__(self):
        self.added = []

    def add(self, item):
        self.added.append(item)


class _MemoryPeriodRepository:
    def __init__(self):
        self.periods = {}
        self.tariffs = {}
        self.invoices = {}

    def save_period(self, period):
        self.periods[period.id] = period

    def get_period(self, period_id):
        return self.periods.get(period_id)

    def list_periods(self, **_filters):
        items = list(self.periods.values())
        return items, len(items)

    def has_issued_invoices(self, period_id):
        return bool(self.invoices.get(period_id))

    def get_tariff(self, period_id, effective_month):
        return next(
            (
                tariff
                for tariff in self.tariffs.values()
                if tariff.stay_period_id == period_id
                and tariff.effective_month == effective_month
            ),
            None,
        )

    def save_tariff(self, tariff):
        self.tariffs[tariff.id] = tariff

    def list_tariffs(self, period_id):
        return sorted(
            (tariff for tariff in self.tariffs.values() if tariff.stay_period_id == period_id),
            key=lambda tariff: tariff.effective_month,
        )


def _service(repo):
    return PeriodService(repo=repo, session=_MemorySession())


def _period_data(**overrides):
    today = date.today()
    values = {
        "name": "Fall Term",
        "starts_on": (today - timedelta(days=30)).isoformat(),
        "ends_on": (today + timedelta(days=60)).isoformat(),
        "room_total_price": "1200000.00",
        "water_fee_per_student": "150000.00",
        "status": "OPEN",
    }
    values.update(overrides)
    return values


def test_stay_period_rejects_invalid_date_order_and_negative_rates():
    repo = _MemoryPeriodRepository()
    service = _service(repo)

    with pytest.raises(ValueError, match="ends_on"):
        service.create_period(
            actor=MANAGER,
            data=_period_data(starts_on="2026-12-01", ends_on="2026-12-01"),
        )
    with pytest.raises(ValueError, match="room_total_price"):
        service.create_period(actor=MANAGER, data=_period_data(room_total_price="-1"))


def test_registration_can_be_open_for_a_period_already_in_progress():
    today = date.today()
    period = StayPeriod(
        id=uuid.uuid4(),
        name="Current Term",
        starts_on=today - timedelta(days=30),
        ends_on=today + timedelta(days=60),
        status="OPEN",
        room_total_price=Decimal("1200000.00"),
        water_fee_per_student=Decimal("150000.00"),
    )

    assert PeriodService.is_registration_open(period, today)


def test_electricity_tariff_must_start_in_a_future_calendar_month():
    repo = _MemoryPeriodRepository()
    service = _service(repo)
    period = service.create_period(actor=MANAGER, data=_period_data())
    today = date.today()
    current_month = today.replace(day=1)

    with pytest.raises(ConflictError, match="next month"):
        service.create_tariff(
            actor=MANAGER,
            period_id=period.id,
            data={"effective_month": current_month.isoformat(), "unit_price": "3.25"},
        )


def test_electricity_tariff_is_unique_per_period_and_month():
    repo = _MemoryPeriodRepository()
    service = _service(repo)
    period = service.create_period(actor=MANAGER, data=_period_data())
    today = date.today()
    next_month = date(today.year + (today.month == 12), 1 if today.month == 12 else today.month + 1, 1)
    payload = {"effective_month": next_month.isoformat(), "unit_price": "3.25"}

    service.create_tariff(actor=MANAGER, period_id=period.id, data=payload)

    with pytest.raises(ConflictError, match="tariff"):
        service.create_tariff(actor=MANAGER, period_id=period.id, data=payload)


def test_period_rates_cannot_change_after_invoices_are_issued():
    repo = _MemoryPeriodRepository()
    service = _service(repo)
    period = service.create_period(actor=MANAGER, data=_period_data())
    issued_invoice = type("Invoice", (), {"amount": Decimal("300000.00")})()
    repo.invoices[period.id] = [issued_invoice]

    with pytest.raises(ConflictError, match="invoices have been issued"):
        service.update_period(
            actor=MANAGER,
            period_id=period.id,
            data={"room_total_price": "1500000.00"},
            reason="Rate review",
        )

    assert period.room_total_price == Decimal("1200000.00")
    assert issued_invoice.amount == Decimal("300000.00")


def test_period_update_requires_an_audit_reason():
    repo = _MemoryPeriodRepository()
    service = _service(repo)
    period = service.create_period(actor=MANAGER, data=_period_data(status="DRAFT"))

    with pytest.raises(ValueError, match="reason"):
        service.update_period(
            actor=MANAGER,
            period_id=period.id,
            data={"name": "Revised term"},
        )
