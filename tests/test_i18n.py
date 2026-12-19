import json
import re
from pathlib import Path

import pytest

from app.i18n import LANGUAGES, TRANSLATIONS, choose_language, safe_next_path

LOCALES = Path(__file__).resolve().parent.parent / "app" / "locales"
HEADINGS = {
    "en": "Some stories only need a chance.",
    "pt": "Algumas histórias só precisam de uma chance.",
    "es": "Algunas historias solo necesitan una oportunidad.",
    "fr": "Certaines histoires ont juste besoin d’une chance.",
    "de": "Manche Geschichten brauchen nur eine Chance.",
}
NAMES = ["English", "Português", "Español", "Français", "Deutsch"]
ISSUES = "https://github.com/vladimirsejas/furfund-stories/issues"


def html_lang(text):
    return re.search(r'<html lang="([a-z]+)"', text).group(1)


@pytest.mark.parametrize("code", list(LANGUAGES))
def test_home_opens_in_each_language_via_cookie(client, code):
    response = client.get("/", cookies={"lang": code})
    assert response.status_code == 200
    assert HEADINGS[code] in response.text
    assert html_lang(response.text) == code


@pytest.mark.parametrize("path", ["/", "/login", "/register"])
def test_selector_with_five_names_on_every_page(client, path):
    text = client.get(path).text
    for name in NAMES:
        assert f">{name}</a>" in text
    assert f"/lang/de?next={path}" in text


@pytest.mark.parametrize("header,expected", [
    ("pt-BR,pt;q=0.9,en;q=0.8", "pt"),
    ("es-MX,es;q=0.9", "es"),
    ("fr-CH, fr;q=0.9, en;q=0.8", "fr"),
    ("de", "de"),
    ("ja,de;q=0.5,fr;q=0.7", "fr"),
    ("en-US,en;q=0.9", "en"),
])
def test_accept_language_picks_language(client, header, expected):
    response = client.get("/", headers={"Accept-Language": header})
    assert HEADINGS[expected] in response.text
    assert html_lang(response.text) == expected


@pytest.mark.parametrize("header", ["ja,zh;q=0.9", "*", "xx", "pt;q=0"])
def test_unknown_language_falls_back_to_english(client, header):
    response = client.get("/", headers={"Accept-Language": header})
    assert HEADINGS["en"] in response.text
    assert html_lang(response.text) == "en"


def test_no_header_is_english_and_bad_cookie_is_ignored(client):
    assert html_lang(client.get("/").text) == "en"
    response = client.get("/", cookies={"lang": "klingon"}, headers={"Accept-Language": "es"})
    assert html_lang(response.text) == "es"


def test_cookie_wins_over_accept_language(client):
    response = client.get("/", cookies={"lang": "de"}, headers={"Accept-Language": "pt"})
    assert html_lang(response.text) == "de"


def test_selector_route_sets_cookie_and_returns_to_page(client):
    response = client.get("/lang/fr?next=/login")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    cookie = response.headers["set-cookie"].lower()
    assert "lang=fr" in cookie
    assert "max-age=31536000" in cookie
    assert "samesite=lax" in cookie
    assert HEADINGS["fr"] in client.get("/").text


def test_selector_route_rejects_unknown_language(client):
    response = client.get("/lang/xx?next=/")
    assert response.status_code == 404
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize("target", [
    "https://evil.example/", "//evil.example/", "/\\evil.example", "http://evil.example",
    "javascript:alert(1)", "evil.example", "/%0d%0aX:y", "/a\r\nb",
])
def test_selector_route_never_redirects_outside_site(client, target):
    response = client.get("/lang/es", params={"next": target})
    assert response.status_code == 303
    location = response.headers["location"]
    assert location == "/" or (location.startswith("/") and not location.startswith("//"))
    assert "evil" not in location.split("?")[0]


def test_safe_next_path_keeps_internal_paths():
    assert safe_next_path("/stories/mel?x=1") == "/stories/mel?x=1"
    assert safe_next_path(None) == "/"


def test_translation_notice_everywhere_except_portuguese(client):
    for code in ["en", "es", "fr", "de"]:
        text = client.get("/", cookies={"lang": code}).text
        assert f'href="{ISSUES}"' in text
        assert TRANSLATIONS[code]["footer.improve"] in text
    pt = client.get("/", cookies={"lang": "pt"}).text
    assert ISSUES not in pt
    assert "Ajude a melhorar esta tradução" not in pt


def test_missing_key_falls_back_to_english(client, monkeypatch):
    monkeypatch.setitem(TRANSLATIONS, "de", {k: v for k, v in TRANSLATIONS["de"].items() if k != "home.heading"})
    text = client.get("/", cookies={"lang": "de"}).text
    assert HEADINGS["en"] in text
    assert html_lang(text) == "de"


def test_error_messages_follow_language(client):
    response = client.get("/stories/nao-existe", headers={"Accept-Language": "fr"})
    assert response.status_code == 404
    assert response.json()["detail"] == TRANSLATIONS["fr"]["err.story_not_found"]


def test_locale_files_have_same_keys_as_english():
    english = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
    for code in LANGUAGES:
        data = json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8"))
        assert set(data) == set(english), code
        for key, value in data.items():
            assert value.strip(), (code, key)
            assert set(re.findall(r"{(\w+)}", value)) == set(re.findall(r"{(\w+)}", english[key])), (code, key)
    assert sorted(p.stem for p in LOCALES.glob("*.json")) == sorted(LANGUAGES)


def test_choose_language_order():
    assert choose_language("es", "pt") == "es"
    assert choose_language(None, "pt") == "pt"
    assert choose_language("zz", None) == "en"


def test_accessibility_navigation_and_header_targets(client):
    response = client.get("/", cookies={"lang": "de"})
    assert 'class="skip-link" href="#main-content"' in response.text
    assert 'id="main-content"' in response.text
    assert "Zum Inhalt springen" in response.text
    css = (Path(__file__).resolve().parent.parent / "app" / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert ".site-header .main-nav a" in css and "min-height:44px" in css
    assert ".eyebrow{font-size:13px" in css
    assert "--muted:#59665f" in css
    assert "*{overflow-wrap:anywhere}" in css


def test_registration_link_and_home_tagline_are_honest_in_all_languages(client):
    expected = {
        "en": ("Register my organization", "Stories of animals waiting for help"),
        "pt": ("Cadastrar minha entidade", "Histórias de animais que esperam por ajuda"),
        "es": ("Registrar mi entidad", "Historias de animales que esperan ayuda"),
        "fr": ("Inscrire mon association", "Histoires d’animaux qui attendent de l’aide"),
        "de": ("Meine Organisation anmelden", "Geschichten von Tieren, die Hilfe brauchen"),
    }
    for code, (link_text, tagline) in expected.items():
        response = client.get("/", cookies={"lang": code})
        assert f'<a href="/register">{link_text}</a>' in response.text
        assert tagline in response.text



@pytest.mark.parametrize("code", list(LANGUAGES))
def test_browser_404_uses_friendly_error_page_in_each_language(client, code):
    response = client.get(
        "/stories/nao-existe",
        cookies={"lang": code},
        headers={"Accept": "text/html"},
    )
    assert response.status_code == 404
    assert TRANSLATIONS[code]["error.not_found"] in response.text
    assert TRANSLATIONS[code]["error.home"] in response.text
    assert 'class="site-header"' in response.text
    assert 'class="site-footer"' in response.text
    assert '{"detail"' not in response.text


@pytest.mark.parametrize("code", list(LANGUAGES))
def test_browser_form_validation_uses_friendly_error_page_in_each_language(client, code):
    response = client.post(
        "/login",
        data={},
        cookies={"lang": code},
        headers={"Accept": "text/html"},
    )
    assert response.status_code == 422
    assert TRANSLATIONS[code]["error.generic"] in response.text
    assert TRANSLATIONS[code]["error.home"] in response.text
    assert 'class="site-header"' in response.text
    assert 'class="site-footer"' in response.text
    assert "RequestValidationError" not in response.text


def test_json_errors_keep_their_original_detail_shape(client):
    missing = client.get("/stories/nao-existe", headers={"Accept": "application/json"})
    assert missing.status_code == 404
    assert missing.json() == {"detail": TRANSLATIONS["en"]["err.story_not_found"]}

    invalid = client.post("/login", data={}, headers={"Accept": "application/json"})
    assert invalid.status_code == 422
    assert set(invalid.json()) == {"detail"}
    assert all("loc" in item and "msg" in item and "type" in item for item in invalid.json()["detail"])



def test_local_help_notice_is_translated_in_all_five_languages():
    expected = {
        "pt": "É apenas uma busca. O FurFund Stories não indica nem recomenda nenhum local e não recebe comissão. Combine com a entidade antes de comprar.",
        "en": "This is only a search. FurFund Stories does not list or recommend any location and receives no commission. Please coordinate with the organization before buying.",
        "es": "Esta es solo una búsqueda. FurFund Stories no indica ni recomienda ningún lugar y no recibe comisiones. Coordina con la organización antes de comprar.",
        "fr": "Il s’agit uniquement d’une recherche. FurFund Stories ne référence ni ne recommande aucun lieu et ne reçoit aucune commission. Contactez l’association avant tout achat.",
        "de": "Dies ist nur eine Suche. FurFund Stories führt keine Orte auf, empfiehlt sie nicht und erhält keine Provision. Bitte stimme dich vor einem Kauf mit der Organisation ab.",
    }
    for code, notice in expected.items():
        assert TRANSLATIONS[code]["story.local_help_notice"] == notice
