def test_salida_valida(client, login_employee, repo):
    response=client.post("/productos/1/movimiento",data={"tipo":"salida","cantidad":"4","motivo":"Venta"},follow_redirects=True)
    assert response.status_code==200 and repo.get_product(1)["stock"]==6
    assert repo.movements[-1]["stock_anterior"]==10 and repo.logs[-1]["accion"]=="SALIDA_STOCK"


def test_salida_mayor_al_stock(client, login_employee, repo):
    response=client.post("/productos/1/movimiento",data={"tipo":"salida","cantidad":"11","motivo":"Venta"})
    assert b"Stock insuficiente" in response.data and repo.get_product(1)["stock"]==10


def test_empleado_no_puede_ajustar(client, login_employee, repo):
    response=client.post("/productos/1/movimiento",data={"tipo":"ajuste","cantidad":"3","motivo":"Conteo"})
    assert response.status_code in (200,403) and repo.get_product(1)["stock"]==10

