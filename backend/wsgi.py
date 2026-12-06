"""WSGI entry point and local development server."""

from app import create_app

app = create_app()


if __name__ == "__main__":
    app.run()
