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
        "city": "Rio Claro", "country": "Brasil", "email": "abrigo@example.org",
        "password": "senha-segura-123",
    }, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin"
    assert "furfund_session" in response.cookies


def test_animal_registration(client):
    response = client.post("/admin/organizations", data={
        "name": "Abrigo A", "city": "Rio Claro", "country": "Brasil",
        "email": "a@example.org", "password": "senha-segura-123",
    })
    assert response.status_code == 303
    response = client.post("/admin/animals", data={"name": "Mel", "species": "Cão"}, follow_redirects=False)
    assert response.status_code == 303
    page = client.get("/admin")
    assert "Mel" in page.text


def test_story_publication_and_public_access(client):
    client.post("/admin/organizations", data={
        "name": "Amigos dos Animais", "city": "Rio Claro", "country": "Brasil",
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
        "name": "Abrigo Um", "city": "Rio Claro", "country": "Brasil",
        "email": "um@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    client.post("/logout")
    client.post("/admin/organizations", data={
        "name": "Abrigo Dois", "city": "Limeira", "country": "Brasil",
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
