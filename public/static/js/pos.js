(() => {
  const scanner = document.getElementById('barcode-input');
  if (!scanner) return;

  const search = document.getElementById('product-search');
  const results = document.getElementById('product-results');
  const cartBox = document.getElementById('cart-items');
  const alertBox = document.getElementById('pos-alert');
  const successBox = document.getElementById('sale-success');
  const checkout = document.getElementById('checkout-button');
  const confirmButton = document.getElementById('confirm-sale-button');
  const modalElement = document.getElementById('confirm-sale-modal');
  const modal = bootstrap.Modal.getOrCreateInstance(modalElement);
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  const cart = new Map();
  const money = value => `S/ ${Number(value).toFixed(2)}`;
  let timer;

  function notify(message, type = 'warning') {
    alertBox.className = `alert alert-${type}`;
    alertBox.textContent = message;
    window.setTimeout(() => alertBox.classList.add('d-none'), 3500);
  }

  function imageNode(product, className = 'product-thumb') {
    if (product.imagen) {
      const img = document.createElement('img');
      img.className = className;
      img.src = product.imagen;
      img.alt = `Imagen de ${product.nombre}`;
      img.loading = 'lazy';
      return img;
    }
    const placeholder = document.createElement('span');
    placeholder.className = `product-placeholder ${className}`;
    placeholder.innerHTML = '<i class="bi bi-box-seam" aria-hidden="true"></i>';
    placeholder.setAttribute('aria-label', 'Producto sin imagen');
    return placeholder;
  }

  function addProduct(product) {
    const current = cart.get(product.id);
    const quantity = current ? current.cantidad + 1 : 1;
    if (quantity > product.stock) {
      notify(`Solo hay ${product.stock} unidades disponibles de ${product.nombre}.`, 'danger');
      scanner.focus();
      return;
    }
    cart.set(product.id, {...product, cantidad: quantity});
    renderCart();
    scanner.value = '';
    scanner.focus();
  }

  function changeQuantity(id, change) {
    const item = cart.get(id);
    if (!item) return;
    const next = item.cantidad + change;
    if (next <= 0) cart.delete(id);
    else if (next > item.stock) notify(`Stock máximo disponible: ${item.stock}.`, 'danger');
    else item.cantidad = next;
    renderCart();
  }

  function renderCart() {
    cartBox.replaceChildren();
    if (!cart.size) {
      const empty = document.createElement('div');
      empty.className = 'empty-state';
      empty.innerHTML = '<i class="bi bi-basket display-5 d-block mb-2"></i>Escanea o selecciona un producto.';
      cartBox.append(empty);
    }
    let total = 0;
    let count = 0;
    cart.forEach(item => {
      total += Number(item.precio_venta) * item.cantidad;
      count += item.cantidad;
      const row = document.createElement('article');
      row.className = 'cart-item';
      const head = document.createElement('div');
      head.className = 'd-flex gap-2';
      head.append(imageNode(item));
      const info = document.createElement('div');
      info.className = 'flex-grow-1 min-w-0';
      const name = document.createElement('strong');
      name.className = 'd-block text-truncate';
      name.textContent = item.nombre;
      const code = document.createElement('small');
      code.className = 'text-muted';
      code.textContent = `${item.codigo} · ${money(item.precio_venta)}`;
      info.append(name, code);
      head.append(info);
      row.append(head);
      const controls = document.createElement('div');
      controls.className = 'cart-controls';
      const minus = document.createElement('button');
      minus.className = 'btn btn-sm btn-light'; minus.type = 'button'; minus.textContent = '−'; minus.ariaLabel = 'Disminuir cantidad';
      minus.addEventListener('click', () => changeQuantity(item.id, -1));
      const quantity = document.createElement('strong'); quantity.textContent = item.cantidad;
      const plus = document.createElement('button');
      plus.className = 'btn btn-sm btn-light'; plus.type = 'button'; plus.textContent = '+'; plus.ariaLabel = 'Aumentar cantidad';
      plus.addEventListener('click', () => changeQuantity(item.id, 1));
      const subtotal = document.createElement('strong'); subtotal.className = 'ms-auto'; subtotal.textContent = money(Number(item.precio_venta) * item.cantidad);
      const remove = document.createElement('button');
      remove.className = 'btn btn-sm btn-outline-danger'; remove.type = 'button'; remove.innerHTML = '<i class="bi bi-trash"></i>'; remove.ariaLabel = `Eliminar ${item.nombre}`;
      remove.addEventListener('click', () => { cart.delete(item.id); renderCart(); });
      controls.append(minus, quantity, plus, subtotal, remove);
      row.append(controls);
      cartBox.append(row);
    });
    document.getElementById('cart-count').textContent = `${count} producto${count === 1 ? '' : 's'}`;
    document.getElementById('cart-subtotal').textContent = money(total);
    document.getElementById('cart-total').textContent = money(total);
    checkout.disabled = !cart.size;
  }

  function renderProducts(products) {
    results.replaceChildren();
    if (!products.length) {
      const empty = document.createElement('div');
      empty.className = 'empty-state'; empty.textContent = 'No hay productos disponibles para esta búsqueda.';
      results.append(empty); return;
    }
    products.forEach(product => {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'product-result';
      button.append(imageNode(product, 'product-result-image'));
      const info = document.createElement('span'); info.className = 'product-result-info';
      const name = document.createElement('strong'); name.textContent = product.nombre;
      const meta = document.createElement('small'); meta.textContent = `${product.codigo}${product.codigo_barras ? ` · ${product.codigo_barras}` : ''}`;
      info.append(name, meta);
      const price = document.createElement('span'); price.className = 'product-result-price'; price.innerHTML = `<strong>${money(product.precio_venta)}</strong><small>${product.stock} disponibles</small>`;
      button.append(info, price);
      button.addEventListener('click', () => addProduct(product));
      results.append(button);
    });
  }

  async function loadProducts(query = '') {
    results.innerHTML = '<div class="empty-state py-4"><span class="spinner-border spinner-border-sm me-2"></span>Buscando…</div>';
    try {
      const response = await fetch(`/api/productos/buscar?q=${encodeURIComponent(query)}`);
      const data = await response.json();
      renderProducts(data.productos || []);
    } catch (_) {
      notify('No se pudo cargar el catálogo.', 'danger');
      results.replaceChildren();
    }
  }

  async function scanBarcode() {
    const code = scanner.value.trim();
    if (!code) return scanner.focus();
    try {
      const response = await fetch(`/api/productos/codigo/${encodeURIComponent(code)}`);
      const data = await response.json();
      if (!response.ok) notify(data.message || 'Producto no encontrado.', response.status === 409 ? 'danger' : 'warning');
      else addProduct(data.producto);
    } catch (_) { notify('No se pudo consultar el código.', 'danger'); }
    scanner.select(); scanner.focus();
  }

  scanner.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); scanBarcode(); } });
  document.getElementById('barcode-submit').addEventListener('click', scanBarcode);
  search.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => loadProducts(search.value.trim()), 250); });
  checkout.addEventListener('click', () => {
    const count = [...cart.values()].reduce((sum, item) => sum + item.cantidad, 0);
    const total = [...cart.values()].reduce((sum, item) => sum + Number(item.precio_venta) * item.cantidad, 0);
    document.getElementById('confirm-count').textContent = `${count} producto${count === 1 ? '' : 's'}`;
    document.getElementById('confirm-total').textContent = money(total);
    modal.show();
  });
  confirmButton.addEventListener('click', async () => {
    confirmButton.disabled = true; confirmButton.textContent = 'Procesando…';
    try {
      const response = await fetch('/ventas/nueva', {
        method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf},
        body: JSON.stringify({items: [...cart.values()].map(item => ({producto_id: item.id, cantidad: item.cantidad}))})
      });
      const data = await response.json();
      if (!response.ok) notify(data.message || 'No se pudo registrar la venta.', 'danger');
      else {
        cart.clear(); renderCart(); modal.hide();
        successBox.className = 'sale-success';
        successBox.innerHTML = `<i class="bi bi-check-circle-fill"></i><div><strong>Venta registrada correctamente</strong><span>N° ${data.venta.numero_venta} · Total: ${money(data.venta.total)}</span></div>`;
        loadProducts(search.value.trim());
      }
    } catch (_) { notify('No se pudo conectar con el servidor.', 'danger'); }
    finally { confirmButton.disabled = false; confirmButton.textContent = 'Confirmar venta'; scanner.focus(); }
  });

  loadProducts();
  window.setTimeout(() => scanner.focus(), 100);
})();
