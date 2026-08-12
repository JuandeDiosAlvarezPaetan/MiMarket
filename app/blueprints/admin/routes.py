from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash
from app.decorators import admin_required
from app.forms import CategoryForm, EmptyForm, LoginForm, NewUserForm, PasswordForm, UserForm
from app.services.auth_service import authenticate
from app.services.usuario_service import user_payload
from app.utils import audit, get_repo, normalize_email, password_is_valid

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _set_admin_session(user):
    session.clear()
    session["user"] = {"id": user["id"], "nombre": f"{user['nombres']} {user['apellidos']}", "rol": "administrador"}


@bp.route("", methods=["GET", "POST"])
def dashboard():
    if session.get("user") and session["user"].get("rol") != "administrador":
        audit("ACCESO_NO_AUTORIZADO", "seguridad", "Empleado intentó entrar al panel administrativo")
        abort(403)
    if not session.get("user"):
        form = LoginForm()
        if form.validate_on_submit():
            repo = get_repo()
            user, error = authenticate(repo, form.correo.data, form.password.data, "administrador")
            if user:
                _set_admin_session(user)
                repo.touch_login(user["id"])
                audit("INICIO_SESION", "autenticacion", "Inicio de sesión administrativo exitoso")
                return redirect(url_for("admin.dashboard"))
            audit("INICIO_SESION_FALLIDO", "autenticacion", f"Intento administrativo fallido para {normalize_email(form.correo.data)}", user={})
            flash(error, "danger")
        return render_template("auth/login.html", form=form, admin=True)
    return render_template("admin/dashboard.html", stats=get_repo().dashboard(admin=True))


@bp.post("/logout")
@admin_required
def logout():
    audit("CIERRE_SESION", "autenticacion", "Cierre de sesión administrativa")
    session.clear()
    flash("Sesión administrativa cerrada.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.get("/usuarios")
@admin_required
def users():
    repo = get_repo()
    active_arg = request.args.get("estado", "")
    active = True if active_arg == "activo" else False if active_arg == "inactivo" else None
    rows = repo.list_users(request.args.get("q", ""), request.args.get("rol", type=int), active)
    return render_template(
        "admin/usuarios.html", usuarios=rows, roles=repo.roles(),
        toggle_form=EmptyForm(), created_id=request.args.get("creado", type=int),
    )


@bp.route("/usuarios/nuevo", methods=["GET", "POST"])
@admin_required
def user_new():
    repo, form = get_repo(), NewUserForm()
    form.rol_id.choices = [(r["id"], r["nombre"].title()) for r in repo.roles()]
    if form.validate_on_submit():
        try:
            if repo.get_user_by_email(normalize_email(form.correo.data)):
                raise ValueError("El correo ya está registrado.")
            created = repo.create_user(user_payload(form, include_password=True))
            audit("CREAR_USUARIO", "usuarios", f"Usuario {created['correo']} creado", "usuarios", created["id"], after=created)
            flash("Usuario creado correctamente.", "success")
            return redirect(url_for("admin.users", creado=created["id"]))
        except ValueError as exc:
            flash(str(exc), "danger")
        except Exception as exc:
            current_app.logger.warning("No se pudo crear el usuario: %s", type(exc).__name__)
            flash("No se pudo crear el usuario. Revisa la conexión e inténtalo nuevamente.", "danger")
    return render_template("admin/usuario_form.html", form=form, title="Nuevo usuario", is_new=True)


@bp.route("/usuarios/<int:user_id>/editar", methods=["GET", "POST"])
@admin_required
def user_edit(user_id):
    repo, user = get_repo(), get_repo().get_user(user_id)
    if not user:
        abort(404)
    form = UserForm(obj=user)
    form.rol_id.choices = [(r["id"], r["nombre"].title()) for r in repo.roles()]
    if request.method == "GET":
        form.rol_id.data = user["rol_id"]
    if form.validate_on_submit():
        try:
            data = user_payload(form)
            duplicate = repo.get_user_by_email(data["correo"])
            if duplicate and duplicate["id"] != user_id:
                raise ValueError("El correo ya está registrado.")
            if user_id == session["user"]["id"] and data["rol_id"] != user["rol_id"]:
                raise ValueError("No puedes cambiar tu propio rol.")
            if ((user.get("roles") or {}).get("nombre") == "administrador"
                    and data["rol_id"] != user["rol_id"] and repo.active_admin_count() <= 1):
                raise ValueError("No puedes cambiar el rol del último administrador activo.")
            updated = repo.update_user(user_id, data)
            action = "CAMBIAR_ROL" if data["rol_id"] != user["rol_id"] else "EDITAR_USUARIO"
            audit(action, "usuarios", f"Usuario {updated['correo']} actualizado", "usuarios", user_id, user, updated)
            flash("Usuario actualizado.", "success")
            return redirect(url_for("admin.users"))
        except ValueError as exc:
            flash(str(exc), "danger")
    return render_template("admin/usuario_form.html", form=form, title="Editar usuario", is_new=False)


@bp.post("/usuarios/<int:user_id>/<action>")
@admin_required
def user_toggle(user_id, action):
    if action not in ("activar", "desactivar"):
        abort(404)
    repo, user = get_repo(), get_repo().get_user(user_id)
    if not user:
        abort(404)
    if action == "desactivar" and (user.get("roles") or {}).get("nombre") == "administrador" and repo.active_admin_count() <= 1:
        flash("No se puede desactivar al último administrador activo.", "danger")
        return redirect(url_for("admin.users"))
    if action == "desactivar" and user_id == session["user"]["id"]:
        flash("No puedes desactivar tu propia cuenta.", "danger")
        return redirect(url_for("admin.users"))
    updated = repo.update_user(user_id, {"activo": action == "activar"})
    audit(action.upper() + "_USUARIO", "usuarios", f"Usuario {action}do", "usuarios", user_id, user, updated)
    flash(f"Usuario {action}do correctamente.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/usuarios/<int:user_id>/password", methods=["GET", "POST"])
@admin_required
def user_password(user_id):
    user, form = get_repo().get_user(user_id), PasswordForm()
    if not user:
        abort(404)
    if form.validate_on_submit():
        if not password_is_valid(form.password.data):
            flash("La contraseña debe tener 8 caracteres, una letra y un número.", "danger")
        else:
            get_repo().update_user(user_id, {"password_hash": generate_password_hash(form.password.data)})
            audit("RESTABLECER_PASSWORD", "usuarios", "Contraseña restablecida", "usuarios", user_id)
            flash("Contraseña restablecida.", "success")
            return redirect(url_for("admin.users"))
    return render_template("admin/password_form.html", form=form, usuario=user)


@bp.route("/categorias", methods=["GET", "POST"])
@admin_required
def categories():
    repo, form = get_repo(), CategoryForm()
    if form.validate_on_submit():
        try:
            created = repo.create_category({"nombre": form.nombre.data.strip(), "descripcion": form.descripcion.data.strip() or None})
            audit("CREAR_CATEGORIA", "categorias", f"Categoría {created['nombre']} creada", "categorias", created["id"], after=created)
            flash("Categoría creada.", "success")
            return redirect(url_for("admin.categories"))
        except Exception:
            flash("No se pudo crear; el nombre debe ser único.", "danger")
    return render_template("admin/categorias.html", categorias=repo.list_categories(), form=form, toggle_form=EmptyForm())


@bp.post("/categorias/<int:category_id>/editar")
@admin_required
def category_edit(category_id):
    category = get_repo().get_category(category_id)
    if not category:
        abort(404)
    name = request.form.get("nombre", "").strip()
    if not name:
        flash("El nombre es obligatorio.", "danger")
    else:
        updated = get_repo().update_category(category_id, {"nombre": name, "descripcion": request.form.get("descripcion", "").strip() or None})
        audit("EDITAR_CATEGORIA", "categorias", f"Categoría {name} editada", "categorias", category_id, category, updated)
        flash("Categoría actualizada.", "success")
    return redirect(url_for("admin.categories"))


@bp.post("/categorias/<int:category_id>/<action>")
@admin_required
def category_toggle(category_id, action):
    if action not in ("activar", "desactivar"):
        abort(404)
    category = get_repo().get_category(category_id)
    if not category:
        abort(404)
    updated = get_repo().update_category(category_id, {"activo": action == "activar"})
    audit(action.upper() + "_CATEGORIA", "categorias", f"Categoría {action}da", "categorias", category_id, category, updated)
    flash(f"Categoría {action}da.", "success")
    return redirect(url_for("admin.categories"))


@bp.get("/logs")
@admin_required
def logs():
    args = request.args
    rows = get_repo().list_logs(args.get("usuario", type=int), args.get("accion", ""), args.get("modulo", ""), args.get("desde", ""), args.get("hasta", ""))
    return render_template("admin/logs.html", logs=rows, usuarios=get_repo().list_users())
