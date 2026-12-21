import sqlite3
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlmodel import select

from app.config import settings
from app.database import get_session
from app.main import app
from app.models import AuditEvent, Organization, Sponsorship, SponsorshipRating
from app.security import hash_password, make_session_token
from tests.test_sponsorship import _login_org, _offer, _story

ROOT = Path(__file__).resolve().parents[1]


def _db():
    return next(app.dependency_overrides[get_session]())


def _rated(client, comment="Great"):
    org_id, _, slug = _story(client)
    token = _offer(client, slug).rsplit("/", 1)[-1]
    session = _db()
    try:
        item = session.exec(select(Sponsorship)).first()
        item.status = "confirmed"
        session.add(item)
        session.commit()
        sponsorship_id = item.id
    finally:
        session.close()
    assert client.post(f"/sponsorships/manage/{token}/rating", data={"stars": "4", "comment": comment, "is_public": "true"}).status_code == 303
    session = _db()
    try:
        rating_id = session.exec(select(SponsorshipRating)).first().id
    finally:
        session.close()
    return org_id, slug, token, sponsorship_id, rating_id


def test_help_types_are_vaccination_food_castration_only(client):
    org_id, _, slug = _story(client)
    page = client.get(f"/stories/{slug}", cookies={"lang": "en"}).text
    for kind in ("vaccination", "food", "castration"):
        assert f'value="{kind}"' in page
    for old in ("supplies", "care", "transport", "volunteer", 'value="other"'):
        assert old not in page.split('name="help_type"')[1].split("</select>")[0]
    for kind in ("vaccination", "food", "castration"):
        assert client.post(f"/stories/{slug}/sponsorships", data={"public_name": "Sam", "help_type": kind}).status_code == 200
    for old in ("supplies", "care", "transport", "volunteer", "other", "hosting"):
        assert client.post(f"/stories/{slug}/sponsorships", data={"public_name": "Sam", "help_type": old}).status_code == 400


def test_database_refuses_delete_and_star_changes_with_raw_sql(client):
    _rated(client)
    session = _db()
    try:
        from sqlalchemy import text
        from sqlalchemy.exc import DatabaseError
        for statement in ("DELETE FROM sponsorship_rating", "UPDATE sponsorship_rating SET stars = 5",
                          "UPDATE sponsorship_rating SET sponsorship_id = sponsorship_id + 1"):
            with pytest.raises(DatabaseError):
                session.execute(text(statement))
            session.rollback()
        assert session.exec(select(SponsorshipRating)).first().stars == 4
        # Allowed: comment, withdrawn_at and visibility.
        session.execute(text("UPDATE sponsorship_rating SET comment = '', comment_visibility = 'hidden_by_operator'"))
        session.commit()
    finally:
        session.close()


def test_migration_installs_the_same_triggers():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "m.db"
        cfg = Config(str(ROOT / "alembic.ini"))
        cfg.set_main_option("script_location", str(ROOT / "migrations"))
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{path.as_posix()}")
        old = settings.database_url
        settings.database_url = f"sqlite:///{path.as_posix()}"
        try:
            command.upgrade(cfg, "head")
        finally:
            settings.database_url = old
        conn = sqlite3.connect(path)
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        columns = {r[1] for r in conn.execute("PRAGMA table_info(sponsorship_rating)")}
        conn.close()
    assert {"sponsorship_rating_no_delete", "sponsorship_rating_no_star_change"} <= names
    assert "comment_visibility" in columns


def test_only_the_author_can_withdraw_a_rating_and_it_stops_counting(client):
    org_id, slug, token, _, rating_id = _rated(client)
    assert "Average 4.0/5" in client.get(f"/stories/{slug}", cookies={"lang": "en"}).text
    # No route lets an entity or operator withdraw/delete a rating.
    paths = {(r.path, m) for r in app.routes for m in getattr(r, "methods", set())}
    assert not [p for p, m in paths if "rating" in p and m in {"DELETE", "PUT", "PATCH"}]
    assert client.post("/sponsorships/manage/not-the-token/withdraw-rating").status_code == 404
    assert client.post(f"/sponsorships/manage/{token}/withdraw-rating").status_code == 303
    session = _db()
    try:
        rating = session.get(SponsorshipRating, rating_id)
        assert rating.withdrawn_at is not None and rating.comment == "" and rating.stars == 4
        assert session.exec(select(Sponsorship)).first().withdrawn_at is None  # support stays
    finally:
        session.close()
    page = client.get(f"/stories/{slug}", cookies={"lang": "en"}).text
    assert "Average" not in page
    assert client.post(f"/sponsorships/manage/{token}/withdraw-rating").status_code == 404  # definitive
    assert client.post(f"/sponsorships/manage/{token}/rating", data={"stars": "1"}).status_code == 409


@pytest.mark.parametrize("who", ["entity", "operator"])
def test_comment_can_be_hidden_but_stars_keep_counting(client, who):
    org_id, slug, token, sponsorship_id, rating_id = _rated(client, comment="Secret opinion")
    assert "Secret opinion" in client.get(f"/stories/{slug}").text
    if who == "entity":
        _login_org(client, org_id)
        assert client.post(f"/admin/ratings/{rating_id}/hide-comment").status_code == 303
        expected, state = "Comment hidden by the organization", "hidden_by_entity"
    else:
        session = _db()
        op = Organization(slug="op", name="Op", city="c", country="c", email="op@example.org",
                          password_hash=hash_password("long-test-password-123"), status="approved")
        session.add(op)
        session.commit()
        session.refresh(op)
        session.close()
        settings.operator_emails = {"op@example.org"}
        client.cookies.set("furfund_session", make_session_token(op.id))
        assert client.post(f"/operator/ratings/{rating_id}/hide-comment", data={"reason": ""}).status_code in (400, 422)
        assert client.post(f"/operator/ratings/{rating_id}/hide-comment", data={"reason": "abusive language"}).status_code == 303
        expected, state = "Comment hidden by the operator", "hidden_by_operator"
    page = client.get(f"/stories/{slug}", cookies={"lang": "en"}).text
    assert "Secret opinion" not in page and expected in page
    assert "4/5" in page and "Average 4.0/5 from 1" in page
    session = _db()
    try:
        rating = session.get(SponsorshipRating, rating_id)
        assert rating.stars == 4 and rating.comment_visibility == state
        events = session.exec(select(AuditEvent).where(AuditEvent.action == f"rating_comment_{state}")).all()
        assert len(events) == 1
        if who == "operator":
            assert "abusive language" in events[0].detail
    finally:
        session.close()


def test_another_organization_cannot_hide_a_comment(client):
    _, _, _, _, rating_id = _rated(client)
    other_id, _, _ = _story(client, email="other-owner@example.org")
    _login_org(client, other_id)
    assert client.post(f"/admin/ratings/{rating_id}/hide-comment").status_code == 404
    client.cookies.clear()
    assert client.post(f"/operator/ratings/{rating_id}/hide-comment", data={"reason": "xxx"}).status_code in (401, 403, 303)
    session = _db()
    try:
        assert session.get(SponsorshipRating, rating_id).comment_visibility == "visible"
    finally:
        session.close()
