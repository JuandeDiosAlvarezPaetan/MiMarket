import re
from datetime import date, datetime
from decimal import Decimal
from flask import current_app, request, session


def get_repo():
    return current_app.extensions["repository"]


def normalize_email(value):
    return (value or "").strip().lower()


def password_is_valid(value):
    return bool(value and len(value) >= 8 and re.search(r"[A-Za-z]", value) and re.search(r"\d", value))


def json_safe(data):
    if data is None:
        return None
    return {k: (v.isoformat() if isinstance(v, (date, datetime)) else float(v) if isinstance(v, Decimal) else v)
            for k, v in data.items() if k != "password_hash"}


def audit(action, module, description, table=None, record_id=None, before=None, after=None, user=None):
    actor = user or session.get("user") or {}
    payload = {
        "usuario_id": actor.get("id"), "usuario_nombre": actor.get("nombre", "Anónimo"),
        "usuario_rol": actor.get("rol"), "accion": action, "modulo": module,
        "tabla_afectada": table, "registro_id": str(record_id) if record_id is not None else None,
        "descripcion": description, "datos_anteriores": json_safe(before), "datos_nuevos": json_safe(after),
        "direccion_ip": request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip(),
    }
    try:
        get_repo().create_log(payload)
    except Exception:
        current_app.logger.exception("No se pudo registrar la auditoría")
