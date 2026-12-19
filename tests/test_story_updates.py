from app.main import app
from app.models import StoryUpdate


def test_story_updates_are_owned_and_append_only(client):
    client.post("/admin/organizations", data={
        "name": "Abrigo A", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "a@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    client.post("/admin/stories", data={
        "animal_id": 1, "title": "A história da Mel", "body": "Texto original da história.",
    })
    client.post("/logout")
    client.post("/admin/organizations", data={
        "name": "Abrigo B", "city": "Limeira", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "b@example.org", "password": "senha-segura-123",
    })

    denied = client.post("/admin/stories/1/updates", data={"body": "Atualização não autorizada."})
    assert denied.status_code == 404
    assert client.get("/stories/mel").status_code == 200
    assert "Atualização não autorizada" not in client.get("/stories/mel").text

    # Update history is append-only: no edit/delete endpoint exists.
    assert client.put("/admin/story-updates/1", data={"body": "Alteração indevida."}).status_code == 404
    assert client.delete("/admin/story-updates/1").status_code == 404
    assert client.post("/admin/stories/1/updates/1/edit", data={"body": "Edição indevida."}).status_code == 404
    assert client.delete("/admin/stories/1/updates/1").status_code == 404
    assert client.delete("/admin/stories/1").status_code == 404

    client.post("/logout")
    client.get("/login")
    csrf = client.cookies.get("furfund_csrf")
    login = client.post("/login", data={
        "email": "a@example.org", "password": "senha-segura-123", "csrf_token": csrf,
    }, follow_redirects=False)
    assert login.status_code == 303

    created = client.post("/admin/stories/1/updates", data={
        "body": "Mel recebeu atendimento veterinário e segue sob os cuidados do abrigo.",
    }, follow_redirects=False)
    assert created.status_code == 303

    page = client.get("/stories/mel", headers={"Accept-Language": "pt-BR"})
    assert page.status_code == 200
    assert "Texto original da história." in page.text
    assert "Mel recebeu atendimento veterinário" in page.text
    assert "Atualizações sobre Mel" in page.text


def test_story_update_rejects_blank_and_oversized_content(client):
    client.post("/admin/organizations", data={
        "name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "abrigo@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    client.post("/admin/stories", data={
        "animal_id": 1, "title": "História", "body": "Conteúdo original.",
    })
    assert client.post("/admin/stories/1/updates", data={"body": "   "}).status_code == 400
    assert client.post("/admin/stories/1/updates", data={"body": "x" * 5001}).status_code == 400
