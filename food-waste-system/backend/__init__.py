"""Application factory."""
import os
import secrets
from pathlib import Path

from flask import Flask, jsonify, send_from_directory
from werkzeug.exceptions import HTTPException

from . import db
from .utils import ApiError

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"


def _load_secret(folder: Path) -> str:
    """Use SECRET_KEY from the environment, or create one on first run."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    key_file = folder / "secret.key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
    return key_file.read_text().strip()


def create_app(config=None):
    app = Flask(__name__, static_folder=None)
    data_dir = ROOT / "instance"
    data_dir.mkdir(exist_ok=True)
    app.config.update(
        DATABASE=str(data_dir / "foodwaste.db"),
        SECRET_KEY=_load_secret(data_dir),
        TOKEN_MAX_AGE=60 * 60 * 24,
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    app.config.update(config or {})
    db.init_app(app)

    from .routes import admin, auth, dashboard, food, requests
    for module in (auth, food, requests, dashboard, admin):
        app.register_blueprint(module.bp, url_prefix="/api")

    @app.errorhandler(ApiError)
    def api_error(err):
        return jsonify(error=err.message), err.status

    @app.errorhandler(HTTPException)
    def http_error(err):
        return jsonify(error=err.description), err.code

    @app.after_request
    def security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'")
        return resp

    @app.get("/")
    def index():
        return send_from_directory(FRONTEND, "index.html")

    @app.get("/<path:filename>")
    def static_files(filename):
        return send_from_directory(FRONTEND, filename)

    return app
