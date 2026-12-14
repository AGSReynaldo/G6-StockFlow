# Guía de captura de evidencias para el equipo

Los videos de Daily Scrum y Sprint Review ya están en poder del equipo; colocar los vínculos reales
en OneDrive/Grabaciones del Proyecto y registrar fecha, sprint, participantes y contenido mostrado.
No se deben generar grabaciones ficticias ni declarar actividades que no estén documentadas.

## Inicio rápido

En Visual Studio Code desde StockFlow:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m flask --app run.py init-db
.\.venv\Scripts\python.exe -m flask --app run.py create-admin admin
.\.venv\Scripts\python.exe -m flask --app run.py seed-demo
.\.venv\Scripts\python.exe run.py
```

En otra terminal (con servidor abierto o detenido, los tests usan base temporal separada):

```powershell
.\.venv\Scripts\python.exe scripts/run_qa.py
```

El script guarda el reporte JUnit y un resumen JSON en `reports/`, y cobertura XML cuando está disponible.

## Capturas mínimas recomendadas, con identificador

1. `E01_inicio_admin.png`: inicio de sesión y tablero, sin mostrar contraseña.
2. `E02_producto_nuevo.png`: alta de artículo y código único (HU-02).
3. `E03_codigo_repetido.png`: mensaje por SKU duplicado y catálogo sin duplicados (HU-02).
4. `E04_entrada_y_ajuste.png`: ajuste y existencias, motivo visible (HU-03).
5. `E05_stock_negativo_bloqueado.png`: rechazo de ajuste que dejaría stock negativo (HU-03).
6. `E06_pedido_pendiente.png`: pedido creado, sin descuento (HU-05).
7. `E07_pedido_confirmado.png`: pedido confirmado, existencias reducidas exactamente una vez (HU-06).
8. `E08_sobreventa_bloqueada.png`: confirmación rechazada sin descuento parcial (HU-06).
9. `E09_cancelacion_devuelve.png`: pedido cancelado y stock restaurado (HU-08).
10. `E10_permiso_ventas_denegado.png`: vendedor no puede alterar inventario (HU-01).
11. `E11_historial.png`: auditoría con usuario, fecha, motivo y cantidad (HU-10).
12. `E12_ci.png`: ejecución de GitHub Actions con commit, fecha y resultado real.
13. `E13_pruebas.png`: salida de pytest y reportes generados.
14. `E14_cruzadas.png`: casos hallados por el equipo externo y sus conclusiones (si se realizó).
15. `E15_issues_pr.png`: incidencia, PR de corrección y evidencia de reprueba.

## Registro verificable

Completar `casos_prueba.csv` después de cada ejecución; guardar capturas con el mismo ID que el caso.
Completar `defectos.csv` solo cuando exista un defecto observado. Un defecto no se cierra por escribir
que se corrigió: debe tener referencia del cambio y resultado de la reprueba.

## Prueba de concurrencia

`tests/test_stockflow.py::test_simultaneous_confirmations_only_one_wins` crea dos pedidos que compiten
por la última unidad y exige respuestas 200/409. Ejecutar solo ese test y capturar salida:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_stockflow.py::test_simultaneous_confirmations_only_one_wins
```

## OneDrive

Crear (si aún no existe) la carpeta `Grabaciones del Proyecto`, más `Casos`, `Capturas`,
`Defectos`, `Métricas`, `Sprints`, `Trazabilidad`, `Cambios`, `Pruebas cruzadas` y `CI-CD`.
Al entregar, colocar los enlaces reales de OneDrive y GitHub; este paquete **no crea ni publica** esos espacios.
