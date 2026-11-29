import os

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from config import Config
from extensions import db, jwt
from models import TokenBlocklist
from routes.assistant import assistant_bp
from routes.auth import auth_bp
from routes.career import career_bp
from routes.dashboard import dashboard_bp
from routes.focus import focus_bp
from routes.notes import notes_bp
from routes.planner import planner_bp
from routes.quizzes import quizzes_bp
from routes.resources import resources_bp
from services.schema_service import ensure_schema_columns


def create_app(config_override=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_override:
        app.config.update(config_override)
        uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")
        if uri.startswith("sqlite"):
            app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {}

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    jwt.init_app(app)

    origins = [
        x.strip()
        for x in os.getenv(
            "FRONTEND_ORIGINS",
            "http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:5501,http://localhost:5501",
        ).split(",")
        if x.strip()
    ]
    for env_host in (os.getenv("VERCEL_URL"), os.getenv("VERCEL_PROJECT_PRODUCTION_URL")):
        host = (env_host or "").strip().removeprefix("https://").removeprefix("http://")
        if host:
            origin = f"https://{host}"
            if origin not in origins:
                origins.append(origin)
    CORS(
        app,
        resources={r"/api/*": {"origins": origins}},
        supports_credentials=True,
        expose_headers=["Content-Disposition"],
    )

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(_jwt_header, jwt_payload):
        jti = jwt_payload.get("jti")
        if not jti:
            return True
        return db.session.query(TokenBlocklist.id).filter_by(jti=jti).first() is not None

    @jwt.revoked_token_loader
    def revoked_token_response(_jwt_header, _jwt_payload):
        return jsonify(error="Token has been revoked. Please log in again."), 401

    @jwt.unauthorized_loader
    def missing_token_response(reason):
        return jsonify(error=reason or "Authorization token is required."), 401

    @jwt.invalid_token_loader
    def invalid_token_response(reason):
        return jsonify(error=reason or "Invalid authorization token."), 401

    @jwt.expired_token_loader
    def expired_token_response(_jwt_header, _jwt_payload):
        return jsonify(error="Session expired. Please log in again."), 401

    @app.get("/api/health")
    def health():
        return jsonify(status="ok", service="HṚDAYA AI API")

    frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))

    @app.get("/")
    def serve_index():
        if os.path.isfile(os.path.join(frontend_dir, "index.html")):
            return send_from_directory(frontend_dir, "index.html", max_age=0)
        return jsonify(status="ok", service="HṚDAYA AI API")

    @app.get("/<path:filename>")
    def serve_frontend(filename):
        if filename.startswith("api/"):
            return jsonify(error="Endpoint not found"), 404
        target = os.path.join(frontend_dir, filename)
        if os.path.isfile(target):
            return send_from_directory(frontend_dir, filename, max_age=0)
        return jsonify(error="Endpoint not found"), 404

    for bp in (
        auth_bp,
        dashboard_bp,
        assistant_bp,
        planner_bp,
        notes_bp,
        focus_bp,
        resources_bp,
        career_bp,
        quizzes_bp,
    ):
        app.register_blueprint(bp)

    @app.errorhandler(404)
    def not_found(_):
        return jsonify(error="Endpoint not found"), 404

    with app.app_context():
        db.create_all()
        ensure_schema_columns(db)

    return app


app = None if os.getenv("FLASK_SKIP_DEFAULT_APP") == "1" else create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=True)
