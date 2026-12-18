from sqlmodel import select
from app.models import Organization, Animal, Story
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
        "name": "Abrigo EsperanÃ§a", "description": "Cuidamos de animais.",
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
    }, follow_redirects=False)
    assert response.status_code == 303
    response = client.post("/admin/animals", data={"name": "Mel", "species": "CÃ£o"}, follow_redirects=False)
    assert response.status_code == 303
    page = client.get("/admin")
    assert "Mel" in page.text


def test_story_publication_and_public_access(client):
    client.post("/admin/organizations", data={
        "name": "Amigos dos Animais", "city": "Rio Claro", "country": "Brasil",
        "email": "amigos@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "CÃ£o"})
    response = client.post("/admin/stories", data={
        "animal_id": 1, "title": "A histÃ³ria da Mel",
        "body": "Mel aguarda uma famÃ­lia e recebe cuidados todos os dias.",
    }, follow_redirects=False)
    assert response.status_code == 303
    page = client.get("/stories/mel")
    assert page.status_code == 200
    assert "A histÃ³ria da Mel" in page.text
    assert "Mel aguarda uma famÃ­lia" in page.text
    assert "Amigos dos Animais" in page.text


def test_organizations_are_isolated(client):
    client.post("/admin/organizations", data={
        "name": "Abrigo Um", "city": "Rio Claro", "country": "Brasil",
        "email": "um@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "CÃ£o"})
    client.post("/logout")
    client.post("/admin/organizations", data={
        "name": "Abrigo Dois", "city": "Limeira", "country": "Brasil",
        "email": "dois@example.org", "password": "senha-segura-123",
    })
    response = client.post("/admin/stories", data={
        "animal_id": 1, "title": "HistÃ³ria indevida", "body": "NÃ£o deve publicar.",
    })
    assert response.status_code == 404
    assert "Mel" not in client.get("/admin").text


def test_admin_operations_require_authentication(client):
    assert client.get("/admin").status_code == 401
    assert client.post("/admin/animals", data={"name": "Mel", "species": "CÃ£o"}).status_code == 401
    assert client.post("/admin/stories", data={"animal_id": 1, "title": "X", "body": "Y"}).status_code == 401


