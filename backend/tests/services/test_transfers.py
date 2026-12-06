import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.models.contract import Contract, RoomStay
from app.models.facility import Floor, Room, Zone
from app.models.period import StayPeriod
from app.models.student import Student
from app.modules.auth.service import ConflictError
from app.modules.contracts.transfer_service import TransferService
from app.services.unit_of_work import UnitOfWork


class _Session:
    def __init__(self):
        self.added = []
        self.fail_action = None
        self._watched = None
        self.repo = None
        self.flush_states = []

    def add(self, item):
        if self.fail_action and getattr(item, "action", None) == self.fail_action:
            raise RuntimeError("injected audit failure")
        self.added.append(item)

    def watch(self, repo):
        self._watched = (
            repo,
            repo.contract.current_room_id,
            repo.contract.version_id,
            repo.contract.status,
            repo.room_stay,
            repo.room_stay.status,
            repo.room_stay.ends_on,
            dict(repo.transfers),
            {
                key: (value.status, value.decision_reason, value.decided_by, value.decided_at)
                for key, value in repo.transfers.items()
            },
        )

    def commit(self):
        return None

    def flush(self):
        self.flush_states.append((self.repo.room_stay.status, self.repo.room_stay.ends_on))

    def rollback(self):
        if self._watched is None:
            return
        (
            repo,
            current_room_id,
            version_id,
            status,
            room_stay,
            stay_status,
            stay_ends_on,
            transfers,
            transfer_states,
        ) = self._watched
        repo.contract.current_room_id = current_room_id
        repo.contract.version_id = version_id
        repo.contract.status = status
        repo.room_stay = room_stay
        room_stay.status = stay_status
        room_stay.ends_on = stay_ends_on
        repo.transfers = transfers
        for transfer_id, state in transfer_states.items():
            (
                repo.transfers[transfer_id].status,
                repo.transfers[transfer_id].decision_reason,
                repo.transfers[transfer_id].decided_by,
                repo.transfers[transfer_id].decided_at,
            ) = state
        self.added.clear()


class _ContractRepository:
    def __init__(self, contract, student, room_stay):
        self.contract = contract
        self.student = student
        self.room_stay = room_stay
        self.transfers = {}

    def get_contract_for_update(self, contract_id):
        return self.contract if contract_id == self.contract.id else None

    def get_student(self, student_id):
        return self.student if student_id == self.student.id else None

    def get_active_room_stay_for_update(self, contract_id):
        return self.room_stay if contract_id == self.contract.id else None

    def save_transfer(self, transfer):
        self.transfers[transfer.id] = transfer

    def has_pending_transfer(self, contract_id):
        return any(
            transfer.contract_id == contract_id and transfer.status == "PENDING"
            for transfer in self.transfers.values()
        )

    def get_transfer_for_update(self, transfer_id):
        return self.transfers.get(transfer_id)

    def get_period(self, period_id):
        return self.period if period_id == self.period.id else None

    def save_contract(self, contract):
        return contract

    def save_room_stay(self, room_stay):
        self.room_stay = room_stay
        return room_stay


class _FacilityRepository:
    def __init__(self, hierarchies):
        self.hierarchies = {hierarchy[0].id: hierarchy for hierarchy in hierarchies}
        self.counts = {}
        self.locked_rooms = []

    def get_room_hierarchy(self, room_id):
        return self.hierarchies.get(room_id)

    def get_room_for_update(self, room_id):
        self.locked_rooms.append(room_id)
        hierarchy = self.get_room_hierarchy(room_id)
        return hierarchy[0] if hierarchy else None

    def count_active_stays(self, room_id):
        return self.counts.get(room_id, 0)

    def list_active_stay_genders(self, room_id):
        return []


def _setup():
    student_id = uuid.uuid4()
    user_id = uuid.uuid4()
    manager_id = uuid.uuid4()
    contract_id = uuid.uuid4()
    current_room_id = uuid.uuid4()
    target_room_id = uuid.uuid4()
    zone = Zone(id=uuid.uuid4(), code="Z", name="Zone", status="ACTIVE", is_deleted=False)
    floor = Floor(
        id=uuid.uuid4(),
        zone_id=zone.id,
        code="1",
        name="Floor",
        status="ACTIVE",
        is_deleted=False,
    )
    current_room = Room(
        id=current_room_id,
        floor_id=floor.id,
        code="101",
        capacity=4,
        operational_status="ACTIVE",
        version_id=1,
        is_deleted=False,
    )
    target_room = Room(
        id=target_room_id,
        floor_id=floor.id,
        code="102",
        capacity=6,
        operational_status="ACTIVE",
        version_id=1,
        is_deleted=False,
    )
    student = Student(
        id=student_id,
        user_id=user_id,
        student_code="S-100",
        cccd="test-100",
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
    today = date.today()
    contract = Contract(
        id=contract_id,
        application_id=uuid.uuid4(),
        student_id=student.id,
        stay_period_id=uuid.uuid4(),
        current_room_id=current_room.id,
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
    room_stay = RoomStay(
        id=uuid.uuid4(),
        contract_id=contract.id,
        room_id=current_room.id,
        status="OCCUPIED",
        starts_on=contract.starts_on,
        ends_on=None,
        created_by=manager_id,
    )
    session = _Session()
    repo = _ContractRepository(contract, student, room_stay)
    repo.period = period
    session.repo = repo
    facility_repo = _FacilityRepository(
        ((current_room, floor, zone), (target_room, floor, zone))
    )
    facility_repo.counts[current_room.id] = 1
    service = TransferService(repo=repo, facility_repo=facility_repo, session=session)
    actor = {"id": str(student.user_id), "role": "STUDENT"}
    return (
        service,
        repo,
        session,
        actor,
        contract,
        room_stay,
        target_room,
        manager_id,
        facility_repo,
    )


def test_student_transfer_request_is_pending_without_changing_assignment():
    service, repo, session, actor, contract, room_stay, target_room, _manager_id, _facility_repo = _setup()

    transfer = service.request_transfer(
        actor=actor,
        contract_id=contract.id,
        target_room_id=target_room.id,
        expected_version=contract.version_id,
        reason="Roommate accommodation",
    )

    assert transfer.status == "PENDING"
    assert transfer.from_room_id == room_stay.room_id
    assert transfer.to_room_id == target_room.id
    assert repo.transfers[transfer.id] is transfer
    assert contract.current_room_id == room_stay.room_id
    assert room_stay.status == "OCCUPIED"
    assert session.added


def test_manager_approval_moves_room_and_creates_prorated_refund():
    service, repo, session, actor, contract, room_stay, target_room, manager_id, facility_repo = _setup()
    transfer = service.request_transfer(
        actor=actor,
        contract_id=contract.id,
        target_room_id=target_room.id,
        expected_version=contract.version_id,
        reason="Roommate accommodation",
    )

    approved, updated_contract, adjustment = service.approve_transfer(
        actor={"id": manager_id, "role": "MANAGER"},
        transfer_id=transfer.id,
        expected_version=contract.version_id,
        reason="Approved",
    )

    assert approved.status == "APPROVED"
    assert approved.decision_reason == "Approved"
    assert updated_contract.current_room_id == target_room.id
    assert updated_contract.version_id == 2
    assert room_stay.status == "ENDED"
    assert room_stay.ends_on == date.today()
    assert repo.room_stay.id != room_stay.id
    assert repo.room_stay.room_id == target_room.id
    assert repo.room_stay.starts_on == date.today()
    assert session.flush_states == [("ENDED", date.today())]
    assert adjustment.kind == "REFUND"
    assert adjustment.amount == Decimal("66.67")
    assert facility_repo.locked_rooms == [target_room.id]


def test_manager_approval_creates_prorated_charge_for_more_expensive_room():
    service, _repo, _session, actor, contract, _stay, target_room, manager_id, facility_repo = _setup()
    current_room = facility_repo.get_room_hierarchy(contract.current_room_id)[0]
    current_room.capacity = 6
    target_room.capacity = 4
    transfer = service.request_transfer(
        actor=actor,
        contract_id=contract.id,
        target_room_id=target_room.id,
        expected_version=contract.version_id,
        reason="Requested room change",
    )

    _transfer, _contract, adjustment = service.approve_transfer(
        actor={"id": manager_id, "role": "MANAGER"},
        transfer_id=transfer.id,
        expected_version=contract.version_id,
        reason="Approved",
    )

    assert adjustment.kind == "CHARGE"
    assert adjustment.amount == Decimal("66.67")


def test_manager_approval_rechecks_target_capacity_before_moving():
    service, repo, _session, actor, contract, room_stay, target_room, manager_id, facility_repo = _setup()
    transfer = service.request_transfer(
        actor=actor,
        contract_id=contract.id,
        target_room_id=target_room.id,
        expected_version=contract.version_id,
        reason="Roommate accommodation",
    )
    facility_repo.counts[target_room.id] = target_room.capacity

    with pytest.raises(ConflictError, match="no remaining capacity"):
        service.approve_transfer(
            actor={"id": manager_id, "role": "MANAGER"},
            transfer_id=transfer.id,
            expected_version=contract.version_id,
            reason="Approved",
        )

    assert contract.current_room_id == room_stay.room_id
    assert room_stay.status == "OCCUPIED"
    assert transfer.status == "PENDING"
    assert repo.room_stay is room_stay


def test_student_cannot_request_transfer_to_an_ineligible_gender_area():
    service, repo, _session, actor, contract, room_stay, target_room, _manager_id, _facility_repo = _setup()
    target_room.gender_designation = "MALE"

    with pytest.raises(ConflictError, match="gender"):
        service.request_transfer(
            actor=actor,
            contract_id=contract.id,
            target_room_id=target_room.id,
            expected_version=contract.version_id,
            reason="Roommate accommodation",
        )

    assert repo.transfers == {}
    assert contract.current_room_id == room_stay.room_id


def test_manager_rejection_leaves_room_assignment_unchanged():
    service, _repo, _session, actor, contract, room_stay, target_room, manager_id, _facility_repo = _setup()
    transfer = service.request_transfer(
        actor=actor,
        contract_id=contract.id,
        target_room_id=target_room.id,
        expected_version=contract.version_id,
        reason="Roommate accommodation",
    )

    rejected = service.reject_transfer(
        actor={"id": manager_id, "role": "MANAGER"},
        transfer_id=transfer.id,
        expected_version=contract.version_id,
        reason="No availability",
    )

    assert rejected.status == "REJECTED"
    assert rejected.decision_reason == "No availability"
    assert contract.current_room_id == room_stay.room_id
    assert room_stay.status == "OCCUPIED"


def test_approval_rolls_back_all_changes_when_contract_audit_fails():
    service, repo, session, actor, contract, room_stay, target_room, manager_id, _facility_repo = _setup()
    transfer = service.request_transfer(
        actor=actor,
        contract_id=contract.id,
        target_room_id=target_room.id,
        expected_version=contract.version_id,
        reason="Roommate accommodation",
    )
    session.watch(repo)
    session.fail_action = "TRANSFER"

    with pytest.raises(RuntimeError, match="injected audit failure"):
        with UnitOfWork(session):
            service.approve_transfer(
                actor={"id": manager_id, "role": "MANAGER"},
                transfer_id=transfer.id,
                expected_version=contract.version_id,
                reason="Approved",
            )

    assert repo.contract.current_room_id == room_stay.room_id
    assert repo.contract.version_id == 1
    assert repo.room_stay is room_stay
    assert repo.room_stay.status == "OCCUPIED"
    assert repo.transfers[transfer.id].status == "PENDING"
    assert repo.transfers[transfer.id].decision_reason is None
