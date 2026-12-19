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
        "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181", "email": "abrigo@example.org",
        "password": "senha-segura-123", "country_code": "BR", "registration_number": "11222333000181",
    }, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin"
    assert "furfund_session" in response.cookies


def test_animal_registration(client):
    response = client.post("/admin/organizations", data={
        "name": "Abrigo A", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "a@example.org", "password": "senha-segura-123",
    })
    assert response.status_code == 303
    response = client.post("/admin/animals", data={"name": "Mel", "species": "Cão"}, follow_redirects=False)
    assert response.status_code == 303
    page = client.get("/admin")
    assert "Mel" in page.text


def test_story_publication_and_public_access(client):
    client.post("/admin/organizations", data={
        "name": "Amigos dos Animais", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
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
        "name": "Abrigo Um", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "um@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    client.post("/logout")
    client.post("/admin/organizations", data={
        "name": "Abrigo Dois", "city": "Limeira", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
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
    assert '<meta property="og:title" content="FurFund Stories — Histórias de animais que esperam por ajuda">' in response.text
    assert '<meta property="og:description" content="Histórias de animais que esperam por ajuda">' in response.text
    assert '<meta property="og:type" content="website">' in response.text
    assert '<meta name="twitter:card" content="summary">' in response.text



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
        "name": "Abrigo Original", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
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
            "name": "Abrigo Senha Curta", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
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
        "name": "Abrigo Foto", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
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
        "name": "Abrigo Ajuda Local", "city": city, "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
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


def test_story_local_help_box_is_hidden_without_organization_city(client):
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
    assert "Quer ajudar de outro jeito?" not in response.text
    assert "google.com/maps/search/" not in response.text


def test_story_local_help_map_query_is_url_encoded_from_organization_location(client):
    from html import unescape
    from urllib.parse import quote_plus

    path = _publish_story_for_local_help(client, city="São José dos Campos")
    response = client.get(path, cookies={"lang": "pt"})
    expected = quote_plus("casa de ração São José dos Campos Brasil")
    html = unescape(response.text)
    assert f"https://www.google.com/maps/search/?api=1&query={expected}" in html
    assert "google.com/maps/search/?api=1&query=" in html
