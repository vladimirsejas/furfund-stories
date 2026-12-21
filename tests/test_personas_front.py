import json
import re
from pathlib import Path

import pytest

from app import main
from app.config import settings
from app.i18n import LANGUAGES, TRANSLATIONS
from tests.test_donor_protection import make_public_story

ROOT = Path(__file__).resolve().parents[1]


def test_hsts_only_when_cookie_secure_and_without_subdomains_or_preload(client, monkeypatch):
    monkeypatch.setattr(settings, "cookie_secure", False)
    assert "strict-transport-security" not in client.get("/").headers
    monkeypatch.setattr(settings, "cookie_secure", True)
    value = client.get("/").headers["strict-transport-security"]
    assert value == "max-age=31536000" and "includeSubDomains" not in value and "preload" not in value


def test_og_image_on_home_only_with_logo_and_site_url_is_used(client, monkeypatch, tmp_path):
    no_brand = {"logo": None, "icon": None, "illustration": None, "favicon": None, "illustration_size": None}
    monkeypatch.setattr(main, "brand_assets", lambda: no_brand)
    assert "og:image" not in client.get("/").text
    monkeypatch.setattr(main, "brand_assets", lambda: {"logo": "/static/brand/logo.png", "icon": None, "illustration": None, "favicon": None})
    assert 'property="og:image" content="http://testserver/static/brand/logo.png"' in client.get("/").text
    monkeypatch.setattr(settings, "site_url", "https://demo.example.org")
    assert 'content="https://demo.example.org/static/brand/logo.png"' in client.get("/").text


def test_language_bar_is_one_line_with_codes_and_full_names_in_labels(client):
    page = client.get("/", cookies={"lang": "fr"}).text
    bar = re.search(r'<nav class="lang-bar".*?</nav>', page, re.S).group(0)
    for code, name in LANGUAGES.items():
        assert f'aria-label="{name}" title="{name}"' in bar and f">{code.upper()}</a>" in bar
    assert 'class="active" aria-current="true">FR<' in bar
    css = (ROOT / "app/static/css/style.css").read_text(encoding="utf-8")
    assert "lang-bar{flex-wrap:nowrap" in css


def test_hero_has_see_animals_button_with_anchor_in_all_languages(client):
    for code in LANGUAGES:
        page = client.get("/", cookies={"lang": code}).text
        assert 'href="#stories"' in page and 'id="stories"' in page
        assert TRANSLATIONS[code]["home.see_animals"] in page


def test_bank_name_label_hidden_when_empty(client):
    from app.database import get_session
    from app.models import Organization
    make_public_story(client)
    prompt = TRANSLATIONS["en"]["story.bank_name_prompt"]
    session = next(main.app.dependency_overrides[get_session]())
    org = session.exec(__import__("sqlmodel").select(Organization)).first()
    org.bank_display_name = ""
    session.add(org)
    session.commit()
    assert prompt not in client.get("/stories/safe-story", cookies={"lang": "en"}).text
    org.bank_display_name = "Safe Shelter Ltd"
    session.add(org)
    session.commit()
    session.close()
    page = client.get("/stories/safe-story", cookies={"lang": "en"}).text
    assert prompt in page and "Safe Shelter Ltd" in page


def test_controls_have_44px_minimum_height_and_warning_icon_has_contrast():
    css = (ROOT / "app/static/css/style.css").read_text(encoding="utf-8")
    assert re.search(r"\.button,button,input:not\(\[type=checkbox\]\):not\(\[type=radio\]\),select,textarea\{min-height:44px\}", css)
    assert ".warning-icon{font-size:1.5rem;line-height:1;color:#A94F16}" in css


@pytest.mark.parametrize("code", sorted(LANGUAGES))
def test_donor_notice_has_intro_three_numbered_steps_and_irreversible_sentence(client, code):
    make_public_story(client)
    page = client.get("/stories/safe-story", cookies={"lang": code}).text
    notice = re.search(r'<aside class="permanent-notice".*?</aside>', page, re.S).group(0)
    assert notice.count("<li>") == 3 and "<ol" in notice
    for key in ("notice.step1", "notice.step2", "notice.step3", "notice.irreversible", "notice.open_source"):
        assert TRANSLATIONS[code][key].replace("{project_name}", "FurFund Stories") in notice.replace("&#39;", "'")
    assert "{" not in re.sub(r"<[^>]+>", "", notice)


def test_startup_check_covers_new_notice_keys(monkeypatch):
    from app import i18n
    for key in ("notice.step1", "notice.step2", "notice.step3", "notice.irreversible"):
        assert key in i18n.REQUIRED_NOTICE_KEYS
        monkeypatch.setitem(i18n.TRANSLATIONS, "de", dict(TRANSLATIONS["de"], **{key: ""}))
        with pytest.raises(RuntimeError):
            i18n.validate_required_notices()
        monkeypatch.setitem(i18n.TRANSLATIONS, "de", TRANSLATIONS["de"])


def test_country_names_are_in_local_language():
    rules = {r["code"]: r["name"] for r in json.loads((ROOT / "app/data/country_rules.json").read_text(encoding="utf-8"))}
    assert rules["BR"] == "Brasil" and rules["DE"] == "Deutschland" and rules["FR"] == "France"
    assert rules["US"] == "United States" and rules["MX"] == "México" and rules["PT"] == "Portugal" and rules["CA"] == "Canada"
