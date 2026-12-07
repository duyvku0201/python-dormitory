"""Unified transaction (UnitOfWork) and optimistic locking helpers."""

from __future__ import annotations

from typing import Any

from app.extensions import db


class OptimisticLockError(Exception):
    """Raised when expected_version does not match the current entity version."""

    status_code = 409
    code = "optimistic_lock_conflict"

    def __init__(self, message: str = "Version conflict: resource was modified by another request"):
        super().__init__(message)
        self.message = message


def assert_expected_version(entity: Any, expected_version: int) -> None:
    """Verify entity.version_id matches expected_version, else raise 409 conflict."""
    current = getattr(entity, "version_id", None)
    if current != expected_version:
        raise OptimisticLockError(
            f"Expected version {expected_version}, but current version is {current}"
        )


def bump_version(entity: Any, expected_version: int) -> int:
    """Validate expected_version and increment entity.version_id."""
    assert_expected_version(entity, expected_version)
    entity.version_id = expected_version + 1
    return entity.version_id


class UnitOfWork:
    """Context manager ensuring atomic commit or full rollback."""

    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def __enter__(self) -> "UnitOfWork":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        if exc_type is not None:
            self.session.rollback()
            return False
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return False
