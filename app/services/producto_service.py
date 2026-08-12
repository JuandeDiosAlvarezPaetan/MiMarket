def product_payload(form):
    return {
        "codigo": form.codigo.data.strip().upper(), "nombre": form.nombre.data.strip(),
        "codigo_barras": (form.codigo_barras.data or "").strip() or None,
        "categoria_id": form.categoria_id.data, "descripcion": (form.descripcion.data or "").strip() or None,
        "precio_compra": str(form.precio_compra.data), "precio_venta": str(form.precio_venta.data),
        "stock_minimo": form.stock_minimo.data,
        "fecha_vencimiento": form.fecha_vencimiento.data.isoformat() if form.fecha_vencimiento.data else None,
    }
