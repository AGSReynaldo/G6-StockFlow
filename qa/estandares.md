# Estándares internos de StockFlow

- Código Python: módulos con funciones pequeñas, nombres en `snake_case`, validaciones en API y controles en SQL.
- SQL: claves primarias/foráneas, restricciones `CHECK`, índices en consultas de auditoría y transacciones explícitas.
- API: JSON en respuestas y errores, códigos HTTP 200/201/400/401/403/404/409, rol revisado en servidor.
- Seguridad: `generate_password_hash`, sesiones HttpOnly, token CSRF, secretos fuera de Git, datos ficticios.
- JavaScript: frontend separado del backend; ninguna decisión de autorización depende exclusivamente de la interfaz.
- Git: ramas `feature/HU-XX-descripcion`, commits concretos y PR con escenario, test y evidencia.
- Calidad: planificación y verificación inspiradas en ISO/IEC 25010, sin alegar certificación o cumplimiento formal auditado.
- Gestión: Scrum con iteraciones propuestas de dos semanas, acta y EDT de proyecto. Cambios registrados.
- Documentos: APA 7 conforme a los requisitos académicos del curso.
