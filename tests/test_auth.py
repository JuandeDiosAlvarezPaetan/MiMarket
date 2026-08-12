def test_login_correcto(client):
    response = client.post("/login", data={"correo":"EMPLEADO@TEST.PE","password":"Empleado1"}, follow_redirects=True)
    assert response.status_code == 200 and b"Panel de inventario" in response.data


def test_login_incorrecto_registra_log(client, repo):
    response = client.post("/login", data={"correo":"empleado@test.pe","password":"mala"})
    assert b"Credenciales inv" in response.data
    assert repo.logs[-1]["accion"] == "INICIO_SESION_FALLIDO"


def test_correo_inexistente_es_error_controlado(client, repo):
    response = client.post("/login", data={"correo":"nadie@test.pe","password":"Incorrecta1"})
    assert response.status_code == 200
    assert len(repo.logs) == 1
    assert repo.logs[0]["accion"] == "INICIO_SESION_FALLIDO"


def test_usuario_inactivo_bloqueado(client):
    response = client.post("/login", data={"correo":"inactivo@test.pe","password":"Inactivo1"})
    assert response.status_code == 200 and b"usuario inactivo" in response.data


def test_error_de_log_no_interrumpe_login_admin(client, repo, monkeypatch):
    def fail_log(_data):
        raise RuntimeError("fallo simulado sin datos sensibles")

    monkeypatch.setattr(repo, "create_log", fail_log)
    response = client.post(
        "/admin",
        data={"correo":"admin@test.pe","password":"Admin123"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Dashboard administrativo" in response.data


def test_accesos_temporales_no_existen(client):
    for path in ("/acceso-demo", "/acceso-demo-empleado"):
        assert client.post(path).status_code == 404


def test_sql_injection_no_autentica(client):
    payloads = ("' OR '1'='1", "admin@test.pe' OR '1'='1", "x'OR'1'='1@example.com")
    for value in payloads:
        response = client.post("/login", data={"correo": value, "password": "' OR '1'='1"})
        assert response.status_code == 200
        with client.session_transaction() as flask_session:
            assert "user" not in flask_session
