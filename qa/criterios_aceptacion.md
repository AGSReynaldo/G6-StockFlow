# Criterios de aceptación de StockFlow

Versión propuesta por el equipo para su revisión formal. Cada historia tiene un escenario exitoso,
uno alternativo y uno de excepción. Los escenarios no constituyen evidencia de ejecución.

## HU-01. Administrar usuarios y roles

**1. Acceso autorizado.** Dado un administrador autenticado, cuando crea un usuario de bodega con datos válidos, entonces recibe 201 y el rol registrado es bodega.

**2. Acceso alternativo.** Dado un usuario de ventas autenticado, cuando consulta productos, entonces puede consultar existencias sin poder modificarlas.

**3. Acceso rechazado.** Dado un usuario de ventas autenticado, cuando intenta crear otro usuario o ajustar existencias, entonces recibe 403 y los datos permanecen iguales.

## HU-02. Registrar productos con SKU único

**1. Registro exitoso.** Dado un usuario de bodega autenticado, cuando registra un SKU nuevo y datos válidos, entonces el producto aparece en catálogo.

**2. Normalización.** Dado un SKU en minúsculas, cuando se registra, entonces el sistema lo normaliza a mayúsculas.

**3. Código duplicado.** Dado que existe el SKU CAFE-001, cuando se intenta crear cafe-001, entonces se rechaza con 409 sin duplicar el producto.

## HU-03. Registrar entradas y ajustes de inventario

**1. Entrada válida.** Dado un producto existente, cuando bodega registra un ajuste positivo con motivo, entonces aumenta el stock y queda una entrada auditada.

**2. Ajuste por merma.** Dado stock suficiente, cuando se registra un ajuste negativo con motivo, entonces se reduce solo la cantidad indicada.

**3. Stock negativo.** Dado stock insuficiente, cuando se intenta un ajuste que dejaría existencias negativas, entonces devuelve 409 sin movimiento.

## HU-04. Consultar existencias

**1. Consulta correcta.** Dado un vendedor autenticado, cuando abre Productos, entonces ve las existencias del catálogo.

**2. Consulta por código.** Dado un SKU existente, cuando se busca por su código, entonces se obtiene el artículo esperado.

**3. Consulta protegida.** Dado un usuario sin sesión, cuando solicita el catálogo, entonces recibe 401.

## HU-05. Crear pedido con líneas

**1. Pedido creado.** Dado un vendedor autenticado y artículos activos, cuando registra cantidades positivas, entonces se crea pedido pendiente con todas las líneas.

**2. Líneas repetidas.** Dado el mismo producto en dos líneas, cuando se crea el pedido, entonces ambas cantidades se consolidan en una sola línea.

**3. Cantidad incorrecta.** Dado una cantidad igual a cero, cuando se crea el pedido, entonces se rechaza con 400 sin crear el registro.

## HU-06. Confirmar pedido y descontar inventario

**1. Confirmación válida.** Dado pedido pendiente con existencias suficientes, cuando se confirma, entonces cambia a confirmado y descuenta una sola vez.

**2. Confirmación paralela.** Dado dos pedidos pendientes por la última unidad, cuando se confirman simultáneamente, entonces uno confirma y el otro se rechaza sin sobreventa.

**3. Confirmación insuficiente.** Dado un pedido con dos productos y uno insuficiente, cuando se confirma, entonces no se descuenta ninguna línea.

## HU-07. Marcar pedido confirmado como entregado

**1. Entrega válida.** Dado pedido confirmado, cuando bodega marca entregado, entonces cambia a entregado sin modificar nuevamente las existencias.

**2. Consulta posterior.** Dado pedido entregado, cuando se consulta el listado, entonces se mantiene su estado entregado.

**3. Entrega inválida.** Dado pedido pendiente, cuando bodega intenta entregarlo, entonces recibe 409 y continúa pendiente.

## HU-08. Cancelar y restaurar existencias cuando corresponda

**1. Cancelación confirmada.** Dado pedido confirmado, cuando bodega lo cancela, entonces devuelve la cantidad exacta una sola vez.

**2. Cancelación pendiente.** Dado pedido pendiente, cuando bodega lo cancela, entonces no modifica existencias.

**3. Cancelación repetida.** Dado pedido cancelado, cuando se intenta cancelarlo de nuevo, entonces recibe 409 sin devolver unidades adicionales.

## HU-09. Consultar estado de pedidos

**1. Listado de pedidos.** Dado usuario autenticado, cuando consulta Pedidos, entonces ve identificador, estado e ítems de los pedidos existentes.

**2. Cambio reflejado.** Dado pedido confirmado, cuando se consulta tras confirmar, entonces el estado indicado es confirmado.

**3. Sin sesión.** Dado usuario no autenticado, cuando consulta pedidos, entonces recibe 401.

## HU-10. Consultar historial de movimientos

**1. Movimientos completos.** Dado administrador autenticado, cuando consulta movimientos, entonces ve producto, variación, actor, motivo y fecha.

**2. Orden de movimientos.** Dado varios ajustes, cuando consulta el historial, entonces se presentan del más reciente al anterior.

**3. Auditoría denegada.** Dado vendedor autenticado, cuando solicita el historial, entonces recibe 403.
