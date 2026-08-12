"""Crea o actualiza cuentas genéricas para desarrollo y demostración.

ADVERTENCIA: estas contraseñas son temporales y deben cambiarse antes de usar
la aplicación en producción.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app.services.supabase_service import SupabaseRepository  # noqa: E402
from app.utils import normalize_email  # noqa: E402


TEST_USERS = (
    {
        "nombres": "Usuario",
        "apellidos": "Administrador",
        "correo": "admin@mistock.local",
        "password": "Admin123!",
        "rol": "administrador",
    },
    {
        "nombres": "Usuario",
        "apellidos": "Empleado",
        "correo": "empleado@mistock.local",
        "password": "Empleado123!",
        "rol": "empleado",
    },
)


def upsert_test_user(repository, definition):
    role = repository.role_by_name(definition["rol"])
    if not role:
        raise RuntimeError(f"No existe el rol requerido: {definition['rol']}")

    email = normalize_email(definition["correo"])
    existing = repository.get_user_by_email(email)
    payload = {
        "nombres": definition["nombres"].strip(),
        "apellidos": definition["apellidos"].strip(),
        "correo": email,
        "rol_id": role["id"],
        "activo": True,
        "password_hash": generate_password_hash(definition["password"]),
    }

    if existing:
        user = repository.update_user(existing["id"], payload)
        return "actualizado", user
    user = repository.create_user(payload)
    return "creado", user


def main():
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise RuntimeError(
            "Configura SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY en .env"
        )

    repository = SupabaseRepository(url, key)
    print("ADVERTENCIA: cambia las contraseñas temporales antes de producción.")
    for definition in TEST_USERS:
        action, user = upsert_test_user(repository, definition)
        print(f"{definition['rol'].title()}: {action} correctamente ({user['correo']})")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error al crear usuarios de prueba: {exc}")
        raise SystemExit(1)
