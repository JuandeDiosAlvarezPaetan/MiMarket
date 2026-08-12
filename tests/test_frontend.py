LOGO_PATH = "/static/img/logo-mimarket.png"


def test_logo_oficial_se_sirve_desde_public_static(client):
    response = client.get(LOGO_PATH)
    assert response.status_code == 200
    assert response.content_type == "image/png"
    assert len(response.data) > 1000


def test_marca_mimarket_aparece_en_ambos_accesos(client):
    for path in ("/login", "/admin"):
        response = client.get(path)
        assert response.status_code == 200
        assert b"MiMarket" in response.data
        assert LOGO_PATH.encode() in response.data
        assert b"MiStock" not in response.data


def test_logo_y_marca_aparecen_en_panel(client, login_employee):
    response = client.get("/panel")
    assert response.status_code == 200
    assert b"MiMarket" in response.data
    assert LOGO_PATH.encode() in response.data


def test_logo_y_marca_aparecen_en_error_404(client):
    response = client.get("/pagina-que-no-existe")
    assert response.status_code == 404
    assert b"MiMarket" in response.data
    assert LOGO_PATH.encode() in response.data
