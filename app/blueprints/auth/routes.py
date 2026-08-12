from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from . import __name__ as _package  # noqa: F401
from app.decorators import login_required
from app.forms import LoginForm
from app.services.auth_service import authenticate
from app.utils import audit, get_repo, normalize_email

bp = Blueprint("auth", __name__)


def _start_session(user):
    role = (user.get("roles") or {}).get("nombre")
    session.clear()
    session["user"] = {"id": user["id"], "nombre": f"{user['nombres']} {user['apellidos']}", "rol": role}
    session.permanent = False


@bp.get("/")
def index():
    if not session.get("user"):
        return redirect(url_for("auth.login"))
    return redirect(url_for("admin.dashboard") if session["user"]["rol"] == "administrador" else url_for("auth.panel"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user"):
        return redirect(url_for("admin.dashboard") if session["user"]["rol"] == "administrador" else url_for("auth.panel"))
    form = LoginForm()
    if form.validate_on_submit():
        repo = get_repo()
        user, error = authenticate(repo, form.correo.data, form.password.data)
        if user:
            _start_session(user)
            repo.touch_login(user["id"])
            audit("INICIO_SESION", "autenticacion", "Inicio de sesión exitoso")
            return redirect(url_for("admin.dashboard") if session["user"]["rol"] == "administrador" else url_for("auth.panel"))
        audit("INICIO_SESION_FALLIDO", "autenticacion", f"Intento fallido para {normalize_email(form.correo.data)}", user={})
        flash(error, "danger")
    return render_template("auth/login.html", form=form, admin=False)


@bp.get("/panel")
@login_required
def panel():
    if session["user"]["rol"] == "administrador":
        return redirect(url_for("admin.dashboard"))
    stats = get_repo().dashboard(user_id=session["user"]["id"], admin=False)
    return render_template("empleado/panel.html", stats=stats)


@bp.post("/logout")
@login_required
def logout():
    role = session["user"]["rol"]
    audit("CIERRE_SESION", "autenticacion", "Cierre de sesión")
    session.clear()
    flash("Sesión cerrada correctamente.", "success")
    return redirect(url_for("admin.dashboard") if role == "administrador" else url_for("auth.login"))
