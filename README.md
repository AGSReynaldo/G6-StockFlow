# StockFlow

**Sistema interno de gestión de inventario y pedidos para Nativa Market S.A.**

Prototipo funcional creado a partir del primer entregable del proyecto académico de ULACIT. Utiliza una interfaz web de HTML, CSS y JavaScript, una API REST en Python con Flask y una base de datos SQLite. No implementa tienda pública, pagos, facturación, contabilidad, aplicaciones móviles ni múltiples bodegas.

Proyecto del curso **Pruebas y Aseguramiento de la Calidad del Software** – ULACIT (Grupo 6).

[![QA StockFlow](https://github.com/AGSReynaldo/G6-StockFlow/actions/workflows/tests.yml/badge.svg)](https://github.com/AGSReynaldo/G6-StockFlow/actions/workflows/tests.yml)

## Equipo

| Integrante | Rol |
|---|---|
| Reynaldo Andrés Gutiérrez Solano | PM y Scrum Master |
| Marco Andros Dávila Morales | Analista / Product Owner |
| Randy Jiménez Cruz | Arquitecto y desarrollador líder |
| Emmanuel Miranda Gómez | Líder de calidad (QA) |

La estructura de desglose del trabajo (EDT) está en [docs/edt.png](docs/edt.png) y el backlog en la pestaña **Issues** del repositorio.

## 1. Requisitos

- Python 3.10 o superior
- Visual Studio Code (recomendado)
- Acceso a una terminal o PowerShell

## 2. Instalación en Windows (PowerShell)

Desde la carpeta raíz `StockFlow`:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Si PowerShell no permite activar el entorno, ejecutá directamente los comandos con `.\.venv\Scripts\python.exe` o ajustá la política local del entorno según las normas de tu equipo.

**Antes de iniciar, configurá una clave secreta persistente** para que las sesiones no se invaliden al reiniciar el servidor:

```powershell
$env:STOCKFLOW_SECRET_KEY = "REEMPLAZAR_POR_UNA_CLAVE_LARGA_Y_ALEATORIA"
```

A continuación ejecutá:

```powershell
python -m flask --app run.py init-db
python -m flask --app run.py create-admin admin
python run.py
```

`create-admin` pedirá una contraseña (mínimo 8 caracteres) y la confirmación. **No se entrega ninguna cuenta ni contraseña predefinida.**

Si querés mostrar el sistema con productos de ejemplo en clase, ejecutá una vez, antes de iniciar el servidor:

```powershell
python -m flask --app run.py seed-demo
```

La carga es opcional y solo utiliza productos ficticios. Si los códigos ya existen, no se duplican.

Abrí la aplicación en <http://127.0.0.1:5000/> y entrá con la cuenta que acabás de crear.

### Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export STOCKFLOW_SECRET_KEY='REEMPLAZAR_POR_UNA_CLAVE_LARGA_Y_ALEATORIA'
flask --app run.py init-db
flask --app run.py create-admin admin
python run.py
```

## 3. Primer recorrido

1. Iniciá sesión como administrador.
2. En **Usuarios**, creá cuentas con rol `bodega` y `ventas`.
3. En **Productos**, registrá artículos con SKU único y existencias iniciales.
4. Con la cuenta de **ventas**, creá un pedido y confirmalo si hay unidades suficientes.
5. Con la cuenta de **bodega**, marcá el pedido como entregado o cancelá un pedido pendiente/confirmado.
6. Con la cuenta de **administrador**, consultá el historial de movimientos.

## 4. Reglas y permisos

| Función | Administrador | Bodega | Ventas |
| --- | :---: | :---: | :---: |
| Consultar productos y pedidos | Sí | Sí | Sí |
| Registrar producto y ajustar existencias | Sí | Sí | No |
| Crear y confirmar pedidos | Sí | No | Sí |
| Entregar y cancelar pedidos | Sí | Sí | No |
| Consultar auditoría y crear usuarios | Sí | No | No |

Reglas esenciales:

- Los códigos de producto (SKU) son únicos, sin diferenciar mayúsculas y minúsculas.
- El inventario no puede ser negativo (validación de negocio y restricción SQL).
- Crear un pedido pendiente no reduce las existencias.
- Confirmar un pedido descuenta las unidades **una sola vez**, dentro de una transacción `BEGIN IMMEDIATE`.
- Si un artículo no tiene existencias suficientes, **ninguna línea del pedido se descuenta**.
- Cancelar un pedido confirmado devuelve el stock exactamente una vez. Cancelar un pendiente no modifica el stock.
- No se permite cancelar pedidos entregados (decisión operativa de esta primera versión).
- Los movimientos registran usuario, fecha, motivo, producto, variación y pedido relacionado, cuando corresponde.
- Las contraseñas se almacenan como hashes, no como texto plano.

## 5. API REST

Todos los endpoints mutables requieren sesión activa y el encabezado `X-CSRF-Token`. El frontend obtiene el token con `GET /api/session`. Las respuestas y los errores son JSON.

| Método | Ruta | Función |
| --- | --- | --- |
| GET | `/api/session` | Usuario actual y token CSRF |
| POST | `/api/auth/login` | Iniciar sesión |
| POST | `/api/auth/logout` | Cerrar sesión |
| GET | `/api/products` | Consultar catálogo |
| POST | `/api/products` | Registrar artículo |
| POST | `/api/products/{id}/adjustments` | Ajustar existencias |
| GET | `/api/orders` | Consultar pedidos |
| POST | `/api/orders` | Crear pedido pendiente |
| POST | `/api/orders/{id}/confirm` | Confirmar y descontar |
| POST | `/api/orders/{id}/cancel` | Cancelar y devolver si corresponde |
| POST | `/api/orders/{id}/deliver` | Marcar entregado |
| GET | `/api/movements` | Auditoría (administrador) |
| GET | `/api/users` | Usuarios (administrador) |
| POST | `/api/users` | Crear usuario (administrador) |

**Ejemplos de solicitudes** (desde la sesión y con el token CSRF):

Registrar artículo:

```json
{"sku":"CAFE-001","name":"Café de altura","category":"Café","price":"4500.00","initial_stock":12}
```

Ajuste de existencias:

```json
{"delta":-2,"reason":"Conteo físico de bodega"}
```

Crear pedido:

```json
{"items":[{"product_id":1,"quantity":3},{"product_id":2,"quantity":1}]}
```

El precio de productos se almacena como entero de centésimos para evitar errores de punto flotante. El frontend muestra colones (CRC) por defecto.

## 6. Pruebas de calidad

```powershell
python -m pytest -q
```

La suite verifica autenticación, roles, protección CSRF, unicidad de SKU, inventario no negativo, registro de auditoría, confirmación idempotente por rechazo de duplicados, transaccionalidad de líneas, cancelación, entrega y dos confirmaciones concurrentes compitiendo por la misma unidad de stock.

## 7. Estructura

```text
StockFlow/
├── app/
│   ├── __init__.py          API Flask y reglas de negocio
│   ├── db.py                Conexión y transacciones
│   ├── schema.sql           Modelo relacional
│   ├── templates/index.html Interfaz principal
│   └── static/
│       ├── app.js           Interfaz y consumo de API
│       └── style.css        Diseño responsivo
├── tests/
│   ├── conftest.py
│   ├── test_quality_extended.py
│   └── test_stockflow.py
├── scripts/                 Validación de esquema y ejecución QA
├── qa/                      Plan de pruebas, casos, métricas, defectos y trazabilidad
├── docs/edt.png             EDT del proyecto
├── .github/workflows/       Pipeline CI (QA StockFlow)
├── run.py
├── requirements.txt
└── README.md
```

La base se crea en `instance/stockflow.sqlite` y no debe versionarse. Hacé respaldos del archivo con la aplicación detenida o mediante el mecanismo de backup de SQLite.

## 8. Alcances y limitaciones

Esta entrega es una **versión académica funcional**, no un sistema listo para operar en producción. Antes de uso real se requieren, como mínimo, configuración segura de despliegue (HTTPS y cookie `Secure`), gestión robusta de sesiones y secretos, recuperación de contraseña, paginación de catálogos extensos, copias de seguridad automatizadas, monitoreo, edición y desactivación de productos, mayor cobertura de pruebas y políticas de devolución para pedidos entregados.

La API y la lógica están separadas del frontend. Para un curso, se puede extender por incrementos con nuevas historias de usuario y pruebas asociadas en GitHub Projects.


## 9. Paquete QA para el entregable final

Este paquete agrega `qa/` con 30 escenarios manuales (tres por historia), backlog propuesto,
matriz de permisos, trazabilidad, métricas, planeación de siete sprints y cierre, bitácoras de
ceremonias, plantillas de defectos, cambios, causa raíz y pruebas cruzadas.

Para instalar también las herramientas de cobertura y ejecutar el reporte verificable:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts/run_qa.py
```

Los resultados se guardan localmente en `reports/` (ignorado por Git). El workflow en
`.github/workflows/tests.yml` vuelve a ejecutar el conjunto en cada push o pull request
y publica los XML como artefactos, únicamente cuando el repositorio tenga esos archivos
en la rama correspondiente. No se declara éxito de CI antes de revisar su ejecución real.

Consultar `qa/guia_evidencias.md`, `qa/plan_pruebas.md` y `qa/casos_prueba.csv` para completar
las evidencias manuales y el informe académico. Los campos de resultados permanecen sin
completar intencionalmente, ya que los debe registrar el equipo tras las pruebas.
