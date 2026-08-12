def product_data(**overrides):
    data={"codigo":"SNK-1","nombre":"Galletas","categoria_id":"1","descripcion":"","precio_compra":"1.50","precio_venta":"2.50","stock_minimo":"2","fecha_vencimiento":""}
    data.update(overrides)
    return data


def test_creacion_producto(client, login_employee, repo):
    response=client.post("/productos/nuevo",data=product_data(),follow_redirects=True)
    assert response.status_code==200 and any(p["codigo"]=="SNK-1" for p in repo.products)
    assert repo.products[-1]["stock"]==0 and repo.logs[-1]["accion"]=="CREAR_PRODUCTO"


def test_precio_negativo_rechazado(client, login_employee, repo):
    response=client.post("/productos/nuevo",data=product_data(precio_compra="-1"))
    assert response.status_code==200 and len(repo.products)==1


def test_edicion_muestra_valores_guardados(client, login_employee):
    response = client.get("/productos/1/editar")
    assert response.status_code == 200
    assert b'value="BEB-1"' in response.data
    assert b'value="Agua"' in response.data
    assert b'value="1.00"' in response.data
    assert b'value="2.00"' in response.data
    assert b'<option selected value="1">Bebidas</option>' in response.data


def test_empleado_no_desactiva_producto(client, login_employee):
    assert client.post("/productos/1/desactivar").status_code==403


def test_paginas_de_alertas_renderizan(client, login_employee):
    assert client.get("/stock-bajo").status_code == 200
    response = client.get("/vencimientos")
    assert response.status_code == 200 and b"pr\xc3\xb3ximo" in response.data
