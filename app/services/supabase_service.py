from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def lima_timezone():
    """Zona horaria operativa; Windows puede no incluir la base IANA."""
    try:
        return ZoneInfo("America/Lima")
    except ZoneInfoNotFoundError:
        # Perú usa UTC-05:00 sin horario de verano. Evita romper el dashboard
        # mientras tzdata no esté disponible en el entorno de ejecución.
        return timezone(timedelta(hours=-5))


class RepositoryError(RuntimeError):
    pass


class SupabaseRepository:
    """Único punto de acceso servidor→Supabase. La service key nunca sale de aquí."""

    def __init__(self, url, key):
        from supabase import create_client
        self.client = create_client(url, key)

    @staticmethod
    def _data(response):
        return response.data or []

    @staticmethod
    def _search_term(value):
        # PostgREST or_ usa una gramática propia; limitar metacaracteres evita alterar el filtro.
        return re.sub(r"[^\w\s@+\-]", " ", value, flags=re.UNICODE).strip()

    def get_user_by_email(self, email):
        # eq() envía el valor como filtro PostgREST codificado; nunca se concatena SQL.
        rows = self._data(self.client.table("usuarios").select("*, roles(id,nombre)").eq("correo", email).limit(1).execute())
        return rows[0] if rows else None

    def get_user(self, user_id):
        rows = self._data(self.client.table("usuarios").select("*, roles(id,nombre)").eq("id", user_id).limit(1).execute())
        return rows[0] if rows else None

    def touch_login(self, user_id):
        self.client.table("usuarios").update({"ultimo_acceso": datetime.now(timezone.utc).isoformat()}).eq("id", user_id).execute()

    def roles(self):
        return self._data(self.client.table("roles").select("*").order("id").execute())

    def role_by_name(self, name):
        rows = self._data(self.client.table("roles").select("*").eq("nombre", name).limit(1).execute())
        return rows[0] if rows else None

    def list_users(self, search="", role_id=None, active=None):
        query = self.client.table("usuarios").select("*, roles(id,nombre)").order("created_at", desc=True)
        if search:
            safe = self._search_term(search)
            query = query.or_(f"nombres.ilike.%{safe}%,apellidos.ilike.%{safe}%,correo.ilike.%{safe}%")
        if role_id:
            query = query.eq("rol_id", role_id)
        if active is not None:
            query = query.eq("activo", active)
        return self._data(query.execute())

    def create_user(self, data):
        rows = self._data(self.client.table("usuarios").insert(data).execute())
        return rows[0]

    def update_user(self, user_id, data):
        rows = self._data(self.client.table("usuarios").update(data).eq("id", user_id).execute())
        return rows[0]

    def active_admin_count(self):
        role = self.role_by_name("administrador")
        if not role:
            return 0
        response = self.client.table("usuarios").select("id", count="exact").eq("rol_id", role["id"]).eq("activo", True).execute()
        return response.count or 0

    def list_categories(self, active_only=False):
        query = self.client.table("categorias").select("*").order("nombre")
        if active_only:
            query = query.eq("activo", True)
        return self._data(query.execute())

    def get_category(self, category_id):
        rows = self._data(self.client.table("categorias").select("*").eq("id", category_id).limit(1).execute())
        return rows[0] if rows else None

    def create_category(self, data):
        rows = self._data(self.client.table("categorias").insert(data).execute())
        return rows[0]

    def update_category(self, category_id, data):
        rows = self._data(self.client.table("categorias").update(data).eq("id", category_id).execute())
        return rows[0]

    def list_products(self, search="", category_id=None, active_only=True):
        query = self.client.table("productos").select("*, categorias(id,nombre)").order("nombre")
        if active_only:
            query = query.eq("activo", True)
        if search:
            safe = self._search_term(search)
            query = query.or_(f"nombre.ilike.%{safe}%,codigo.ilike.%{safe}%,codigo_barras.ilike.%{safe}%")
        if category_id:
            query = query.eq("categoria_id", category_id)
        return [self._with_product_image(row) for row in self._data(query.execute())]

    def get_product(self, product_id):
        rows = self._data(self.client.table("productos").select("*, categorias(id,nombre)").eq("id", product_id).limit(1).execute())
        return self._with_product_image(rows[0]) if rows else None

    def create_product(self, data):
        rows = self._data(self.client.table("productos").insert(data).execute())
        return rows[0]

    def update_product(self, product_id, data):
        rows = self._data(self.client.table("productos").update(data).eq("id", product_id).execute())
        return rows[0]

    def product_image_url(self, path):
        if not path:
            return None
        try:
            return self.client.storage.from_("productos").get_public_url(path)
        except Exception:
            return None

    def _with_product_image(self, product):
        row = dict(product)
        row["imagen_url"] = self.product_image_url(row.get("imagen_path"))
        return row

    def upload_product_image(self, path, content, content_type):
        return self.client.storage.from_("productos").upload(
            path, content, {"content-type": content_type, "upsert": "false"}
        )

    def remove_product_image(self, path):
        if path:
            self.client.storage.from_("productos").remove([path])

    def search_pos_products(self, search="", limit=20):
        query = (self.client.table("productos")
                 .select("id,codigo,codigo_barras,nombre,precio_venta,stock,imagen_path,categorias(nombre)")
                 .eq("activo", True).gt("stock", 0).order("nombre").limit(limit))
        if search:
            safe = self._search_term(search)
            query = query.or_(f"nombre.ilike.%{safe}%,codigo.ilike.%{safe}%,codigo_barras.ilike.%{safe}%")
        return [self._with_product_image(row) for row in self._data(query.execute())]

    def product_by_barcode(self, barcode):
        rows = self._data(
            self.client.table("productos")
            .select("id,codigo,codigo_barras,nombre,precio_venta,stock,imagen_path,categorias(nombre)")
            .eq("codigo_barras", barcode).eq("activo", True).limit(1).execute()
        )
        return self._with_product_image(rows[0]) if rows else None

    def register_sale(self, user_id, items):
        data = self.client.rpc("registrar_venta", {"p_usuario_id": user_id, "p_items": items}).execute().data
        return data[0] if isinstance(data, list) and data else data

    def cancel_sale(self, sale_id, user_id):
        data = self.client.rpc("anular_venta", {"p_venta_id": sale_id, "p_usuario_id": user_id}).execute().data
        return data[0] if isinstance(data, list) and data else data

    def list_sales(self, number="", user_id=None, sale_date="", state=""):
        query = (self.client.table("ventas")
                 .select("*, usuarios(id,nombres,apellidos)")
                 .order("created_at", desc=True).limit(250))
        if number:
            query = query.ilike("numero_venta", f"%{self._search_term(number)}%")
        if user_id:
            query = query.eq("usuario_id", user_id)
        if sale_date:
            query = query.gte("created_at", f"{sale_date}T00:00:00-05:00").lt("created_at", f"{sale_date}T23:59:59.999999-05:00")
        if state in ("completada", "anulada"):
            query = query.eq("estado", state)
        return self._data(query.execute())

    def get_sale(self, sale_id):
        rows = self._data(
            self.client.table("ventas").select("*, usuarios(id,nombres,apellidos)")
            .eq("id", sale_id).limit(1).execute()
        )
        if not rows:
            return None
        sale = rows[0]
        sale["detalles"] = self._data(
            self.client.table("detalle_ventas")
            .select("*, productos(id,codigo,codigo_barras,nombre,imagen_path)")
            .eq("venta_id", sale_id).order("id").execute()
        )
        for detail in sale["detalles"]:
            detail["productos"] = self._with_product_image(detail.get("productos") or {})
        return sale

    def sales_today(self, user_id=None):
        lima = lima_timezone()
        start_local = datetime.now(lima).replace(hour=0, minute=0, second=0, microsecond=0)
        query = (self.client.table("ventas").select("id,total,cantidad_items")
                 .eq("estado", "completada")
                 .gte("created_at", start_local.astimezone(timezone.utc).isoformat()))
        if user_id:
            query = query.eq("usuario_id", user_id)
        rows = self._data(query.execute())
        return {
            "ventas_hoy": len(rows),
            "monto_ventas_hoy": sum(Decimal(str(row["total"])) for row in rows),
            "items_vendidos_hoy": sum(int(row["cantidad_items"]) for row in rows),
        }

    def register_movement(self, product_id, user_id, kind, quantity, reason):
        rows = self._data(self.client.rpc("registrar_movimiento_inventario", {
            "p_producto_id": product_id, "p_usuario_id": user_id, "p_tipo": kind,
            "p_cantidad": quantity, "p_motivo": reason,
        }).execute())
        return rows[0] if rows else None

    def list_movements(self, product_id=None, user_id=None, limit=100):
        query = self.client.table("movimientos_inventario").select("*, productos(codigo,nombre), usuarios(nombres,apellidos)").order("created_at", desc=True).limit(limit)
        if product_id:
            query = query.eq("producto_id", product_id)
        if user_id:
            query = query.eq("usuario_id", user_id)
        return self._data(query.execute())

    def stock_alerts(self, mode):
        products = self.list_products(active_only=True)
        today, horizon = date.today(), date.today() + timedelta(days=30)
        if mode == "low":
            return [p for p in products if int(p["stock"]) <= int(p["stock_minimo"])]
        result = []
        for product in products:
            raw = product.get("fecha_vencimiento")
            if not raw:
                continue
            expires = date.fromisoformat(str(raw)[:10])
            if mode == "expired" and expires < today:
                result.append(product)
            elif mode == "soon" and today <= expires <= horizon:
                result.append(product)
        return result

    def dashboard(self, user_id=None, admin=False):
        products = self.list_products(active_only=True)
        users = self.list_users(active=True) if admin else []
        employees = [u for u in users if (u.get("roles") or {}).get("nombre") == "empleado"]
        result = {
            "total_productos": len(products), "total_usuarios": len(users), "total_empleados": len(employees),
            "stock_bajo": len(self.stock_alerts("low")), "por_vencer": len(self.stock_alerts("soon")),
            "vencidos": len(self.stock_alerts("expired")),
            "valor_inventario": sum(Decimal(str(p["precio_compra"])) * int(p["stock"]) for p in products),
            "movimientos": self.list_movements(user_id=None if admin else user_id, limit=8),
            "logs": self.list_logs(limit=8) if admin else [],
        }
        result.update(self.sales_today(None if admin else user_id))
        return result

    def create_log(self, data):
        rows = self._data(self.client.table("logs").insert(data).execute())
        return rows[0] if rows else data

    def list_logs(self, user_id=None, action="", module="", start="", end="", limit=200):
        query = self.client.table("logs").select("*").order("created_at", desc=True).limit(limit)
        if user_id:
            query = query.eq("usuario_id", user_id)
        if action:
            query = query.eq("accion", action)
        if module:
            query = query.eq("modulo", module)
        if start:
            query = query.gte("created_at", f"{start}T00:00:00Z")
        if end:
            query = query.lte("created_at", f"{end}T23:59:59Z")
        return self._data(query.execute())
