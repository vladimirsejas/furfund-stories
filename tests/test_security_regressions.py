import io

from PIL import Image
from app.main import app, validate_csrf
from app.models import Organization, Animal, Story
from app.security import hash_password


def test_csrf_is_required_for_state_changing_routes(client):
    app.dependency_overrides.pop(validate_csrf, None)
    response = client.post("/admin/animals", data={"name": "Mel", "species": "Cão", "csrf_token": "forged"})
    assert response.status_code == 403


def test_registration_rejects_invalid_email_and_short_password(client):
    response = client.post("/admin/organizations", data={
        "name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "nao-e-email", "password": "senha-segura-123",
    })
    assert response.status_code == 400
    response = client.post("/admin/organizations", data={
        "name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "abrigo@example.org", "password": "curta",
    })
    assert response.status_code == 400


def test_upload_rejects_fake_image_even_with_image_mime(client, monkeypatch, tmp_path):
    from app import main
    monkeypatch.setattr(main.settings, "upload_dir", tmp_path)
    client.post("/admin/organizations", data={
        "name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "abrigo@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    response = client.post(
        "/admin/animals/1/photo",
        files={"photo": ("fake.jpg", b"isto nao e jpeg", "image/jpeg")},
    )
    assert response.status_code == 400
    assert list(tmp_path.iterdir()) == []


def test_upload_rejects_cross_organization_animal(client):
    client.post("/admin/organizations", data={
        "name": "Abrigo A", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "a@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    client.post("/logout")
    client.post("/admin/organizations", data={
        "name": "Abrigo B", "city": "Limeira", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "b@example.org", "password": "senha-segura-123",
    })
    image = Image.new("RGB", (20, 20), "white")
    stream = io.BytesIO()
    image.save(stream, format="JPEG")
    response = client.post(
        "/admin/animals/1/photo",
        files={"photo": ("mel.jpg", stream.getvalue(), "image/jpeg")},
    )
    assert response.status_code == 404


def test_upload_rejects_image_with_mismatched_declared_mime(client):
    client.post("/admin/organizations", data={
        "name": "Abrigo", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "abrigo@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    image = Image.new("RGB", (20, 20), "white")
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    response = client.post(
        "/admin/animals/1/photo",
        files={"photo": ("mel.png", stream.getvalue(), "image/jpeg")},
    )
    assert response.status_code == 400


def test_story_owner_can_edit_and_unpublish_but_other_org_cannot(client):
    client.post("/admin/organizations", data={
        "name": "Abrigo A", "city": "Rio Claro", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "a@example.org", "password": "senha-segura-123",
    })
    client.post("/admin/animals", data={"name": "Mel", "species": "Cão"})
    client.post("/admin/stories", data={
        "animal_id": 1, "title": "História original", "body": "Texto original verdadeiro.",
    })
    client.post("/logout")
    client.post("/admin/organizations", data={
        "name": "Abrigo B", "city": "Limeira", "country": "Brasil", "country_code": "BR", "registration_number": "11222333000181", "country_code": "BR", "registration_number": "11222333000181",
        "email": "b@example.org", "password": "senha-segura-123",
    })
    denied = client.post("/admin/stories/1/edit", data={"title": "Alterada", "body": "Ataque"})
    assert denied.status_code == 404
    denied = client.post("/admin/stories/1/unpublish")
    assert denied.status_code == 404
    client.post("/logout")
    login_page = client.get("/login")
    csrf = client.cookies.get("furfund_csrf")
    login_response = client.post("/login", data={"email": "a@example.org", "password": "senha-segura-123", "csrf_token": csrf}, follow_redirects=False)
    assert login_response.status_code == 303
    assert "furfund_session" in login_response.cookies
    updated = client.post("/admin/stories/1/edit", data={
        "title": "História atualizada", "body": "Atualização informada pelo abrigo.",
    }, follow_redirects=False)
    assert updated.status_code == 303
    assert "Atualização informada" in client.get("/stories/mel").text
    hidden = client.post("/admin/stories/1/unpublish", follow_redirects=False)
    assert hidden.status_code == 303
    assert client.get("/stories/mel").status_code == 404
