from decimal import Decimal


def serialize_product(product):
    return {
        "id": product["id"],
        "codigo": product["codigo"],
        "codigo_barras": product.get("codigo_barras"),
        "nombre": product["nombre"],
        "precio_venta": f"{Decimal(str(product['precio_venta'])):.2f}",
        "stock": int(product["stock"]),
        "imagen": product.get("imagen_url"),
        "categoria": (product.get("categorias") or {}).get("nombre"),
    }


def validate_sale_items(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list) or not payload["items"]:
        raise ValueError("Agrega al menos un producto a la venta.")
    items = []
    for item in payload["items"]:
        if not isinstance(item, dict):
            raise ValueError("El carrito contiene datos no válidos.")
        try:
            product_id, quantity = int(item["producto_id"]), int(item["cantidad"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("El carrito contiene datos no válidos.") from None
        if product_id <= 0 or quantity <= 0:
            raise ValueError("Las cantidades deben ser mayores que cero.")
        items.append({"producto_id": product_id, "cantidad": quantity})
    return items


def register_sale(repo, user_id, payload):
    return repo.register_sale(user_id, validate_sale_items(payload))
