import os
import sys

import pytest

os.environ["FLASK_SKIP_DEFAULT_APP"] = "1"
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app import create_app
from extensions import db


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "test_buddy.db"
    flask_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "SECRET_KEY": "test-secret-key-for-automated-suite",
            "JWT_SECRET_KEY": "test-jwt-secret-key-for-automated-suite",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "GEMINI_API_KEY": "",
            "AI_API_KEY": "",
            "GOOGLE_CLIENT_ID": "",
        }
    )
    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
