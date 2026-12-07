"""Tests for UnitOfWork transaction atomicity and fault-injection rollback."""

import uuid
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.account import UserAccount
from app.services.unit_of_work import UnitOfWork


def test_unit_of_work_commits_on_success(db_app):
    with db_app.app_context():
        account_id = uuid.uuid4()
        account = UserAccount(
            id=account_id,
            email_normalized=f"{uuid.uuid4()}@example.com",
            password_hash="hashed",
            role="MANAGER",
            status="ACTIVE",
            is_deleted=False,
        )

        with UnitOfWork(session=db.session) as uow:
            uow.session.add(account)

        persisted = db.session.get(UserAccount, account_id)
        assert persisted is not None
        assert persisted.email_normalized == account.email_normalized


def test_unit_of_work_rolls_back_on_exception_fault_injection(db_app):
    with db_app.app_context():
        account_id = uuid.uuid4()
        account = UserAccount(
            id=account_id,
            email_normalized=f"{uuid.uuid4()}@example.com",
            password_hash="hashed",
            role="STUDENT",
            status="ACTIVE",
            is_deleted=False,
        )

        with pytest.raises(RuntimeError, match="audit insert failed"):
            with UnitOfWork(session=db.session) as uow:
                uow.session.add(account)
                raise RuntimeError("audit insert failed")

        assert db.session.get(UserAccount, account_id) is None


def test_unit_of_work_commit_integrity_error_rolls_back_and_session_remains_queryable(db_app):
    with db_app.app_context():
        email = f"{uuid.uuid4()}@example.com"
        existing = UserAccount(
            id=uuid.uuid4(),
            email_normalized=email,
            password_hash="hashed",
            role="MANAGER",
            status="ACTIVE",
            is_deleted=False,
        )
        db.session.add(existing)
        db.session.commit()

        duplicate_id = uuid.uuid4()
        duplicate = UserAccount(
            id=duplicate_id,
            email_normalized=email,
            password_hash="hashed",
            role="STUDENT",
            status="ACTIVE",
            is_deleted=False,
        )

        with pytest.raises(IntegrityError):
            with UnitOfWork(session=db.session) as uow:
                uow.session.add(duplicate)

        persisted_duplicate = db.session.get(UserAccount, duplicate_id)
        persisted_existing = db.session.execute(
            select(UserAccount).where(UserAccount.email_normalized == email)
        ).scalar_one()
        assert persisted_duplicate is None
        assert persisted_existing.id == existing.id
