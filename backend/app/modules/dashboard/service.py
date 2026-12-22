"""Service layer for dashboard summary access control and date parsing."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any

from app.extensions import db
from app.modules.dashboard.queries import get_dashboard_summary
from app.security.permissions import ROLE_ADMIN, ROLE_MANAGER, require_roles


def _parse_bound(raw: str | None, field: str, *, end_of_day: bool) -> datetime | None:
    if raw is None or raw == "":
        return None
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be an ISO date string")
    value = raw.strip()
    if not value:
        return None
    try:
        if "T" in value:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        parsed_date = date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{field} must be a valid ISO date (YYYY-MM-DD)") from error
    bound_time = time(23, 59, 59, 999999) if end_of_day else time(0, 0, 0, 0)
    return datetime.combine(parsed_date, bound_time, tzinfo=timezone.utc)


class DashboardService:
    """Provides role-guarded dashboard metrics."""

    def get_summary(
        self,
        *,
        actor: dict[str, Any],
        date_from: str | None = None,
        date_to: str | None = None,
        as_of: datetime | None = None,
    ) -> dict[str, Any]:
        require_roles(actor, (ROLE_ADMIN, ROLE_MANAGER))
        from_dt = _parse_bound(date_from, "from", end_of_day=False)
        to_dt = _parse_bound(date_to, "to", end_of_day=True)
        if from_dt is not None and to_dt is not None and from_dt > to_dt:
            raise ValueError("from must be on or before to")

        summary = get_dashboard_summary(
            db.session,
            from_dt=from_dt,
            to_dt=to_dt,
            as_of=as_of,
        )
        summary["period"] = {
            "from": date_from.strip() if isinstance(date_from, str) and date_from.strip() else None,
            "to": date_to.strip() if isinstance(date_to, str) and date_to.strip() else None,
        }
        return summary
