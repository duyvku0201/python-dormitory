"""Serialization helpers for announcement endpoints."""

from __future__ import annotations

from typing import Any


def serialize_announcement(ann: Any, *, is_read: bool | None = None) -> dict[str, Any]:
    data = {
        "id": str(ann.id),
        "title": ann.title,
        "body": ann.body,
        "status": ann.status,
        "author_id": str(ann.author_id),
        "published_at": ann.published_at.isoformat() if ann.published_at else None,
        "created_at": ann.created_at.isoformat() if ann.created_at else None,
    }
    if is_read is not None:
        data["is_read"] = is_read
    return data
