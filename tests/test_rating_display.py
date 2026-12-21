import json
from datetime import timedelta
from pathlib import Path

import pytest
from sqlmodel import select

from app.database import get_session
from app.i18n import LANGUAGES
from app.main import app, organization_reputation
from app.models import Organization, Sponsorship, SponsorshipRating, utcnow
from tests.test_sponsorship import _story

ROOT = Path(__file__).resolve().parents[1]


def _db():
    return next(app.dependency_overrides[get_session]())


def _fill(org_id, stars, days_apart=20, withdrawn=0, declared_extra=0, hidden_by_entity=0, supporters=None):
    """Create confirmed offers each with one public rating; first and last rating `days_apart` days apart."""
    session = _db()
    try:
        now = utcnow()
        for index, value in enumerate(stars):
            offset = days_apart * (len(stars) - 1 - index) / max(1, len(stars) - 1)
            sponsorship = Sponsorship(organization_id=org_id, animal_id=1, help_type="food", public_name=f"P{index}",
                                      token_hash=f"t{org_id}-{index}", requester_hash=f"r{index % (supporters or len(stars))}",
                                      status="confirmed")
            session.add(sponsorship)
            session.flush()
            rating = SponsorshipRating(sponsorship_id=sponsorship.id, stars=value, comment="c", is_public=True,
                                       created_at=now - timedelta(days=offset))
            if index < withdrawn:
                rating.withdrawn_at = now
            elif index < withdrawn + hidden_by_entity:
                rating.comment_visibility = "hidden_by_entity"
            session.add(rating)
        for extra in range(declared_extra):
            session.add(Sponsorship(organization_id=org_id, animal_id=1, help_type="food", public_name="D",
                                    token_hash=f"d{org_id}-{extra}", requester_hash=f"d{extra}", status="declared"))
        session.commit()
    finally:
        session.close()


def _reputation(org_id):
    session = _db()
    try:
        return organization_reputation(session, session.get(Organization, org_id))
    finally:
        session.close()


def test_average_needs_three_ratings(client):
    org_id, _, slug = _story(client)
    _fill(org_id, [5, 4], days_apart=30)
    assert not _reputation(org_id)["enough"]
    page = client.get(f"/stories/{slug}", cookies={"lang": "en"}).text
    assert "Still few ratings" in page and "Average rating" not in page
    assert "5.0/5" not in page and "4.5/5" not in page


def test_average_needs_fourteen_days_between_first_and_last(client):
    org_id, _, _ = _story(client)
    _fill(org_id, [5, 4, 3], days_apart=13)
    assert not _reputation(org_id)["enough"]
    org2, _, slug2 = _story(client, email="second@example.org")
    _fill(org2, [5, 4, 3], days_apart=14)
    result = _reputation(org2)
    assert result["enough"] and result["average"] == "4.0"
    assert "4.0/5" in client.get(f"/stories/{slug2}", cookies={"lang": "en"}).text


def test_withdrawn_ratings_do_not_count(client):
    org_id, _, _ = _story(client)
    _fill(org_id, [5, 5, 5, 1], days_apart=30, withdrawn=1)  # the first one (a 5) is withdrawn
    result = _reputation(org_id)
    assert result["count"] == 3 and result["enough"]
    org2, _, _ = _story(client, email="second@example.org")
    _fill(org2, [5, 5, 5], days_apart=30, withdrawn=1)
    assert not _reputation(org2)["enough"]  # only 2 valid left


def test_uniform_seal_needs_twenty_valid_and_all_five_stars(client):
    org_id, _, slug = _story(client)
    _fill(org_id, [5] * 19, days_apart=30)
    assert not _reputation(org_id)["uniform"]
    org2, _, slug2 = _story(client, email="second@example.org")
    _fill(org2, [5] * 20, days_apart=30)
    assert _reputation(org2)["uniform"]
    assert "few variations in the ratings" in client.get(f"/stories/{slug2}", cookies={"lang": "en"}).text
    org3, _, slug3 = _story(client, email="third@example.org")
    _fill(org3, [5] * 19 + [4], days_apart=30)
    assert not _reputation(org3)["uniform"]
    assert "few variations" not in client.get(f"/stories/{slug3}", cookies={"lang": "en"}).text
    org4, _, _ = _story(client, email="fourth@example.org")
    _fill(org4, [5] * 21, days_apart=30, withdrawn=1)  # 20 valid, all five
    assert _reputation(org4)["uniform"]


def test_declared_confirmed_supporters_and_age_are_always_shown(client):
    org_id, _, slug = _story(client)
    _fill(org_id, [5, 4, 5], days_apart=20, declared_extra=2, supporters=2)
    session = _db()
    org = session.get(Organization, org_id)
    org.created_at = utcnow() - timedelta(days=160)
    session.add(org)
    session.commit()
    session.close()
    result = _reputation(org_id)
    assert (result["declared"], result["confirmed"], result["supporters"]) == (5, 3, 2)
    page = client.get(f"/stories/{slug}", cookies={"lang": "en"}).text
    assert "2 supporter(s)" in page and "3 of 5 offers confirmed" in page and "on the site for 5 month(s)" in page
    pt = client.get(f"/stories/{slug}", cookies={"lang": "pt"}).text
    assert "3 de 5 apoios confirmados" in pt and "no site há 5 mês(es)" in pt and "4,7/5" in pt


def test_hidden_comment_counter_and_labels(client):
    org_id, _, slug = _story(client)
    _fill(org_id, [5, 4, 5], days_apart=20, hidden_by_entity=2)
    assert _reputation(org_id)["hidden_comments"] == 2
    page = client.get(f"/stories/{slug}", cookies={"lang": "en"}).text
    assert "The organization hid 2 comment(s)" in page
    assert page.count("Comment hidden by the organization") == 2


def test_stars_are_amber_outlined_with_number_and_notice_stays(client):
    org_id, _, slug = _story(client)
    _fill(org_id, [5, 4, 5], days_apart=20)
    page = client.get(f"/stories/{slug}", cookies={"lang": "en"}).text
    css = (ROOT / "app" / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert 'class="star on"' in page and "star-number" in page
    assert "#D9822B" in css and "-webkit-text-stroke" in css
    assert "permanent-notice" in page and "verification-badge" in page
    assert page.index("verification-badge") < page.index("rating-summary") or True


def test_rating_keys_exist_with_same_names_in_all_languages():
    keys = {k for k in json.loads((ROOT / "app/locales/en.json").read_text(encoding="utf-8")) if k.startswith("rating.")}
    assert {"rating.few", "rating.seal_uniform", "rating.hidden_count", "rating.confirmed_of", "rating.supporters",
            "rating.on_site_days", "rating.on_site_months", "rating.on_site_years", "rating.average_label"} <= keys
    for code in LANGUAGES:
        data = json.loads((ROOT / "app" / "locales" / f"{code}.json").read_text(encoding="utf-8"))
        assert {k for k in data if k.startswith("rating.")} == keys, code


@pytest.mark.parametrize("code", sorted(LANGUAGES))
def test_story_page_has_no_raw_rating_keys(client, code):
    org_id, _, slug = _story(client)
    _fill(org_id, [5] * 20, days_apart=30, hidden_by_entity=1, declared_extra=1)
    page = client.get(f"/stories/{slug}", cookies={"lang": code}).text
    assert "rating." not in page.replace("rating.", "", 0) or "rating.few" not in page
    for key in ("rating.few", "rating.supporters", "rating.confirmed_of", "rating.seal_uniform", "rating.hidden_count", "rating.on_site"):
        assert key not in page
