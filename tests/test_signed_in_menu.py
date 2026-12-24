def _register(client):
    return client.post("/admin/organizations", data={
        "name": "Patinhas", "city": "Rio Claro", "country_code": "BR", "registration_kind": "independent",
        "reference_url": "https://example.org/p", "reference_note": "Cuido de gatos de rua ha anos; o perfil publico mostra as fotos.",
        "email": "menu@example.org", "password": "senha-bem-longa-123"})


def test_header_offers_login_when_signed_out(client):
    html = client.get("/").text
    assert 'href="/login"' in html and 'action="/logout"' not in html


def test_header_offers_panel_and_logout_when_signed_in(client):
    assert _register(client).status_code in (200, 303)
    html = client.get("/").text
    assert 'href="/admin"' in html and 'action="/logout"' in html
    assert 'href="/login"' not in html


def test_header_returns_to_login_after_logout(client):
    _register(client)
    token = client.get("/").text.split('name="csrf_token" value="')[1].split('"')[0]
    client.post("/logout", data={"csrf_token": token})
    assert 'href="/login"' in client.get("/").text
