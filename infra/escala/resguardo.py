"""El resguardo de los scripts de la prueba de escala: solo corren en local, contra un PostgreSQL propio y en esta máquina.

Los medidores escriben (corridas, borradores de Abastín, usuarios de prueba) y uno marca empresas como revisadas con el
superusuario: contra la base de la app del fundador (puerto 20870) dañarían datos reales. Cada script llama a
`exigir_base_propia()` antes de abrir una conexión, y revisa todas las URL de base del entorno, no solo la que usa: la API que
levanta `medir_rutas` lee las suyas.
"""

import os
import sys
from urllib.parse import parse_qs, urlsplit

PUERTOS_PROHIBIDOS: tuple[int, ...] = (20870, 8010, 3010)
"""La base, la API y la web de la app del fundador."""

VARIABLES_DE_BASE = ("BD_ADMIN_URL", "BD_MIGRACIONES_URL", "BD_API_URL", "BD_TRABAJADOR_URL", "BD_WEB_URL")
_HOSTS_LOCALES = frozenset({"127.0.0.1", "localhost", "::1"})


def motivo_de_rechazo(url: str) -> str | None:
    """Por qué `url` no sirve para la prueba de escala, o `None` si sirve.

    Lee el puerto con `urlsplit` (y el `port=`/`host=` de la consulta, que libpq también acepta), así que no se salta con
    `host:20870?...` ni con una URL sin nombre de base. Sin puerto explícito se rechaza: libpq tomaría `PGPORT` o el 5432 y no
    se sabe a qué base apunta.
    """
    try:
        partes = urlsplit(url)
        puertos = [partes.port] if partes.port is not None else []
    except ValueError:
        return "la URL de la base no se puede leer"
    consulta = parse_qs(partes.query)
    hosts = [partes.hostname] if partes.hostname else []
    for valor in consulta.get("port", []):
        for p in valor.split(","):
            if not p.strip().isdigit():
                return "el puerto de la consulta no es un número"
            puertos.append(int(p))
    for valor in consulta.get("host", []) + consulta.get("hostaddr", []):
        hosts += [h.strip() for h in valor.split(",") if h.strip()]
    if not puertos:
        return "la URL de la base no dice su puerto"
    if any(p in PUERTOS_PROHIBIDOS for p in puertos):
        return "esa base es la de la app del fundador: la prueba de escala usa su propio PostgreSQL"
    if not hosts or any(h not in _HOSTS_LOCALES for h in hosts):
        return "la prueba de escala solo corre contra un PostgreSQL de esta máquina"
    return None


def exigir_base_propia(*urls: str) -> None:
    """Sale del script si el ambiente no es local o si alguna URL de base (las de `urls` y las del entorno) no sirve."""
    if os.environ.get("ABASTO_AMBIENTE") != "local":
        sys.exit("La prueba de escala solo corre con ABASTO_AMBIENTE=local.")
    revisar = {f"argumento {i + 1}": u for i, u in enumerate(urls)}
    revisar |= {nombre: os.environ[nombre] for nombre in VARIABLES_DE_BASE if os.environ.get(nombre)}
    for nombre, url in revisar.items():
        motivo = motivo_de_rechazo(url)
        if motivo is not None:
            sys.exit(f"{nombre}: {motivo}.")


def exigir_puerto_propio(puerto: int) -> None:
    if puerto in PUERTOS_PROHIBIDOS:
        sys.exit("Ese puerto es de la app del fundador.")
