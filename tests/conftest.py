from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from config import TestConfig


class FakeRepository:
    def __init__(self):
        self._roles = [{"id": 1, "nombre": "administrador"}, {"id": 2, "nombre": "empleado"}]
        self.users = [
            {"id": 1, "rol_id": 1, "roles": self._roles[0], "nombres": "Ada", "apellidos": "Admin", "correo": "admin@test.pe", "password_hash": generate_password_hash("Admin123"), "activo": True, "ultimo_acceso": None},
            {"id": 2, "rol_id": 2, "roles": self._roles[1], "nombres": "Eva", "apellidos": "Empleada", "correo": "empleado@test.pe", "password_hash": generate_password_hash("Empleado1"), "activo": True, "ultimo_acceso": None},
            {"id": 3, "rol_id": 2, "roles": self._roles[1], "nombres": "Ina", "apellidos": "Inactiva", "correo": "inactivo@test.pe", "password_hash": generate_password_hash("Inactivo1"), "activo": False, "ultimo_acceso": None},
        ]
        self.categories = [{"id": 1, "nombre": "Bebidas", "descripcion": "", "activo": True}]
        self.products = [{"id": 1, "categoria_id": 1, "categorias": self.categories[0], "codigo": "BEB-1", "codigo_barras": "775000000001", "nombre": "Agua", "descripcion": "", "precio_compra": "1.00", "precio_venta": "2.00", "stock": 10, "stock_minimo": 3, "fecha_vencimiento": (date.today()+timedelta(days=10)).isoformat(), "imagen_path": None, "imagen_url": None, "activo": True}]
        self.movements, self.logs, self.sales, self.sale_details = [], [], [], []
        self.storage = {}

    def get_user_by_email(self, email): return next((deepcopy(u) for u in self.users if u["correo"] == email), None)
    def get_user(self, uid): return next((deepcopy(u) for u in self.users if u["id"] == uid), None)
    def touch_login(self, uid): next(u for u in self.users if u["id"] == uid)["ultimo_acceso"] = datetime.now(timezone.utc).isoformat()
    def roles(self): return deepcopy(self._roles)
    def role_by_name(self, name): return next((deepcopy(r) for r in self._roles if r["nombre"] == name), None)
    def list_users(self, search="", role_id=None, active=None):
        rows = self.users
        if search: rows = [u for u in rows if search.lower() in (u["nombres"]+u["apellidos"]+u["correo"]).lower()]
        if role_id: rows = [u for u in rows if u["rol_id"] == int(role_id)]
        if active is not None: rows = [u for u in rows if u["activo"] is active]
        return deepcopy(rows)
    def create_user(self, data):
        row = {**data, "id": max(u["id"] for u in self.users)+1, "activo": True, "ultimo_acceso": None, "roles": next(r for r in self._roles if r["id"] == data["rol_id"])}
        self.users.append(row); return deepcopy(row)
    def update_user(self, uid, data):
        row = next(u for u in self.users if u["id"] == uid); row.update(data)
        if "rol_id" in data: row["roles"] = next(r for r in self._roles if r["id"] == data["rol_id"])
        return deepcopy(row)
    def active_admin_count(self): return len([u for u in self.users if u["activo"] and u["rol_id"] == 1])
    def list_categories(self, active_only=False): return deepcopy([c for c in self.categories if c["activo"] or not active_only])
    def get_category(self, cid): return next((deepcopy(c) for c in self.categories if c["id"] == cid), None)
    def create_category(self, data):
        row = {**data, "id": len(self.categories)+1, "activo": True}; self.categories.append(row); return deepcopy(row)
    def update_category(self, cid, data):
        row = next(c for c in self.categories if c["id"] == cid); row.update(data); return deepcopy(row)
    def list_products(self, search="", category_id=None, active_only=True):
        rows = self.products
        if active_only: rows = [p for p in rows if p["activo"]]
        if search: rows = [p for p in rows if search.lower() in (p["nombre"]+p["codigo"]+(p.get("codigo_barras") or "")).lower()]
        if category_id: rows = [p for p in rows if p["categoria_id"] == int(category_id)]
        return deepcopy(rows)
    def get_product(self, pid): return next((deepcopy(p) for p in self.products if p["id"] == pid), None)
    def create_product(self, data):
        row = {**data, "id": len(self.products)+1, "activo": True, "categorias": self.categories[0]}; self.products.append(row); return deepcopy(row)
    def update_product(self, pid, data):
        row = next(p for p in self.products if p["id"] == pid); row.update(data); return deepcopy(row)
    def upload_product_image(self, path, content, content_type): self.storage[path] = (content, content_type)
    def remove_product_image(self, path): self.storage.pop(path, None)
    def search_pos_products(self, search="", limit=20):
        rows = [p for p in self.products if p["activo"] and p["stock"] > 0 and search.lower() in (p["nombre"]+p["codigo"]+(p.get("codigo_barras") or "")).lower()]
        return deepcopy(rows[:limit])
    def product_by_barcode(self, barcode):
        return next((deepcopy(p) for p in self.products if p["activo"] and p.get("codigo_barras") == barcode), None)
    def register_sale(self, uid, items):
        user = next((u for u in self.users if u["id"] == uid and u["activo"]), None)
        if not user: raise ValueError("Usuario no disponible")
        grouped = {}
        for item in items: grouped[item["producto_id"]] = grouped.get(item["producto_id"], 0) + item["cantidad"]
        selected = []
        for pid, quantity in grouped.items():
            product = next((p for p in self.products if p["id"] == pid and p["activo"]), None)
            if not product: raise ValueError("Producto no disponible")
            if quantity > product["stock"]: raise RuntimeError("Stock insuficiente")
            selected.append((product, quantity))
        total = sum(Decimal(str(p["precio_venta"])) * quantity for p, quantity in selected)
        sale = {"id": len(self.sales)+1, "usuario_id": uid, "numero_venta": f"V-{len(self.sales)+1:06d}", "subtotal": str(total), "total": str(total), "cantidad_items": sum(grouped.values()), "estado": "completada", "created_at": datetime.now(timezone.utc).isoformat(), "usuarios": {"id":uid,"nombres":user["nombres"],"apellidos":user["apellidos"]}}
        self.sales.append(sale)
        for product, quantity in selected:
            old = product["stock"]; product["stock"] -= quantity
            detail = {"id":len(self.sale_details)+1,"venta_id":sale["id"],"producto_id":product["id"],"cantidad":quantity,"precio_unitario":product["precio_venta"],"subtotal":str(Decimal(str(product["precio_venta"]))*quantity),"productos":deepcopy(product)}
            self.sale_details.append(detail)
            self.movements.append({"id":len(self.movements)+1,"producto_id":product["id"],"usuario_id":uid,"venta_id":sale["id"],"tipo":"salida","cantidad":quantity,"stock_anterior":old,"stock_nuevo":product["stock"],"motivo":f"Venta N° {sale['numero_venta']}","created_at":datetime.now(timezone.utc).isoformat(),"productos":{"nombre":product["nombre"]},"usuarios":{"nombres":user["nombres"],"apellidos":user["apellidos"]}})
        return deepcopy(sale)
    def list_sales(self, number="", user_id=None, sale_date="", state=""):
        rows = [s for s in self.sales if (not number or number.lower() in s["numero_venta"].lower()) and (not user_id or s["usuario_id"] == user_id) and (not state or s["estado"] == state) and (not sale_date or s["created_at"].startswith(sale_date))]
        return deepcopy(rows)
    def get_sale(self, sale_id):
        sale = next((deepcopy(s) for s in self.sales if s["id"] == sale_id), None)
        if sale: sale["detalles"] = deepcopy([d for d in self.sale_details if d["venta_id"] == sale_id])
        return sale
    def cancel_sale(self, sale_id, uid):
        sale = next(s for s in self.sales if s["id"] == sale_id)
        if sale["estado"] != "completada": raise ValueError("Venta anulada")
        for detail in [d for d in self.sale_details if d["venta_id"] == sale_id]:
            product = next(p for p in self.products if p["id"] == detail["producto_id"]); old = product["stock"]; product["stock"] += detail["cantidad"]
            self.movements.append({"id":len(self.movements)+1,"producto_id":product["id"],"usuario_id":uid,"venta_id":sale_id,"tipo":"entrada","cantidad":detail["cantidad"],"stock_anterior":old,"stock_nuevo":product["stock"],"motivo":f"Anulación de venta N° {sale['numero_venta']}","created_at":datetime.now(timezone.utc).isoformat(),"productos":{"nombre":product["nombre"]},"usuarios":{"nombres":"Ada","apellidos":"Admin"}})
        sale["estado"] = "anulada"; return deepcopy(sale)
    def register_movement(self, pid, uid, kind, quantity, reason):
        product = next(p for p in self.products if p["id"] == pid); old = product["stock"]
        new = old + quantity if kind == "entrada" else old - quantity if kind == "salida" else quantity
        if new < 0: raise ValueError("Stock insuficiente")
        product["stock"] = new
        row = {"id": len(self.movements)+1, "producto_id": pid, "usuario_id": uid, "tipo": kind, "cantidad": quantity, "stock_anterior": old, "stock_nuevo": new, "motivo": reason, "created_at": datetime.now(timezone.utc).isoformat(), "productos": {"nombre": product["nombre"]}, "usuarios": {"nombres": "Test", "apellidos": "User"}}
        self.movements.append(row); return deepcopy(row)
    def list_movements(self, product_id=None, user_id=None, limit=100):
        rows = [m for m in self.movements if (not product_id or m["producto_id"] == product_id) and (not user_id or m["usuario_id"] == user_id)]
        return deepcopy(rows[-limit:])
    def stock_alerts(self, mode):
        if mode == "low": return deepcopy([p for p in self.products if p["activo"] and p["stock"] <= p["stock_minimo"]])
        today = date.today(); dated = [(p, date.fromisoformat(p["fecha_vencimiento"])) for p in self.products if p.get("fecha_vencimiento")]
        return deepcopy([p for p,d in dated if (mode == "soon" and today <= d <= today+timedelta(days=30)) or (mode == "expired" and d < today)])
    def dashboard(self, user_id=None, admin=False):
        products = self.list_products(); users = self.list_users(active=True) if admin else []
        today = date.today().isoformat(); sales = [s for s in self.sales if s["estado"]=="completada" and s["created_at"].startswith(today) and (admin or s["usuario_id"]==user_id)]
        return {"total_productos":len(products),"total_usuarios":len(users),"total_empleados":len([u for u in users if u["rol_id"]==2]),"stock_bajo":len(self.stock_alerts("low")),"por_vencer":len(self.stock_alerts("soon")),"vencidos":len(self.stock_alerts("expired")),"valor_inventario":sum(Decimal(p["precio_compra"])*p["stock"] for p in products),"movimientos":self.list_movements(user_id=user_id,limit=8),"logs":self.list_logs(limit=8) if admin else [],"ventas_hoy":len(sales),"monto_ventas_hoy":sum(Decimal(s["total"]) for s in sales),"items_vendidos_hoy":sum(s["cantidad_items"] for s in sales)}
    def create_log(self, data):
        row = {**data, "id": len(self.logs)+1, "created_at": datetime.now(timezone.utc).isoformat()}; self.logs.append(row); return deepcopy(row)
    def list_logs(self, user_id=None, action="", module="", start="", end="", limit=200):
        rows = [x for x in self.logs if (not user_id or x.get("usuario_id")==user_id) and (not action or x["accion"]==action) and (not module or x["modulo"]==module)]
        return deepcopy(rows[-limit:])


@pytest.fixture
def repo(): return FakeRepository()


@pytest.fixture
def app(repo): return create_app(TestConfig, repository=repo)


@pytest.fixture
def client(app): return app.test_client()


@pytest.fixture
def login_employee(client):
    client.post("/login", data={"correo":"empleado@test.pe","password":"Empleado1"})


@pytest.fixture
def login_admin(client):
    client.post("/admin", data={"correo":"admin@test.pe","password":"Admin123"})
