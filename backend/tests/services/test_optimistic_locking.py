"""Tests for optimistic locking (expected_version conflict)."""

import pytest

from app.services.unit_of_work import OptimisticLockError, assert_expected_version, bump_version


class _VersionedEntity:
    def __init__(self, version_id: int = 1):
        self.version_id = version_id


def test_assert_expected_version_passes_when_matching():
    entity = _VersionedEntity(version_id=3)
    assert_expected_version(entity, 3)


def test_assert_expected_version_raises_conflict_on_stale_version():
    entity = _VersionedEntity(version_id=2)
    with pytest.raises(OptimisticLockError) as exc_info:
        assert_expected_version(entity, 1)
    assert exc_info.value.status_code == 409


def test_two_concurrent_updates_one_succeeds_one_conflicts():
    entity = _VersionedEntity(version_id=1)

    # Session A reads version 1 and bumps to 2
    bump_version(entity, expected_version=1)
    assert entity.version_id == 2

    # Session B still holds expected_version=1 and conflicts
    with pytest.raises(OptimisticLockError):
        bump_version(entity, expected_version=1)
