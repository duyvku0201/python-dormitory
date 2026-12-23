"""Flask application package and factory."""

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, request

from app.api import api_blueprint
from app.config import get_config
from app.extensions import db, migrate

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def create_app(environment: str | None = None) -> Flask:
    """Create the API application without opening a database connection."""
    load_dotenv(dotenv_path=ENV_FILE, override=False)
    app = Flask(__name__)
    app.config.from_object(get_config(environment))

    db.init_app(app)
    migrate.init_app(app, db)

    from app.api.request_context import init_request_context
    from app.security.sessions import configure_session_security
    from app.modules.auth.routes import auth_blueprint
    from app.modules.applications.routes import applications_blueprint
    from app.modules.contracts.routes import contracts_blueprint
    from app.modules.facilities.routes import facilities_blueprint
    from app.modules.periods.routes import periods_blueprint
    from app.modules.students.routes import students_blueprint
    from app.modules.billing.routes import billing_blueprint
    from app.modules.payments.routes import payments_blueprint
    from app.modules.incidents.routes import incidents_blueprint
    from app.modules.announcements.routes import announcements_blueprint
    from app.modules.history.routes import history_blueprint
    from app.modules.trash.routes import trash_blueprint
    from app.modules.dashboard.routes import dashboard_blueprint

    init_request_context(app)
    configure_session_security(app)
    app.register_blueprint(api_blueprint)
    app.register_blueprint(auth_blueprint)
    app.register_blueprint(applications_blueprint)
    app.register_blueprint(contracts_blueprint)
    app.register_blueprint(facilities_blueprint)
    app.register_blueprint(periods_blueprint)
    app.register_blueprint(students_blueprint)
    app.register_blueprint(billing_blueprint)
    app.register_blueprint(payments_blueprint)
    app.register_blueprint(incidents_blueprint)
    app.register_blueprint(announcements_blueprint)
    app.register_blueprint(history_blueprint)
    app.register_blueprint(trash_blueprint)
    app.register_blueprint(dashboard_blueprint)

    from app.api.errors import register_error_handlers

    register_error_handlers(app)

    allowed_origins = set(
        os.environ.get(
            "CORS_ALLOWED_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080"
        ).split(",")
    )

    @app.before_request
    def handle_cors_preflight():
        if request.method == "OPTIONS":
            return ("", 204)

    @app.after_request
    def add_cors_headers(response):
        origin = request.headers.get("Origin")
        if origin in allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRF-Token"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
            response.headers["Vary"] = "Origin"
        return response

    return app
