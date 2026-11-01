# Versiones fijadas

Registro de las versiones que usa Abasto, con su fecha de fijación y la regla que las rige (06 RF-ARQ-003). Cada tarea que fija piezas nuevas agrega su sección aquí.

## Regla de los 14 días

- Una dependencia se adopta con 14 o más días corridos de publicada (`dependencia_antiguedad_min_dias_corridos` = 14, 00 §8), salvo un parche de seguridad con la etiqueta `parche-seguridad` que cite el aviso (RF-ARQ-003.CA3).
- Decisión 8 del plan: la regla rige desde B0. `exclude-newer` de uv vale la fecha de fijación menos 14 días. Fijación del 01-11-2026, entonces `exclude-newer = "2026-10-18T00:00:00Z"` en el `pyproject.toml` de la raíz.
- `uv.lock` deja cada versión exacta (RF-ARQ-003.CA1). Ningún paquete del bloqueo, directo o indirecto, se publicó después del 17-10-2026.

## Python (Tarea 1) · fijado el 01-11-2026

| Pieza | Versión fijada | Publicada | Días al fijar | Nota |
|---|---|---|---|---|
| Python | 3.14.10 | 25-10-2026 | 7 | Runtime: `.python-version` y `requires-python = ">=3.14,<3.15"`. Por decisión 8 se mantiene el valor de la tabla de 06; cumple los 14 días el 08-11-2026, antes de B1 |
| uv | 0.13.6 | 27-10-2026 | 5 | Runtime, instalado en la Tarea 0. Cumple los 14 días el 10-11-2026 (decisión 8) |
| uv_build | 0.13.1 | 14-10-2026 | 18 | Backend de los dos paquetes del workspace: `uv_build>=0.13.1,<0.14`. Es la última publicada antes del 18-10-2026 (la 0.13.2 salió el 19-10-2026). La plantilla de uv 0.13.6 pide `>=0.13.6`, que `exclude-newer` deja fuera |
| pytest | 9.1.1 | 19-06-2026 | 135 | 06 trae 9.2.0 (27-10-2026, con menos de 14 días): la regla manda sobre el techo |
| hypothesis | 6.170.1 | 16-10-2026 | 16 | 06 trae 6.170.14 (30-10-2026) |
| ruff | 0.17.1 | 15-10-2026 | 17 | 06 trae 0.17.3 (27-10-2026) |
| mypy | 2.4.0 | 01-10-2026 | 31 | 06 trae 2.4.1 (28-10-2026) |
| pip-audit | 2.10.1 | 10-06-2026 | 144 | Igual a 06 |
| anyio | 4.15.1 | 05-09-2026 | 57 | Complemento de pytest para las pruebas `async def` (`infra/pruebas_comunes.py`). No está en la tabla de 06 |
| httpx | 0.28.1 | 06-12-2024 | 695 | Cliente HTTP de las pruebas y de la comprobación del despliegue. No está en la tabla de 06 |
| pyyaml | 6.0.3 | 25-09-2025 | 402 | Lectura de los archivos YAML de configuración (flujos de CI, Dependabot, Render) en las pruebas. No está en la tabla de 06 |

Las demás piezas de la tabla de 06 (FastAPI, SQLAlchemy, Pydantic, Alembic, Procrastinate, psycopg, Node, Next.js y el resto) las fija la tarea que las usa por primera vez, con la misma regla.

## Segunda fijación

Segunda fijación al comenzar B1 (RF-ARQ-003.CA2): cada pieza de la tabla de 06 pasa a la versión más nueva con 14 o más días de publicada a esa fecha, y la lista nueva con su fecha reemplaza a esta. Si B1 fija una versión de `better-auth` distinta de 1.7.10, vuelve a correr `infra/verificaciones/rutas_better_auth.mjs` (decisión 8).
