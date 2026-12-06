"""Flask application package and factory."""

from flask import Flask

from app.api import api_blueprint
from app.config import get_config
from app.extensions import db, migrate


def create_app(environment: str | None = None) -> Flask:
    """Create the API application without opening a database connection."""
    app = Flask(__name__)
    app.config.from_object(get_config(environment))

    db.init_app(app)
    migrate.init_app(app, db)
    app.register_blueprint(api_blueprint)

    from app.api.errors import register_error_handlers

    register_error_handlers(app)
    return app
