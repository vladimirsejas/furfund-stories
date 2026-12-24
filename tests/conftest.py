import os
import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.pool import StaticPool

os.environ["SECRET_KEY"] = "test-secret-key-with-sufficient-length"
os.environ["BOOTSTRAP_EMAIL"] = ""
os.environ["BOOTSTRAP_PASSWORD"] = ""

from app import database
from app.main import app, validate_csrf
from app.config import settings
from app.database import get_session


@pytest.fixture()
def client(monkeypatch, tmp_path):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    settings.auto_approve = True
    settings.operator_emails = set()
    settings.demo_mode = False
    settings.require_story_photo = False
    SQLModel.metadata.create_all(test_engine)

    def override_session():
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    # Most functional tests focus on their route behavior. Dedicated CSRF
    # regression tests remove this override and exercise the real validator.
    app.dependency_overrides[validate_csrf] = lambda: None
    with TestClient(app, follow_redirects=False) as test_client:
        original_post = test_client.post

        def post(url, *args, **kwargs):
            # The server now requires the e-mail typed twice. Older tests that only care about other rules
            # get the confirmation filled in; a test that sets "email_confirm" itself (even empty) is untouched.
            data = kwargs.get("data")
            if url == "/admin/organizations" and isinstance(data, dict) and "email_confirm" not in data and data.get("email"):
                kwargs["data"] = {**data, "email_confirm": data["email"]}
            return original_post(url, *args, **kwargs)

        test_client.post = post
        yield test_client
    app.dependency_overrides.clear()
    test_engine.dispose()
