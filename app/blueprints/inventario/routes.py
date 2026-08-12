from datetime import date
from decimal import Decimal

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from app.decorators import admin_required, empleado_o_admin_required
from app.forms import EmptyForm, MovementForm, ProductForm
from app.services.inventario_service import register
from app.services.producto_service import product_payload
from app.services.storage_service import ProductImageError, replace_product_image, validate_product_image
from app.utils import audit, get_repo

bp = Blueprint("inventory", __name__)


def _product_form(form):
    form.categoria_id.choices = [(c["id"], c["nombre"]) for c in get_repo().list_categories(active_only=True)]
    return form


def _product_form_data(product):
    data = {
        "codigo": product.get("codigo"),
        "codigo_barras": product.get("codigo_barras"),
        "nombre": product.get("nombre"),
        "categoria_id": product.get("categoria_id"),
        "descripcion": product.get("descripcion"),
        "precio_compra": product.get("precio_compra"),
        "precio_venta": product.get("precio_venta"),
        "stock_minimo": product.get("stock_minimo"),
        "fecha_vencimiento": product.get("fecha_vencimiento"),
    }
    if isinstance(data["fecha_vencimiento"], str):
        data["fecha_vencimiento"] = date.fromisoformat(data["fecha_vencimiento"][:10])
    data["categoria_id"] = int(data["categoria_id"])
    data["precio_compra"] = Decimal(str(data["precio_compra"]))
    data["precio_venta"] = Decimal(str(data["precio_venta"]))
    data["stock_minimo"] = int(data["stock_minimo"])
    return data


@bp.get("/productos")
@empleado_o_admin_required
def products():
    rows = get_repo().list_products(request.args.get("q", ""), request.args.get("categoria", type=int), active_only=session["user"]["rol"] != "administrador" or request.args.get("todos") != "1")
    return render_template("productos/lista.html", productos=rows, categorias=get_repo().list_categories(True), toggle_form=EmptyForm())


@bp.route("/productos/nuevo", methods=["GET", "POST"])
@empleado_o_admin_required
def product_new():
    form = _product_form(ProductForm())
    if form.validate_on_submit():
        try:
            validate_product_image(form.imagen.data)
            data = product_payload(form)
            data["stock"] = 0
            created = get_repo().create_product(data)
            if form.imagen.data and form.imagen.data.filename:
                try:
                    replace_product_image(get_repo(), created["id"], form.imagen.data)
                    created = get_repo().get_product(created["id"])
                except Exception as exc:
                    current_app.logger.warning("Producto %s creado sin imagen: %s", created["id"], type(exc).__name__)
                    audit("CREAR_PRODUCTO", "productos", f"Producto {created['nombre']} creado sin imagen", "productos", created["id"], after=created)
                    flash("Producto creado, pero la imagen no pudo subirse. Puedes intentarlo nuevamente al editarlo.", "warning")
                    return redirect(url_for("inventory.products"))
            audit("CREAR_PRODUCTO", "productos", f"Producto {created['nombre']} creado", "productos", created["id"], after=created)
            flash("Producto creado. Registra una entrada para añadir stock.", "success")
            return redirect(url_for("inventory.products"))
        except ProductImageError as exc:
            flash(str(exc), "danger")
        except Exception:
            flash("No se pudo crear; verifica que el código sea único.", "danger")
    return render_template("productos/formulario.html", form=form, title="Nuevo producto")


@bp.route("/productos/<int:product_id>/editar", methods=["GET", "POST"])
@empleado_o_admin_required
def product_edit(product_id):
    product = get_repo().get_product(product_id)
    if not product:
        abort(404)
    form = ProductForm(data=_product_form_data(product)) if request.method == "GET" else ProductForm()
    form = _product_form(form)
    if form.validate_on_submit():
        try:
            validate_product_image(form.imagen.data)
            updated = get_repo().update_product(product_id, product_payload(form))
            if form.imagen.data and form.imagen.data.filename:
                try:
                    replace_product_image(get_repo(), product_id, form.imagen.data, product.get("imagen_path"))
                    updated = get_repo().get_product(product_id)
                except Exception as exc:
                    current_app.logger.warning("Producto %s actualizado sin reemplazar imagen: %s", product_id, type(exc).__name__)
                    audit("EDITAR_PRODUCTO", "productos", f"Producto {updated['nombre']} actualizado sin reemplazar imagen", "productos", product_id, product, updated)
                    flash("Producto actualizado, pero la nueva imagen no pudo subirse. Se conservó la imagen anterior.", "warning")
                    return redirect(url_for("inventory.products"))
            audit("EDITAR_PRODUCTO", "productos", f"Producto {updated['nombre']} actualizado", "productos", product_id, product, updated)
            flash("Producto actualizado.", "success")
            return redirect(url_for("inventory.products"))
        except ProductImageError as exc:
            flash(str(exc), "danger")
        except Exception:
            flash("No se pudo actualizar; verifica el código.", "danger")
    return render_template("productos/formulario.html", form=form, title="Editar producto", producto=product)


@bp.route("/productos/<int:product_id>/movimiento", methods=["GET", "POST"])
@empleado_o_admin_required
def movement(product_id):
    product, form = get_repo().get_product(product_id), MovementForm()
    if not product:
        abort(404)
    if session["user"]["rol"] != "administrador":
        form.tipo.choices = [("entrada", "Entrada"), ("salida", "Salida")]
    if form.validate_on_submit():
        if form.tipo.data == "ajuste" and session["user"]["rol"] != "administrador":
            abort(403)
        try:
            result = register(get_repo(), product_id, session["user"]["id"], form.tipo.data, form.cantidad.data, form.motivo.data)
            action = {"entrada": "ENTRADA_STOCK", "salida": "SALIDA_STOCK", "ajuste": "AJUSTE_STOCK"}[form.tipo.data]
            audit(action, "inventario", f"{form.tipo.data.title()} de {form.cantidad.data} unidades en {product['nombre']}", "productos", product_id, product, result)
            flash("Movimiento registrado correctamente.", "success")
            return redirect(url_for("inventory.history", product_id=product_id))
        except ValueError as exc:
            flash(str(exc), "danger")
        except Exception as exc:
            message = "Stock insuficiente." if "stock insuficiente" in str(exc).lower() else "No se pudo registrar el movimiento."
            flash(message, "danger")
    return render_template("productos/movimiento.html", form=form, producto=product)


@bp.get("/productos/<int:product_id>/historial")
@empleado_o_admin_required
def history(product_id):
    product = get_repo().get_product(product_id)
    if not product:
        abort(404)
    return render_template("productos/historial.html", producto=product, movimientos=get_repo().list_movements(product_id=product_id))


@bp.post("/productos/<int:product_id>/<action>")
@admin_required
def product_toggle(product_id, action):
    if action not in ("activar", "desactivar"):
        abort(404)
    product = get_repo().get_product(product_id)
    if not product:
        abort(404)
    updated = get_repo().update_product(product_id, {"activo": action == "activar"})
    audit(action.upper() + "_PRODUCTO", "productos", f"Producto {action}do", "productos", product_id, product, updated)
    flash(f"Producto {action}do.", "success")
    return redirect(url_for("inventory.products", todos=1))


@bp.get("/stock-bajo")
@empleado_o_admin_required
def low_stock():
    return render_template("productos/alertas.html", title="Stock bajo", productos=get_repo().stock_alerts("low"), mode="low")


@bp.get("/vencimientos")
@empleado_o_admin_required
def expirations():
    expired = get_repo().stock_alerts("expired")
    soon = get_repo().stock_alerts("soon")
    for product in expired:
        product["estado_vencimiento"] = "vencido"
    for product in soon:
        product["estado_vencimiento"] = "próximo"
    return render_template("productos/alertas.html", title="Vencimientos", productos=expired + soon, mode="expiry")
