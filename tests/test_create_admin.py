import pytest
from werkzeug.security import check_password_hash

from scripts.create_admin import create_admin


def test_crear_primer_administrador(repo):
    created = create_admin(repo, "  María ", " Admin ", "NUEVA@TEST.PE", "Segura123")
    assert created["correo"] == "nueva@test.pe"
    assert created["activo"] is True
    assert created["rol_id"] == 1
    assert check_password_hash(created["password_hash"], "Segura123")
    assert created["password_hash"] != "Segura123"


def test_crear_admin_falla_si_no_existe_rol(repo):
    repo._roles = [role for role in repo._roles if role["nombre"] != "administrador"]
    with pytest.raises(ValueError, match="No existe el rol administrador"):
        create_admin(repo, "María", "Admin", "nueva@test.pe", "Segura123")
