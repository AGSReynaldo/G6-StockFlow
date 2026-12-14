# Plan de aseguramiento y pruebas de StockFlow

## Objetivo y alcance

Verificar las diez historias HU-01 a HU-10 y las reglas de integridad, autorización y trazabilidad.
Se prueban aplicación web, API REST, capa de persistencia SQLite y proceso de cambio.
No se prueban pagos, facturación, tienda pública ni múltiples bodegas por estar excluidos del alcance.

## Ambientes

- **Local Windows:** Python 3.10+, VS Code, navegador Edge o Chrome, instancia Flask y SQLite temporal.
- **Automatizado:** GitHub Actions con Python 3.12, SQLite temporal por test y `pytest`.
- **Seguridad:** nunca usar contraseñas reales ni información personal en datos de demo o capturas.

## Diseño / pirámide

1. Pruebas de esquema y reglas de validación con un coste bajo de ejecución.
2. Pruebas de integración de API y base de datos, incluyendo transacciones y concurrencia.
3. Pruebas manuales del navegador (humo, regresión, exploratorias y aceptación), registradas en `casos_prueba.csv`.

Se prioriza la integración porque el principal riesgo es una sobreventa causada por errores transaccionales.
Las pruebas manuales complementan, pero no sustituyen, la automatización.

## Entrada y salida

Entrada: rama identificada, instalación documentada, datos de prueba listos, criterios revisados.
Salida propuesta: todas las pruebas críticas ejecutadas y aprobadas, ningún defecto crítico abierto,
trazabilidad actualizada y evidencia disponible. Si no se cumple, registrar el bloqueo sin declarar aceptación.

## Secuencia de ejecución

1. `python -m compileall -q app tests scripts`
2. `python scripts/check_schema.py`
3. `python -m pytest -q --junitxml=reports/pytest-results.xml --cov=app --cov-report=xml:reports/coverage.xml`
4. Cargar demo en una base **separada** de las pruebas, nunca sobre datos que deban conservarse.
5. Ejecutar las 30 pruebas manuales y anotar resultado real, estado, fecha, responsable, captura y defecto.
6. Ejecutar una prueba cruzada con el equipo que designe el profesor y registrar hallazgos.
7. Corregir por PR, documentar causa raíz y hacer repruebas.

## Riesgos y límites

Las pruebas automatizadas no prueban por sí solas la usabilidad real; la ejecución concurrente local no
representa una carga productiva; una CI verde indica que ese conjunto de pruebas pasó en ese commit,
no acredita una certificación ISO. Reportar resultados medidos, sin reemplazarlos por metas.
