import json
import os
import re
from pathlib import Path

import pytest

from app.config import Settings, settings
from app.i18n import LANGUAGES, TRANSLATIONS
from app.main import app, slugify, templates

ROOT = Path(__file__).resolve().parents[1]
LOCALES = ROOT / "app" / "locales"


def test_custom_site_name_in_title_header_and_social_metadata(client, monkeypatch):
    monkeypatch.setattr(settings, "site_name", "Rio Claro Animal Care")
    monkeypatch.setitem(templates.env.globals, "SITE_NAME", "Rio Claro Animal Care")
    response = client.get("/", cookies={"lang": "en"})
    assert "<title>Home — Rio Claro Animal Care</title>" in response.text or "Rio Claro Animal Care" in response.text
    assert '>Rio Claro Animal Care</a>' in response.text
    assert '<meta property="og:site_name" content="Rio Claro Animal Care">' in response.text


@pytest.mark.parametrize("value", ["", "x" * 61])
def test_site_name_invalid_uses_project_default(monkeypatch, value):
    monkeypatch.setenv("SITE_NAME", value)
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-with-sufficient-length")
    assert Settings().site_name == "FurFund Stories"


def test_unknown_theme_falls_back_to_default(monkeypatch, caplog):
    monkeypatch.setenv("THEME", "not-a-theme")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-with-sufficient-length")
    assert Settings().theme == "default"
    assert "Unknown THEME" in caplog.text


@pytest.mark.parametrize("code", list(LANGUAGES))
def test_about_is_translated_and_has_no_raw_translation_keys(client, code):
    response = client.get("/about", cookies={"lang": code})
    assert response.status_code == 200
    for value in ("footer.origin", "footer.about", "about.title", "about.bridge", "about.money", "about.software"):
        assert value not in response.text


def test_origin_footer_is_present_on_home_login_story_and_404(client):
    assert "Made with the free software" in client.get("/", cookies={"lang": "en"}).text
    assert "Made with the free software" in client.get("/login", cookies={"lang": "en"}).text
    assert "Made with the free software" in client.get("/stories/not-found", headers={"Accept": "text/html"}).text
    registered = client.post("/admin/organizations", data={
        "name": "Abrigo Ajuda Local", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181",
        "email": "ajuda-local@example.org", "password": "senha-segura-123",
    })
    assert registered.status_code == 303
    animal = client.post("/admin/animals", data={"name": "Luna", "species": "Gato"})
    assert animal.status_code == 303
    published = client.post("/admin/stories", data={"animal_id": 1, "title": "A história de Luna", "body": "Luna espera por uma família."})
    assert published.status_code == 303
    story = client.get("/stories/luna")
    assert story.status_code == 200
    assert "Made with the free software" in story.text


def test_slugify_handles_accents_non_latin_and_empty_values():
    assert slugify("Associação Amigos") == "associacao-amigos"
    assert re.fullmatch(r"org-[0-9a-f]{6}", slugify("مرحبا"))
    assert re.fullmatch(r"org-[0-9a-f]{6}", slugify("动物"))
    assert re.fullmatch(r"org-[0-9a-f]{6}", slugify(""))


def test_template_translation_keys_exist_in_every_locale():
    templates_text = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "app" / "templates").glob("*.html"))
    keys = set(re.findall(r"\bt\(\s*['\"]([a-z][a-z0-9_.]+)['\"]\s*(?:,|\))", templates_text))
    for code in LANGUAGES:
        data = json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8"))
        assert keys <= set(data), (code, sorted(keys - set(data)))


def test_project_name_is_only_in_attribution_and_about_exceptions():
    for path in (ROOT / "app" / "templates").glob("*.html"):
        text = path.read_text(encoding="utf-8")
        if path.name == "base.html":
            text = text.replace("<!-- FurFund Stories is free software under the MIT License: https://github.com/vladimirsejas/furfund-stories -->", "")
            text = text.replace('<meta name="generator" content="FurFund Stories">', "")
            text = re.sub(r'href="https://github.com/vladimirsejas/[^"]+"', "", text)
            text = re.sub(r'<span>.*?FurFund Stories.*?</span>', "", text)
        elif path.name == "about.html":
            continue
        assert "furfund" not in text.lower(), path.name
    for path in LOCALES.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        for key, value in data.items():
            if key == "about.software":
                continue
            assert "furfund" not in value.lower(), (path.name, key)


def _contrast(foreground, background):
    def channel(value):
        value = value / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    def luminance(color):
        rgb = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
        r, g, b = [channel(v) for v in rgb]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    a, b = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def test_all_theme_color_pairs_meet_wcag_aa():
    css = (ROOT / "app" / "static" / "css" / "style.css").read_text(encoding="utf-8")
    default = dict(re.findall(r"--([a-z-]+):(#(?:[0-9A-Fa-f]{6}))", css.split("}", 1)[0]))
    themes = {"default": default}
    for name, color in re.findall(r'data-theme="([^"]+)"\]\s*\{--identity:(#[0-9A-Fa-f]{6})\}', css):
        themes[name] = {**default, "identity": color}
    assert set(themes) == {"default", "ocean", "plum", "petroleum", "indigo"}
    for name, palette in themes.items():
        pairs = [
            (palette["text"], palette["bg"]), (palette["text"], palette["surface"]),
            (palette["muted"], palette["bg"]), (palette["muted"], palette["surface"]),
            (palette["identity"], palette["bg"]), (palette["identity"], palette["surface"]),
            (palette["action-text"], palette["action"]), ("#FFFFFF", palette["identity"]),
            (palette["identity"], palette["bg"]), (palette["identity"], palette["surface"]),
        ]
        assert min(_contrast(fg, bg) for fg, bg in pairs) >= 4.5, name
