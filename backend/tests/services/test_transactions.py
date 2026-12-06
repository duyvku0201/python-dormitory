"""Tests for UnitOfWork transaction atomicity and fault-injection rollback."""

import uuid
import pytest

from app.services.unit_of_work import UnitOfWork


class _FakeSession:
    def __init__(self, fail_on_flush=False):
        self.added = []
        self.committed = False
        self.rolled_back = False
        self.flushed = False
        self.fail_on_flush = fail_on_flush

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        self.flushed = True
        if self.fail_on_flush:
            raise RuntimeError("Simulated DB flush failure")

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True
        self.added.clear()


def test_unit_of_work_commits_on_success():
    session = _FakeSession()
    with UnitOfWork(session=session) as uow:
        uow.session.add({"id": uuid.uuid4()})

    assert session.committed is True
    assert session.rolled_back is False
    assert len(session.added) == 1


def test_unit_of_work_rolls_back_on_exception_fault_injection():
    session = _FakeSession()
    with pytest.raises(RuntimeError, match="audit insert failed"):
        with UnitOfWork(session=session) as uow:
            uow.session.add({"entity": "student"})
            raise RuntimeError("audit insert failed")

    assert session.committed is False
    assert session.rolled_back is True
    assert session.added == []
