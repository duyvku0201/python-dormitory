"""Tests for Student profile service: CRUD, masking, RBAC, soft delete/restore."""

import uuid
import pytest

from app.modules.students.schemas import mask_national_id
from app.modules.students.service import StudentService
from app.security.permissions import ForbiddenError
from app.services.soft_delete import SoftDeleteError


class _InMemoryStudentRepo:
    def __init__(self):
        self.students = {}
        self.added = []
        self.active_contracts = set()

    def add(self, obj):
        self.added.append(obj)

    def get_by_id(self, student_id):
        return self.students.get(student_id)

    def get_by_student_code(self, code: str):
        return next((s for s in self.students.values() if s.student_code == code and not s.is_deleted), None)

    def get_by_national_id(self, cccd: str):
        return next((s for s in self.students.values() if s.cccd == cccd and not s.is_deleted), None)

    def has_active_contract(self, student_id) -> bool:
        return student_id in self.active_contracts

    def list_students(self, *, search=None, page=1, page_size=20):
        items = [s for s in self.students.values() if not s.is_deleted]
        if search:
            q = search.lower()
            items = [s for s in items if q in s.full_name.lower() or q in s.student_code.lower()]
        total = len(items)
        start = (page - 1) * page_size
        return items[start : start + page_size], total

    def save_student(self, student):
        self.students[student.id] = student
        return student


def test_mask_national_id_hides_full_cccd():
    assert mask_national_id("079203001234") == "********1234"
    assert mask_national_id("1234") == "1234"
    assert mask_national_id(None) is None


def test_student_can_only_update_own_phone_and_address():
    repo = _InMemoryStudentRepo()
    service = StudentService(repo=repo, session=repo)
    user_id = uuid.uuid4()
    other_id = uuid.uuid4()
    manager_actor = {"id": uuid.uuid4(), "role": "MANAGER"}

    student = service.create_student(
        actor=manager_actor,
        data={
            "user_id": user_id,
            "student_code": "SV001",
            "full_name": "Nguyen Van A",
            "cccd": "079203001234",
            "phone_number": "0901111111",
            "address": "HCMC",
        },
    )

    # Own phone/address update succeeds
    updated = service.update_student(
        actor={"id": user_id, "role": "STUDENT"},
        student_id=student.id,
        expected_version=1,
        data={"phone_number": "0902222222", "address": "Ha Noi"},
    )
    assert updated.phone_number == "0902222222"
    assert updated.version_id == 2

    # Student cannot edit full_name
    with pytest.raises(ForbiddenError):
        service.update_student(
            actor={"id": user_id, "role": "STUDENT"},
            student_id=student.id,
            expected_version=2,
            data={"full_name": "Hacker"},
        )

    # Other student cannot edit
    with pytest.raises(ForbiddenError):
        service.update_student(
            actor={"id": other_id, "role": "STUDENT"},
            student_id=student.id,
            expected_version=2,
            data={"phone_number": "0903333333"},
        )


def test_delete_student_blocked_when_active_contract_exists():
    repo = _InMemoryStudentRepo()
    service = StudentService(repo=repo, session=repo)
    manager_actor = {"id": uuid.uuid4(), "role": "MANAGER"}

    student = service.create_student(
        actor=manager_actor,
        data={
            "user_id": uuid.uuid4(),
            "student_code": "SV002",
            "full_name": "Tran Thi B",
            "cccd": "079203009999",
        },
    )
    repo.active_contracts.add(student.id)

    with pytest.raises(SoftDeleteError, match="active contract"):
        service.delete_student(
            actor=manager_actor,
            student_id=student.id,
            expected_version=1,
            reason="cleanup",
        )
