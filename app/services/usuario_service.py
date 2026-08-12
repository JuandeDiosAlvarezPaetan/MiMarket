from werkzeug.security import generate_password_hash
from app.utils import normalize_email, password_is_valid


def user_payload(form, include_password=False):
    data = {"nombres": form.nombres.data.strip(), "apellidos": form.apellidos.data.strip(),
            "correo": normalize_email(form.correo.data), "rol_id": form.rol_id.data}
    if include_password:
        if not password_is_valid(form.password.data):
            raise ValueError("La contraseña debe tener al menos 8 caracteres, una letra y un número.")
        data["password_hash"] = generate_password_hash(form.password.data)
    return data

