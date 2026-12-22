"""Fixed-text translations (UI labels, messages) for the five supported languages.

Story content written by organizations is never translated here.
"""
import json
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlsplit
from app.config import settings

LOCALES_DIR = Path(__file__).resolve().parent / "locales"
DEFAULT_LANG = "en"
PROJECT_NAME = "FurFund Stories"
# Keys that every language must provide; the application refuses to start otherwise.
REQUIRED_NOTICE_KEYS = ("notice.open_source", "story.donor_warning", "notice.step1", "notice.step1_no_number", "notice.step2", "notice.step3", "notice.irreversible", "notice.independent")
LANG_COOKIE = "lang"
LANG_COOKIE_MAX_AGE = 365 * 24 * 3600
# Language names are always written in their own language.
LANGUAGES = {"en": "English", "pt": "Português", "es": "Español", "fr": "Français", "de": "Deutsch"}

TRANSLATIONS = {
    code: json.loads((LOCALES_DIR / f"{code}.json").read_text(encoding="utf-8")) for code in LANGUAGES
}

_current_lang: ContextVar[str] = ContextVar("current_lang", default=DEFAULT_LANG)


def validate_required_notices() -> None:
    """Refuse to start when a mandatory notice is missing or blank in any language."""
    missing = [
        f"{code}:{key}" for code in LANGUAGES for key in REQUIRED_NOTICE_KEYS
        if not str(TRANSLATIONS.get(code, {}).get(key, "")).strip()
    ]
    if missing:
        raise RuntimeError("Mandatory notice text is missing: " + ", ".join(missing))


def parse_accept_language(header: str) -> str | None:
    """Return the best supported language from an Accept-Language header, or None."""
    candidates = []
    for position, part in enumerate(header.split(",")):
        pieces = part.strip().split(";")
        tag = pieces[0].strip().lower()
        if not tag or tag == "*":
            continue
        quality = 1.0
        for param in pieces[1:]:
            name, _, value = param.strip().partition("=")
            if name.strip().lower() == "q":
                try:
                    quality = float(value)
                except ValueError:
                    quality = 0.0
        primary = tag.split("-")[0]
        if quality > 0 and primary in LANGUAGES:
            candidates.append((-quality, position, primary))
    return min(candidates)[2] if candidates else None


def choose_language(cookie_value: str | None, accept_language: str | None) -> str:
    if cookie_value in LANGUAGES:
        return cookie_value
    if accept_language:
        found = parse_accept_language(accept_language)
        if found:
            return found
    return DEFAULT_LANG


def set_language(code: str):
    return _current_lang.set(code)


def reset_language(token) -> None:
    _current_lang.reset(token)


def current_language() -> str:
    return _current_lang.get()


def t(key: str, **values) -> str:
    """Translate a key into the current language, falling back to English, then to the key."""
    text = TRANSLATIONS[current_language()].get(key)
    if text is None:
        text = TRANSLATIONS[DEFAULT_LANG].get(key, key)
    text = text.replace("{site_name}", settings.site_name).replace("{project_name}", PROJECT_NAME)
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def tp(key: str, count: int, **values) -> str:
    """Pluralised text: looks up `<key>.one` or `<key>.other` using the rule of the current language."""
    lang = current_language()
    singular = count < 2 if lang in ("pt", "fr") else count == 1
    return t(f"{key}.{'one' if singular else 'other'}", **{"n": count, **values})


def safe_next_path(value: str | None) -> str:
    """Accept only internal absolute paths; anything else becomes '/'."""
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return "/"
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        return "/"
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        return "/"
    return value


class LanguageMiddleware:
    """Pure ASGI middleware: picks the language once per request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        accept = cookie_header = None
        for name, value in scope.get("headers", []):
            if name == b"accept-language":
                accept = value.decode("latin-1")
            elif name == b"cookie":
                cookie_header = value.decode("latin-1")
        cookie_lang = None
        if cookie_header:
            for item in cookie_header.split(";"):
                key, _, val = item.strip().partition("=")
                if key == LANG_COOKIE:
                    cookie_lang = val
        token = set_language(choose_language(cookie_lang, accept))
        try:
            await self.app(scope, receive, send)
        finally:
            reset_language(token)
