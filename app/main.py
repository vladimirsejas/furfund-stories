import re
import secrets
from pathlib import Path
from typing import Annotated
from fastapi import FastAPI, Depends, Form, HTTPException, Request, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlmodel import Session
from app.config import BASE_DIR, settings
from app.database import engine, get_session, init_db
from app.models import Organization, Animal, Story, utcnow
from app.security import hash_password, verify_password, make_session_token, read_session_token

app = FastAPI(title="FurFund Stories", version="0.1.0")
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")
app.mount("/uploads", StaticFiles(directory=str(settings.upload_dir)), name="uploads")

SessionDep = Annotated[Session, Depends(get_session)]


@app.on_event("startup")
def on_startup() -> None:
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)
    init_db()
    # Optional first-run administrator; credentials are supplied only by environment.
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


@app.get("/", response_class=HTMLResponse)
def home(request: Request, session: SessionDep):
    # Public listings must keep the story, animal and organization in the same tenant.
    statement = (
        select(Story, Animal, Organization)
        .join(Animal, Animal.id == Story.animal_id)
        .join(Organization, Organization.id == Story.organization_id)
        .where(
            Story.published.is_(True),
            Animal.organization_id == Story.organization_id,
        )
        .order_by(Story.published_at.desc())
    )
    rows = session.exec(statement).all()
    items = [
        {"story": story, "animal": animal, "organization": organization}
        for story, animal, organization in rows
    ]
    return templates.TemplateResponse("home.html", {"request": request, "items": items})


@app.get("/health")
def health():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/stories/{slug}", response_class=HTMLResponse)
def public_story(slug: str, request: Request, session: SessionDep):
    # A published story is visible only when its linked animal belongs to
    # the same organization recorded on the story.
    statement = (
        select(Story, Animal, Organization)
        .join(Animal, Animal.id == Story.animal_id)
        .join(Organization, Organization.id == Story.organization_id)
        .where(
            Story.slug == slug,
            Story.published.is_(True),
            Animal.organization_id == Story.organization_id,
        )
    )
    row = session.exec(statement).first()
    if not row:
        raise HTTPException(status_code=404, detail="História não encontrada.")

    story, animal, organization = row
    return templates.TemplateResponse("story.html", {
        "request": request, "story": story, "animal": animal, "organization": organization,
        "canonical_url": str(request.url),
    })


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@app.post("/login")
def login(email: Annotated[str, Form()], password: Annotated[str, Form()], session: SessionDep):
    organization = session.exec(select(Organization).where(Organization.email == email.lower().strip())).first()
    if not organization or not verify_password(password, organization.password_hash):
        return RedirectResponse("/login?error=1", status_code=303)
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie(
        "furfund_session", make_session_token(organization.id),
        httponly=True, secure=settings.cookie_secure, samesite="lax", max_age=43200,
    )
    return response


@app.post("/logout")
def logout():
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie("furfund_session")
    return response


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request, session: SessionDep, organization: Annotated[Organization, Depends(current_organization)]):
    animals = session.exec(select(Animal).where(Animal.organization_id == organization.id)).all()
    stories = session.exec(select(Story).where(Story.organization_id == organization.id)).all()
    return templates.TemplateResponse("dashboard.html", {
        "request": request, "organization": organization, "animals": animals, "stories": stories,
    })


@app.post("/admin/organizations")
def create_organization(
    request: Request, session: SessionDep,
    name: Annotated[str, Form()], description: Annotated[str, Form()] = "",
    city: Annotated[str, Form()] = "", country: Annotated[str, Form()] = "",
    email: Annotated[str, Form()] = "", password: Annotated[str, Form()] = "",
):
    # Self-registration creates a separate organization account; no client-supplied owner IDs.
    email = email.lower().strip()
    if len(password) < 12:
        raise HTTPException(status_code=400, detail="A senha deve ter pelo menos 12 caracteres.")
    if session.exec(select(Organization).where(Organization.email == email)).first():
        raise HTTPException(status_code=409, detail="E-mail já cadastrado.")
    base = slugify(name)
    slug = base
    suffix = 2
    while session.exec(select(Organization).where(Organization.slug == slug)).first():
        slug = f"{base}-{suffix}"
        suffix += 1
    organization = Organization(
        slug=slug, name=name.strip(), description=description.strip(),
        city=city.strip(), country=country.strip(), email=email, password_hash=hash_password(password),
    )
    session.add(organization)
    session.commit()
    session.refresh(organization)
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie("furfund_session", make_session_token(organization.id), httponly=True,
                        secure=settings.cookie_secure, samesite="lax", max_age=43200)
    return response


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})


@app.post("/admin/animals")
def create_animal(
    session: SessionDep,
    organization: Annotated[Organization, Depends(current_organization)],
    name: Annotated[str, Form()], species: Annotated[str, Form()],
):
    base = slugify(name)
    slug = base
    suffix = 2
    while session.exec(select(Animal).where(Animal.slug == slug)).first():
        slug = f"{base}-{suffix}"
        suffix += 1
    animal = Animal(organization_id=organization.id, slug=slug, name=name.strip(), species=species.strip())
    session.add(animal)
    session.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/animals/{animal_id}/photo")
async def upload_animal_photo(
    animal_id: int, session: SessionDep,
    organization: Annotated[Organization, Depends(current_organization)],
    photo: UploadFile = File(...),
):
    animal = session.exec(select(Animal).where(Animal.id == animal_id, Animal.organization_id == organization.id)).first()
    if not animal:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    allowed = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
    if photo.content_type not in allowed:
        raise HTTPException(status_code=400, detail="Envie uma imagem JPG, PNG ou WEBP.")
    content = await photo.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="A imagem deve ter no máximo 5 MB.")
    if not content:
        raise HTTPException(status_code=400, detail="Arquivo vazio.")
    filename = f"{secrets.token_hex(16)}{allowed[photo.content_type]}"
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    (settings.upload_dir / filename).write_bytes(content)
    animal.photo_path = f"/uploads/{filename}"
    session.add(animal)
    session.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/stories")
def publish_story(
    session: SessionDep,
    organization: Annotated[Organization, Depends(current_organization)],
    animal_id: Annotated[int, Form()], title: Annotated[str, Form()],
    body: Annotated[str, Form()],
):
    animal = session.exec(select(Animal).where(Animal.id == animal_id, Animal.organization_id == organization.id)).first()
    if not animal:
        raise HTTPException(status_code=404, detail="Animal não encontrado.")
    existing = session.exec(select(Story).where(Story.animal_id == animal.id)).first()
    if existing:
        raise HTTPException(status_code=409, detail="Este animal já possui uma história nesta versão.")
    base = animal.slug
    slug = base
    suffix = 2
    while session.exec(select(Story).where(Story.slug == slug)).first():
        slug = f"{base}-{suffix}"
        suffix += 1
    story = Story(
        organization_id=organization.id, animal_id=animal.id, slug=slug,
        title=title.strip(), body=body.strip(), published=True, published_at=utcnow(),
    )
    session.add(story)
    session.commit()
    return RedirectResponse(f"/stories/{slug}", status_code=303)
