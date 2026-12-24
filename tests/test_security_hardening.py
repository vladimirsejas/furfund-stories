import pytest

from app.main import app, validate_csrf
from app.security import (
    LOGIN_FAILURE_LIMIT,
    _login_failures,
    clear_login_failures,
    login_is_blocked,
    record_login_failure,
)


@pytest.mark.parametrize(
    ("path", "data", "files"),
    [
        ("/login", {"email": "x@example.org", "password": "wrong"}, None),
        ("/logout", {}, None),
        ("/admin/organizations", {
            "name": "Abrigo", "city": "Rio Claro", "country": "Brasil",
            "email": "x@example.org", "password": "senha-segura-123",
        }, None),
        ("/admin/animals", {"name": "Mel", "species": "Cão"}, None),
        ("/admin/animals/1/photo", {}, {"photo": ("x.jpg", b"x", "image/jpeg")}),
        ("/admin/stories", {"animal_id": "1", "title": "História", "body": "Texto"}, None),
        ("/admin/stories/1/edit", {"title": "História", "body": "Texto"}, None),
        ("/admin/stories/1/unpublish", {}, None),
        ("/admin/stories/1/updates", {"body": "Atualização"}, None),
    ],
)
def test_every_state_changing_form_requires_valid_csrf(client, path, data, files):
    # The shared fixture bypasses CSRF for unrelated functional tests. Remove
    # that bypass here and exercise the real dependency on every POST form.
    app.dependency_overrides.pop(validate_csrf, None)
    payload = {**data, "csrf_token": "invalid-token"}
    response = client.post(path, data=payload, files=files)
    assert response.status_code == 403


def test_login_throttle_blocks_account_and_address_and_can_be_cleared():
    _login_failures.clear()
    email = "throttle@example.org"
    address = "203.0.113.10"

    for attempt in range(LOGIN_FAILURE_LIMIT):
        record_login_failure(email, address, now=1000 + attempt)

    assert login_is_blocked(email, address, now=1010)
    assert login_is_blocked(email, "203.0.113.11", now=1010)
    assert login_is_blocked("other@example.org", address, now=1010)

    clear_login_failures(email, address)
    assert not login_is_blocked(email, "203.0.113.11", now=1010)  # the account is free again
    assert login_is_blocked("other@example.org", address, now=1010)  # the address limit is not reset
    _login_failures.clear()


def test_login_throttle_expires_after_temporary_block():
    _login_failures.clear()
    email = "expiry@example.org"
    address = "203.0.113.20"
    for attempt in range(LOGIN_FAILURE_LIMIT):
        record_login_failure(email, address, now=2000 + attempt)

    assert login_is_blocked(email, address, now=2010)
    assert not login_is_blocked(email, address, now=2000 + 15 * 60 + 10)
    _login_failures.clear()


def test_sqlite_engine_enables_foreign_keys_on_every_connection(tmp_path):
    from sqlalchemy import event
    from sqlmodel import create_engine
    from app.database import engine as app_engine, _enable_sqlite_foreign_keys

    assert event.contains(app_engine, "connect", _enable_sqlite_foreign_keys)
    test_engine = create_engine(f"sqlite:///{tmp_path / 'foreign-keys.db'}")
    event.listen(test_engine, "connect", _enable_sqlite_foreign_keys)
    try:
        with test_engine.connect() as connection:
            enabled = connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()
        assert enabled == 1
    finally:
        test_engine.dispose()
