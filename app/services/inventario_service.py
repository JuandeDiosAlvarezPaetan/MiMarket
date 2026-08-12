def register(repository, product_id, user_id, kind, quantity, reason):
    if kind not in ("entrada", "salida", "ajuste"):
        raise ValueError("Tipo de movimiento inválido.")
    if quantity <= 0:
        raise ValueError("La cantidad debe ser mayor que cero.")
    product = repository.get_product(product_id)
    if not product or not product.get("activo"):
        raise ValueError("Producto no disponible.")
    if kind == "salida" and quantity > int(product["stock"]):
        raise ValueError("Stock insuficiente para registrar la salida.")
    return repository.register_movement(product_id, user_id, kind, quantity, reason.strip())
