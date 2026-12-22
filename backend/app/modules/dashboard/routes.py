"""Flask REST endpoints for the dashboard summary aggregate."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.dashboard.schemas import serialize_dashboard_summary
from app.modules.dashboard.service import DashboardService
from app.security.permissions import UnauthorizedError
from app.security.sessions import get_current_actor

dashboard_blueprint = Blueprint("dashboard", __name__)


@dashboard_blueprint.get("/api/v1/dashboard/summary")
def dashboard_summary():
    actor = get_current_actor()
    if actor is None:
        raise UnauthorizedError("Authentication required")
    summary = DashboardService().get_summary(
        actor=actor,
        date_from=request.args.get("from"),
        date_to=request.args.get("to"),
    )
    return jsonify(serialize_dashboard_summary(summary)), 200
