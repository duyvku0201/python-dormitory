"""Flask routes for Student profile endpoints."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.modules.students.schemas import serialize_student
from app.modules.students.service import StudentService
from app.security.sessions import get_current_actor
from app.services.unit_of_work import UnitOfWork

students_blueprint = Blueprint("students", __name__, url_prefix="/api/v1/students")


@students_blueprint.get("")
def list_students():
    actor = get_current_actor()
    search = request.args.get("search")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(100, max(1, int(request.args.get("page_size", 20))))
    items, total = StudentService().list_students(
        actor=actor, search=search, page=page, page_size=page_size
    )
    return jsonify(
        {
            "items": [serialize_student(s, mask_pii=True) for s in items],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
    ), 200


@students_blueprint.post("")
def create_student():
    actor = get_current_actor()
    payload = request.get_json(silent=True) or {}
    with UnitOfWork():
        student = StudentService().create_student(actor=actor, data=payload)
    return jsonify({"student": serialize_student(student, mask_pii=False)}), 201


@students_blueprint.get("/me")
def get_own_student():
    student = StudentService().get_own_student(actor=get_current_actor())
    return jsonify({"student": serialize_student(student, mask_pii=False)}), 200


@students_blueprint.patch("/me")
def update_own_student():
    actor = get_current_actor()
    payload = request.get_json(silent=True) or {}
    expected_version = int(payload.pop("expected_version", 0))
    reason = payload.pop("reason", None)
    service = StudentService()
    with UnitOfWork():
        student = service.get_own_student(actor=actor)
        student = service.update_student(
            actor=actor, student_id=student.id, expected_version=expected_version,
            data=payload, reason=reason,
        )
    return jsonify({"student": serialize_student(student, mask_pii=False)}), 200


@students_blueprint.get("/<student_id>")
def get_student(student_id: str):
    actor = get_current_actor()
    student = StudentService().get_student(actor=actor, student_id=student_id)
    return jsonify({"student": serialize_student(student, mask_pii=False)}), 200


@students_blueprint.patch("/<student_id>")
def update_student(student_id: str):
    actor = get_current_actor()
    payload = request.get_json(silent=True) or {}
    expected_version = int(payload.pop("expected_version", 0))
    reason = payload.pop("reason", None)
    with UnitOfWork():
        student = StudentService().update_student(
            actor=actor,
            student_id=student_id,
            expected_version=expected_version,
            data=payload,
            reason=reason,
        )
    return jsonify({"student": serialize_student(student, mask_pii=False)}), 200


@students_blueprint.delete("/<student_id>")
def delete_student(student_id: str):
    actor = get_current_actor()
    payload = request.get_json(silent=True) or {}
    expected_version = int(payload.get("expected_version", 0))
    reason = payload.get("reason")
    with UnitOfWork():
        student = StudentService().delete_student(
            actor=actor,
            student_id=student_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify({"student": serialize_student(student, mask_pii=True)}), 200


@students_blueprint.post("/<student_id>/restore")
def restore_student(student_id: str):
    actor = get_current_actor()
    payload = request.get_json(silent=True) or {}
    expected_version = int(payload.get("expected_version", 0))
    reason = payload.get("reason")
    with UnitOfWork():
        student = StudentService().restore_student(
            actor=actor,
            student_id=student_id,
            expected_version=expected_version,
            reason=reason,
        )
    return jsonify({"student": serialize_student(student, mask_pii=True)}), 200
