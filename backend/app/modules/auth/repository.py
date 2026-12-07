"""Repository for UserAccount persistence."""

from __future__ import annotations

import uuid
from typing import Any

from app.extensions import db
from app.models.account import UserAccount


class AuthRepository:
    """Data access for user accounts."""

    def __init__(self, session: Any | None = None) -> None:
        self.session = session if session is not None else db.session

    def get_by_email(self, email_normalized: str) -> UserAccount | None:
        return (
            self.session.query(UserAccount)
            .filter(UserAccount.email_normalized == email_normalized)
            .first()
        )

    def get_by_id(self, user_id: Any) -> UserAccount | None:
        return (
            self.session.query(UserAccount)
            .filter(UserAccount.id == user_id, UserAccount.is_deleted.is_(False))
            .first()
        )

    def create_user(self, *, email_normalized: str, password_hash: str, role: str) -> UserAccount:
        user = UserAccount(
            id=uuid.uuid4(),
            email_normalized=email_normalized,
            password_hash=password_hash,
            role=role,
            status="ACTIVE",
            is_deleted=False,
        )
        self.session.add(user)
        return user
