from werkzeug.security import check_password_hash
from app.utils import normalize_email


def authenticate(repository, email, password, required_role=None):
    user = repository.get_user_by_email(normalize_email(email))
    role = (user or {}).get("roles") or {}
    if not user or not user.get("activo") or not check_password_hash(user.get("password_hash", ""), password):
        return None, "Credenciales inválidas o usuario inactivo."
    if required_role and role.get("nombre") != required_role:
        return None, "No tienes permisos para acceder al panel administrativo."
    return user, None

