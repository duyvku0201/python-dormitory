import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.models.application import Application
from app.models.contract import Contract, RoomStay
from app.models.invoice import Invoice
from app.models.payment import PaymentEvent
from app.models.period import StayPeriod
from app.modules.auth.service import ConflictError
from app.modules.contracts.service import ContractService


class _Session:
    def __init__(self):
        self.added = []

    def add(self, item):
        self.added.append(item)


class _Repository:
    def __init__(self, *, contract, stay, period, application=None, invoices=None):
        self.contract = contract
        self.stay = stay
        self.period = period
        self.application = application
        self.invoices = invoices or []

    def get_contract_for_update(self, contract_id):
        return self.contract if contract_id == self.contract.id else None

    def get_active_room_stay_for_update(self, contract_id):
        return self.stay if contract_id == self.contract.id else None

    def get_period(self, period_id):
        return self.period if period_id == self.period.id else None

    def get_application_for_update(self, application_id):
        return self.application if self.application and application_id == self.application.id else None

    def list_contract_invoices(self, contract_id):
        return self.invoices

    def save_contract(self, contract):
        return contract

    def save_room_stay(self, room_stay):
        self.stay = room_stay
        return room_stay

    def save_application(self, application):
        return application

    def save_invoice(self, invoice):
        return invoice


def _setup(status="ACTIVE", *, seven_days_old=False, days_old=None):
    today = date.today()
    manager_id = uuid.uuid4()
    age = days_old if days_old is not None else (7 if seven_days_old else 10)
    contract_start = today - timedelta(days=age)
    contract = Contract(
        id=uuid.uuid4(),
        application_id=uuid.uuid4(),
        student_id=uuid.uuid4(),
        stay_period_id=uuid.uuid4(),
        current_room_id=uuid.uuid4(),
        status=status,
        starts_on=contract_start,
        ends_on=today + timedelta(days=20),
        version_id=1,
    )
    period = StayPeriod(
        id=contract.stay_period_id,
        name="Current period",
        starts_on=contract_start,
        ends_on=contract.ends_on,
        status="OPEN",
        room_total_price=Decimal("1200.00"),
        water_fee_per_student=Decimal("90.00"),
    )
    stay = RoomStay(
        id=uuid.uuid4(),
        contract_id=contract.id,
        room_id=contract.current_room_id,
        status="RESERVED" if status == "PENDING_PAYMENT" else "OCCUPIED",
        starts_on=contract_start,
        ends_on=None,
        created_by=manager_id,
    )
    application = Application(
        id=contract.application_id,
        student_id=contract.student_id,
        stay_period_id=contract.stay_period_id,
        desired_capacity=4,
        status="APPROVED",
        version_id=2,
    )
    invoices = [
        Invoice(
            id=uuid.uuid4(),
            contract_id=contract.id,
            student_id=contract.student_id,
            room_id=None,
            type=kind,
            period_start=period.starts_on,
            period_end=period.ends_on,
            billing_month=None,
            amount=amount,
            status="UNPAID",
            due_at=datetime.now(timezone.utc),
            paid_at=None,
            version_id=1,
        )
        for kind, amount in (("RENT", Decimal("300.00")), ("WATER", Decimal("90.00")))
    ]
    session = _Session()
    repo = _Repository(
        contract=contract,
        stay=stay,
        period=period,
        application=application,
        invoices=invoices,
    )
    service = ContractService(repo=repo, session=session)
    manager = {"id": manager_id, "role": "MANAGER"}
    return service, repo, session, manager, contract, stay, application, invoices


def test_manager_can_terminate_for_violation_with_audited_effective_date():
    service, _repo, session, manager, contract, stay, _application, _invoices = _setup()
    effective_on = date.today()

    result = service.terminate(
        actor=manager,
        contract_id=contract.id,
        expected_version=contract.version_id,
        effective_on=effective_on,
        termination_type="VIOLATION",
        reason="Documented violation",
    )

    assert result.status == "TERMINATED"
    assert result.ends_on == effective_on
    assert result.end_reason == "Documented violation"
    assert stay.status == "ENDED"
    assert stay.ends_on == effective_on
    assert any(getattr(item, "action", None) == "TERMINATE" for item in session.added)


def test_manager_confirms_expiry_and_uses_period_end_as_effective_date():
    service, _repo, _session, manager, contract, stay, _application, _invoices = _setup()
    period_end = date.today() - timedelta(days=1)
    contract.ends_on = period_end
    service.repo.period.ends_on = period_end

    result = service.terminate(
        actor=manager,
        contract_id=contract.id,
        expected_version=contract.version_id,
        effective_on=date.today(),
        termination_type="EXPIRED",
        reason="Stay period ended",
    )

    assert result.status == "COMPLETED"
    assert result.ends_on == period_end
    assert stay.status == "ENDED"
    assert stay.ends_on == period_end


def test_manager_cannot_confirm_expiry_before_the_period_ends():
    service, _repo, _session, manager, contract, _stay, _application, _invoices = _setup()

    with pytest.raises(ConflictError, match="has not ended"):
        service.terminate(
            actor=manager,
            contract_id=contract.id,
            expected_version=contract.version_id,
            effective_on=contract.ends_on,
            termination_type="EXPIRED",
            reason="Premature expiry",
        )


def test_manager_cannot_confirm_unpaid_cancellation_before_seven_days():
    service, _repo, _session, manager, contract, stay, application, invoices = _setup(
        "PENDING_PAYMENT",
        days_old=6,
    )

    with pytest.raises(ConflictError, match="seven days"):
        service.confirm_unpaid_cancellation(
            actor=manager,
            contract_id=contract.id,
            expected_version=contract.version_id,
            application_expected_version=application.version_id,
            reason="Payment overdue",
        )

    assert contract.status == "PENDING_PAYMENT"
    assert stay.status == "RESERVED"
    assert [invoice.status for invoice in invoices] == ["UNPAID", "UNPAID"]


def test_manager_cancels_partly_paid_contract_without_mutating_paid_records():
    service, _repo, session, manager, contract, stay, application, invoices = _setup(
        "PENDING_PAYMENT",
        seven_days_old=True,
    )
    invoices[0].status = "PAID"
    invoices[0].paid_at = datetime.now(timezone.utc)
    payment_event = PaymentEvent(
        id=uuid.uuid4(),
        invoice_id=invoices[0].id,
        amount=invoices[0].amount,
        paid_at=invoices[0].paid_at,
        recorded_by=manager["id"],
    )
    session.add(payment_event)

    result = service.confirm_unpaid_cancellation(
        actor=manager,
        contract_id=contract.id,
        expected_version=contract.version_id,
        application_expected_version=application.version_id,
        reason="Payment overdue",
    )

    assert result.status == "CANCELLED"
    assert application.status == "CANCELLED"
    assert stay.status == "ENDED"
    assert invoices[0].status == "PAID"
    assert invoices[0].version_id == 1
    assert invoices[1].status == "VOID"
    assert payment_event in session.added
    assert not any(
        getattr(item, "action", None) == "VOID"
        and getattr(item, "record_id", None) == invoices[0].id
        for item in session.added
    )


def test_manager_cannot_cancel_when_all_initial_invoices_are_paid():
    service, _repo, _session, manager, contract, _stay, application, invoices = _setup(
        "PENDING_PAYMENT",
        seven_days_old=True,
    )
    for invoice in invoices:
        invoice.status = "PAID"
        invoice.paid_at = datetime.now(timezone.utc)

    with pytest.raises(ConflictError, match="at least one unpaid"):
        service.confirm_unpaid_cancellation(
            actor=manager,
            contract_id=contract.id,
            expected_version=contract.version_id,
            application_expected_version=application.version_id,
            reason="Payment overdue",
        )


def test_manager_confirmation_after_seven_days_cancels_and_releases_reservation():
    service, _repo, session, manager, contract, stay, application, invoices = _setup(
        "PENDING_PAYMENT",
        seven_days_old=True,
    )
    for invoice in invoices:
        invoice.status = "OVERDUE"

    result = service.confirm_unpaid_cancellation(
        actor=manager,
        contract_id=contract.id,
        expected_version=contract.version_id,
        application_expected_version=application.version_id,
        reason="Payment overdue",
    )

    assert result.status == "CANCELLED"
    assert application.status == "CANCELLED"
    assert stay.status == "ENDED"
    assert stay.ends_on == date.today()
    assert [invoice.status for invoice in invoices] == ["VOID", "VOID"]
    assert any(getattr(item, "action", None) == "CONFIRM_CANCEL" for item in session.added)
