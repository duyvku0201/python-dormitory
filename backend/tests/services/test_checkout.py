import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.models.contract import Contract, RoomStay
from app.models.invoice import Invoice, MeterReading
from app.models.period import StayPeriod
from app.modules.auth.service import ConflictError
from app.modules.contracts.checkout_service import CheckoutService
from app.security.permissions import ForbiddenError


class _Session:
    def __init__(self):
        self.added = []

    def add(self, item):
        self.added.append(item)


class _Repository:
    def __init__(self, contract, stay, period, invoices):
        self.contract = contract
        self.stay = stay
        self.period = period
        self.invoices = invoices
        self.latest_meter_reading = None

    def get_contract_for_update(self, contract_id):
        return self.contract if contract_id == self.contract.id else None

    def get_active_room_stay_for_update(self, contract_id):
        return self.stay if contract_id == self.contract.id else None

    def get_period(self, period_id):
        return self.period if period_id == self.period.id else None

    def list_contract_invoices(self, contract_id):
        return self.invoices

    def get_latest_meter_reading(self, room_id, through_billing_month):
        reading = self.latest_meter_reading
        if (
            reading is not None
            and reading.room_id == room_id
            and reading.billing_month <= through_billing_month
        ):
            return reading
        return None

    def save_contract(self, contract):
        return contract

    def save_room_stay(self, room_stay):
        self.stay = room_stay
        return room_stay


def _setup():
    today = date.today()
    manager_id = uuid.uuid4()
    contract = Contract(
        id=uuid.uuid4(),
        application_id=uuid.uuid4(),
        student_id=uuid.uuid4(),
        stay_period_id=uuid.uuid4(),
        current_room_id=uuid.uuid4(),
        status="ACTIVE",
        starts_on=today - timedelta(days=10),
        ends_on=today + timedelta(days=20),
        version_id=1,
    )
    period = StayPeriod(
        id=contract.stay_period_id,
        name="Current period",
        starts_on=contract.starts_on,
        ends_on=contract.ends_on,
        status="OPEN",
        room_total_price=Decimal("1200.00"),
        water_fee_per_student=Decimal("90.00"),
    )
    stay = RoomStay(
        id=uuid.uuid4(),
        contract_id=contract.id,
        room_id=contract.current_room_id,
        status="OCCUPIED",
        starts_on=contract.starts_on,
        ends_on=None,
        created_by=manager_id,
    )
    rent = Invoice(
        id=uuid.uuid4(),
        contract_id=contract.id,
        student_id=contract.student_id,
        room_id=None,
        type="RENT",
        period_start=period.starts_on,
        period_end=period.ends_on,
        billing_month=None,
        amount=Decimal("300.00"),
        status="PAID",
        due_at=datetime.now(timezone.utc),
        paid_at=datetime.now(timezone.utc),
        version_id=1,
    )
    water = Invoice(
        id=uuid.uuid4(),
        contract_id=contract.id,
        student_id=contract.student_id,
        room_id=None,
        type="WATER",
        period_start=period.starts_on,
        period_end=period.ends_on,
        billing_month=None,
        amount=Decimal("90.00"),
        status="UNPAID",
        due_at=datetime.now(timezone.utc),
        paid_at=None,
        version_id=1,
    )
    session = _Session()
    repo = _Repository(contract, stay, period, [rent, water])
    service = CheckoutService(repo=repo, session=session)
    manager = {"id": manager_id, "role": "MANAGER"}
    return service, repo, session, manager, contract, stay, rent, water


def test_manager_checkout_prorates_paid_rent_and_records_closing_meter():
    service, _repo, session, manager, contract, stay, rent, water = _setup()
    today = date.today()

    updated_contract, adjustment = service.checkout(
        actor=manager,
        contract_id=contract.id,
        expected_version=contract.version_id,
        effective_on=today,
        closing_meter_kwh=1234,
        reason="In-person early checkout",
    )

    assert updated_contract.status == "COMPLETED"
    assert updated_contract.ends_on == today
    assert stay.status == "ENDED"
    assert stay.ends_on == today
    assert adjustment.kind == "REFUND"
    assert adjustment.amount == Decimal("200.00")
    assert rent.status == "PAID"
    assert water.status == "UNPAID"
    checkout_event = next(
        item
        for item in session.added
        if getattr(item, "action", None) == "EARLY_CHECKOUT"
    )
    assert checkout_event.change_details["closing_meter_kwh"] == 1234


def test_checkout_rejects_closing_meter_below_latest_prior_reading():
    service, repo, _session, manager, contract, stay, _rent, _water = _setup()
    today = date.today()
    previous_month = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    repo.latest_meter_reading = MeterReading(
        id=uuid.uuid4(),
        room_id=stay.room_id,
        invoice_id=uuid.uuid4(),
        billing_month=previous_month,
        start_kwh=1200,
        end_kwh=1234,
        unit_price=Decimal("2.00"),
        recorded_by=manager["id"],
    )

    with pytest.raises(ConflictError, match="latest meter reading"):
        service.checkout(
            actor=manager,
            contract_id=contract.id,
            expected_version=contract.version_id,
            effective_on=today,
            closing_meter_kwh=1233,
            reason="In-person early checkout",
        )

    assert contract.status == "ACTIVE"
    assert stay.status == "OCCUPIED"


def test_checkout_rejects_closing_meter_below_current_month_start():
    service, repo, _session, manager, contract, stay, _rent, _water = _setup()
    today = date.today()
    repo.latest_meter_reading = MeterReading(
        id=uuid.uuid4(),
        room_id=stay.room_id,
        invoice_id=uuid.uuid4(),
        billing_month=today.replace(day=1),
        start_kwh=1200,
        end_kwh=1300,
        unit_price=Decimal("2.00"),
        recorded_by=manager["id"],
    )

    with pytest.raises(ConflictError, match="latest meter reading"):
        service.checkout(
            actor=manager,
            contract_id=contract.id,
            expected_version=contract.version_id,
            effective_on=today,
            closing_meter_kwh=1199,
            reason="In-person early checkout",
        )


def test_student_cannot_confirm_early_checkout():
    service, _repo, _session, _manager, contract, _stay, _rent, _water = _setup()

    with pytest.raises(ForbiddenError):
        service.checkout(
            actor={"id": contract.student_id, "role": "STUDENT"},
            contract_id=contract.id,
            expected_version=contract.version_id,
            effective_on=date.today(),
            closing_meter_kwh=1234,
            reason="Online checkout",
        )


def test_checkout_rejects_a_date_not_after_room_stay_start():
    service, _repo, _session, manager, contract, stay, _rent, _water = _setup()

    with pytest.raises(ConflictError, match="after the active stay start"):
        service.checkout(
            actor=manager,
            contract_id=contract.id,
            expected_version=contract.version_id,
            effective_on=stay.starts_on,
            closing_meter_kwh=1234,
            reason="Same-day checkout",
        )


def test_checkout_rejects_a_future_effective_date():
    service, _repo, _session, manager, contract, _stay, _rent, _water = _setup()

    with pytest.raises(ConflictError, match="future"):
        service.checkout(
            actor=manager,
            contract_id=contract.id,
            expected_version=contract.version_id,
            effective_on=date.today() + timedelta(days=1),
            closing_meter_kwh=1234,
            reason="Scheduled checkout",
        )
