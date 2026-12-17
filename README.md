<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/portada-dark.svg">
  <img src="docs/portada-light.svg" alt="MiMarket: inventario y punto de venta para minimarkets" width="100%">
</picture>

# MiMarket: inventario y punto de venta

Sistema web para que un minimarket venda, controle su stock y sepa qué productos están por agotarse o vencer.

**[Ver aplicación desplegada](https://mi-market-zeta.vercel.app)** (requiere una cuenta; no hay registro público)

![Punto de venta con productos en el carrito](docs/punto-de-venta.png)

<details>
<summary>Ver el dashboard administrativo</summary>

![Dashboard administrativo con indicadores de stock y ventas](docs/dashboard.png)

</details>

Las capturas usan datos ficticios.

## Objetivos

- Evitar ventas sin stock, incluso con varias cajas operando a la vez.
- Dejar registro de quién hizo cada movimiento y cada venta.
- Separar lo que puede hacer un empleado de lo que puede hacer un administrador.

## Tecnologías

| Capa | Herramientas |
| --- | --- |
| Backend | Python 3.12, Flask, Flask-WTF |
| Base de datos | PostgreSQL en Supabase, con funciones PL/pgSQL |
| Interfaz | Jinja2, Bootstrap 5, JavaScript |
| Pruebas | Pytest, 41 pruebas sin conexión a la base de datos |
| Despliegue | Vercel |

La autenticación y la autorización se resuelven en Flask. No usa Supabase Auth y ninguna credencial de base de datos llega al navegador.

## Arquitectura

```text
Navegador → Vercel → Flask → Supabase PostgreSQL
```

Flask valida formularios, sesiones, CSRF y permisos; los blueprints llaman a una capa de servicios; esa capa usa `supabase-py` con la service role key solo en el servidor. Los procedimientos PostgreSQL `registrar_movimiento_inventario`, `registrar_venta` y `anular_venta` bloquean las filas necesarias y ejecutan cada operación de stock en una única transacción.

### Modelo relacional

```text
roles 1 ─── N usuarios 1 ─── N movimientos_inventario N ─── 1 productos
                   │                                      │
                   └──────────── 1 ─── N logs             N
                                                          │
                                                          1
                                                     categorias
```

- `roles`: `administrador` y `empleado`.
- `usuarios`: cuentas con correo normalizado, hash Werkzeug y desactivación lógica.
- `categorias` y `productos`: catálogo con estado activo.
- `movimientos_inventario`: historial inmutable funcional de entradas, salidas y ajustes.
- `logs`: auditoría protegida por trigger contra edición o eliminación.

## Funcionalidad

- Inicio independiente en `/login` y `/admin`, sesiones seguras y cierre mediante POST.
- Permisos de administrador/empleado verificados en cada ruta.
- Productos: búsqueda, filtro, alta, edición, activación y desactivación lógica.
- Categorías: alta, edición, activación y desactivación administrativa.
- Inventario: entradas, salidas, ajustes administrativos e historial por producto.
- Salidas protegidas contra stock negativo, incluso ante operaciones concurrentes.
- Alertas de stock bajo, próximos vencimientos (30 días) y vencidos.
- Usuarios: búsqueda, filtros, altas, edición, rol, estado y restablecimiento de contraseña.
- Protección del último administrador y de la cuenta administrativa propia.
- Dashboards por rol y auditoría filtrable por usuario, acción, módulo y fechas.
- Páginas 403, 404 y 500; interfaz responsive con Bootstrap 5.
- Punto de venta en `/ventas/nueva` para administrador y empleado, con scanner USB/entrada manual, búsqueda por nombre, código interno o código de barras y carrito en el navegador.
- Historial y detalle de ventas. El empleado consulta sus ventas; el administrador puede filtrar todas y anular una venta, reponiendo el stock de forma transaccional.
- Imágenes de productos en Supabase Storage, miniaturas y placeholder accesible cuando no existe imagen.

## Módulo POS y ventas

El carrito conserva temporalmente `producto_id` y `cantidad` en el navegador. Al confirmar, Flask envía únicamente esos datos al RPC `registrar_venta`; PostgreSQL vuelve a leer precios, valida usuario/productos/stock, calcula importes, crea cabecera y detalles, descuenta existencias y registra movimientos. Si falla un solo artículo, toda la transacción se revierte.

Los números se generan mediante la secuencia PostgreSQL `ventas_numero_seq` con formato `V-000001`. No se calculan en JavaScript. Los importes definitivos usan `numeric`, y no existe venta parcial ni stock negativo.

## Requisitos

- Python 3.11 a 3.13 (se recomienda Python 3.12 en Windows).
- Un proyecto de [Supabase](https://supabase.com/) con acceso al SQL Editor.
- Git y, para despliegue, una cuenta de Vercel.

## Instalación local

En PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edite `.env`:

```env
SUPABASE_URL=https://TU-PROYECTO.supabase.co
SUPABASE_SERVICE_ROLE_KEY=clave-secreta-sb_secret_o-service-role-legacy
FLASK_SECRET_KEY=una-clave-larga-aleatoria
APP_ENV=development
```

No use la clave `anon`. Utilice una clave secreta moderna `sb_secret_...` (recomendada) o la `service_role` heredada. Debe permanecer en el servidor y `.env` está excluido de Git.

### Preparar Supabase

1. Abra **SQL Editor** en Supabase.
2. Copie y ejecute completo [`supabase/schema.sql`](supabase/schema.sql).
3. El archivo crea tablas, restricciones, índices, triggers, función transaccional, roles y categorías iniciales.
4. [`supabase/seed.sql`](supabase/seed.sql) es opcional e idempotente; repone las categorías base.

Para actualizar una instalación existente, ejecute una sola vez y completo [`supabase/sales_migration.sql`](supabase/sales_migration.sql). Este script agrega código de barras e imagen a productos, tablas de ventas/detalles, trazabilidad desde movimientos y los RPC transaccionales.

### Storage de productos

Ejecute [`supabase/storage_setup.sql`](supabase/storage_setup.sql) en SQL Editor. Crea/configura el bucket público `productos`, limita archivos a 2 MB y acepta solo JPEG, PNG y WebP. La lectura es pública porque el catálogo no contiene información sensible; altas y eliminaciones las realiza exclusivamente Flask con `service_role`.

En el formulario de producto se guarda solo `imagen_path`. El archivo recibe una ruta aleatoria `{producto_id}/{uuid}.ext`; nunca se escribe en el filesystem efímero de Vercel. Al reemplazarlo, primero se publica la nueva imagen y luego se elimina la anterior cuando es seguro.

### Security Advisor de Supabase

En una instalación existente, ejecute [`supabase/security_hardening.sql`](supabase/security_hardening.sql) para fijar el `search_path` de las funciones auxiliares y retirar la política que permitía listar objetos del bucket. Las imágenes continúan accesibles mediante su URL pública.

Los avisos informativos **RLS Enabled No Policy** son intencionales: MiMarket no concede acceso a `anon` ni `authenticated`; todas las consultas pasan por Flask usando `service_role` exclusivamente en el servidor. No agregue políticas públicas solo para ocultar esos avisos.

El esquema activa RLS sin políticas para `anon` ni `authenticated`. La aplicación accede exclusivamente desde Flask mediante `service_role`.

### Crear el administrador inicial

Después de ejecutar el esquema y configurar `.env`:

```powershell
python scripts/create_admin.py
```

El script solicita nombres, apellidos, correo y contraseña de forma interactiva. La contraseña no se muestra, exige 8 caracteres, una letra y un número, y solo se guarda su hash. No hay credenciales predeterminadas ni contraseñas de prueba válidas contra producción.

### Ejecutar

```powershell
python index.py
```

Abra `http://127.0.0.1:5000`. Empleados ingresan en `/login`; administradores en `/admin`.

## Pruebas

La suite usa un repositorio en memoria y no toca Supabase:

```powershell
python -m pytest -q
python -m compileall app scripts index.py
```

Cubre sesión válida e inválida, permisos, productos, imágenes, búsquedas POS, ventas simples y múltiples, cálculo de totales, rollback por stock insuficiente, detalles, movimientos, auditoría y anulación administrativa.

## Despliegue en Vercel

1. Suba el repositorio a GitHub sin `.env`.
2. En Vercel, seleccione **Add New → Project** e importe el repositorio.
3. No es necesario elegir un framework: Vercel detecta Flask, [`vercel.json`](vercel.json) declara el framework y [`index.py`](index.py) exporta la instancia `app`.
4. En **Project Settings → Environment Variables**, configure las cuatro variables indicadas abajo para Production (y Preview si corresponde).
5. Despliegue. Vercel instala [`requirements.txt`](requirements.txt).
6. Compruebe `/admin`, inicie sesión y luego revise `/admin/logs`.

No se escribe información persistente en el disco de Vercel. La persistencia está en Supabase.

## Variables de entorno

| Variable | Obligatoria | Uso |
|---|---:|---|
| `SUPABASE_URL` | Sí | URL del proyecto Supabase |
| `SUPABASE_SERVICE_ROLE_KEY` | Sí | Clave `sb_secret_...` o `service_role` heredada para acceso exclusivo del servidor |
| `FLASK_SECRET_KEY` | Sí | Firma de sesiones y tokens CSRF |
| `APP_ENV` | Sí | `development` local o `production` en Vercel |

En producción las cookies de sesión usan `Secure`, `HttpOnly` y `SameSite=Lax`. Si falta una variable obligatoria, el arranque falla con un mensaje explícito.

## Estructura principal

```text
index.py                       # punto de entrada local/Vercel
config.py                      # configuración y validación de entorno
app/
  blueprints/                  # auth, admin e inventario
  services/                    # acceso a datos y reglas de dominio
  templates/                   # Jinja2/Bootstrap
public/static/                 # CSS y JavaScript, servido también por el CDN de Vercel
supabase/schema.sql            # modelo y operación atómica de stock
supabase/sales_migration.sql   # actualización idempotente del módulo de ventas
supabase/storage_setup.sql     # bucket público limitado para imágenes de productos
scripts/create_admin.py        # primer administrador
tests/                         # pruebas pytest sin red
```

## Errores comunes

- **Faltan variables de entorno**: copie `.env.example` a `.env`; no agregue comillas innecesarias.
- **Invalid API key / 401**: use la service role key del mismo proyecto que `SUPABASE_URL`, solo en el servidor.
- **No existe el rol administrador**: ejecute primero `supabase/schema.sql` completo.
- **CSRF token missing**: recargue el formulario; las mutaciones manuales deben incluir el token y usar POST.
- **Cookie no funciona en HTTP local**: use `APP_ENV=development`. En producción debe ser `production` para activar `Secure`.
- **Código o correo duplicado**: ambos son únicos; edite el registro existente o use otro valor.
- **Stock insuficiente**: registre primero una entrada. El stock no se edita desde el formulario del producto.
- **Error después de modificar el SQL**: vuelva a ejecutar el esquema; usa `if not exists`, `create or replace` y `on conflict` donde corresponde.

## Seguridad operativa

No incluya claves reales en commits, capturas, JavaScript ni logs. Rote inmediatamente una service role key que haya sido expuesta. Para un entorno real, añada monitoreo de errores, copias de seguridad de Supabase y límites de intentos de inicio de sesión a nivel de Vercel/WAF.
