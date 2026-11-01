"""Las 9 verificaciones de CI (06 RF-PRU-006): nombre de cada job de `verificaciones.yml`, en el orden de la tabla.

Una sola definición para los flujos de CI (Tareas 21 y 22) y para `unir.py`.
"""

VERIFICACIONES: tuple[str, ...] = (
    "calidad",
    "motor",
    "api",
    "migraciones",
    "aislamiento",
    "web",
    "recorridos",
    "seguridad",
    "construccion",
)
