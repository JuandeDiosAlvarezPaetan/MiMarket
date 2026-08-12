"""Crea de forma interactiva el primer administrador en Supabase."""
import getpass
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app.services.supabase_service import SupabaseRepository  # noqa: E402
from app.utils import normalize_email, password_is_valid  # noqa: E402


def create_admin(repository, nombres, apellidos, correo, password):
    role = repository.role_by_name("administrador")
    if not role:
        raise ValueError("No existe el rol administrador; ejecuta primero supabase/schema.sql")
    nombres = (nombres or "").strip()
    apellidos = (apellidos or "").strip()
    correo = normalize_email(correo)
    if not nombres or not apellidos or not correo:
        raise ValueError("Todos los campos son obligatorios")
    if not password_is_valid(password):
        raise ValueError("La contraseña requiere 8 caracteres, una letra y un número")
    if repository.get_user_by_email(correo):
        raise ValueError("El correo ya está registrado")
    return repository.create_user({
        "rol_id": role["id"],
        "nombres": nombres,
        "apellidos": apellidos,
        "correo": correo,
        "password_hash": generate_password_hash(password),
        "activo": True,
    })


def main():
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise SystemExit("Error: configura SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY en .env")
    repo = SupabaseRepository(url, key)
    nombres = input("Nombres: ").strip()
    apellidos = input("Apellidos: ").strip()
    correo = normalize_email(input("Correo: "))
    password = getpass.getpass("Contraseña (no se mostrará): ")
    create_admin(repo, nombres, apellidos, correo, password)
    print("Administrador creado correctamente.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nOperación cancelada.")
        raise SystemExit(1)
    except Exception as exc:
        print(f"Error al crear el administrador: {exc}")
        raise SystemExit(1)
