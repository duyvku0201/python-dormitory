import copy
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.models.application import Application
from app.models.contract import RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.invoice import Invoice
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.auth.service import ConflictError
from app.modules.applications.service import ApplicationService
from app.security.permissions import ForbiddenError
from app.services.unit_of_work import UnitOfWork


class _MemorySession:
    def __init__(self):
        self.added = []
        self.fail_on_invoice_snapshot = False
        self.rollback_count = 0
        self._watched = None

    def add(self, item):
        if (
            self.fail_on_invoice_snapshot
            and item.__class__.__name__ == "EntityVersion"
            and item.entity_type == "INVOICE"
        ):
            raise RuntimeError("injected invoice snapshot failure")
        self.added.append(item)

    def watch(self, repo):
        names = ("applications", "contracts", "room_stays", "invoices")
        self._watched = (repo, {name: copy.deepcopy(getattr(repo, name)) for name in names})

    def commit(self):
        return None

    def rollback(self):
        self.rollback_count += 1
        if self._watched:
            repo, state = self._watched
            for name, value in state.items():
                setattr(repo, name, value)
        self.added.clear()


class _MemoryApplicationRepository:
    def __init__(self):
        self.students = {}
        self.periods = {}
        self.applications = {}
        self.contracts = {}
        self.room_stays = {}
        self.invoices = {}
        self.restricted_students = set()

    def get_student_by_user_id(self, user_id):
        return next((student for student in self.students.values() if student.user_id == user_id), None)

    def get_student(self, student_id):
        return self.students.get(student_id)

    def get_period(self, period_id):
        return self.periods.get(period_id)

    def has_active_application(self, student_id, period_id):
        return any(
            app.student_id == student_id
            and app.stay_period_id == period_id
            and app.status in {"PENDING", "UNDER_REVIEW", "APPROVED"}
            for app in self.applications.values()
        )

    def save_application(self, application):
        self.applications[application.id] = application

    def get_application(self, application_id):
        return self.applications.get(application_id)

    def get_application_for_update(self, application_id):
        return self.get_application(application_id)

    def list_applications(self, *, student_id=None, status=None, page=1, page_size=20):
        items = list(self.applications.values())
        if student_id is not None:
            items = [app for app in items if app.student_id == student_id]
        if status:
            items = [app for app in items if app.status == status]
        total = len(items)
        start = (page - 1) * page_size
        return items[start : start + page_size], total

    def has_active_restriction(self, student_id):
        return student_id in self.restricted_students

    def save_contract(self, contract):
        self.contracts[contract.id] = contract

    def save_room_stay(self, room_stay):
        self.room_stays[room_stay.id] = room_stay

    def save_invoice(self, invoice):
        self.invoices[invoice.id] = invoice


class _MemoryFacilityRepository:
    def __init__(self):
        self.hierarchies = {}
        self.active_stays = {}
        self.active_stay_genders = {}
        self.locked_rooms = []

    def get_room_hierarchy(self, room_id):
        return self.hierarchies.get(room_id)

    def get_room_for_update(self, room_id):
        self.locked_rooms.append(room_id)
        hierarchy = self.get_room_hierarchy(room_id)
        return hierarchy[0] if hierarchy else None

    def list_room_hierarchies_for_allocation(self):
        return list(self.hierarchies.values())

    def count_active_stays(self, room_id):
        return self.active_stays.get(room_id, 0)

    def list_active_stay_genders(self, room_id):
        return self.active_stay_genders.get(room_id, [])


def _setup():
    actor_id = uuid.uuid4()
    student_id = uuid.uuid4()
    today = date.today()
    student = Student(
        id=student_id,
        user_id=actor_id,
        student_code="S-001",
        cccd="synthetic",
        full_name="Test Student",
        date_of_birth=date(2000, 1, 1),
        gender="FEMALE",
        phone_number="000",
        address="Test",
        faculty="Test",
        class_name="Test",
        academic_year="2026",
        is_deleted=False,
    )
    period = StayPeriod(
        id=uuid.uuid4(),
        name="Current period",
        starts_on=today - timedelta(days=30),
        ends_on=today + timedelta(days=60),
        status="OPEN",
        room_total_price=Decimal("1000.00"),
        water_fee_per_student=Decimal("90.00"),
    )
    zone = Zone(id=uuid.uuid4(), code="Z", name="Zone", status="ACTIVE", is_deleted=False)
    floor = Floor(
        id=uuid.uuid4(),
        zone_id=zone.id,
        code="1",
        name="Floor",
        status="ACTIVE",
        is_deleted=False,
    )
    room = Room(
        id=uuid.uuid4(),
        floor_id=floor.id,
        code="101",
        capacity=6,
        operational_status="ACTIVE",
        version_id=1,
        is_deleted=False,
    )
    repo = _MemoryApplicationRepository()
    repo.students[student.id] = student
    repo.periods[period.id] = period
    facility_repo = _MemoryFacilityRepository()
    facility_repo.hierarchies[room.id] = (room, floor, zone)
    session = _MemorySession()
    service = ApplicationService(
        repo=repo,
        facility_repo=facility_repo,
        session=session,
    )
    actor = {"id": actor_id, "role": "STUDENT"}
    manager = {"id": uuid.uuid4(), "role": "MANAGER"}
    return service, repo, facility_repo, session, actor, manager, period, student, room


def test_student_can_reapply_after_rejected_application():
    service, _repo, _facility_repo, _session, actor, manager, period, _student, _room = _setup()
    first = service.create_application(
        actor=actor,
        data={"stay_period_id": period.id, "desired_capacity": 4},
    )

    with pytest.raises(ConflictError, match="active application"):
        service.create_application(
            actor=actor,
            data={"stay_period_id": period.id, "desired_capacity": 4},
        )

    service.reject_application(
        actor=manager,
        application_id=first.id,
        expected_version=1,
        reason="No room available",
    )
    second = service.create_application(
        actor=actor,
        data={"stay_period_id": period.id, "desired_capacity": 4},
    )

    assert second.id != first.id
    assert second.status == "PENDING"


def test_initial_application_snapshot_contains_submission_time():
    service, _repo, _facility_repo, session, actor, _manager, period, _student, _room = _setup()

    application = service.create_application(
        actor=actor,
        data={"stay_period_id": period.id, "desired_capacity": 4},
    )
    initial_snapshot = next(
        item.snapshot_json
        for item in session.added
        if item.__class__.__name__ == "EntityVersion"
        and item.entity_type == "APPLICATION"
    )

    assert application.submitted_at is not None
    assert initial_snapshot["submitted_at"] is not None


def test_manager_cannot_cancel_a_student_application():
    service, _repo, _facility_repo, _session, actor, manager, period, _student, _room = _setup()
    application = service.create_application(
        actor=actor,
        data={"stay_period_id": period.id, "desired_capacity": 4},
    )

    with pytest.raises(ForbiddenError):
        service.cancel_application(
            actor=manager,
            application_id=application.id,
            expected_version=application.version_id,
            reason="Use rejection workflow",
        )

    assert application.status == "PENDING"
    cancelled = service.cancel_application(
        actor=actor,
        application_id=application.id,
        expected_version=application.version_id,
    )
    assert cancelled.status == "CANCELLED"


def test_approval_creates_reservation_contract_invoices_and_history():
    service, repo, facility_repo, session, actor, manager, period, _student, room = _setup()
    application = service.create_application(
        actor=actor,
        data={"stay_period_id": period.id, "desired_capacity": 4},
    )
    service.review_application(
        actor=manager,
        application_id=application.id,
        expected_version=1,
        reason="Reviewed",
    )
    due_at = datetime.now(timezone.utc) + timedelta(days=7)

    approved, contract, invoices = service.approve_application(
        actor=manager,
        application_id=application.id,
        expected_version=2,
        room_id=room.id,
        due_at=due_at,
        reason="Approved for current period",
    )

    assert approved.status == "APPROVED"
    assert contract.status == "PENDING_PAYMENT"
    assert contract.starts_on == date.today()
    assert len(invoices) == 2
    assert {invoice.type for invoice in invoices} == {"RENT", "WATER"}
    assert next(invoice for invoice in invoices if invoice.type == "RENT").amount == Decimal("166.67")
    assert next(invoice for invoice in invoices if invoice.type == "WATER").amount == Decimal("90.00")
    assert all(invoice.due_at == due_at for invoice in invoices)
    assert next(iter(repo.room_stays.values())).status == "RESERVED"
    assert facility_repo.locked_rooms == [room.id]
    assert sum(item.__class__.__name__ == "EntityVersion" for item in session.added) >= 4


def test_approval_failure_rolls_back_all_staged_application_records():
    service, repo, _facility_repo, session, actor, manager, period, _student, room = _setup()
    application = service.create_application(
        actor=actor,
        data={"stay_period_id": period.id, "desired_capacity": 4},
    )
    service.review_application(
        actor=manager,
        application_id=application.id,
        expected_version=1,
        reason="Reviewed",
    )
    session.watch(repo)
    session.fail_on_invoice_snapshot = True

    with pytest.raises(RuntimeError, match="injected invoice snapshot failure"):
        with UnitOfWork(session=session):
            service.approve_application(
                actor=manager,
                application_id=application.id,
                expected_version=2,
                room_id=room.id,
                due_at=datetime.now(timezone.utc) + timedelta(days=7),
                reason="Approval test",
            )

    assert repo.applications[application.id].status == "UNDER_REVIEW"
    assert not repo.contracts
    assert not repo.room_stays
    assert not repo.invoices
    assert session.rollback_count == 1
