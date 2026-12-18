import hmac
import re
import secrets
from contextlib import asynccontextmanager
from io import BytesIO
from typing import Annotated

from fastapi import FastAPI, Depends, Form, HTTPException, Request, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image, UnidentifiedImageError
from sqlmodel import Session, select

from app.config import BASE_DIR, settings
from app.database import engine, get_session, init_db
from app.models import Organization, Animal, Story, StoryUpdate, utcnow
from app.security import hash_password, verify_password, make_session_token, read_session_token

CSRF_COOKIE = "furfund_csrf"
ALLOWED_IMAGE_FORMATS = {"JPEG": ("image/jpeg", ".jpg"), "PNG": ("image/png", ".png"), "WEBP": ("image/webp", ".webp")}


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)
    init_db()
    if settings.bootstrap_email and settings.bootstrap_password:
        with Session(engine) as session:
            existing = session.exec(select(Organization).where(Organization.email == settings.bootstrap_email)).first()
            if not existing:
                session.add(Organization(
                    slug="organizacao-demo", name="FurFund Stories Demo",
                    description="Organização demonstrativa para testar a publicação.",
                    city="Rio Claro", country="Brasil", email=settings.bootstrap_email,
                    password_hash=hash_password(settings.bootstrap_password),
                ))
                session.commit()
    yield


app = FastAPI(title="FurFund Stories", version="0.1.0", lifespan=lifespan)
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")
# The upload directory is created during application lifespan; defer the
# directory check so importing the ASGI app remains safe in clean test/CI runs.
app.mount("/uploads", StaticFiles(directory=str(settings.upload_dir), check_dir=False), name="uploads")
SessionDep = Annotated[Session, Depends(get_session)]


def render_template(request: Request, template: str, context: dict, *, status_code: int = 200):
    csrf = request.cookies.get(CSRF_COOKIE) or secrets.token_urlsafe(32)
    response = templates.TemplateResponse(template, {**context, "request": request, "csrf_token": csrf}, status_code=status_code)
    if not request.cookies.get(CSRF_COOKIE):
        response.set_cookie(
            CSRF_COOKIE, csrf, httponly=True, secure=settings.cookie_secure,
            samesite="strict", max_age=43200, path="/",
        )
    return response


def validate_csrf(request: Request, csrf_token: Annotated[str, Form()]) -> None:
    cookie_token = request.cookies.get(CSRF_COOKIE, "")
    if not cookie_token or not csrf_token or not hmac.compare_digest(cookie_token, csrf_token):
        raise HTTPException(status_code=403, detail="Token CSRF inválido. Atualize a página e tente novamente.")


CsrfDep = Annotated[None, Depends(validate_csrf)]


def current_organization(request: Request, session: SessionDep) -> Organization:
    token = request.cookies.get("furfund_session")
    organization_id = read_session_token(token) if token else None
    if organization_id is None:
        raise HTTPException(status_code=401, detail="Autenticação necessária.")
    organization = session.get(Organization, organization_id)
    if not organization:
        raise HTTPException(status_code=401, detail="Sessão inválida.")
    return organization


def slugify(value: str) -> str:
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or secrets.token_hex(4)


def validate_text(value: str, field: str, maximum: int, *, minimum: int = 1) -> str:
    cleaned = value.strip()
    if not minimum <= len(cleaned) <= maximum:
        raise HTTPException(status_code=400, detail=f"{field}: informe entre {minimum} e {maximum} caracteres.")
    return cleaned


@app.get("/", response_class=HTMLResponse)
def home(request: Request, session: SessionDep):
    statement = (
        select(Story, Animal, Organization)
        .join(Animal, Animal.id == Story.animal_id)
        .join(Organization, Organization.id == Story.organization_id)
        .where(Story.published.is_(True), Animal.organization_id == Story.organization_id)
        .order_by(Story.published_at.desc())
    )
    rows = session.exec(statement).all()
    items = [{"story": story, "animal": animal, "organization": organization} for story, animal, organization in rows]
    return render_template(request, "home.html", {"items": items})


@app.get("/health")
def health():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/stories/{slug}", response_class=HTMLResponse)
def public_story(slug: str, request: Request, session: SessionDep):
    statement = (
        select(Story, Animal, Organization)
        .join(Animal, Animal.id == Story.animal_id)
        .join(Organization, Organization.id == Story.organization_id)
        .where(Story.slug == slug, Story.published.is_(True), Animal.organization_id == Story.organization_id)
    )
    row = session.exec(statement).first()
    if not row:
        raise HTTPException(status_code=404, detail="História não encontrada.")
    story, animal, organization = row
    updates = session.exec(
        select(StoryUpdate)
        .where(StoryUpdate.story_id == story.id, StoryUpdate.organization_id == organization.id)
        .order_by(StoryUpdate.created_at.desc(), StoryUpdate.id.desc())
    ).all()
    return render_template(request, "story.html", {
        "story": story, "animal": animal, "organization": organization,
        "updates": updates, "canonical_url": str(request.url),
    })


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return render_template(request, "login.html", {"error": None})


@app.post("/login", dependencies=[Depends(validate_csrf)])
def login(email: Annotated[str, Form()], password: Annotated[str, Form()], session: SessionDep):
    normalized_email = email.strip().lower()
    organization = session.exec(select(Organization).where(Organization.email == normalized_email)).first()
    if not organization or not verify_password(password, organization.password_hash):
        return RedirectResponse("/login?error=1", status_code=303)
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie(
        "furfund_session", make_session_token(organization.id), httponly=True,
        secure=settings.cookie_secure, samesite="lax", max_age=43200, path="/",
    )
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


@app.post("/logout", dependencies=[Depends(validate_csrf)])
def logout():
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie("furfund_session", path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request, session: SessionDep, organization: Annotated[Organization, Depends(current_organization)]):
    animals = session.exec(select(Animal).where(Animal.organization_id == organization.id)).all()
    stories = session.exec(select(Story).where(Story.organization_id == organization.id)).all()
    return render_template(request, "dashboard.html", {"organization": organization, "animals": animals, "stories": stories})


@app.post("/admin/organizations", dependencies=[Depends(validate_csrf)])
def create_organization(
    session: SessionDep, name: Annotated[str, Form()], description: Annotated[str, Form()] = "",
    city: Annotated[str, Form()] = "", country: Annotated[str, Form()] = "",
    email: Annotated[str, Form()] = "", password: Annotated[str, Form()] = "",
):
    name = validate_text(name, "Nome", 160)
    city = validate_text(city, "Cidade", 120)
    country = validate_text(country, "País", 120)
    description = validate_text(description, "Descrição", 2000, minimum=0)
    email = email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=400, detail="E-mail inválido.")
    if len(password) < 12 or len(password) > 128:
        raise HTTPException(status_code=400, detail="A senha deve ter entre 12 e 128 caracteres.")
    if session.exec(select(Organization).where(Organization.email == email)).first():
        raise HTTPException(status_code=409, detail="E-mail já cadastrado.")
    base = slugify(name)
    slug, suffix = base, 2
    while session.exec(select(Organization).where(Organization.slug == slug)).first():
        slug, suffix = f"{base}-{suffix}", suffix + 1
    organization = Organization(
        slug=slug, name=name, description=description, city=city, country=country,
        email=email, password_hash=hash_password(password),
    )
    session.add(organization)
    session.commit()
    session.refresh(organization)
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie("furfund_session", make_session_token(organization.id), httponly=True,
                        secure=settings.cookie_secure, samesite="lax", max_age=43200, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return render_template(request, "register.html", {})


@app.post("/admin/animals", dependencies=[Depends(validate_csrf)])
def create_animal(
    session: SessionDep, organization: Annotated[Organization, Depends(current_organization)],
    name: Annotated[str, Form()], species: Annotated[str, Form()],
):
    name = validate_text(name, "Nome do animal", 100)
    species = validate_text(species, "Espécie", 40)
    base = slugify(name)
    slug, suffix = base, 2
    while session.exec(select(Animal).where(Animal.slug == slug)).first():
        slug, suffix = f"{base}-{suffix}", suffix + 1
    animal = Animal(organization_id=organization.id, slug=slug, name=name, species=species)
    session.add(animal)
    session.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/animals/{animal_id}/photo", dependencies=[Depends(validate_csrf)])
async def upload_animal_photo(
    animal_id: int, session: SessionDep,
    organization: Annotated[Organization, Depends(current_organization)], photo: UploadFile = File(...),
):
    animal = session.exec(select(Animal).where(Animal.id == animal_id, Animal.organization_id == organization.id)).first()
    if not animal:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    content = await photo.read(settings.max_upload_bytes + 1)
    await photo.close()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="A imagem deve ter no máximo 5 MB.")
    if not content:
        raise HTTPException(status_code=400, detail="Arquivo vazio.")
    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()
            image_format = image.format
            width, height = image.size
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=400, detail="O arquivo não contém uma imagem válida.")
    if image_format not in ALLOWED_IMAGE_FORMATS or width < 1 or height < 1 or width * height > 25_000_000:
        raise HTTPException(status_code=400, detail="Formato ou dimensões de imagem não permitidos.")
    expected_mime, extension = ALLOWED_IMAGE_FORMATS[image_format]
    if photo.content_type not in {expected_mime, "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="O tipo declarado não corresponde à imagem.")
    filename = f"{secrets.token_hex(16)}{extension}"
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    (settings.upload_dir / filename).write_bytes(content)
    animal.photo_path = f"/uploads/{filename}"
    session.add(animal)
    session.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/stories", dependencies=[Depends(validate_csrf)])
def publish_story(
    session: SessionDep, organization: Annotated[Organization, Depends(current_organization)],
    animal_id: Annotated[int, Form()], title: Annotated[str, Form()], body: Annotated[str, Form()],
):
    animal = session.exec(select(Animal).where(Animal.id == animal_id, Animal.organization_id == organization.id)).first()
    if not animal:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    title = validate_text(title, "Título", 180)
    body = validate_text(body, "História", 10000)
    existing = session.exec(select(Story).where(Story.animal_id == animal.id)).first()
    if existing:
        raise HTTPException(status_code=409, detail="Este animal já possui uma história nesta versão.")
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
    return RedirectResponse(f"/stories/{slug}", status_code=303)

@app.post("/admin/stories/{story_id}/edit", dependencies=[Depends(validate_csrf)])
def edit_story(
    story_id: int, session: SessionDep,
    organization: Annotated[Organization, Depends(current_organization)],
    title: Annotated[str, Form()], body: Annotated[str, Form()],
):
    story = session.exec(select(Story).where(
        Story.id == story_id, Story.organization_id == organization.id,
    )).first()
    if not story:
        raise HTTPException(status_code=404, detail="História não encontrada.")
    story.title = validate_text(title, "Título", 180)
    story.body = validate_text(body, "História", 10000)
    session.add(story)
    session.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/stories/{story_id}/unpublish", dependencies=[Depends(validate_csrf)])
def unpublish_story(
    story_id: int, session: SessionDep,
    organization: Annotated[Organization, Depends(current_organization)],
):
    story = session.exec(select(Story).where(
        Story.id == story_id, Story.organization_id == organization.id,
    )).first()
    if not story:
        raise HTTPException(status_code=404, detail="História não encontrada.")
    story.published = False
    story.published_at = None
    session.add(story)
    session.commit()
    return RedirectResponse("/admin", status_code=303)



@app.post("/admin/stories/{story_id}/updates", dependencies=[Depends(validate_csrf)])
def create_story_update(
    story_id: int, session: SessionDep,
    organization: Annotated[Organization, Depends(current_organization)],
    body: Annotated[str, Form()],
):
    story = session.exec(select(Story).where(
        Story.id == story_id,
        Story.organization_id == organization.id,
    )).first()
    if not story:
        raise HTTPException(status_code=404, detail="História não encontrada.")
    update = StoryUpdate(
        story_id=story.id,
        organization_id=organization.id,
        body=validate_text(body, "Atualização", 5000),
    )
    session.add(update)
    session.commit()
    session.refresh(update)
    return RedirectResponse("/admin", status_code=303)
