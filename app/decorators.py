from functools import wraps
from flask import abort, flash, redirect, request, session, url_for
from .utils import audit


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user"):
            flash("Inicia sesión para continuar.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def empleado_o_admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if session["user"].get("rol") not in ("administrador", "empleado"):
            audit("ACCESO_NO_AUTORIZADO", "seguridad", f"Intento de acceso a {request.path}")
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if session["user"].get("rol") != "administrador":
            audit("ACCESO_NO_AUTORIZADO", "seguridad", f"Intento de acceso administrativo a {request.path}")
            abort(403)
        return view(*args, **kwargs)
    return wrapped

