from decimal import Decimal

from flask import Blueprint, abort, current_app, jsonify, render_template, request, session

from app.decorators import admin_required, empleado_o_admin_required
from app.services.venta_service import register_sale, serialize_product
from app.utils import audit, get_repo


bp = Blueprint("sales", __name__)


@bp.get("/ventas")
@empleado_o_admin_required
def history():
    args = request.args
    requested_user = args.get("usuario", type=int)
    user_id = requested_user if session["user"]["rol"] == "administrador" else session["user"]["id"]
    sales = get_repo().list_sales(
        args.get("numero", ""), user_id, args.get("fecha", ""), args.get("estado", "")
    )
    users = get_repo().list_users(active=True) if session["user"]["rol"] == "administrador" else []
    return render_template("ventas/lista.html", ventas=sales, usuarios=users)


@bp.get("/ventas/<int:sale_id>")
@empleado_o_admin_required
def detail(sale_id):
    sale = get_repo().get_sale(sale_id)
    if not sale:
        abort(404)
    if session["user"]["rol"] != "administrador" and sale["usuario_id"] != session["user"]["id"]:
        abort(403)
    return render_template("ventas/detalle.html", venta=sale)


@bp.route("/ventas/nueva", methods=["GET", "POST"])
@empleado_o_admin_required
def new():
    if request.method == "GET":
        return render_template("ventas/pos.html")
    try:
        result = register_sale(get_repo(), session["user"]["id"], request.get_json(silent=True))
    except ValueError as exc:
        return jsonify(ok=False, message=str(exc)), 400
    except Exception as exc:
        current_app.logger.exception("No se pudo registrar la venta")
        text = str(exc).lower()
        message = "Stock insuficiente para completar la venta." if "stock insuficiente" in text else "No se pudo completar la venta. Revisa los productos e inténtalo nuevamente."
        return jsonify(ok=False, message=message), 409
    audit(
        "REGISTRAR_VENTA", "VENTAS",
        f"{session['user']['nombre']} registró la venta {result['numero_venta']} por S/ {Decimal(str(result['total'])):.2f}",
        "ventas", result["id"], after=result,
    )
    return jsonify(ok=True, venta=result), 201


@bp.post("/ventas/<int:sale_id>/anular")
@admin_required
def cancel(sale_id):
    try:
        result = get_repo().cancel_sale(sale_id, session["user"]["id"])
    except Exception as exc:
        current_app.logger.warning("No se pudo anular la venta %s: %s", sale_id, type(exc).__name__)
        return jsonify(ok=False, message="No se pudo anular la venta."), 409
    audit("ANULAR_VENTA", "VENTAS", f"Venta {result['numero_venta']} anulada", "ventas", sale_id, after=result)
    return jsonify(ok=True, venta=result)


@bp.get("/api/productos/buscar")
@empleado_o_admin_required
def product_search():
    query = request.args.get("q", "").strip()[:100]
    products = get_repo().search_pos_products(query, limit=20)
    return jsonify(ok=True, productos=[serialize_product(product) for product in products])


@bp.get("/api/productos/codigo/<path:barcode>")
@empleado_o_admin_required
def product_barcode(barcode):
    product = get_repo().product_by_barcode(barcode.strip()[:100])
    if not product:
        return jsonify(ok=False, message="Producto no encontrado."), 404
    if int(product["stock"]) <= 0:
        return jsonify(ok=False, message="El producto no tiene stock disponible."), 409
    return jsonify(ok=True, producto=serialize_product(product))
