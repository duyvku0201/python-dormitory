"""Flask routes for authentication and session endpoints."""

from __future__ import annotations

import uuid

from flask import Blueprint, jsonify, request, session

from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import parse_json_dict, serialize_user, validate_signup_payload
from app.modules.auth.service import AuthService
from app.modules.students.service import StudentService
from app.security.permissions import require_authenticated
from app.security.sessions import (
    CSRF_TOKEN_KEY,
    clear_session_actor,
    get_current_actor,
    set_session_actor,
)
from app.services.unit_of_work import UnitOfWork

auth_blueprint = Blueprint("auth", __name__, url_prefix="/api/v1/auth")


def _register_or_signup():
    payload = parse_json_dict(request)
    email, password = validate_signup_payload(payload)
    profile = payload.get("profile")
    if "profile" in payload and not isinstance(profile, dict):
        raise ValueError("profile must be an object")
    service = AuthService()
    with UnitOfWork() as uow:
        user = service.signup(email=email, password=password)
        uow.session.flush()
        if profile is not None:
            StudentService().create_student(
                actor={"id": str(user.id), "role": user.role}, data=profile
            )
            uow.session.flush()
        user_id, role, user_data = user.id, user.role, serialize_user(user)
    csrf_token = set_session_actor(user_id, role)
    return jsonify({"user": user_data, "csrf_token": csrf_token}), 201


@auth_blueprint.post("/register")
def register():
    return _register_or_signup()


@auth_blueprint.post("/signup")
def signup():
    return _register_or_signup()


@auth_blueprint.post("/login")
def login():
    payload = parse_json_dict(request)
    email = payload.get("email", "")
    password = payload.get("password", "")
    user = AuthService().login(email=email, password=password)
    user_data = serialize_user(user)
    csrf_token = set_session_actor(user.id, user.role)
    return jsonify({"user": user_data, "csrf_token": csrf_token}), 200


@auth_blueprint.post("/logout")
def logout():
    require_authenticated(get_current_actor())
    clear_session_actor()
    return jsonify({"ok": True}), 200


@auth_blueprint.get("/me")
def me():
    actor = require_authenticated(get_current_actor())
    user = AuthRepository().get_by_id(uuid.UUID(str(actor["id"]))) if _is_uuid(actor["id"]) else None
    user_data = serialize_user(user) if user is not None else {
        "id": str(actor["id"]), "role": actor["role"]
    }
    response = jsonify({"user": user_data, "csrf_token": session.get(CSRF_TOKEN_KEY)})
    response.headers["Cache-Control"] = "no-store"
    return response, 200


@auth_blueprint.patch("/users/<user_id>/role")
def promote_role(user_id: str):
    actor = get_current_actor()
    try:
        parsed_id = uuid.UUID(user_id)
    except ValueError as err:
        raise ValueError("Invalid user_id format") from err

    payload = parse_json_dict(request)
    reason = payload.get("reason")
    if reason is not None and not isinstance(reason, str):
        raise ValueError("reason must be a string")

    service = AuthService()
    with UnitOfWork() as uow:
        user = service.promote_role(
            actor=actor,
            target_user_id=parsed_id,
            new_role=payload.get("role", ""),
            reason=reason,
        )
        uow.session.flush()
        user_data = serialize_user(user)
    return jsonify({"user": user_data}), 200


def _is_uuid(value: object) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False
