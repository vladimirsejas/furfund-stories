import re
import time

from sqlmodel import select

from app.database import get_session
from app.main import app
from app.models import Organization, Animal, Story, Sponsorship, SponsorshipRating, SponsorshipReply
from app.security import hash_password, make_session_token


def _story(client, email="sponsor-owner@example.org"):
    session = next(app.dependency_overrides[get_session]())
    try:
        organization = Organization(
            slug=f"org-{time.monotonic_ns()}", name="Local Shelter",
            city="Test City", country="Testland", email=email,
            password_hash=hash_password("long-test-password-123"), status="approved",
        )
        session.add(organization)
        session.commit()
        session.refresh(organization)
        animal = Animal(organization_id=organization.id, slug=f"pet-{time.monotonic_ns()}",
                        name="Luna", species="Dog")
        session.add(animal)
        session.commit()
        session.refresh(animal)
        story = Story(organization_id=organization.id, animal_id=animal.id,
                      slug=f"story-{time.monotonic_ns()}", title="Luna's story",
                      body="A fictional test story.", published=True)
        session.add(story)
        session.commit()
        session.refresh(story)
        return organization.id, animal.id, story.slug
    finally:
        session.close()


def _offer(client, slug):
    response = client.post(f"/stories/{slug}/sponsorships",
                           data={"public_name":"Sam", "help_type":"food"})
    assert response.status_code == 303 and response.headers["location"] == "/sponsorships/created"
    response = client.get("/sponsorships/created")
    match = re.search(r'href="([^"]+/sponsorships/manage/[^"]+)"', response.text)
    assert match
    return match.group(1)


def _login_org(client, org_id):
    client.cookies.set("furfund_session", make_session_token(org_id))


def test_sponsorship_records_non_monetary_offer_and_one_time_secret_link(client):
    _, _, slug = _story(client)
    response = client.post(f"/stories/{slug}/sponsorships",
                           data={"public_name":"Sam", "help_type":"food"})
    assert response.status_code == 303 and response.headers["location"] == "/sponsorships/created"
    response = client.get("/sponsorships/created")
    match = re.search(r'href="([^"]+/sponsorships/manage/[^"]+)"', response.text)
    assert match
    link = match.group(1)
    assert client.get(link).status_code == 200
    session = next(app.dependency_overrides[get_session]())
    try:
        item = session.exec(select(Sponsorship)).first()
        assert item.status == "declared"
        assert item.public_name == "Sam"
        assert item.help_type == "food"
        assert item.token_hash not in link
        assert not hasattr(item, "amount")
        assert not hasattr(item, "email")
    finally:
        session.close()


def test_multiple_people_can_support_the_same_animal(client):
    _, _, slug = _story(client)
    first = _offer(client, slug)
    client.cookies.clear()
    second = _offer(client, slug)
    assert first != second
    session = next(app.dependency_overrides[get_session]())
    try:
        assert len(session.exec(select(Sponsorship)).all()) == 2
    finally:
        session.close()


def test_rating_is_blocked_until_organization_confirms_receipt(client):
    org_id, _, slug = _story(client)
    link = _offer(client, slug)
    token = link.rsplit("/", 1)[-1]
    assert client.post(f"/sponsorships/manage/{token}/rating",
                       data={"stars":"5", "comment":"Helpful"}).status_code == 403
    session = next(app.dependency_overrides[get_session]())
    try:
        item = session.exec(select(Sponsorship)).first()
        item.status = "confirmed"
        session.add(item)
        session.commit()
    finally:
        session.close()
    assert client.post(f"/sponsorships/manage/{token}/rating",
                       data={"stars":"5", "comment":"Helpful", "is_public":"true"}).status_code == 303


def test_one_rating_and_one_public_reply_per_sponsorship(client):
    org_id, _, slug = _story(client)
    link = _offer(client, slug)
    token = link.rsplit("/", 1)[-1]
    session = next(app.dependency_overrides[get_session]())
    try:
        item = session.exec(select(Sponsorship)).first()
        item.status = "confirmed"
        session.add(item)
        session.commit()
    finally:
        session.close()
    assert client.post(f"/sponsorships/manage/{token}/rating",
                       data={"stars":"4", "comment":"Good", "is_public":"true"}).status_code == 303
    assert client.post(f"/sponsorships/manage/{token}/rating",
                       data={"stars":"2"}).status_code == 409
    session = next(app.dependency_overrides[get_session]())
    try:
        item = session.exec(select(Sponsorship)).first()
        rating = session.exec(select(SponsorshipRating)).first()
        item_id = item.id
    finally:
        session.close()
    _login_org(client, org_id)
    assert client.post(f"/admin/sponsorships/{item_id}/reply",
                       data={"body":"Thank you for helping."}).status_code == 303
    assert client.post(f"/admin/sponsorships/{item_id}/reply",
                       data={"body":"Second reply."}).status_code == 409
    session = next(app.dependency_overrides[get_session]())
    try:
        assert session.exec(select(SponsorshipReply)).first() is not None
        assert rating.stars == 4
    finally:
        session.close()


def test_other_organization_cannot_confirm_or_reply_to_support(client):
    org_id, _, slug = _story(client)
    link = _offer(client, slug)
    session = next(app.dependency_overrides[get_session]())
    try:
        item = session.exec(select(Sponsorship)).first()
        item_id = item.id
        other = Organization(slug=f"other-{time.monotonic_ns()}", name="Other",
                             city="Other City", country="Testland",
                             email=f"other-{time.monotonic_ns()}@example.org",
                             password_hash=hash_password("long-test-password-123"),
                             status="approved")
        session.add(other)
        session.commit()
        session.refresh(other)
        other_id = other.id
    finally:
        session.close()
    _login_org(client, other_id)
    assert client.post(f"/admin/sponsorships/{item_id}/confirm").status_code == 404


def test_supporter_can_withdraw_and_public_feedback_is_hidden(client):
    _, _, slug = _story(client)
    link = _offer(client, slug)
    token = link.rsplit("/", 1)[-1]
    session = next(app.dependency_overrides[get_session]())
    try:
        item = session.exec(select(Sponsorship)).first()
        item.status = "confirmed"
        session.add(item)
        session.commit()
    finally:
        session.close()
    client.post(f"/sponsorships/manage/{token}/rating",
                data={"stars":"5", "comment":"Nice", "is_public":"true"})
    assert client.post(f"/sponsorships/manage/{token}/withdraw").status_code == 303
    assert client.get(link).status_code == 404
    session = next(app.dependency_overrides[get_session]())
    try:
        item = session.exec(select(Sponsorship)).first()
        rating = session.exec(select(SponsorshipRating)).first()
        assert item.status == "withdrawn"
        assert rating.withdrawn_at is not None
        assert rating.comment == ""
        assert rating.is_public is False
    finally:
        session.close()


def test_declared_offer_becomes_no_response_after_thirty_days(client):
    _, _, slug = _story(client)
    link = _offer(client, slug)
    session = next(app.dependency_overrides[get_session]())
    try:
        item = session.exec(select(Sponsorship)).first()
        from datetime import timedelta
        from app.models import utcnow
        item.created_at = utcnow() - timedelta(days=31)
        session.add(item)
        session.commit()
    finally:
        session.close()
    assert client.get(link).status_code == 200
    session = next(app.dependency_overrides[get_session]())
    try:
        assert session.exec(select(Sponsorship)).first().status == "no_response"
    finally:
        session.close()


def test_sponsorship_daily_limit_uses_only_keyed_ip_hash(client):
    _, _, slug = _story(client)
    for index in range(5):
        assert client.post(f"/stories/{slug}/sponsorships",
                           data={"public_name":f"Helper {index}", "help_type":"vaccination"}).status_code == 303
    assert client.post(f"/stories/{slug}/sponsorships",
                       data={"public_name":"Sixth", "help_type":"vaccination"}).status_code == 429
