document.querySelectorAll('.confirm-form').forEach(form=>form.addEventListener('submit',event=>{if(!window.confirm('¿Confirmas esta acción?'))event.preventDefault()}));
document.querySelectorAll('.sale-cancel-form').forEach(form => form.addEventListener('submit', async event => {
  event.preventDefault();
  if (!window.confirm('¿Anular esta venta y reponer todo el stock?')) return;
  const response = await fetch(form.action, {method: 'POST', headers: {'X-CSRFToken': document.querySelector('meta[name="csrf-token"]').content}});
  const data = await response.json();
  if (response.ok) window.location.reload();
  else window.alert(data.message || 'No se pudo anular la venta.');
}));
