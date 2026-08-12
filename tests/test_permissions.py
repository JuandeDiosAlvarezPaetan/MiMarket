def test_ruta_protegida_redirige(client):
    assert client.get("/productos").status_code == 302


def test_empleado_bloqueado_en_admin(client, login_employee, repo):
    response = client.get("/admin")
    assert response.status_code == 403
    assert repo.logs[-1]["accion"] == "ACCESO_NO_AUTORIZADO"


def test_administrador_autorizado(client, login_admin):
    response = client.get("/admin")
    assert response.status_code == 200 and b"Dashboard administrativo" in response.data


def test_ultimo_admin_no_se_desactiva(client, login_admin, repo):
    response = client.post("/admin/usuarios/1/desactivar", follow_redirects=True)
    assert b"ltimo administrador activo" in response.data
    assert repo.get_user(1)["activo"] is True


def test_paginas_administrativas_renderizan(client, login_admin):
    for path in ("/admin/usuarios", "/admin/categorias", "/admin/logs"):
        response = client.get(path)
        assert response.status_code == 200, path


def test_administrador_crea_usuario_desde_formulario(client, login_admin, repo):
    response = client.post(
        "/admin/usuarios/nuevo",
        data={
            "nombres": "Papo", "apellidos": "Prueba",
            "correo": "PAPO@TEST.PE", "rol_id": "2",
            "password": "Papo1234",
        },
        follow_redirects=True,
    )
    created = repo.get_user_by_email("papo@test.pe")
    assert response.status_code == 200
    assert created is not None and created["activo"] is True
    assert (created["roles"] or {})["nombre"] == "empleado"
    assert b"Usuario creado correctamente" in response.data
    assert b"Reci\xc3\xa9n creado" in response.data
    assert repo.logs[-1]["accion"] == "CREAR_USUARIO"


def test_formulario_usuario_muestra_todos_los_errores(client, login_admin, repo):
    response = client.post(
        "/admin/usuarios/nuevo",
        data={
            "nombres": "Papo", "apellidos": "",
            "correo": "correo-invalido", "rol_id": "2", "password": "papo",
        },
    )
    assert response.status_code == 200 and len(repo.users) == 3
    assert b"Revisa los campos marcados" in response.data
    assert b"Introduce un correo v\xc3\xa1lido" in response.data
    assert b"al menos 8 caracteres" in response.data
