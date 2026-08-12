from copy import deepcopy
from io import BytesIO
from datetime import timedelta

import app.services.supabase_service as supabase_service
from zoneinfo import ZoneInfoNotFoundError


def test_zona_horaria_lima_tiene_fallback_en_windows(monkeypatch):
    def missing_timezone(_key):
        raise ZoneInfoNotFoundError("tzdata no disponible")

    monkeypatch.setattr(supabase_service, "ZoneInfo", missing_timezone)
    assert supabase_service.lima_timezone().utcoffset(None) == timedelta(hours=-5)


def test_pos_requiere_autenticacion(client):
    assert client.get("/ventas/nueva").status_code == 302
    assert client.get("/api/productos/buscar?q=agua").status_code == 302


def test_empleado_puede_abrir_pos(client, login_employee):
    response = client.get("/ventas/nueva")
    assert response.status_code == 200
    assert b"Punto de venta" in response.data
    assert b"barcode-input" in response.data


def test_buscar_producto_por_nombre_y_codigo(client, login_employee):
    by_name = client.get("/api/productos/buscar?q=agua").get_json()
    by_code = client.get("/api/productos/buscar?q=BEB-1").get_json()
    assert by_name["productos"][0]["nombre"] == "Agua"
    assert by_code["productos"][0]["codigo"] == "BEB-1"
    assert "precio_compra" not in by_name["productos"][0]


def test_buscar_codigo_barras_y_producto_inexistente(client, login_employee):
    response = client.get("/api/productos/codigo/775000000001")
    assert response.status_code == 200 and response.get_json()["producto"]["id"] == 1
    missing = client.get("/api/productos/codigo/000")
    assert missing.status_code == 404 and missing.get_json()["ok"] is False


def test_producto_sin_stock_no_se_puede_agregar(client, login_employee, repo):
    repo.products[0]["stock"] = 0
    assert client.get("/api/productos/codigo/775000000001").status_code == 409
    assert client.get("/api/productos/buscar?q=agua").get_json()["productos"] == []


def test_registrar_venta_simple_reduce_stock_detalle_movimiento_y_log(client, login_employee, repo):
    response = client.post("/ventas/nueva", json={"items": [{"producto_id": 1, "cantidad": 2}]})
    data = response.get_json()
    assert response.status_code == 201
    assert data["venta"]["numero_venta"] == "V-000001"
    assert data["venta"]["total"] == "4.00"
    assert repo.products[0]["stock"] == 8
    assert repo.sale_details[0]["cantidad"] == 2
    assert repo.movements[0]["tipo"] == "salida" and repo.movements[0]["venta_id"] == 1
    assert repo.logs[-1]["accion"] == "REGISTRAR_VENTA" and repo.logs[-1]["modulo"] == "VENTAS"
    assert repo.sales[0]["usuario_id"] == 2


def test_venta_varios_productos_calcula_total(client, login_employee, repo):
    repo.products.append({**deepcopy(repo.products[0]), "id": 2, "codigo": "SNK-1", "codigo_barras": "775000000002", "nombre": "Galletas", "precio_venta": "3.50", "stock": 4})
    response = client.post("/ventas/nueva", json={"items": [{"producto_id": 1, "cantidad": 2}, {"producto_id": 2, "cantidad": 3}]})
    sale = response.get_json()["venta"]
    assert response.status_code == 201 and sale["total"] == "14.50" and sale["cantidad_items"] == 5
    assert len(repo.sale_details) == 2 and len(repo.movements) == 2
    assert [p["stock"] for p in repo.products] == [8, 1]


def test_stock_insuficiente_hace_rollback_completo(client, login_employee, repo):
    repo.products.append({**deepcopy(repo.products[0]), "id": 2, "codigo": "SNK-1", "codigo_barras": "775000000002", "stock": 1})
    response = client.post("/ventas/nueva", json={"items": [{"producto_id": 1, "cantidad": 2}, {"producto_id": 2, "cantidad": 2}]})
    assert response.status_code == 409
    assert [p["stock"] for p in repo.products] == [10, 1]
    assert repo.sales == [] and repo.sale_details == [] and repo.movements == []


def test_historial_y_detalle_de_venta(client, login_employee):
    client.post("/ventas/nueva", json={"items": [{"producto_id": 1, "cantidad": 1}]})
    assert b"V-000001" in client.get("/ventas").data
    detail = client.get("/ventas/1")
    assert detail.status_code == 200 and b"TOTAL PAGADO" in detail.data


def test_empleado_no_anula_y_admin_repone_stock(client, login_employee, repo):
    client.post("/ventas/nueva", json={"items": [{"producto_id": 1, "cantidad": 2}]})
    assert client.post("/ventas/1/anular").status_code == 403
    client.post("/logout")
    client.post("/admin", data={"correo": "admin@test.pe", "password": "Admin123"})
    response = client.post("/ventas/1/anular")
    assert response.status_code == 200 and repo.products[0]["stock"] == 10
    assert repo.sales[0]["estado"] == "anulada" and repo.logs[-1]["accion"] == "ANULAR_VENTA"


def _product_form(image):
    return {"codigo":"IMG-1","codigo_barras":"775099999999","nombre":"Producto imagen","categoria_id":"1","descripcion":"","precio_compra":"1.00","precio_venta":"2.00","stock_minimo":"1","fecha_vencimiento":"","imagen":image}


def test_imagen_producto_valida_se_guarda_en_storage(client, login_employee, repo):
    response = client.post("/productos/nuevo", data=_product_form((BytesIO(b"valid-image"), "foto.png", "image/png")), content_type="multipart/form-data")
    assert response.status_code == 302
    assert repo.products[-1]["imagen_path"].endswith(".png")
    assert repo.products[-1]["imagen_path"] in repo.storage


def test_imagen_producto_rechaza_formato_y_tamano(client, login_employee, repo):
    bad = client.post("/productos/nuevo", data=_product_form((BytesIO(b"x"), "foto.gif", "image/gif")), content_type="multipart/form-data")
    assert bad.status_code == 200 and len(repo.products) == 1
    huge = client.post("/productos/nuevo", data=_product_form((BytesIO(b"x" * (2*1024*1024+1)), "foto.png", "image/png")), content_type="multipart/form-data")
    assert huge.status_code == 200 and len(repo.products) == 1
