# Guía del repositorio

- Mantener todo acceso a datos dentro de `app/services/`.
- No exponer ni registrar `SUPABASE_SERVICE_ROLE_KEY`.
- Las mutaciones usan POST y protección CSRF.
- El stock solo cambia mediante `registrar_movimiento_inventario`.
- Usuarios, categorías y productos se desactivan lógicamente; no se borran.
- Ejecutar `pytest` y `python -m compileall app scripts` antes de entregar cambios.
