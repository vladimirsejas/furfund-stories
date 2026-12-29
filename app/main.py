import hmac
import hashlib
import re
import secrets
import json
import logging
import unicodedata
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, quote_plus, urlsplit
from contextlib import asynccontextmanager
from io import BytesIO
from typing import Annotated

from fastapi import FastAPI, Depends, Form, HTTPException, Request, UploadFile, File
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.config import BASE_DIR, settings
from app.database import engine, get_session, init_db
from app.demo import seed_org_description, seed_story_body, seed_story_title
from app.i18n import (
    LANGUAGES, LANG_COOKIE, validate_required_notices, LANG_COOKIE_MAX_AGE, LanguageMiddleware, current_language, safe_next_path, t, tp,
)
from app.validators import check_registration
from app.ml import estimate
from app.models import Organization, Animal, Story, StoryUpdate, AuditEvent, DonorReport, Sponsorship, SponsorshipRating, SponsorshipReply, OrganizationProof, AdoptionEstimate, StoredFile, utcnow
from app.security import (
    hash_password, verify_password, make_session_token, read_session_token,
    login_is_blocked, record_login_failure, clear_login_failures,
)

CSRF_COOKIE = "furfund_csrf"
OFFER_COOKIE = "furfund_offer"
DUMMY_PASSWORD_HASH = hash_password("not-a-real-password-for-timing-only")
ALLOWED_IMAGE_FORMATS = {"JPEG": ("image/jpeg", ".jpg"), "PNG": ("image/png", ".png"), "WEBP": ("image/webp", ".webp")}


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_required_notices()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)
    init_db()
    if settings.demo_mode or settings.demo_seed:
        from app.demo import retire_public_demo_password
        with Session(engine) as session:
            retire_public_demo_password(session)
    if settings.demo_mode and settings.demo_seed:
        from app.demo import seed_demo, ensure_demo_images
        from app.demo_showcase import seed_showcase
        with Session(engine) as session:
            seed_demo(session, settings.upload_dir)
            seed_showcase(session)
            ensure_demo_images(session, settings.upload_dir)
    if settings.bootstrap_email and settings.bootstrap_password:
        with Session(engine) as session:
            existing = session.exec(select(Organization).where(Organization.email == settings.bootstrap_email)).first()
            if not existing:
                session.add(Organization(
                    slug="organizacao-demo", name="Demo organization",
                    description="Organização demonstrativa para testar a publicação.",
                    city="Demo city", country="Demo country", email=settings.bootstrap_email,
                    password_hash=hash_password(settings.bootstrap_password),
                ))
                session.commit()
    yield


from app import logging_filters


async def reject_nul_characters(request: Request) -> None:
    """No text field may carry \x00: PostgreSQL cannot store it, and nobody types it."""
    values = [request.url.path, *(item for pair in request.query_params.multi_items() for item in pair)]
    content_type = request.headers.get("content-type", "").lower()
    if request.method == "POST" and content_type.startswith(("application/x-www-form-urlencoded", "multipart/form-data")):
        values += [value for _, value in (await request.form()).multi_items() if isinstance(value, str)]
    if any("\x00" in value for value in values):
        raise HTTPException(status_code=400, detail=t("err.invalid_characters"))


logging_filters.install()
app = FastAPI(title=settings.site_name, version="0.1.0", lifespan=lifespan,
              dependencies=[Depends(reject_nul_characters)])
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
app.add_middleware(LanguageMiddleware)


class SecurityHeadersMiddleware:
    """Adds conservative response headers to every HTTP response (pages, static files and uploads)."""

    HEADERS = (
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", b"strict-origin-when-cross-origin"),
        (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
        (b"content-security-policy", b"default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"),
    )

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                present = {name.lower() for name, _ in message.get("headers", [])}
                extra = [h for h in self.HEADERS if h[0] not in present]
                if settings.cookie_secure and b"strict-transport-security" not in present:
                    extra.append((b"strict-transport-security", b"max-age=31536000"))  # no includeSubDomains, no preload
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        await self.app(scope, receive, send_with_headers)


app.add_middleware(SecurityHeadersMiddleware)
templates.env.globals["SITE_NAME"] = settings.site_name
templates.env.globals["SITE_TAGLINE"] = settings.site_tagline
templates.env.globals["THEME"] = settings.theme
templates.env.globals["CONTACT_EMAIL"] = settings.contact_email
def _is_demo_org(organization) -> bool:
    return str(organization.slug).startswith("fictional-demo-")


def story_title(story, organization, animal) -> str:
    """Untouched seeded demo texts follow the visitor's language; anything anyone wrote is shown exactly as written."""
    seeded = _is_demo_org(organization) and story.title == seed_story_title(animal.name)
    return t("demo.story_title", name=animal.name) if seeded else story.title


def story_body(story, organization, animal) -> str:
    seeded = _is_demo_org(organization) and story.body == seed_story_body(animal.name)
    return t("demo.story_body", name=animal.name) if seeded else story.body


def organization_description(organization) -> str:
    seeded = _is_demo_org(organization) and organization.description == seed_org_description(organization.city)
    return t("demo.org_description", city=organization.city) if seeded else organization.description


templates.env.globals["story_title"] = story_title
templates.env.globals["story_body"] = story_body
templates.env.globals["organization_description"] = organization_description
templates.env.globals["t"] = t
templates.env.globals["brand_assets"] = lambda: brand_assets()
templates.env.globals["current_language"] = current_language
templates.env.globals["LANGUAGES"] = LANGUAGES
templates.env.globals["DEMO_MODE"] = settings.demo_mode
class SafeStaticFiles(StaticFiles):
    """A file name the operating system refuses (too long, for instance) is a missing file, not a server error."""

    async def get_response(self, path: str, scope):
        try:
            return await super().get_response(path, scope)
        except (OSError, ValueError):
            raise StarletteHTTPException(status_code=404)


app.mount("/static", SafeStaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")
# The upload directory is created during application lifespan; defer the
# directory check so importing the ASGI app remains safe in clean test/CI runs.
class UploadFiles(SafeStaticFiles):
    """Uploads come from disk; if the disk was erased (free hosts do that), the copy kept in the database is used."""

    async def get_response(self, path: str, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as error:
            if error.status_code != 404 or not re.fullmatch(r"[0-9a-f]{32}(_thumb)?\.jpg", path):
                raise
        provider = app.dependency_overrides.get(get_session, get_session)
        sessions = provider()
        db = next(sessions)
        try:
            stored = db.get(StoredFile, path)
            if not stored:
                raise StarletteHTTPException(status_code=404)
            content = bytes(stored.content)
        finally:
            sessions.close()
        try:  # put it back on disk as a cache; failing to do so is harmless
            settings.upload_dir.mkdir(parents=True, exist_ok=True)
            (settings.upload_dir / path).write_bytes(content)
        except OSError:
            pass
        return Response(content, media_type="image/jpeg", headers={"cache-control": "public, max-age=3600"})


app.mount("/uploads", UploadFiles(directory=str(settings.upload_dir), check_dir=False), name="uploads")
SessionDep = Annotated[Session, Depends(get_session)]


def world_countries() -> list[dict]:
    """Every ISO 3166-1 country with its name in each interface language (the interface languages never limit the countries)."""
    return json.loads((BASE_DIR / "app" / "data" / "countries.json").read_text(encoding="utf-8"))


def country_options() -> list[dict]:
    lang = current_language()
    items = [{"code": c["code"], "name": c.get(lang) or c["en"]} for c in world_countries()]
    return sorted(items, key=lambda item: item["name"].casefold())


def country_rules() -> list[dict]:
    return json.loads((BASE_DIR / "app" / "data" / "country_rules.json").read_text(encoding="utf-8"))


def record_audit(session: Session, organization: Organization, action: str, actor_email: str = "", detail: str = "") -> None:
    session.add(AuditEvent(organization_id=organization.id, actor_email=actor_email, action=action, detail=detail))


def clean_contact(website: str, address: str, show_address: bool = False) -> tuple[str, str, bool]:
    """Optional contact link (https only, which includes wa.me links) and an optional visit address.

    The address is public only when the organization ticked the box; an empty address is never public.
    """
    website, address = (website or "").strip(), (address or "").strip()
    if website:
        parts = urlsplit(website)
        if parts.scheme != "https" or not parts.netloc or len(website) > 200 or any(c.isspace() for c in website):
            raise HTTPException(status_code=400, detail=t("contact.website_invalid"))
    address = validate_text(address, t("contact.address"), 300, minimum=0)
    return website, address, bool(show_address and address)


def clean_https_link(value: str, error_key: str) -> str:
    """A link of up to 300 characters, https only, without spaces."""
    value = (value or "").strip()
    try:
        parts = urlsplit(value)
        ok = parts.scheme == "https" and bool(parts.netloc) and len(value) <= 300 and not any(c.isspace() for c in value)
    except ValueError:
        ok = False
    if not ok:
        raise HTTPException(status_code=400, detail=t(error_key))
    return value


def require_operator(organization: Organization) -> None:
    if organization.email.lower() not in settings.operator_emails:
        raise HTTPException(status_code=403, detail=t("err.forbidden"))



def brand_assets() -> dict:
    """Optional logo files in app/static/brand/. Any missing file simply means text only."""
    folder = BASE_DIR / "app" / "static" / "brand"

    def first(*names: str) -> str | None:
        return next((f"/static/brand/{name}" for name in names if (folder / name).is_file()), None)

    illustration = first("logo-ilustracao.png")
    size = None
    if illustration:
        try:
            with Image.open(folder / "logo-ilustracao.png") as picture:
                width, height = picture.size
            size = (340, max(1, round(340 * height / width))) if width > 0 else None  # shown at most 340 px wide
        except (OSError, ValueError, UnidentifiedImageError):
            size = None
    return {
        "illustration_size": size,
        "logo": first("logo.svg", "logo.png"),            # an installation's own full logo replaces the name
        "icon": first("logo-icone.png"),                    # small icon shown next to the name
        "illustration": first("logo-ilustracao.png"),       # picture on the About page
        "favicon": first("favicon.ico", "favicon.png"),
    }


MIN_RATINGS_TO_SHOW = 3
MIN_DAYS_BETWEEN_RATINGS = 14
UNIFORM_SEAL_MIN_RATINGS = 20


def _aware(moment):
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def organization_reputation(session: Session, organization: Organization) -> dict:
    """Public numbers about an organization's supporters. The average is shown only with enough history."""
    offers = session.exec(select(Sponsorship).where(
        Sponsorship.organization_id == organization.id, Sponsorship.withdrawn_at.is_(None))).all()
    confirmed = [o for o in offers if o.status == "confirmed"]
    ratings = session.exec(select(SponsorshipRating).join(Sponsorship, Sponsorship.id == SponsorshipRating.sponsorship_id).where(
        Sponsorship.organization_id == organization.id, Sponsorship.status == "confirmed",
        Sponsorship.withdrawn_at.is_(None), SponsorshipRating.is_public.is_(True),
        SponsorshipRating.withdrawn_at.is_(None))).all()  # withdrawn ratings never count
    hidden = session.exec(select(SponsorshipRating).join(Sponsorship, Sponsorship.id == SponsorshipRating.sponsorship_id).where(
        Sponsorship.organization_id == organization.id, SponsorshipRating.withdrawn_at.is_(None),
        SponsorshipRating.comment_visibility == "hidden_by_entity")).all()
    days_on_site = max(0, (utcnow() - _aware(organization.created_at)).days)
    if days_on_site >= 365:
        age_key, age_n = "rating.on_site_years", days_on_site // 365
    elif days_on_site >= 30:
        age_key, age_n = "rating.on_site_months", days_on_site // 30
    else:
        age_key, age_n = "rating.on_site_days", days_on_site
    span_days = (max(_aware(r.created_at) for r in ratings) - min(_aware(r.created_at) for r in ratings)).days if ratings else 0
    enough = len(ratings) >= MIN_RATINGS_TO_SHOW and span_days >= MIN_DAYS_BETWEEN_RATINGS
    average = None
    if enough:
        average = f"{sum(r.stars for r in ratings) / len(ratings):.1f}"
        if current_language() != "en":
            average = average.replace(".", ",")
    return {
        "enough": enough, "average": average, "average_value": float(average.replace(",", ".")) if average else 0,
        "count": len(ratings),
        "supporters": len({o.requester_hash for o in confirmed}),
        "declared": len(offers), "confirmed": len(confirmed),
        "age_key": age_key, "age_n": age_n,
        "uniform": len(ratings) >= UNIFORM_SEAL_MIN_RATINGS and all(r.stars == 5 for r in ratings),
        "hidden_comments": len(hidden),
    }


PROOF_KINDS = ("registry_entry", "tax_status", "local_license", "vet_reference", "press", "partnership", "rescue_history", "other")
MAX_PROOFS = 8
URL_SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly", "rebrand.ly", "cutt.ly",
    "shorturl.at", "t.ly", "rb.gy", "tiny.cc", "lnkd.in", "s.id", "v.gd", "shorte.st", "bl.ink",
}
templates.env.globals["PROOF_KINDS"] = PROOF_KINDS


def clean_proof_url(value: str, error_key: str = "err.proof_url_invalid") -> str:
    value = clean_https_link(value, error_key)
    host = (urlsplit(value).hostname or "").lower()
    if any(host == short or host.endswith("." + short) for short in URL_SHORTENERS):
        raise HTTPException(status_code=400, detail=t(error_key))
    return value


def ordered_proof_kinds(country_rule: dict) -> list[str]:
    """Standard order, with the kinds a country rule highlights moved to the front (data only)."""
    first = [k for k in (country_rule.get("proof_kinds_first") or []) if k in PROOF_KINDS]
    return first + [k for k in PROOF_KINDS if k not in first]


def map_links(organization: Organization) -> list[dict]:
    """External map links, only when the address is public. No embedded map and nothing is sent by this site."""
    if not (organization.contact_address and organization.contact_address_public):
        return []
    query = quote(", ".join(p for p in (organization.contact_address, organization.city, organization.country) if p), safe="")
    return [
        {"key": "map.google", "url": f"https://www.google.com/maps/search/?api=1&query={query}"},
        {"key": "map.osm", "url": f"https://www.openstreetmap.org/search?query={query}"},
    ]


templates.env.globals["map_links"] = map_links


def site_history(session: Session, organization: Organization, reputation: dict) -> dict:
    """Facts the site itself computes; the entity cannot edit them. Zero values are left out."""
    approved = session.exec(select(AuditEvent).where(
        AuditEvent.organization_id == organization.id, AuditEvent.action == "approval").order_by(AuditEvent.created_at)).first()
    since = _aware(approved.created_at if approved else organization.created_at)
    days = max(0, (utcnow() - since).days)
    if days >= 365:
        age = ("history.approved_years", days // 365)
    elif days >= 30:
        age = ("history.approved_months", days // 30)
    else:
        age = ("history.approved_days", days)
    updates = len(session.exec(select(StoryUpdate.id).where(StoryUpdate.organization_id == organization.id)).all())
    facts = []
    if age[1] > 0:
        facts.append(age)
    if updates:
        facts.append(("history.updates", updates))
    if reputation["confirmed"]:
        facts.append(("history.confirmed", reputation["confirmed"]))
    return {"facts": facts, "average": reputation["average"] if reputation["enough"] else None, "count": reputation["count"]}


HELP_TYPES = ("vaccination", "food", "castration")
templates.env.globals["HELP_TYPES"] = HELP_TYPES


def parse_page(raw: str) -> int:
    """Page numbers are positive integers; anything else (abc, 1.5, empty, negative) means page 1."""
    raw = (raw or "").strip()
    if not raw.isascii() or not raw.isdigit():
        return 1
    return max(1, min(int(raw), 100000))


def client_ip(request: Request) -> str:
    """Address used for throttling and report limits.

    TRUSTED_PROXY_HOPS=0 (default): the TCP peer address; X-Forwarded-For is ignored.
    TRUSTED_PROXY_HOPS=N: the entry N places from the RIGHT of X-Forwarded-For, i.e. the one
    appended by our own N-th proxy. Entries further left can be forged by the client and are never used.
    """
    peer = request.client.host if request.client else "unknown"
    hops = settings.trusted_proxy_hops
    if hops <= 0:
        return peer
    entries = [item.strip() for item in request.headers.get("x-forwarded-for", "").split(",") if item.strip()]
    if len(entries) < hops:
        return peer
    return entries[-hops]


def report_warning_level(session: Session, organization_id: int) -> str | None:
    """Public warning from recent reports. Reports never hide payment details or take a page offline.

    Counts distinct reporter hashes (one person = one) in the last 30 days, ignoring archived reports.
    threshold -> "yellow"; twice the threshold -> "red". The numbers themselves are never shown.
    """
    from datetime import timedelta
    hashes = session.exec(select(DonorReport.client_hash).where(
        DonorReport.organization_id == organization_id, DonorReport.archived_at.is_(None),
        DonorReport.created_at >= utcnow() - timedelta(days=30),
    ).distinct()).all()
    count = len(set(hashes))
    if count >= 2 * settings.report_threshold:
        return "red"
    if count >= settings.report_threshold:
        return "yellow"
    return None


def absolute_url(request: Request, path: str | None) -> str | None:
    """Absolute URL for link previews: SITE_URL when set, otherwise the host of the request."""
    if not path:
        return None
    base = settings.site_url or str(request.base_url).rstrip("/")
    return base + path if path.startswith("/") else path


def thumb_url(photo_path: str) -> str:
    """Home cards use the small copy when it exists; older photos fall back to the original."""
    if photo_path and photo_path.startswith("/uploads/") and photo_path.endswith(".jpg"):
        thumb = photo_path[:-4] + "_thumb.jpg"
        if (settings.upload_dir / thumb.rsplit("/", 1)[-1]).is_file():
            return thumb
    return photo_path


TRANSLATED_SPECIES = ("dog", "cat")


def species_label(species: str) -> str:
    """Species is free text; the ones the site has words for follow the visitor's language."""
    key = (species or "").strip().lower()
    return t(f"species.{key}") if key in TRANSLATED_SPECIES else species


templates.env.globals["species_label"] = species_label
templates.env.globals["thumb_url"] = thumb_url
templates.env.globals["tp"] = tp


def render_template(request: Request, template: str, context: dict, *, status_code: int = 200):
    csrf = request.cookies.get(CSRF_COOKIE) or secrets.token_urlsafe(32)
    og_image = absolute_url(request, context.get("og_image"))
    session_cookie = request.cookies.get("furfund_session")
    revoked = getattr(request.state, "session_revoked", False)
    signed_in = bool(not revoked and session_cookie and read_session_token(session_cookie) is not None)
    response = templates.TemplateResponse(request, template, {**context, "csrf_token": csrf, "og_image_url": og_image, "signed_in": signed_in}, status_code=status_code)
    if revoked:
        response.delete_cookie("furfund_session", path="/")
    if not request.cookies.get(CSRF_COOKIE):
        response.set_cookie(
            CSRF_COOKIE, csrf, httponly=True, secure=settings.cookie_secure,
            samesite="strict", max_age=43200, path="/",
        )
    return response



MAP_SEARCH_TERMS = {
    "pt": ("casa de ração", "veterinário"),
    "en": ("pet store", "veterinarian"),
    "es": ("tienda de mascotas", "veterinario"),
    "fr": ("animalerie", "vétérinaire"),
    "de": ("Tierfutter", "Tierarzt"),
}


def _map_search_links(location: str) -> dict:
    terms = MAP_SEARCH_TERMS.get(current_language(), MAP_SEARCH_TERMS["en"])
    return {
        "pet_stores": "https://www.google.com/maps/search/?api=1&query=" + quote_plus(f"{terms[0]} {location}"),
        "veterinarians": "https://www.google.com/maps/search/?api=1&query=" + quote_plus(f"{terms[1]} {location}"),
    }


def _local_help_links(organization: Organization) -> dict | None:
    """Vets and pet stores around the organisation, so a donor can compare prices or buy locally instead of sending money."""
    city = (organization.city or "").strip()
    if not city:
        return None
    names = {c["code"]: c.get(current_language()) or c["en"] for c in world_countries()}
    country = names.get(organization.country_code) or (organization.country or "").strip()
    street = (organization.contact_address or "").strip() if organization.contact_address_public else ""
    return _map_search_links(", ".join(part for part in (street, city, country) if part))


def _visitor_help_links(request: Request, organization: Organization) -> dict:
    """Links for the place the visitor chooses (any country in the world); nothing is stored."""
    names = {c["code"]: c.get(current_language()) or c["en"] for c in world_countries()}
    code = request.query_params.get("help_country", "").strip().upper()
    if code not in names:
        code = organization.country_code if organization.country_code in names else ""
    city = " ".join(request.query_params.get("help_city", "").split())[:80]
    searched = "help_country" in request.query_params or "help_city" in request.query_params
    place = ", ".join(part for part in (city, names.get(code, "")) if part)
    return {"selected": code, "city": city, "place": place, "links": _map_search_links(place) if searched and place else None}


def checked(field: str, function, *args, **kwargs):
    """Run a validator and remember which form field its refusal belongs to."""
    try:
        return function(*args, **kwargs)
    except RegistrationError:
        raise
    except HTTPException as error:
        raise RegistrationError(field, error.detail, error.status_code)


async def _animal_form_response(request: Request, exc: StarletteHTTPException):
    """The panel again, with the animal form filled and the message at its field. None when not signed in."""
    provider = app.dependency_overrides.get(get_session, get_session)
    sessions = provider()
    session = next(sessions)
    try:
        try:
            organization = current_organization(request, session)
        except HTTPException:
            return None
        form = await request.form()
        field = getattr(exc, "field", None)
        detail = exc.detail if isinstance(exc.detail, str) else t("error.generic")
        return render_template(request, "dashboard.html", {
            **_dashboard_context(session, organization),
            "public_page_url": absolute_url(request, f"/organizations/{organization.slug}"),
            "values": {key: value for key, value in form.items() if isinstance(value, str)},
            "errors": {field: detail} if field else {}, "form_error": detail,
        }, status_code=exc.status_code)
    finally:
        sessions.close()


def _wants_html_error(request: Request) -> bool:
    accept = request.headers.get("accept", "").lower()
    if "application/json" in accept:
        return False
    return "text/html" in accept


def _render_error(request: Request, status_code: int, detail: str | None = None):
    if status_code == 404:
        message = t("error.not_found")
    elif status_code in {400, 401, 403, 409, 413} and isinstance(detail, str):
        message = detail
    else:
        message = t("error.generic")
    return render_template(request, "error.html", {
        "error_status": status_code,
        "error_message": message,
    }, status_code=status_code)


class RegistrationError(HTTPException):
    """A correctable problem in the sign-up form: names the field so the page can show the message beside it."""

    def __init__(self, field: str | None, detail: str, status_code: int = 400):
        super().__init__(status_code=status_code, detail=detail)
        self.field = field


def _registration_form_response(request: Request, exc: StarletteHTTPException):
    """Browsers stay on the sign-up form: typed values (never the password) are kept and the message is shown at the field."""
    field = getattr(exc, "field", None)
    detail = exc.detail if isinstance(exc.detail, str) else t("error.generic")
    return render_template(request, "register.html", {
        "country_rules": country_rules(), "country_options": country_options(),
        "values": getattr(request.state, "registration_values", {}),
        "errors": {field: detail} if field else {}, "form_error": detail,
    }, status_code=exc.status_code)


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    if (request.method == "POST" and request.url.path == "/admin/organizations"
            and exc.status_code in {400, 409} and _wants_html_error(request)):
        return _registration_form_response(request, exc)
    if (request.method == "POST" and request.url.path == "/admin/animals"
            and exc.status_code in {400, 413} and _wants_html_error(request)):
        page = await _animal_form_response(request, exc)
        if page:
            return page
    if _wants_html_error(request):
        return _render_error(request, exc.status_code, exc.detail if isinstance(exc.detail, str) else None)
    return JSONResponse(
        {"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    if _wants_html_error(request):
        return _render_error(request, 422)
    return JSONResponse(
        {"detail": jsonable_encoder(exc.errors())}, status_code=422,
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    if _wants_html_error(request):
        return _render_error(request, 500)
    return JSONResponse({"detail": "Internal Server Error"}, status_code=500)


def validate_csrf(request: Request, csrf_token: Annotated[str, Form()]) -> None:
    cookie_token = request.cookies.get(CSRF_COOKIE, "")
    if not cookie_token or not csrf_token or not hmac.compare_digest(cookie_token, csrf_token):
        raise HTTPException(status_code=403, detail=t("err.csrf"))


CsrfDep = Annotated[None, Depends(validate_csrf)]


def current_organization(request: Request, session: SessionDep) -> Organization:
    token = request.cookies.get("furfund_session")
    issued = read_session_token(token, with_time=True) if token else None
    if issued is None:
        raise HTTPException(status_code=401, detail=t("err.auth_required"))
    organization_id, issued_at, version = issued
    organization = session.get(Organization, organization_id)
    if not organization or version != organization.session_version:
        request.state.session_revoked = True  # the error page must offer to log in, not the panel
        raise HTTPException(status_code=401, detail=t("err.session_invalid"))
    # A cookie is only valid for the account that existed when it was issued: if the database was recreated
    # and the same number was handed to a new account, a cookie older than that account is refused.
    created = organization.created_at if organization.created_at.tzinfo else organization.created_at.replace(tzinfo=timezone.utc)
    if issued_at + timedelta(seconds=2) < created:
        raise HTTPException(status_code=401, detail=t("err.session_invalid"))
    return organization


def active_organization(organization: Annotated[Organization, Depends(current_organization)]) -> Organization:
    """Organizations that were rejected or suspended may log in but cannot change anything."""
    if organization.status in {"rejected", "suspended"}:
        raise HTTPException(status_code=403, detail=t("err.organization_inactive"))
    return organization


ActiveOrganization = Annotated[Organization, Depends(active_organization)]


def slugify(value: str, city: str = "") -> str:
    def ascii_slug(source: str) -> str:
        normalized = unicodedata.normalize("NFKD", (source or "").strip())
        plain = "".join(char for char in normalized if not unicodedata.combining(char))
        return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    return ascii_slug(value) or ascii_slug(city) or ("org-" + secrets.token_hex(3))


def fit_slug(base: str, column_length: int) -> str:
    """PostgreSQL refuses text longer than the column: cut the slug, leaving room for a "-2" or random suffix."""
    return base[:column_length - 10].rstrip("-")


def validate_text(value: str, field: str, maximum: int, *, minimum: int = 1) -> str:
    cleaned = value.strip()
    if not minimum <= len(cleaned) <= maximum:
        raise HTTPException(status_code=400, detail=t("err.length", field=field, min=minimum, max=maximum))
    return cleaned


@app.get("/", response_class=HTMLResponse)
def home(request: Request, session: SessionDep):
    page = parse_page(request.query_params.get("page", ""))
    country = request.query_params.get("country", "").strip()[:120]
    search = request.query_params.get("q", "").strip()[:100]
    statement = (
        select(Story, Animal, Organization)
        .join(Animal, Animal.id == Story.animal_id)
        .join(Organization, Organization.id == Story.organization_id)
        .where(Story.published.is_(True), Animal.organization_id == Story.organization_id,
               Organization.status.in_({"approved", "under_review"}))
    )
    if country:
        if country.upper() in {c["code"] for c in world_countries()}:
            statement = statement.where(Organization.country_code == country.upper())
        else:
            statement = statement.where(Organization.country == country)
    if search:
        pattern = "%" + search.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        statement = statement.where(Animal.name.ilike(pattern, escape="!"))
    statement = statement.order_by(Story.published_at.desc(), Story.id.desc())
    rows = session.exec(statement.offset((page - 1) * 12).limit(13)).all()
    has_next = len(rows) > 12
    rows = rows[:12]
    items = [{"story": story, "animal": animal, "organization": organization} for story, animal, organization in rows]
    # Every country in the world is offered; countries typed freely by an organisation and not matching an ISO code are added at the end.
    iso_codes = {c["code"] for c in world_countries()}
    extra = sorted({text for code, text in session.exec(select(Organization.country_code, Organization.country).where(Organization.status.in_({"approved", "under_review"})).distinct()).all() if code not in iso_codes and text})
    countries = [{"value": item["code"], "label": item["name"]} for item in country_options()] + [{"value": text, "label": text} for text in extra]
    return render_template(request, "home.html", {
        "items": items, "page": page, "has_next": has_next, "country": country,
        "search": search, "countries": countries,
        "og_image": next((a[k] for a in [brand_assets()] for k in ("illustration", "logo") if a.get(k)), None),
    })


@app.get("/lang/{code}")
def change_language(code: str, next: str = "/"):
    if code not in LANGUAGES:
        raise HTTPException(status_code=404, detail="Unknown language.")
    response = RedirectResponse(safe_next_path(next), status_code=303)
    response.set_cookie(
        LANG_COOKIE, code, max_age=LANG_COOKIE_MAX_AGE, samesite="lax",
        secure=settings.cookie_secure, httponly=True, path="/",
    )
    return response


@app.get("/about", response_class=HTMLResponse)
def about_page(request: Request):
    return render_template(request, "about.html", {})


@app.get("/health")
def health():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/stories/{slug}", response_class=HTMLResponse)
def public_story(slug: str, request: Request, session: SessionDep):
    statement = (
        select(Story, Animal, Organization)
        .join(Animal, Animal.id == Story.animal_id)
        .join(Organization, Organization.id == Story.organization_id)
        .where(Story.slug == slug, Story.published.is_(True), Animal.organization_id == Story.organization_id, Organization.status.in_({"approved", "under_review"}))
    )
    row = session.exec(statement).first()
    if not row:
        raise HTTPException(status_code=404, detail=t("err.story_not_found"))
    story, animal, organization = row
    from datetime import timedelta
    sponsorships = session.exec(select(Sponsorship).where(Sponsorship.animal_id == animal.id, Sponsorship.organization_id == organization.id, Sponsorship.withdrawn_at.is_(None)).order_by(Sponsorship.created_at.desc())).all()
    for item in sponsorships:
        created_at = item.created_at if item.created_at.tzinfo else item.created_at.replace(tzinfo=timezone.utc)
        if item.status == "declared" and created_at <= utcnow() - timedelta(days=30):
            item.status = "no_response"
            session.add(item)
    if sponsorships:
        session.commit()
    public_feedback = []
    for item in sponsorships:
        rating = session.exec(select(SponsorshipRating).where(SponsorshipRating.sponsorship_id == item.id, SponsorshipRating.is_public.is_(True), SponsorshipRating.withdrawn_at.is_(None))).first()
        if rating and item.status == "confirmed":
            reply = session.exec(select(SponsorshipReply).where(SponsorshipReply.rating_id == rating.id)).first()
            public_feedback.append({"sponsorship": item, "rating": rating, "reply": reply})
    rating_summary = organization_reputation(session, organization)
    updates = session.exec(
        select(StoryUpdate)
        .where(StoryUpdate.story_id == story.id, StoryUpdate.organization_id == organization.id)
        .order_by(StoryUpdate.created_at.desc(), StoryUpdate.id.desc())
    ).all()
    rules = {item["code"]: item for item in country_rules()}
    country_rule = rules.get(organization.country_code, rules.get("XX", {}))
    complaint_url = (country_rule.get("complaint_url") or "").strip()
    if not complaint_url.lower().startswith("https://"):
        complaint_url = ""
    return render_template(request, "story.html", {
        "story": story, "animal": animal, "organization": organization,
        "updates": updates, "sponsorships": sponsorships, "public_feedback": public_feedback, "rating_summary": rating_summary, "og_image": animal.photo_path if animal.photo_path else None, "canonical_url": str(request.url),
        "local_help_links": _local_help_links(organization),
        "visitor_help": _visitor_help_links(request, organization), "country_options": country_options(),
        "country_rule": country_rule, "complaint_url": complaint_url,
        "report_submitted": request.query_params.get("reported") == "1",
        "report_warning": report_warning_level(session, organization.id),
        "proofs": session.exec(select(OrganizationProof).where(OrganizationProof.organization_id == organization.id).order_by(OrganizationProof.id)).all(),
        "site_history": site_history(session, organization, rating_summary),
    })


@app.get("/organizations/{slug}", response_class=HTMLResponse)
def public_organization(slug: str, request: Request, session: SessionDep):
    """One address an organization can send around: who they are and every published story of theirs."""
    organization = session.exec(select(Organization).where(
        Organization.slug == slug, Organization.status.in_({"approved", "under_review"}))).first()
    if not organization:
        raise HTTPException(status_code=404, detail=t("error.not_found"))
    page = parse_page(request.query_params.get("page", ""))
    rows = session.exec(
        select(Story, Animal).join(Animal, Animal.id == Story.animal_id)
        .where(Story.organization_id == organization.id, Story.published.is_(True), Animal.organization_id == organization.id)
        .order_by(Story.published_at.desc(), Story.id.desc()).offset((page - 1) * 12).limit(13)).all()
    items = [{"story": story, "animal": animal} for story, animal in rows[:12]]
    brand = brand_assets()
    photo = next((item["animal"].photo_path for item in items if item["animal"].photo_path), None)
    description = " ".join((organization_description(organization) or "").split())[:200]
    return render_template(request, "organization.html", {
        "organization": organization, "items": items, "page": page, "has_next": len(rows) > 12,
        "page_url": absolute_url(request, f"/organizations/{organization.slug}"),
        "og_image": photo or brand.get("illustration") or brand.get("logo"), "og_description": description,
        "report_warning": report_warning_level(session, organization.id),
        "proofs": session.exec(select(OrganizationProof).where(OrganizationProof.organization_id == organization.id).order_by(OrganizationProof.id)).all(),
        "site_history": site_history(session, organization, organization_reputation(session, organization)),
    })


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    code = request.query_params.get("error")
    error = {"blocked": "login.error_blocked"}.get(code, "login.error_bad" if code else None)
    return render_template(request, "login.html", {"error": error})


@app.post("/login", dependencies=[Depends(validate_csrf)])
def login(request: Request, email: Annotated[str, Form()], password: Annotated[str, Form()], session: SessionDep):
    normalized_email = email.strip().lower()
    address = client_ip(request)
    if login_is_blocked(normalized_email, address):
        return RedirectResponse("/login?error=blocked", status_code=303)
    organization = session.exec(select(Organization).where(Organization.email == normalized_email)).first()
    # Always verify a hash so unknown accounts take about as long as wrong passwords.
    if not verify_password(password, organization.password_hash if organization else DUMMY_PASSWORD_HASH) or not organization:
        record_login_failure(normalized_email, address)
        return RedirectResponse("/login?error=1", status_code=303)
    clear_login_failures(normalized_email, address)
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie(
        "furfund_session", make_session_token(organization.id, organization.session_version), httponly=True,
        secure=settings.cookie_secure, samesite="lax", max_age=43200, path="/",
    )
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


@app.post("/logout", dependencies=[Depends(validate_csrf)])
def logout(request: Request, session: SessionDep):
    try:
        organization = current_organization(request, session)
    except HTTPException:
        pass  # nothing valid to end; the cookies are removed all the same
    else:
        organization.session_version += 1
        session.add(organization)
        session.commit()
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie("furfund_session", path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request, session: SessionDep, organization: Annotated[Organization, Depends(current_organization)]):
    published_pending = request.query_params.get("published") == "pending" and organization.status == "pending"
    return render_template(request, "dashboard.html", {
        **_dashboard_context(session, organization), "published_pending": published_pending,
        "public_page_url": absolute_url(request, f"/organizations/{organization.slug}")})


def _dashboard_context(session: Session, organization: Organization) -> dict:
    animals = session.exec(select(Animal).where(Animal.organization_id == organization.id)).all()
    stories = session.exec(select(Story).where(Story.organization_id == organization.id)).all()
    sponsorships = session.exec(select(Sponsorship).where(Sponsorship.organization_id == organization.id, Sponsorship.withdrawn_at.is_(None))).all()
    sponsorship_items = []
    for item in sponsorships:
        rating = session.exec(select(SponsorshipRating).where(SponsorshipRating.sponsorship_id == item.id, SponsorshipRating.withdrawn_at.is_(None))).first()
        reply = session.exec(select(SponsorshipReply).where(SponsorshipReply.rating_id == rating.id)).first() if rating else None
        sponsorship_items.append({"sponsorship": item, "rating": rating, "reply": reply})
    proofs = session.exec(select(OrganizationProof).where(OrganizationProof.organization_id == organization.id).order_by(OrganizationProof.id)).all()
    rules = {item["code"]: item for item in country_rules()}
    country_rule = rules.get(organization.country_code, rules.get("XX", {}))
    registry_link = (country_rule.get("registry_url") or "").strip()
    if not registry_link.lower().startswith("https://"):
        registry_link = ""
    return {"estimate_bands": estimate_bands(session, animals), "proofs": proofs, "proof_kinds": ordered_proof_kinds(country_rule), "proof_registry_url": registry_link, "max_proofs": MAX_PROOFS, "organization": organization, "animals": animals, "stories": stories, "sponsorships": sponsorships, "sponsorship_items": sponsorship_items}


@app.post("/admin/organizations", dependencies=[Depends(validate_csrf)])
def create_organization(
    request: Request,
    session: SessionDep, name: Annotated[str, Form()], description: Annotated[str, Form()] = "",
    city: Annotated[str, Form()] = "", country: Annotated[str, Form()] = "",
    email: Annotated[str, Form()] = "", password: Annotated[str, Form()] = "",
    legal_name: Annotated[str, Form()] = "", country_code: Annotated[str, Form()] = "XX",
    registration_number: Annotated[str, Form()] = "", registry_name: Annotated[str, Form()] = "",
    registry_url: Annotated[str, Form()] = "", bank_display_name: Annotated[str, Form()] = "",
    payment_info: Annotated[str, Form()] = "",
    contact_website: Annotated[str, Form()] = "", contact_address: Annotated[str, Form()] = "",
    contact_address_public: Annotated[bool, Form()] = False,
    registration_kind: Annotated[str, Form()] = "registered",
    reference_url: Annotated[str, Form()] = "", reference_note: Annotated[str, Form()] = "",
    email_confirm: Annotated[str, Form()] = "",
):
    request.state.registration_values = {
        "name": name, "legal_name": legal_name, "description": description, "city": city, "country_code": country_code,
        "email": email, "email_confirm": email_confirm, "registration_kind": registration_kind,
        "registration_number": registration_number, "registry_name": registry_name, "registry_url": registry_url,
        "reference_url": reference_url, "reference_note": reference_note, "bank_display_name": bank_display_name,
        "payment_info": payment_info, "contact_website": contact_website, "contact_address": contact_address,
        "contact_address_public": contact_address_public,
    }  # never the password

    # The type must be chosen on purpose: an unknown or empty value is refused, never turned into "registered".
    # (A client that omits the field entirely gets the stricter "registered" rules.)
    if registration_kind not in {"registered", "independent"}:
        raise RegistrationError("registration_kind", t("err.kind_required"))
    if not email_confirm.strip():
        raise RegistrationError("email_confirm", t("err.email_confirm_required"))
    if email_confirm.strip().lower() != email.strip().lower():
        raise RegistrationError("email_confirm", t("err.email_mismatch"))
    independent = registration_kind == "independent"
    contact_website = checked("contact_website", clean_contact, contact_website, "")[0]
    _, contact_address, contact_address_public = checked("contact_address", clean_contact, "", contact_address, contact_address_public)
    name = checked("name", validate_text, name, t("field.name"), 160)
    city = checked("city", validate_text, city, t("field.city"), 120)
    country_code = country_code.strip().upper()
    if not country.strip():
        # The country is chosen once, from the list; its name comes from the same list in the interface language.
        country = next((c.get(current_language()) or c["en"] for c in world_countries() if c["code"] == country_code), "")
    country = checked("country_code", validate_text, country, t("field.country"), 120)
    description = checked("description", validate_text, description, t("field.description"), 2000, minimum=0)
    legal_name = checked("legal_name", validate_text, legal_name or name, t("register.legal_name"), 160)
    country_code = country_code.strip().upper()
    rules = {item["code"]: item for item in country_rules()}
    stored_code = country_code if country_code in rules or country_code in {c["code"] for c in world_countries()} else "XX"
    rule_code = country_code if country_code in rules else "XX"
    if independent:
        # No registration exists to check: a donor-checkable reference link and a short description replace it.
        registration_number, registry_name, registry_url = "", "", ""
        reference_url = checked("reference_url", clean_proof_url, reference_url, "err.reference_url_invalid")
        reference_note = (reference_note or "").strip()
        if len(reference_note) < 40 or len(reference_note) > 500:
            raise RegistrationError("reference_note", t("err.reference_note_invalid"))
    else:
        reference_url, reference_note = "", ""
    if not independent:
        if not registration_number.strip():
            raise RegistrationError("registration_number", t("err.registration_number_required"))
        registration_number = checked("registration_number", validate_text, registration_number, t("register.registration_number"), 64)
        checked_number = check_registration(rules[rule_code].get("registration_check"), registration_number)
        if checked_number is None:
            raise RegistrationError("registration_number", t("err.registration_invalid", document=rules[rule_code].get("registry_label", "")))
        registration_number = checked_number
        registry_name = checked("registry_name", validate_text, registry_name or rules[rule_code].get("registry_label", ""), t("register.registry_name"), 160, minimum=0 if rule_code != "XX" else 1)
        registry_url = (registry_url or rules[rule_code].get("registry_url", "")).strip()
        try:
            parsed_registry_url = urlsplit(registry_url)
            valid_registry_url = (
                parsed_registry_url.scheme.lower() == "https"
                and bool(parsed_registry_url.netloc)
                and len(registry_url) <= 300
                and not any(character.isspace() for character in registry_url)
            )
        except ValueError:
            valid_registry_url = False
        if not valid_registry_url:
            raise RegistrationError("registry_url", t("err.registry_url_invalid"))
    bank_display_name = checked("bank_display_name", validate_text, bank_display_name, t("register.bank_display_name"), 160, minimum=0)
    payment_info = checked("payment_info", validate_text, payment_info, t("register.payment_info"), 1000, minimum=0)
    email = email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise RegistrationError("email", t("err.email_invalid"))
    if len(password) < 12 or len(password) > 128:
        raise RegistrationError("password", t("err.password_length"))
    # Operator accounts are never created through public registration: the e-mail is not verified,
    # so anyone knowing it could otherwise claim operator rights. Use BOOTSTRAP_EMAIL instead.
    if email in settings.operator_emails:
        raise RegistrationError("email", t("err.email_taken"), 409)
    by_email = select(Organization).where(Organization.email == email)
    existing = session.exec(by_email).first()
    if existing:
        return _sign_in_or_email_taken(request, existing, password)
    # In demo mode every organization and animal is fictional (the site says so), so nobody waits for approval,
    # whatever AUTO_APPROVE says. Outside demo mode an independent protector always waits for an operator.
    status = "approved" if settings.demo_mode or (settings.auto_approve and not independent) else "pending"
    password_hash = hash_password(password)
    base = fit_slug(slugify(name, city), 80)
    for attempt in range(8):
        slug, suffix = base, 2
        while session.exec(select(Organization).where(Organization.slug == slug)).first():
            slug, suffix = f"{base}-{suffix}", suffix + 1
        if attempt >= 3:  # several people signing up with the same name at once: stop competing for the next number
            slug = f"{base}-{secrets.token_hex(3)}"
        organization = Organization(
            slug=slug, name=name, description=description, city=city, country=country,
            email=email, password_hash=password_hash, legal_name=legal_name,
            country_code=stored_code, registration_number=registration_number,
            registry_name=registry_name, registry_url=registry_url,
            bank_display_name=bank_display_name, payment_info=payment_info,
            contact_website=contact_website, contact_address=contact_address, contact_address_public=contact_address_public,
            registration_kind=registration_kind, reference_url=reference_url, reference_note=reference_note,
            status=status, verification_level="informed",
        )
        session.add(organization)
        try:
            session.commit()
            break
        except IntegrityError:
            session.rollback()
            existing = session.exec(by_email).first()
            if existing:  # the same e-mail got there first
                return _sign_in_or_email_taken(request, existing, password)
    else:
        raise HTTPException(status_code=500)
    session.refresh(organization)
    record_audit(session, organization, "registration", email, "Organization registered")
    session.commit()
    return _signed_in_redirect(organization)


def _signed_in_redirect(organization: Organization) -> RedirectResponse:
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie("furfund_session", make_session_token(organization.id, organization.session_version), httponly=True,
                        secure=settings.cookie_secure, samesite="lax", max_age=43200, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


def _sign_in_or_email_taken(request: Request, existing: Organization, password: str) -> RedirectResponse:
    """A second click, or a retry after the connection dropped, carries the password of the account just created.

    This is a login by another door, so it counts in the same throttle and says nothing that /login does not.
    """
    address = client_ip(request)
    if not login_is_blocked(existing.email, address):
        if verify_password(password, existing.password_hash):
            clear_login_failures(existing.email, address)
            return _signed_in_redirect(existing)
        record_login_failure(existing.email, address)
    raise RegistrationError("email", t("err.email_taken"), 409)


@app.post("/admin/contact", dependencies=[Depends(validate_csrf)])
def update_contact(
    session: SessionDep, organization: ActiveOrganization,
    contact_website: Annotated[str, Form()] = "", contact_address: Annotated[str, Form()] = "",
    contact_address_public: Annotated[bool, Form()] = False,
):
    organization.contact_website, organization.contact_address, organization.contact_address_public = clean_contact(
        contact_website, contact_address, contact_address_public)
    session.add(organization)
    record_audit(session, organization, "contact_updated", organization.email, "Public contact details changed")
    session.commit()
    return RedirectResponse("/admin", status_code=303)


def _clean_proof_form(kind: str, label: str, url: str, note: str) -> tuple[str, str, str, str]:
    if kind not in PROOF_KINDS:
        raise HTTPException(status_code=400, detail=t("err.proof_kind_invalid"))
    label = validate_text(label, t("proof.label"), 80)
    note = validate_text(note, t("proof.note"), 200, minimum=0)
    return kind, label, clean_proof_url(url), note


def _own_proof(session: Session, organization: Organization, proof_id: int) -> OrganizationProof:
    proof = session.get(OrganizationProof, proof_id)
    if not proof or proof.organization_id != organization.id:
        raise HTTPException(status_code=404)
    return proof


@app.post("/admin/proofs", dependencies=[Depends(validate_csrf)])
def add_proof(
    session: SessionDep, organization: ActiveOrganization,
    kind: Annotated[str, Form()] = "", label: Annotated[str, Form()] = "",
    url: Annotated[str, Form()] = "", note: Annotated[str, Form()] = "",
):
    kind, label, url, note = _clean_proof_form(kind, label, url, note)
    count = len(session.exec(select(OrganizationProof.id).where(OrganizationProof.organization_id == organization.id)).all())
    if count >= MAX_PROOFS:
        raise HTTPException(status_code=400, detail=t("err.proof_limit", n=MAX_PROOFS))
    proof = OrganizationProof(organization_id=organization.id, kind=kind, label=label, url=url, note=note)
    session.add(proof)
    session.flush()
    record_audit(session, organization, "proof_added", organization.email, f"Proof #{proof.id} ({kind}) added")
    session.commit()
    return RedirectResponse("/admin#credibility", status_code=303)


@app.post("/admin/proofs/{proof_id}", dependencies=[Depends(validate_csrf)])
def edit_proof(
    proof_id: int, session: SessionDep, organization: ActiveOrganization,
    kind: Annotated[str, Form()] = "", label: Annotated[str, Form()] = "",
    url: Annotated[str, Form()] = "", note: Annotated[str, Form()] = "",
):
    proof = _own_proof(session, organization, proof_id)
    proof.kind, proof.label, proof.url, proof.note = _clean_proof_form(kind, label, url, note)
    session.add(proof)
    record_audit(session, organization, "proof_edited", organization.email, f"Proof #{proof.id} ({proof.kind}) edited")
    session.commit()
    return RedirectResponse("/admin#credibility", status_code=303)


@app.post("/admin/proofs/{proof_id}/delete", dependencies=[Depends(validate_csrf)])
def delete_proof(proof_id: int, session: SessionDep, organization: ActiveOrganization):
    proof = _own_proof(session, organization, proof_id)
    record_audit(session, organization, "proof_removed", organization.email, f"Proof #{proof.id} ({proof.kind}) removed")
    session.delete(proof)  # really deleted: nothing is kept
    session.commit()
    return RedirectResponse("/admin#credibility", status_code=303)


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return render_template(request, "register.html", {"country_rules": country_rules(), "country_options": country_options()})


@app.get("/operator", response_class=HTMLResponse)
def operator_page(request: Request, session: SessionDep,
                  organization: Annotated[Organization, Depends(current_organization)]):
    require_operator(organization)
    organizations = session.exec(select(Organization).order_by(Organization.status, Organization.created_at.desc())).all()
    reports = session.exec(select(DonorReport).order_by(DonorReport.created_at.desc()).limit(200)).all()
    comment_ratings = session.exec(select(SponsorshipRating).where(
        SponsorshipRating.comment != "", SponsorshipRating.withdrawn_at.is_(None),
        SponsorshipRating.comment_visibility == "visible").order_by(SponsorshipRating.created_at.desc()).limit(100)).all()
    return render_template(request, "operator.html", {"organizations": organizations, "reports": reports, "comment_ratings": comment_ratings})


@app.post("/operator/organizations/{organization_id}/{decision}", dependencies=[Depends(validate_csrf)])
def operator_decision(organization_id: int, decision: str, session: SessionDep,
                      operator: Annotated[Organization, Depends(current_organization)]):
    require_operator(operator)
    organization = session.get(Organization, organization_id)
    if not organization:
        raise HTTPException(status_code=404, detail=t("err.organization_not_found"))
    transitions = {
        "approve": ("approved", "approval"),
        "reject": ("rejected", "rejection"),
        "suspend": ("suspended", "suspension"),
        "reactivate": ("approved", "reactivation"),
        "restore": ("approved", "report_restoration"),
    }
    if decision == "check":
        organization.verification_level, organization.checked_at = "checked", utcnow()
        status, action = organization.status, "organization_checked"
    elif decision == "uncheck":
        organization.verification_level, organization.checked_at = "informed", None
        status, action = organization.status, "organization_unchecked"
    elif decision in transitions:
        status, action = transitions[decision]
        organization.status = status
    else:
        raise HTTPException(status_code=404, detail=t("err.organization_not_found"))
    session.add(organization)
    record_audit(session, organization, action, operator.email, f"Status changed to {status}")
    session.commit()
    return RedirectResponse("/operator", status_code=303)


@app.post("/stories/{slug}/sponsorships", dependencies=[Depends(validate_csrf)])
def create_sponsorship(
    slug: str, request: Request, session: SessionDep,
    public_name: Annotated[str, Form()],
    help_type: Annotated[str, Form()],
):
    row = session.exec(
        select(Story, Animal, Organization)
        .join(Animal, Animal.id == Story.animal_id)
        .join(Organization, Organization.id == Story.organization_id)
        .where(Story.slug == slug, Story.published.is_(True),
               Organization.status == "approved", Animal.organization_id == Story.organization_id)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail=t("err.story_not_found"))
    story, animal, organization = row
    public_name = validate_text(public_name, t("sponsorship.public_name"), 40, minimum=2)
    if help_type not in HELP_TYPES:
        raise HTTPException(status_code=400, detail=t("sponsorship.invalid_help"))
    ip = client_ip(request)
    ip_hash = hmac.new(settings.secret_key.encode(), ip.encode(), hashlib.sha256).hexdigest()
    from datetime import timedelta
    since = utcnow() - timedelta(days=1)
    # Only the keyed hash is retained; raw IP addresses are never stored.
    recent = session.exec(select(Sponsorship).where(
        Sponsorship.requester_hash == ip_hash, Sponsorship.created_at >= since,
    )).all()
    if len(recent) >= 5:
        raise HTTPException(status_code=429, detail=t("sponsorship.rate_limited"))
    token = secrets.token_urlsafe(32)
    sponsorship = Sponsorship(
        organization_id=organization.id, animal_id=animal.id, help_type=help_type,
        public_name=public_name, token_hash=hashlib.sha256(token.encode()).hexdigest(), requester_hash=ip_hash,
        status="declared",
    )
    session.add(sponsorship)
    session.commit()
    response = RedirectResponse("/sponsorships/created", status_code=303)
    # The private link travels once, in a short cookie only the result page receives; it never enters an address or log.
    response.set_cookie(OFFER_COOKIE, token, httponly=True, secure=settings.cookie_secure,
                        samesite="lax", max_age=600, path="/sponsorships/created")
    return response


@app.get("/sponsorships/created", response_class=HTMLResponse)
def sponsorship_created(request: Request, session: SessionDep):
    token = request.cookies.get(OFFER_COOKIE, "")
    known = token and session.exec(select(Sponsorship.id).where(
        Sponsorship.token_hash == hashlib.sha256(token.encode()).hexdigest())).first()
    response = render_template(request, "sponsorship_created.html", {
        "management_url": str(request.url_for("manage_sponsorship", token=token)) if known else None,
    })
    response.headers["cache-control"] = "no-store"
    if token:
        response.delete_cookie(OFFER_COOKIE, path="/sponsorships/created")
    return response


@app.get("/sponsorships/manage/{token}", response_class=HTMLResponse, name="manage_sponsorship")
def manage_sponsorship(token: str, request: Request, session: SessionDep):
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    sponsorship = session.exec(select(Sponsorship).where(Sponsorship.token_hash == token_hash)).first()
    if not sponsorship or sponsorship.withdrawn_at:
        raise HTTPException(status_code=404, detail=t("sponsorship.not_found"))
    from datetime import timedelta
    created_at = sponsorship.created_at if sponsorship.created_at.tzinfo else sponsorship.created_at.replace(tzinfo=timezone.utc)
    if sponsorship.status == "declared" and created_at <= utcnow() - timedelta(days=30):
        sponsorship.status = "no_response"
        session.add(sponsorship)
        session.commit()
    rating = session.exec(select(SponsorshipRating).where(
        SponsorshipRating.sponsorship_id == sponsorship.id,
    )).first()
    reply = session.exec(select(SponsorshipReply).where(
        SponsorshipReply.rating_id == rating.id,
    )).first() if rating else None
    return render_template(request, "sponsorship_manage.html", {
        "sponsorship": sponsorship, "rating": rating, "reply": reply, "token": token,
    })


@app.post("/sponsorships/manage/{token}/rating", dependencies=[Depends(validate_csrf)])
def rate_sponsorship(
    token: str, session: SessionDep,
    stars: Annotated[int, Form()], comment: Annotated[str, Form()] = "",
    is_public: Annotated[bool, Form()] = False,
):
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    sponsorship = session.exec(select(Sponsorship).where(Sponsorship.token_hash == token_hash)).first()
    if not sponsorship or sponsorship.withdrawn_at:
        raise HTTPException(status_code=404, detail=t("sponsorship.not_found"))
    if sponsorship.status != "confirmed":
        raise HTTPException(status_code=403, detail=t("sponsorship.rating_requires_confirmation"))
    if not 1 <= stars <= 5:
        raise HTTPException(status_code=400, detail=t("sponsorship.invalid_rating"))
    comment = (comment or "").strip()
    if len(comment) > 1000:
        raise HTTPException(status_code=400, detail=t("sponsorship.comment_too_long"))
    existing = session.exec(select(SponsorshipRating).where(
        SponsorshipRating.sponsorship_id == sponsorship.id,
    )).first()
    if existing:
        raise HTTPException(status_code=409, detail=t("sponsorship.rating_exists"))
    session.add(SponsorshipRating(
        sponsorship_id=sponsorship.id, stars=stars, comment=comment, is_public=is_public,
    ))
    session.commit()
    return RedirectResponse(f"/sponsorships/manage/{token}", status_code=303)


@app.post("/sponsorships/manage/{token}/withdraw", dependencies=[Depends(validate_csrf)])
def withdraw_sponsorship(token: str, session: SessionDep):
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    sponsorship = session.exec(select(Sponsorship).where(Sponsorship.token_hash == token_hash)).first()
    if not sponsorship or sponsorship.withdrawn_at:
        raise HTTPException(status_code=404, detail=t("sponsorship.not_found"))
    sponsorship.status = "withdrawn"
    sponsorship.withdrawn_at = utcnow()
    sponsorship.public_name = "Withdrawn"
    sponsorship.token_hash = hashlib.sha256(secrets.token_urlsafe(32).encode()).hexdigest()
    rating = session.exec(select(SponsorshipRating).where(
        SponsorshipRating.sponsorship_id == sponsorship.id,
    )).first()
    if rating:
        rating.is_public = False
        rating.comment = ""
        rating.withdrawn_at = utcnow()
        session.add(rating)
    session.add(sponsorship)
    session.commit()
    return RedirectResponse("/", status_code=303)


@app.post("/sponsorships/manage/{token}/withdraw-rating", dependencies=[Depends(validate_csrf)])
def withdraw_own_rating(token: str, session: SessionDep):
    """Only the author (owner of the private link) can withdraw a rating. Definitive; the text is erased."""
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    sponsorship = session.exec(select(Sponsorship).where(Sponsorship.token_hash == token_hash)).first()
    if not sponsorship or sponsorship.withdrawn_at:
        raise HTTPException(status_code=404, detail=t("sponsorship.not_found"))
    rating = session.exec(select(SponsorshipRating).where(
        SponsorshipRating.sponsorship_id == sponsorship.id, SponsorshipRating.withdrawn_at.is_(None))).first()
    if not rating:
        raise HTTPException(status_code=404, detail=t("sponsorship.rating_not_found"))
    rating.withdrawn_at = utcnow()
    rating.comment = ""
    session.add(rating)
    session.commit()
    return RedirectResponse(f"/sponsorships/manage/{token}", status_code=303)


def _hide_comment(session: Session, rating: SponsorshipRating, organization: Organization, new_state: str, actor: str, detail: str) -> None:
    if rating.withdrawn_at or rating.comment_visibility != "visible":
        raise HTTPException(status_code=409, detail=t("rating.cannot_hide"))
    rating.comment_visibility = new_state  # stars are never touched
    session.add(rating)
    record_audit(session, organization, "rating_comment_" + new_state, actor, f"Rating #{rating.id}: {detail}")
    session.commit()


@app.post("/admin/ratings/{rating_id}/hide-comment", dependencies=[Depends(validate_csrf)])
def entity_hides_comment(rating_id: int, session: SessionDep, organization: ActiveOrganization):
    rating = session.exec(select(SponsorshipRating).join(Sponsorship, Sponsorship.id == SponsorshipRating.sponsorship_id).where(
        SponsorshipRating.id == rating_id, Sponsorship.organization_id == organization.id)).first()
    if not rating:
        raise HTTPException(status_code=404, detail=t("sponsorship.rating_not_found"))
    _hide_comment(session, rating, organization, "hidden_by_entity", organization.email, "hidden by the entity")
    return RedirectResponse("/admin", status_code=303)


@app.post("/operator/ratings/{rating_id}/hide-comment", dependencies=[Depends(validate_csrf)])
def operator_hides_comment(rating_id: int, session: SessionDep,
                           operator: Annotated[Organization, Depends(current_organization)], reason: Annotated[str, Form()]):
    require_operator(operator)
    reason = validate_text(reason, t("rating.hide_reason"), 300, minimum=3)
    rating = session.get(SponsorshipRating, rating_id)
    sponsorship = session.get(Sponsorship, rating.sponsorship_id) if rating else None
    organization = session.get(Organization, sponsorship.organization_id) if sponsorship else None
    if not rating or not organization:
        raise HTTPException(status_code=404, detail=t("sponsorship.rating_not_found"))
    _hide_comment(session, rating, organization, "hidden_by_operator", operator.email, f"reason: {reason}")
    return RedirectResponse("/operator", status_code=303)


@app.post("/admin/sponsorships/{sponsorship_id}/reply", dependencies=[Depends(validate_csrf)])
def reply_to_sponsorship_rating(
    sponsorship_id: int, session: SessionDep,
    organization: ActiveOrganization, body: Annotated[str, Form()],
):
    sponsorship = session.exec(select(Sponsorship).where(
        Sponsorship.id == sponsorship_id, Sponsorship.organization_id == organization.id,
        Sponsorship.status == "confirmed", Sponsorship.withdrawn_at.is_(None),
    )).first()
    if not sponsorship:
        raise HTTPException(status_code=404, detail=t("sponsorship.not_found"))
    rating = session.exec(select(SponsorshipRating).where(
        SponsorshipRating.sponsorship_id == sponsorship.id,
        SponsorshipRating.withdrawn_at.is_(None), SponsorshipRating.is_public.is_(True),
    )).first()
    if not rating:
        raise HTTPException(status_code=404, detail=t("sponsorship.rating_not_found"))
    existing = session.exec(select(SponsorshipReply).where(
        SponsorshipReply.rating_id == rating.id,
    )).first()
    if existing:
        raise HTTPException(status_code=409, detail=t("sponsorship.reply_exists"))
    body = validate_text(body, t("sponsorship.reply"), 1000)
    session.add(SponsorshipReply(
        rating_id=rating.id, organization_id=organization.id, body=body,
    ))
    session.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/sponsorships/{sponsorship_id}/{decision}", dependencies=[Depends(validate_csrf)])
def update_sponsorship_status(
    sponsorship_id: int, decision: str, session: SessionDep,
    organization: ActiveOrganization,
):
    sponsorship = session.exec(select(Sponsorship).where(
        Sponsorship.id == sponsorship_id,
        Sponsorship.organization_id == organization.id,
    )).first()
    if not sponsorship or sponsorship.withdrawn_at:
        raise HTTPException(status_code=404, detail=t("sponsorship.not_found"))
    if decision not in {"confirm", "not_received"} or sponsorship.status != "declared":
        raise HTTPException(status_code=400, detail=t("sponsorship.invalid_status"))
    sponsorship.status = "confirmed" if decision == "confirm" else "not_received"
    if decision == "confirm":
        sponsorship.confirmed_at = utcnow()
    session.add(sponsorship)
    session.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/stories/{slug}/report", dependencies=[Depends(validate_csrf)])
def report_story(slug: str, request: Request, session: SessionDep, reason: Annotated[str, Form()], note: Annotated[str, Form()] = ""):
    row = session.exec(select(Story, Organization).join(Organization, Organization.id == Story.organization_id).where(Story.slug == slug, Story.published.is_(True))).first()
    if not row:
        raise HTTPException(status_code=404, detail=t("err.story_not_found"))
    story, organization = row
    if reason not in {"name_mismatch", "suspicious", "other"}:
        raise HTTPException(status_code=400, detail=t("report.invalid_reason"))
    note = (note or "").strip()
    if len(note) > 500 or (reason == "other" and not note):
        raise HTTPException(status_code=400, detail=t("report.note_required" if not note else "report.note_too_long"))
    ip = client_ip(request)
    client_hash = hmac.new(settings.secret_key.encode(), ip.encode(), hashlib.sha256).hexdigest()
    from datetime import timedelta
    recent = session.exec(select(DonorReport).where(DonorReport.client_hash == client_hash, DonorReport.created_at >= utcnow() - timedelta(days=1))).all()
    if len(recent) >= 5:
        raise HTTPException(status_code=429, detail=t("report.rate_limited"))
    session.add(DonorReport(organization_id=organization.id, story_id=story.id, reason=reason, note=note, client_hash=client_hash))
    session.commit()
    return RedirectResponse(f"/stories/{slug}?reported=1", status_code=303)


@app.post("/operator/reports/{report_id}/{decision}", dependencies=[Depends(validate_csrf)])
def operator_report_decision(report_id: int, decision: str, session: SessionDep, operator: Annotated[Organization, Depends(current_organization)]):
    require_operator(operator)
    report = session.get(DonorReport, report_id)
    if not report or decision not in {"archive", "restore", "suspend"}:
        raise HTTPException(status_code=404, detail=t("err.organization_not_found"))
    organization = session.get(Organization, report.organization_id)
    if not organization:
        raise HTTPException(status_code=404, detail=t("err.organization_not_found"))
    if decision == "suspend":
        organization.status = "suspended"
        session.add(organization)
    else:
        # Archiving clears the public warning: every open report about this organization stops counting.
        now = utcnow()
        for open_report in session.exec(select(DonorReport).where(
            DonorReport.organization_id == organization.id, DonorReport.archived_at.is_(None))).all():
            open_report.archived_at = now
            session.add(open_report)
        if organization.status == "under_review":  # legacy value from before reports became warnings
            organization.status = "approved"
            session.add(organization)
        decision = "archive"
    record_audit(session, organization, f"report_{decision}", operator.email, f"Report #{report.id}")
    session.commit()
    return RedirectResponse("/operator", status_code=303)


ANIMAL_OPTIONS = {"sex": 3, "size": 4, "fur_length": 3, "vaccinated": 3, "dewormed": 3, "sterilized": 3, "health": 3, "mixed_breed": 2}


def animal_facts(
    age_months: Annotated[str, Form()] = "", sex: Annotated[str, Form()] = "", size: Annotated[str, Form()] = "",
    fur_length: Annotated[str, Form()] = "", vaccinated: Annotated[str, Form()] = "", dewormed: Annotated[str, Form()] = "",
    sterilized: Annotated[str, Form()] = "", health: Annotated[str, Form()] = "", mixed_breed: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
) -> dict:
    """The optional facts of the animal form. Empty means not informed."""
    facts: dict = {"description": checked("description", validate_text, description, t("animal.description"), 1000, minimum=0)}
    age = age_months.strip()
    if age and not (age.isascii() and age.isdigit() and len(age) <= 3 and int(age) <= 600):
        raise RegistrationError("age_months", t("err.animal_age"))
    facts["age_months"] = int(age) if age else None
    values = {"sex": sex, "size": size, "fur_length": fur_length, "vaccinated": vaccinated, "dewormed": dewormed,
              "sterilized": sterilized, "health": health, "mixed_breed": mixed_breed}
    for name, value in values.items():
        if value and value not in {str(n) for n in range(1, ANIMAL_OPTIONS[name] + 1)}:
            raise HTTPException(status_code=400, detail=t("err.animal_option"))
        facts[name] = int(value) if value else None
    if facts["mixed_breed"] is not None:
        facts["mixed_breed"] = facts["mixed_breed"] == 1
    return facts


AnimalFacts = Annotated[dict, Depends(animal_facts)]


def record_estimate(session: Session, animal: Animal) -> None:
    """Store a new estimate after an animal is saved. Never blocks the save."""
    try:
        model = estimate.load_model()
        features = estimate.animal_features(animal)
        if not model or not features:
            return
        session.add(AdoptionEstimate(
            animal_id=animal.id, model_version=model["model_version"],
            score=estimate.probability(features, model), inputs=estimate.summary(features)))
        session.commit()
    except Exception:  # an experimental hint must never break the registration
        session.rollback()
        logging.getLogger("furfund").exception("Adoption estimate failed")


def estimate_bands(session: Session, animals: list[Animal]) -> dict[int, str]:
    """Band per animal, only when the stored estimate matches the animal's current facts and model."""
    model = estimate.load_model()
    bands: dict[int, str] = {}
    if not model:
        return bands
    for animal in animals:
        features = estimate.animal_features(animal)
        if not features:
            continue
        latest = session.exec(select(AdoptionEstimate).where(AdoptionEstimate.animal_id == animal.id)
                              .order_by(AdoptionEstimate.id.desc())).first()
        if latest and latest.model_version == model["model_version"] and latest.inputs == estimate.summary(features):
            bands[animal.id] = estimate.band(latest.score)
    return bands


REPEATED_SUBMIT_SECONDS = 30


@app.post("/admin/animals", dependencies=[Depends(validate_csrf)])
async def create_animal(
    session: SessionDep, organization: ActiveOrganization,
    name: Annotated[str, Form()], species: Annotated[str, Form()], facts: AnimalFacts,
    photo: UploadFile | None = File(None),
    story_title: Annotated[str, Form()] = "",
    story_body: Annotated[str, Form()] = "",
):
    """Register an animal; with a story title and text it also publishes the story in the same step."""
    name = checked("name", validate_text, name, t("field.animal_name"), 100)
    species = checked("species", validate_text, species, t("field.species"), 40)
    has_photo = photo is not None and bool(photo.filename)
    wants_story = bool(story_title.strip() or story_body.strip())
    if wants_story:
        story_title = checked("story_title", validate_text, story_title, t("field.title"), 180)
        story_body = checked("story_body", validate_text, story_body, t("field.story"), 10000)
        if settings.require_story_photo and not has_photo:
            raise RegistrationError("photo", t("err.story_needs_photo"))
    # The photo is read before touching the database: with no pause between the duplicate check and the writes,
    # two clicks on "publish" cannot both pass it.
    content = await read_photo(photo) if has_photo else b""
    if wants_story:
        repeated = session.exec(select(Story).join(Animal, Animal.id == Story.animal_id).where(
            Animal.organization_id == organization.id, Animal.name == name, Story.title == story_title,
            Animal.created_at >= utcnow() - timedelta(seconds=REPEATED_SUBMIT_SECONDS))).first()
        if repeated:
            return after_publishing(organization, repeated.slug)
    base = fit_slug(slugify(name), 100)
    slug, suffix = base, 2
    while session.exec(select(Animal).where(Animal.slug == slug)).first():
        slug, suffix = f"{base}-{suffix}", suffix + 1
    if wants_story and not (facts.get("description") or "").strip():
        # one form, one text: the story also serves as the description the adoption estimate reads
        facts = {**facts, "description": story_body[:1000]}
    animal = Animal(organization_id=organization.id, slug=slug, name=name, species=species, **facts)
    session.add(animal)
    session.commit()
    if has_photo:
        try:
            store_animal_photo(session, animal, content, photo.content_type)
        except HTTPException as error:
            # an unusable photo must not leave a half-made animal behind
            session.delete(animal)
            session.commit()
            raise RegistrationError("photo", error.detail, error.status_code)
    record_estimate(session, animal)
    if wants_story:
        story = make_story(session, organization, animal, story_title, story_body)
        return after_publishing(organization, story.slug)
    return RedirectResponse("/admin", status_code=303)


def after_publishing(organization: Organization, story_slug: str) -> RedirectResponse:
    """The public page answers 404 until the organization is approved, so a pending one goes back to its panel."""
    if organization.status in {"approved", "under_review"}:
        return RedirectResponse(f"/stories/{story_slug}", status_code=303)
    return RedirectResponse("/admin?published=pending", status_code=303)


def make_story(session: Session, organization: Organization, animal: Animal, title: str, body: str) -> Story:
    base = animal.slug
    slug, suffix = base, 2
    while session.exec(select(Story).where(Story.slug == slug)).first():
        slug, suffix = f"{base}-{suffix}", suffix + 1
    story = Story(
        organization_id=organization.id, animal_id=animal.id, slug=slug,
        title=title, body=body, published=True, published_at=utcnow(),
    )
    session.add(story)
    session.commit()
    return story


@app.post("/admin/animals/{animal_id}/details", dependencies=[Depends(validate_csrf)])
def edit_animal_details(animal_id: int, session: SessionDep, organization: ActiveOrganization, facts: AnimalFacts):
    animal = session.exec(select(Animal).where(Animal.id == animal_id, Animal.organization_id == organization.id)).first()
    if not animal:
        raise HTTPException(status_code=404, detail=t("err.animal_not_found"))
    for name, value in facts.items():
        setattr(animal, name, value)
    session.add(animal)
    session.commit()
    record_estimate(session, animal)
    return RedirectResponse("/admin", status_code=303)


def clean_photo(content: bytes) -> tuple[bytes, bytes]:
    """Re-encode an uploaded photo: orientation applied, all metadata (EXIF, GPS) dropped, RGB, max 1600 px, JPEG 82.

    Also returns a 480 px thumbnail made from the already cleaned image.
    """
    with Image.open(BytesIO(content)) as source:
        image = ImageOps.exif_transpose(source)  # applies the rotation, then the tag is gone
        image = image.convert("RGB")             # also flattens palette/alpha
    image.thumbnail((1600, 1600))
    out = BytesIO()
    image.save(out, format="JPEG", quality=82)   # no exif= argument: nothing is carried over
    small = image.copy()
    small.thumbnail((480, 480))
    thumb = BytesIO()
    small.save(thumb, format="JPEG", quality=82)
    return out.getvalue(), thumb.getvalue()


async def read_photo(photo: UploadFile) -> bytes:
    content = await photo.read(settings.max_upload_bytes + 1)
    await photo.close()
    return content


async def save_animal_photo(session: Session, animal: Animal, photo: UploadFile) -> None:
    """Validate, clean and store an uploaded photo for the animal (shared by the add form and the photo form)."""
    store_animal_photo(session, animal, await read_photo(photo), photo.content_type)


def store_animal_photo(session: Session, animal: Animal, content: bytes, content_type: str | None) -> None:
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=t("err.image_too_large"))
    if not content:
        raise HTTPException(status_code=400, detail=t("err.file_empty"))
    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()
            image_format = image.format
            width, height = image.size
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(status_code=400, detail=t("err.image_invalid"))
    if image_format not in ALLOWED_IMAGE_FORMATS or width < 1 or height < 1 or width * height > 25_000_000:
        raise HTTPException(status_code=400, detail=t("err.image_format"))
    expected_mime, extension = ALLOWED_IMAGE_FORMATS[image_format]
    if content_type not in {expected_mime, "application/octet-stream"}:
        raise HTTPException(status_code=400, detail=t("err.image_mime"))
    try:
        content, thumbnail = clean_photo(content)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(status_code=400, detail=t("err.image_invalid"))
    filename = f"{secrets.token_hex(16)}.jpg"
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    thumb_name = f"{filename[:-4]}_thumb.jpg"
    (settings.upload_dir / filename).write_bytes(content)
    (settings.upload_dir / thumb_name).write_bytes(thumbnail)
    animal.photo_path = f"/uploads/{filename}"
    session.add(animal)
    session.add(StoredFile(name=filename, content=content))
    session.add(StoredFile(name=thumb_name, content=thumbnail))
    try:
        session.commit()
    except Exception:
        session.rollback()
        for leftover in (filename, thumb_name):  # no orphan files if the database refused the whole save
            (settings.upload_dir / leftover).unlink(missing_ok=True)
        raise


@app.post("/admin/animals/{animal_id}/photo", dependencies=[Depends(validate_csrf)])
async def upload_animal_photo(
    animal_id: int, session: SessionDep,
    organization: ActiveOrganization, photo: UploadFile = File(...),
):
    animal = session.exec(select(Animal).where(Animal.id == animal_id, Animal.organization_id == organization.id)).first()
    if not animal:
        raise HTTPException(status_code=404, detail=t("err.animal_not_found"))
    await save_animal_photo(session, animal, photo)
    record_estimate(session, animal)
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/stories", dependencies=[Depends(validate_csrf)])
async def publish_story(
    session: SessionDep, organization: ActiveOrganization,
    animal_id: Annotated[int, Form()], title: Annotated[str, Form()], body: Annotated[str, Form()],
    photo: UploadFile | None = File(None),
):
    animal = session.exec(select(Animal).where(Animal.id == animal_id, Animal.organization_id == organization.id)).first()
    if not animal:
        raise HTTPException(status_code=404, detail=t("err.animal_not_found"))
    title = validate_text(title, t("field.title"), 180)
    body = validate_text(body, t("field.story"), 10000)
    existing = session.exec(select(Story).where(Story.animal_id == animal.id)).first()
    if existing:
        raise HTTPException(status_code=409, detail=t("err.story_exists"))
    if photo is not None and photo.filename:
        await save_animal_photo(session, animal, photo)
        record_estimate(session, animal)
    if settings.require_story_photo and animal.photo_path in (None, "", "/static/images/mel.svg"):
        raise HTTPException(status_code=400, detail=t("err.story_needs_photo"))
    story = make_story(session, organization, animal, title, body)
    return after_publishing(organization, story.slug)

@app.post("/admin/stories/{story_id}/edit", dependencies=[Depends(validate_csrf)])
def edit_story(
    story_id: int, session: SessionDep,
    organization: ActiveOrganization,
    title: Annotated[str, Form()], body: Annotated[str, Form()],
):
    story = session.exec(select(Story).where(
        Story.id == story_id, Story.organization_id == organization.id,
    )).first()
    if not story:
        raise HTTPException(status_code=404, detail=t("err.story_not_found"))
    story.title = validate_text(title, t("field.title"), 180)
    story.body = validate_text(body, t("field.story"), 10000)
    session.add(story)
    session.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/stories/{story_id}/unpublish", dependencies=[Depends(validate_csrf)])
def unpublish_story(
    story_id: int, session: SessionDep,
    organization: ActiveOrganization,
):
    story = session.exec(select(Story).where(
        Story.id == story_id, Story.organization_id == organization.id,
    )).first()
    if not story:
        raise HTTPException(status_code=404, detail=t("err.story_not_found"))
    story.published = False
    story.published_at = None
    session.add(story)
    session.commit()
    return RedirectResponse("/admin", status_code=303)



@app.post("/admin/stories/{story_id}/updates", dependencies=[Depends(validate_csrf)])
def create_story_update(
    story_id: int, session: SessionDep,
    organization: ActiveOrganization,
    body: Annotated[str, Form()],
):
    story = session.exec(select(Story).where(
        Story.id == story_id,
        Story.organization_id == organization.id,
    )).first()
    if not story:
        raise HTTPException(status_code=404, detail=t("err.story_not_found"))
    update = StoryUpdate(
        story_id=story.id,
        organization_id=organization.id,
        body=validate_text(body, t("field.update"), 5000),
    )
    session.add(update)
    session.commit()
    session.refresh(update)
    return RedirectResponse("/admin", status_code=303)
