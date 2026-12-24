"""Public page of an organization, and the optional suggestions link."""
import html
import re
from pathlib import Path

import pytest
from sqlmodel import select

import app.main as main
from app.config import Settings
from app.database import get_session
from app.i18n import TRANSLATIONS
from app.main import app
from app.models import Animal, Organization, Story
from app.security import make_session_token

ROOT = Path(__file__).resolve().parents[1]
LANGS = ["en", "pt", "es", "fr", "de"]


def db():
    return next(app.dependency_overrides[get_session]())


def make_org(slug="happy-paws", status="approved", stories=1, **fields) -> int:
    values = dict(name="Happy Paws", city="Nairobi", country="Kenya", email=f"{slug}@login.example",
                  password_hash="h", description="We foster street animals.",
                  payment_info="IBAN-SECRET-123", bank_display_name="Secret Bank Name",
                  contact_address="Hidden Street 9", contact_address_public=False)
    values.update(fields)
    with db() as session:
        organization = Organization(slug=slug, status=status, **values)
        session.add(organization)
        session.commit()
        session.refresh(organization)
        for index in range(stories):
            animal = Animal(organization_id=organization.id, name=f"Pet{index:02d}", species="dog",
                            slug=f"{slug}-pet{index}", photo_path=f"/uploads/{slug}{index}.jpg")
            session.add(animal)
            session.commit()
            session.refresh(animal)
            session.add(Story(animal_id=animal.id, organization_id=organization.id, slug=f"{slug}-story{index}",
                              title=f"Title {index}", body="Body", published=True))
        session.commit()
        return organization.id


def names(page: str) -> list[str]:
    return re.findall(r"<h3>(Pet\d+)</h3>", page)


def test_approved_organization_lists_its_stories_newest_first(client):
    make_org(stories=3)
    make_org(slug="other", stories=1, name="Other")
    response = client.get("/organizations/happy-paws")
    assert response.status_code == 200
    assert names(response.text) == ["Pet02", "Pet01", "Pet00"]
    assert "other-story0" not in response.text
    assert "Nairobi, Kenya" in response.text and "We foster street animals." in response.text


def test_unpublished_stories_are_left_out_and_long_lists_are_paged(client):
    make_org(stories=14)
    with db() as session:
        story = session.exec(select(Story).where(Story.slug == "happy-paws-story13")).one()
        story.published = False
        session.add(story)
        session.commit()
    first, second = client.get("/organizations/happy-paws").text, client.get("/organizations/happy-paws?page=2").text
    assert len(names(first)) == 12 and "Pet13" not in names(first) and names(second) == ["Pet00"]
    assert 'href="?page=2"' in first


@pytest.mark.parametrize("status", ["pending", "rejected", "suspended"])
def test_organization_that_is_not_public_is_404(client, status):
    make_org(status=status)
    assert client.get("/organizations/happy-paws").status_code == 404


def test_unknown_address_is_404(client):
    for slug in ("nobody", "a" * 300, "%27%20OR%201=1"):
        assert client.get(f"/organizations/{slug}").status_code == 404


def test_private_data_never_appears(client):
    make_org()
    page = client.get("/organizations/happy-paws").text
    for secret in ("happy-paws@login.example", "Hidden Street 9", "IBAN-SECRET-123", "Secret Bank Name", "estimate"):
        assert secret not in page


def test_html_in_name_and_description_is_escaped(client):
    evil = '"><script>alert(1)</script>'
    make_org(name=evil, description=evil)
    page = client.get("/organizations/happy-paws").text
    assert "<script>alert(1)" not in page and "&lt;script&gt;" in page
    assert '<h1 dir="auto">' in page and '<p dir="auto">' in page


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("kind", ["registered", "independent"])
def test_page_in_five_languages_without_raw_keys(client, lang, kind):
    make_org(stories=0, registration_kind=kind, reference_url="https://example.org/ref", reference_note="note")
    client.cookies.set("lang", lang)
    raw = client.get("/organizations/happy-paws").text
    page = html.unescape(raw)
    words = TRANSLATIONS[lang]
    for key in ("organization.animals", "organization.empty", "organization.share"):
        assert words[key] in page
    assert words["kind.badge" if kind == "independent" else "kind.registered"] in page
    assert words["notice.title"] in page
    visible = re.sub(r"<script.*?</script>|<[^>]+>", " ", page, flags=re.S)
    assert not re.findall(r"\b(?:organization|story|kind|notice|footer|home|contact|proof)\.[a-z_]+\b", visible)


def test_metadata_and_shareable_link_follow_site_url(client, monkeypatch):
    make_org(stories=2)
    monkeypatch.setattr(main.settings, "site_url", "https://paws.example")
    page = client.get("/organizations/happy-paws?page=1").text
    assert "<title>Happy Paws — " in page
    assert '<meta property="og:description" content="We foster street animals.">' in page
    assert 'og:image" content="https://paws.example/uploads/happy-paws1.jpg"' in page
    assert 'href="https://paws.example/organizations/happy-paws"' in page
    assert '"url": "https://paws.example/organizations/happy-paws"' in page and "/static/js/share.js" in page


def test_story_page_links_to_the_organization_and_keeps_its_details(client):
    make_org(contact_website="https://example.org/site")
    page = client.get("/stories/happy-paws-story0").text
    assert 'href="/organizations/happy-paws"' in page
    assert "We foster street animals." in page and "https://example.org/site" in page
    assert "IBAN-SECRET-123" in page  # payment details stay on the story page, beside the warnings


@pytest.mark.parametrize("status,public", [("approved", True), ("pending", False)])
def test_panel_shows_the_link(client, status, public):
    organization_id = make_org(status=status)
    client.cookies.set("furfund_session", make_session_token(organization_id))
    client.cookies.set("lang", "pt")
    page = client.get("/admin").text
    assert "Esta é a página que você pode enviar para as pessoas" in page
    assert "/organizations/happy-paws" in page
    assert ('id="share-button"' in page) is public


@pytest.mark.parametrize("lang", LANGS)
def test_suggestions_link_only_when_an_address_is_configured(client, monkeypatch, lang):
    client.cookies.set("lang", lang)
    assert "mailto:" not in client.get("/about").text
    monkeypatch.setitem(main.templates.env.globals, "CONTACT_EMAIL", "suggestions@example.invalid")
    for path in ("/", "/about", "/register", "/login", "/nothing-here"):
        page = html.unescape(client.get(path, headers={"accept": "text/html"}).text)
        assert f'href="mailto:suggestions@example.invalid">{TRANSLATIONS[lang]["footer.suggestions"]}</a>' in page


def test_suggestions_address_is_escaped_and_read_from_the_environment(client, monkeypatch):
    monkeypatch.setitem(main.templates.env.globals, "CONTACT_EMAIL", '"><script>x</script>@example.invalid')
    assert "<script>x</script>" not in client.get("/about").text
    monkeypatch.setenv("CONTACT_EMAIL", " suggestions@example.invalid ")
    assert Settings().contact_email == "suggestions@example.invalid"
    monkeypatch.delenv("CONTACT_EMAIL")
    assert Settings().contact_email == ""


def test_repository_files_carry_no_contact_address():
    assert re.search(r"- key: CONTACT_EMAIL\s+sync: false", (ROOT / "render.yaml").read_text(encoding="utf-8"))
    assert re.search(r"^CONTACT_EMAIL=\s*$", (ROOT / ".env.example").read_text(encoding="utf-8"), re.M)
