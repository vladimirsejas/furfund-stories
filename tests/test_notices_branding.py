import json
import re
from pathlib import Path

import pytest

from app import i18n
from app.i18n import LANGUAGES, TRANSLATIONS, REQUIRED_NOTICE_KEYS, validate_required_notices
from app.main import app, brand_assets
from tests.test_donor_protection import make_public_story

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["/about", "/stories/safe-story", "/register"]


@pytest.mark.parametrize("code", sorted(LANGUAGES))
@pytest.mark.parametrize("path", PAGES)
def test_permanent_notice_is_on_every_page_with_payment_or_donor_data(client, code, path):
    make_public_story(client)
    response = client.get(path, cookies={"lang": code})
    assert response.status_code == 200
    assert "permanent-notice" in response.text
    text = response.text
    assert TRANSLATIONS[code]["notice.title"] in text
    assert "{project_name}" not in text and "notice.open_source" not in text
    assert "FurFund Stories" in text


def test_notice_cannot_be_turned_off_by_settings_or_routes():
    source = (ROOT / "app" / "templates" / "_permanent_notice.html").read_text(encoding="utf-8")
    # The only condition allowed ADDS the extra sentence for independent protectors; nothing hides the notice.
    base = re.sub(r"\{% if organization is defined.*?\{% endif %\}", "", source, flags=re.S)
    assert "{% if" not in base and "{% set" not in base and "{% else" not in base
    assert "notice.open_source" in base and "story.donor_warning" in base and "notice.irreversible" in base
    from app.config import settings
    assert not [name for name in vars(settings) if "notice" in name.lower()]
    assert not [r.path for r in app.routes if "notice" in getattr(r, "path", "").lower()]


def test_app_refuses_to_start_when_a_notice_is_empty_in_any_language(monkeypatch):
    validate_required_notices()
    for key in REQUIRED_NOTICE_KEYS:
        patched = dict(TRANSLATIONS["fr"], **{key: "  "})
        monkeypatch.setitem(i18n.TRANSLATIONS, "fr", patched)
        with pytest.raises(RuntimeError, match="fr"):
            validate_required_notices()
        monkeypatch.setitem(i18n.TRANSLATIONS, "fr", TRANSLATIONS["fr"])


def test_site_works_without_brand_files_and_uses_them_when_present(client, monkeypatch, tmp_path):
    # In this checkout the brand folder may or may not exist: both states must render.
    assert client.get("/").status_code == 200
    assert client.get("/about").status_code == 200
    import app.main as main
    empty = tmp_path / "app" / "static" / "brand"
    monkeypatch.setattr(main, "BASE_DIR", tmp_path)
    assert brand_assets() == {"logo": None, "icon": None, "illustration": None, "favicon": None, "illustration_size": None}
    empty.mkdir(parents=True)
    (empty / "logo-ilustracao.png").write_bytes(b"x")
    (empty / "favicon.png").write_bytes(b"x")
    found = brand_assets()
    assert found["illustration"] == "/static/brand/logo-ilustracao.png" and found["favicon"] == "/static/brand/favicon.png"


def test_about_shows_ai_note_only_with_illustration_and_footer_has_tm(client, monkeypatch, tmp_path):
    import app.main as main
    folder = tmp_path / "app" / "static" / "brand"
    folder.mkdir(parents=True)
    (folder / "logo-ilustracao.png").write_bytes(b"x")
    monkeypatch.setattr(main, "BASE_DIR", tmp_path)
    page = client.get("/about", cookies={"lang": "pt"}).text
    assert "Ilustração criada com ajuda de IA" in page
    assert "FurFund Stories™" in page.replace("&trade;", "™")
    monkeypatch.setattr(main, "BASE_DIR", tmp_path / "nothing")
    assert "Ilustração criada com ajuda de IA" not in client.get("/about", cookies={"lang": "pt"}).text


def test_trademark_file_exists_and_distinguishes_code_from_name():
    text = (ROOT / "TRADEMARK.md").read_text(encoding="utf-8")
    assert "MIT" in text and "powered by FurFund Stories" in text and "™" in text


def test_forbidden_claim_words_do_not_appear_in_any_language_catalog():
    pattern = re.compile(r"verificad|garantid|\boficial|\bverified|\bofficial|vérifié|officiel|verifiziert|offiziell|\bguaranteed", re.I)
    for code in LANGUAGES:
        for key, value in json.loads((ROOT / "app" / "locales" / f"{code}.json").read_text(encoding="utf-8")).items():
            assert not pattern.search(value), (code, key)
