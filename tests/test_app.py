import pytest

from sqlmodel import select
from app.main import app
from app.models import Organization, Animal, Story, utcnow
from app.security import hash_password, make_session_token


def create_org(session, email, name):
    org = Organization(slug=name.lower(), name=name, description="Projeto local", city="Rio Claro",
                       country="Brasil", email=email, password_hash=hash_password("senha-segura-123"))
    session.add(org)
    session.commit()
    session.refresh(org)
    return org


def test_app_initializes_and_health_works(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["version"] == "0.1.0"


def test_tables_are_created(client):
    from app.database import SQLModel
    assert {"organization", "animal", "story"}.issubset(set(SQLModel.metadata.tables))


def test_organization_registration(client):
    response = client.post("/admin/organizations", data={
        "name": "Abrigo Esperança", "description": "Cuidamos de animais.",
        "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "email": "abrigo@example.org",
        "password": "senha-segura-123", "country_code": "BR", "registration_number": "11222333000181",
    }, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin"
    assert "furfund_session" in response.cookies


def test_animal_registration(client):
    response = client.post("/admin/organizations", data={
        "name": "Abrigo A", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181",
        "email": "a@example.org", "password": "senha-segura-123",
    })
    assert response.status_code == 303
    response = client.post("/admin/animals", data={"name": "Mel", "species": "Cão"}, follow_redirects=False)
    assert response.status_code == 303
    page = client.get("/admin")
    assert "Mel" in page.text


def test_story_publication_and_public_access(client):
    client.post("/admin/organizations", data={
        "name": "Amigos dos Animais", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181",
        "email": "amigos@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    response = client.post("/admin/stories", data={
        "animal_id": 1, "title": "A história da Mel",
        "body": "Mel aguarda uma família e recebe cuidados todos os dias.",
    }, follow_redirects=False)
    assert response.status_code == 303
    page = client.get("/stories/mel")
    assert page.status_code == 200
    assert "A história da Mel" in page.text
    assert "Mel aguarda uma família" in page.text
    assert "Amigos dos Animais" in page.text


def test_organizations_are_isolated(client):
    client.post("/admin/organizations", data={
        "name": "Abrigo Um", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181",
        "email": "um@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    client.post("/logout")
    client.post("/admin/organizations", data={
        "name": "Abrigo Dois", "city": "Limeira", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181",
        "email": "dois@example.org", "password": "senha-segura-123",
    })
    response = client.post("/admin/stories", data={
        "animal_id": 1, "title": "História indevida", "body": "Não deve publicar.",
    })
    assert response.status_code == 404
    assert "Mel" not in client.get("/admin").text


def test_admin_operations_require_authentication(client):
    assert client.get("/admin").status_code == 401
    assert client.post("/admin/animals", data={"name": "Mel", "species": "Cão"}).status_code == 401
    assert client.post("/admin/stories", data={"animal_id": 1, "title": "X", "body": "Y"}).status_code == 401


def test_public_story_rejects_animal_from_another_organization(client):
    from app.database import get_session
    from app.models import Organization, Animal, Story, utcnow
    from app.security import hash_password
    from sqlmodel import Session

    # Create two organizations and deliberately create an inconsistent story
    # link to simulate a corrupted or legacy database record.
    db_session = next(app.dependency_overrides[get_session]())
    try:
        first = Organization(
            slug="abrigo-a", name="Abrigo A", city="Rio Claro", country="Brasil",
            email="a@example.org", password_hash=hash_password("senha-segura-123"),
        )
        second = Organization(
            slug="abrigo-b", name="Abrigo B", city="Limeira", country="Brasil",
            email="b@example.org", password_hash=hash_password("senha-segura-123"),
        )
        db_session.add(first)
        db_session.add(second)
        db_session.commit()
        db_session.refresh(first)
        db_session.refresh(second)

        animal = Animal(
            organization_id=first.id, slug="animal-abrigo-a", name="Mel", species="Cão",
        )
        db_session.add(animal)
        db_session.commit()
        db_session.refresh(animal)

        story = Story(
            organization_id=second.id, animal_id=animal.id, slug="historia-inconsistente",
            title="História inconsistente", body="Não deve ser exibida.",
            published=True, published_at=utcnow(),
        )
        db_session.add(story)
        db_session.commit()
    finally:
        db_session.close()

    response = client.get("/stories/historia-inconsistente")
    assert response.status_code == 404


def test_public_home_excludes_story_with_cross_organization_animal(client):
    from app.database import get_session
    from app.models import utcnow

    db_session = next(app.dependency_overrides[get_session]())
    try:
        first = Organization(
            slug="abrigo-c", name="Abrigo C", city="Rio Claro", country="Brasil",
            email="c@example.org", password_hash=hash_password("senha-segura-123"),
        )
        second = Organization(
            slug="abrigo-d", name="Abrigo D", city="Limeira", country="Brasil",
            email="d@example.org", password_hash=hash_password("senha-segura-123"),
        )
        db_session.add(first)
        db_session.add(second)
        db_session.commit()
        db_session.refresh(first)
        db_session.refresh(second)

        animal = Animal(
            organization_id=first.id, slug="animal-abrigo-c", name="Luna", species="Gato",
        )
        db_session.add(animal)
        db_session.commit()
        db_session.refresh(animal)

        story = Story(
            organization_id=second.id, animal_id=animal.id, slug="luna-inconsistente",
            title="Luna", body="História que deve ficar fora da página inicial.",
            published=True, published_at=utcnow(),
        )
        db_session.add(story)
        db_session.commit()
    finally:
        db_session.close()

    response = client.get("/")
    assert response.status_code == 200
    assert "História que deve ficar fora" not in response.text


def test_home_has_translated_social_preview_metadata(client):
    response = client.get("/", cookies={"lang": "pt"})
    assert response.status_code == 200
    assert '<meta name="description" content="Histórias de animais que esperam por ajuda">' in response.text
    assert '<meta property="og:title" content="Histórias de animais que esperam por ajuda — FurFund Stories">' in response.text
    assert '<meta property="og:description" content="Histórias de animais que esperam por ajuda">' in response.text
    assert '<meta property="og:type" content="website">' in response.text
    # The home page carries the brand illustration as its preview image.
    assert '<meta property="og:image" content="http://testserver/static/brand/logo-ilustracao.png">' in response.text
    assert '<meta name="twitter:card" content="summary_large_image">' in response.text



def test_error_page_uses_shared_site_layout_and_home_link(client):
    response = client.get("/stories/missing", headers={"Accept": "text/html"})
    assert response.status_code == 404
    assert 'class="site-header"' in response.text
    assert 'class="site-footer"' in response.text
    assert 'href="/">Back to home</a>' in response.text



@pytest.mark.parametrize("code", ["pt", "de"])
def test_browser_duplicate_email_shows_translated_detail(client, code):
    from app.i18n import TRANSLATIONS

    data = {
        "name": "Abrigo Original", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181",
        "email": "duplicado@example.org", "password": "senha-segura-123",
    }
    assert client.post("/admin/organizations", data=data).status_code == 303
    response = client.post(
        "/admin/organizations", data={**data, "name": "Outro Abrigo"},
        cookies={"lang": code}, headers={"Accept": "text/html"},
    )
    assert response.status_code == 409
    assert TRANSLATIONS[code]["err.email_taken"] in response.text
    assert TRANSLATIONS[code]["error.generic"] not in response.text


@pytest.mark.parametrize("code", ["pt", "de"])
def test_browser_short_password_shows_translated_detail(client, code):
    from app.i18n import TRANSLATIONS

    response = client.post(
        "/admin/organizations",
        data={
            "name": "Abrigo Senha Curta", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181",
            "email": "senha-curta@example.org", "password": "curta",
        },
        cookies={"lang": code}, headers={"Accept": "text/html"},
    )
    assert response.status_code == 400
    assert TRANSLATIONS[code]["err.password_length"] in response.text
    assert TRANSLATIONS[code]["error.generic"] not in response.text


@pytest.mark.parametrize("code", ["pt", "de"])
def test_browser_large_image_shows_translated_detail(client, code):
    from app.i18n import TRANSLATIONS

    created = client.post("/admin/organizations", data={
        "name": "Abrigo Foto", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181",
        "email": "foto@example.org", "password": "senha-segura-123",
    })
    assert created.status_code == 303
    animal = client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    assert animal.status_code == 303
    response = client.post(
        "/admin/animals/1/photo",
        files={"photo": ("grande.jpg", b"x" * (5 * 1024 * 1024 + 1), "image/jpeg")},
        cookies={"lang": code}, headers={"Accept": "text/html"},
    )
    assert response.status_code == 413
    assert TRANSLATIONS[code]["err.image_too_large"] in response.text
    assert TRANSLATIONS[code]["error.generic"] not in response.text


def test_unexpected_500_browser_page_hides_exception_text():
    import asyncio
    from starlette.requests import Request
    from app.main import unexpected_error_handler

    request = Request({
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1", "method": "GET", "scheme": "http",
        "path": "/", "raw_path": b"/", "query_string": b"",
        "headers": [(b"accept", b"text/html"), (b"cookie", b"lang=pt")],
        "server": ("testserver", 80), "client": ("testclient", 50000),
    })
    response = asyncio.run(unexpected_error_handler(
        request, RuntimeError("SEGREDO-TECNICO-NAO-EXIBIR"),
    ))
    body = response.body.decode("utf-8")
    assert response.status_code == 500
    assert "SEGREDO-TECNICO-NAO-EXIBIR" not in body



def _publish_story_for_local_help(client, city="Rio Claro"):
    registered = client.post("/admin/organizations", data={
        "name": "Abrigo Ajuda Local", "city": city, "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181",
        "email": "ajuda-local@example.org", "password": "senha-segura-123",
    })
    assert registered.status_code == 303
    animal = client.post("/admin/animals", data={"name": "Luna", "species": "Gato"})
    assert animal.status_code == 303
    published = client.post("/admin/stories", data={
        "animal_id": 1, "title": "A história de Luna", "body": "Luna espera por uma família."
    }, follow_redirects=False)
    assert published.status_code == 303
    return "/stories/luna"


def test_story_local_help_box_appears_when_organization_has_city(client):
    path = _publish_story_for_local_help(client)
    response = client.get(path, cookies={"lang": "pt"})
    assert response.status_code == 200
    assert "Quer ajudar de outro jeito?" in response.text
    assert "Procure perto de Rio Claro" in response.text
    assert 'target="_blank" rel="noopener noreferrer"' in response.text
    assert "Casas de ração" in response.text
    assert "Veterinários" in response.text


def test_story_local_help_has_no_near_animal_links_without_organization_city(client):
    path = _publish_story_for_local_help(client)
    from app.database import get_session
    from app.models import Organization

    db_session = next(app.dependency_overrides[get_session]())
    try:
        organization = db_session.exec(select(Organization)).first()
        organization.city = ""
        db_session.add(organization)
        db_session.commit()
    finally:
        db_session.close()

    response = client.get(path, cookies={"lang": "pt"})
    assert response.status_code == 200
    # The visitor can still choose any country; only the "near the animal" links disappear.
    assert "Ou procure perto de você" in response.text
    assert "Procure perto de" not in response.text
    chosen = client.get(path + "?help_country=JP&help_city=Osaka", cookies={"lang": "pt"})
    assert "Osaka, Japão" in chosen.text and "google.com/maps/search" in chosen.text
    assert "google.com/maps/search/" not in response.text


def test_story_local_help_map_query_is_url_encoded_from_organization_location(client):
    from html import unescape
    from urllib.parse import quote_plus

    path = _publish_story_for_local_help(client, city="São José dos Campos")
    response = client.get(path, cookies={"lang": "pt"})
    expected = quote_plus("casa de ração São José dos Campos, Brasil")
    html = unescape(response.text)
    assert f"https://www.google.com/maps/search/?api=1&query={expected}" in html
    assert "google.com/maps/search/?api=1&query=" in html


def _tiny_jpeg() -> bytes:
    from io import BytesIO
    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (40, 30), (200, 150, 90)).save(buffer, "JPEG")
    return buffer.getvalue()


def _register_photo_org(client, email):
    created = client.post("/admin/organizations", data={
        "name": "Abrigo Foto Junto", "city": "Rio Claro", "country": "Brasil", "country_code": "BR",
        "registration_number": "11222333000181", "email": email, "password": "senha-segura-123",
    })
    assert created.status_code == 303


def test_add_animal_form_accepts_photo_together_with_the_animal(client):
    _register_photo_org(client, "foto-junto@example.org")
    response = client.post(
        "/admin/animals", data={"name": "Mel", "species": "Dog"},
        files={"photo": ("mel.jpg", _tiny_jpeg(), "image/jpeg")},
    )
    assert response.status_code == 303
    from app.database import get_session
    from app.main import app
    from app.models import Animal
    from sqlmodel import select

    session = next(app.dependency_overrides.get(get_session, get_session)())
    animal = session.exec(select(Animal).where(Animal.name == "Mel")).first()
    assert animal.photo_path.startswith("/uploads/") and animal.photo_path.endswith(".jpg")


def test_add_animal_form_photo_is_optional_and_invalid_photo_is_rejected(client):
    _register_photo_org(client, "foto-opcional@example.org")
    assert client.post("/admin/animals", data={"name": "Sem Foto", "species": "Dog"}).status_code == 303
    empty = client.post("/admin/animals", data={"name": "Vazio", "species": "Dog"},
                        files={"photo": ("", b"", "application/octet-stream")})
    assert empty.status_code == 303
    bad = client.post("/admin/animals", data={"name": "Falso", "species": "Dog"},
                      files={"photo": ("falso.jpg", b"isto nao e imagem", "image/jpeg")})
    assert bad.status_code == 400


def _org_form(email, **extra):
    return {"name": "Abrigo Dois Emails", "city": "Rio Claro", "country": "Brasil", "country_code": "BR",
            "registration_number": "11222333000181", "email": email, "password": "senha-segura-123", **extra}


def test_registration_rejects_two_different_emails_and_accepts_equal_ones(client):
    from app.i18n import TRANSLATIONS

    wrong = client.post("/admin/organizations", data=_org_form("a@example.org", email_confirm="b@example.org"),
                        cookies={"lang": "pt"}, headers={"Accept": "text/html"})
    assert wrong.status_code == 400
    assert TRANSLATIONS["pt"]["err.email_mismatch"] in wrong.text
    ok = client.post("/admin/organizations", data=_org_form("a@example.org", email_confirm=" A@Example.org "))
    assert ok.status_code == 303


def test_register_and_login_pages_have_email_confirmation_and_show_password(client):
    register = client.get("/register").text
    assert 'name="email_confirm"' in register and "data-toggle-password" in register
    assert "/static/js/password-toggle.js" in register
    login = client.get("/login").text
    assert "data-toggle-password" in login and "/static/js/password-toggle.js" in login
    assert client.get("/static/js/password-toggle.js").status_code == 200


def test_story_requires_a_photo_unless_the_animal_already_has_one(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "require_story_photo", True)
    _register_photo_org(client, "historia-foto@example.org")
    assert client.post("/admin/animals", data={"name": "Rex", "species": "Dog"}).status_code == 303
    story = {"animal_id": "1", "title": "Rex espera", "body": "Rex procura uma familia."}
    blocked = client.post("/admin/stories", data=story, cookies={"lang": "pt"}, headers={"Accept": "text/html"})
    assert blocked.status_code == 400
    from app.i18n import TRANSLATIONS
    assert TRANSLATIONS["pt"]["err.story_needs_photo"] in blocked.text
    published = client.post("/admin/stories", data=story, files={"photo": ("rex.jpg", _tiny_jpeg(), "image/jpeg")})
    assert published.status_code == 303 and published.headers["location"].startswith("/stories/")


def test_story_publishes_without_new_photo_when_animal_already_has_one(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "require_story_photo", True)
    _register_photo_org(client, "historia-ja-tem@example.org")
    created = client.post("/admin/animals", data={"name": "Bia", "species": "Dog"},
                          files={"photo": ("bia.jpg", _tiny_jpeg(), "image/jpeg")})
    assert created.status_code == 303
    published = client.post("/admin/stories", data={"animal_id": "1", "title": "Bia", "body": "Bia e docil."})
    assert published.status_code == 303


_FACTS = {"age_months": "12", "sex": "1", "size": "2", "fur_length": "1", "vaccinated": "1", "dewormed": "1",
          "sterilized": "2", "health": "1", "mixed_breed": "1"}


def test_one_form_registers_animal_photo_story_and_feeds_the_estimate(client, monkeypatch):
    from app.config import settings
    from app.database import get_session
    from app.main import app as fastapi_app
    from app.models import AdoptionEstimate, Animal, Story
    from sqlmodel import select

    monkeypatch.setattr(settings, "require_story_photo", True)
    _register_photo_org(client, "formulario-unico@example.org")
    response = client.post(
        "/admin/animals",
        data={"name": "Zeus", "species": "Dog", "story_title": "Zeus procura uma familia",
              "story_body": "Zeus e um cachorro grande, calmo e muito carinhoso com criancas.", **_FACTS},
        files={"photo": ("zeus.jpg", _tiny_jpeg(), "image/jpeg")},
    )
    assert response.status_code == 303 and response.headers["location"] == "/stories/zeus"
    session = next(fastapi_app.dependency_overrides[get_session]())
    animal = session.exec(select(Animal).where(Animal.slug == "zeus")).one()
    story = session.exec(select(Story).where(Story.animal_id == animal.id)).one()
    assert animal.photo_path.startswith("/uploads/") and story.published
    assert "calmo" in animal.description  # the story text feeds the description the AI reads
    stored = session.exec(select(AdoptionEstimate).where(AdoptionEstimate.animal_id == animal.id)).all()
    assert len(stored) == 1  # the AI estimate exists right after the single step, photo counted
    page = client.get("/stories/zeus")
    assert page.status_code == 200 and "Zeus procura uma familia" in page.text and animal.photo_path in page.text
    assert "Zeus" in client.get("/").text  # and it is on the public list
    dashboard = client.get("/admin").text
    assert 'name="story_title"' in dashboard and 'action="/admin/stories"' not in dashboard


def test_one_form_without_photo_is_refused_and_leaves_no_half_made_animal(client, monkeypatch):
    from app.config import settings
    from app.database import get_session
    from app.main import app as fastapi_app
    from app.models import Animal
    from sqlmodel import select

    monkeypatch.setattr(settings, "require_story_photo", True)
    _register_photo_org(client, "formulario-sem-foto@example.org")
    blocked = client.post("/admin/animals", data={"name": "Luna", "species": "Cat",
                                                  "story_title": "Luna", "story_body": "Luna e timida."})
    assert blocked.status_code == 400
    bad = client.post("/admin/animals", data={"name": "Nina", "species": "Cat",
                                              "story_title": "Nina", "story_body": "Nina e doce."},
                      files={"photo": ("x.jpg", b"not an image", "image/jpeg")})
    assert bad.status_code == 400
    session = next(fastapi_app.dependency_overrides[get_session]())
    assert session.exec(select(Animal)).all() == []


def test_demo_mode_auto_approves_independent_protector_but_normal_mode_does_not(client, monkeypatch):
    from app.config import settings
    from app.database import get_session
    from app.main import app as fastapi_app
    from app.models import Organization
    from sqlmodel import select

    def register(email):
        data = {"name": "Protetora Demo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR",
                "registration_kind": "independent", "email": email, "password": "senha-segura-123",
                "reference_url": "https://exemplo.org/perfil", "reference_note": "Protetora independente que cuida de caes resgatados em Rio Claro, demonstracao."}
        return client.post("/admin/organizations", data=data)

    monkeypatch.setattr(settings, "demo_mode", False)
    assert register("independente-normal@example.org").status_code == 303
    monkeypatch.setattr(settings, "demo_mode", True)
    assert register("independente-demo@example.org").status_code == 303
    session = next(fastapi_app.dependency_overrides[get_session]())
    status = {o.email: o.status for o in session.exec(select(Organization)).all()}
    assert status["independente-normal@example.org"] == "pending"
    assert status["independente-demo@example.org"] == "approved"


def test_login_page_explains_wrong_password_and_blocking_in_plain_words(client, monkeypatch):
    from app import security
    from app.config import settings
    from app.i18n import TRANSLATIONS

    security._login_failures.clear()
    monkeypatch.setattr(settings, "demo_mode", False)
    wrong = client.get("/login?error=1", cookies={"lang": "pt"})
    assert TRANSLATIONS["pt"]["login.error_bad"] in wrong.text
    assert "alert" not in client.get("/login").text.split("<form")[0]
    for _ in range(5):
        client.post("/login", data={"email": "nao@existe.org", "password": "senha-errada-123"})
    blocked = client.post("/login", data={"email": "nao@existe.org", "password": "senha-errada-123"})
    assert blocked.headers["location"] == "/login?error=blocked"
    assert TRANSLATIONS["pt"]["login.error_blocked"] in client.get("/login?error=blocked", cookies={"lang": "pt"}).text
    security._login_failures.clear()


def test_demo_mode_never_blocks_login(client, monkeypatch):
    from app import security
    from app.config import settings

    security._login_failures.clear()
    monkeypatch.setattr(settings, "demo_mode", True)
    for _ in range(30):
        response = client.post("/login", data={"email": "nao@existe.org", "password": "senha-errada-123"})
        assert response.headers["location"] == "/login?error=1"  # never blocked, however many mistakes
    security._login_failures.clear()


def test_full_account_flow_with_real_csrf_register_logout_login(client, monkeypatch):
    """Register, sign out, sign in again, with the real CSRF check (no test shortcut) and a demo-mode site."""
    import re
    from app import security
    from app.config import settings
    from app.main import app as fastapi_app, validate_csrf

    fastapi_app.dependency_overrides.pop(validate_csrf, None)
    monkeypatch.setattr(settings, "demo_mode", True)
    monkeypatch.setattr(settings, "auto_approve", False)  # the live service may not have AUTO_APPROVE set
    security._login_failures.clear()

    def token(path):
        return re.search(r'name="csrf_token" value="([^"]+)"', client.get(path).text).group(1)

    created = client.post("/admin/organizations", data={
        "csrf_token": token("/register"), "registration_kind": "independent", "name": "Patinhas", "city": "Rio Claro",
        "country_code": "BR", "reference_url": "https://github.com/exemplo",
        "reference_note": "Protetor independente de caes e gatos em Rio Claro, demonstracao.",
        "email": "Fluxo@Example.org", "email_confirm": "fluxo@example.org", "password": "senha-bem-longa-123"})
    assert created.status_code == 303 and created.headers["location"] == "/admin"
    assert "approved" in client.get("/admin").text  # no waiting for an operator in the demo
    assert client.post("/logout", data={"csrf_token": token("/admin")}).status_code == 303
    assert client.get("/admin").status_code == 401
    for _ in range(25):  # wrong tries never lock a demo site
        client.post("/login", data={"csrf_token": token("/login"), "email": "x@y.org", "password": "errada-errada-12"})
    back = client.post("/login", data={"csrf_token": token("/login"), "email": "FLUXO@example.org ", "password": "senha-bem-longa-123"})
    assert back.status_code == 303 and back.headers["location"] == "/admin"
    assert client.get("/admin").status_code == 200


def test_demo_registration_needs_only_name_city_country_email_and_password(client, monkeypatch):
    import re
    from app.main import templates
    from app.config import settings

    monkeypatch.setattr(settings, "demo_mode", True)
    monkeypatch.setitem(templates.env.globals, "DEMO_MODE", True)
    page = client.get("/register").text
    assert 'name="registration_kind" value="independent"' in page and "<details" in page
    visible = page.split("<details")[0] + page.split("</details>")[1]
    assert 'name="registration_number"' not in visible and 'name="reference_note"' not in visible
    done = client.post("/admin/organizations", data={
        "name": "Patinhas", "city": "Rio Claro", "country_code": "BR", "email": "simples@example.org",
        "email_confirm": "simples@example.org", "password": "senha-bem-longa-123"})
    assert done.status_code == 303 and done.headers["location"] == "/admin"
    even_if_type_was_registered = client.post("/admin/organizations", data={
        "registration_kind": "registered", "name": "Outra", "city": "Rio Claro", "country_code": "BR",
        "email": "simples2@example.org", "email_confirm": "simples2@example.org", "password": "senha-bem-longa-123"})
    assert even_if_type_was_registered.status_code == 303


def test_normal_mode_registration_still_requires_a_registration_number(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "demo_mode", False)
    refused = client.post("/admin/organizations", data={
        "registration_kind": "registered", "name": "Real", "city": "Rio Claro", "country_code": "BR",
        "email": "real@example.org", "email_confirm": "real@example.org", "password": "senha-bem-longa-123"})
    assert refused.status_code == 400


def test_demo_login_ignores_a_trailing_space_in_the_password(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "demo_mode", True)
    client.post("/admin/organizations", data={"name": "Espaco", "city": "Rio Claro", "country_code": "BR",
        "email": "espaco@example.org", "email_confirm": "espaco@example.org", "password": "senha-bem-longa-123 "})
    client.get("/logout")
    ok = client.post("/login", data={"email": "espaco@example.org", "password": "senha-bem-longa-123"})
    assert ok.status_code == 303 and ok.headers["location"] == "/admin"
