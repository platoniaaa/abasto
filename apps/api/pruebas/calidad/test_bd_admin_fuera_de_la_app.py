"""La aplicación no conoce la conexión de administración de la base (06 RF-SEG-001.CA1, RF-SEG-002).

`BD_ADMIN_URL` y `BD_CLAVE_POSTGRES` son del superusuario `postgres` del clúster local y de CI: lo necesitan las
herramientas de `infra/local`, la preparación de fixtures y el catálogo (crear roles y bases, leer `pg_authid`). Un superusuario
salta la RLS, así que si el código de la API o de la web los leyera, "ningún proceso en ejecución se conecta con un rol con
bypass" dejaría de ser cierto sin que nada lo avisara. Esta prueba falla si algún archivo de `apps/api/src` o de `apps/web`
los nombra.
"""

import os
from collections.abc import Iterable
from pathlib import Path

import pytest

from infra.rutas import RAIZ_REPO

NOMBRES_DE_ADMINISTRACION: tuple[bytes, ...] = (b"BD_ADMIN_URL", b"BD_CLAVE_POSTGRES")
CARPETAS_QUE_NO_SE_REVISAN = frozenset({"node_modules", ".next", "__pycache__"})


def archivos_que_nombran(raiz: Path, nombres: Iterable[bytes]) -> list[str]:
    """Rutas (relativas a `raiz`, en POSIX y ordenadas) de los archivos bajo `raiz` cuyo contenido contiene alguno de `nombres`.

    No entra en `node_modules`, `.next` ni `__pycache__`. Se leen los bytes, así que también revisa archivos que no son de texto.
    """
    buscados = tuple(nombres)
    encontrados: list[str] = []
    for carpeta, subcarpetas, archivos in os.walk(raiz):
        subcarpetas[:] = [s for s in subcarpetas if s not in CARPETAS_QUE_NO_SE_REVISAN]
        for archivo in archivos:
            ruta = Path(carpeta) / archivo
            contenido = ruta.read_bytes()
            if any(nombre in contenido for nombre in buscados):
                encontrados.append(ruta.relative_to(raiz).as_posix())
    return sorted(encontrados)


@pytest.mark.criterio("RF-SEG-001.CA1")
def test_la_api_y_la_web_no_nombran_la_conexion_de_administracion() -> None:
    api = RAIZ_REPO / "apps" / "api" / "src"
    assert api.is_dir(), f"No existe {api}: una ruta mal escrita no debe contar como 'sin coincidencias'."
    web = RAIZ_REPO / "apps" / "web"  # la crea la Tarea 15: hasta entonces no existe y no hay nada que revisar
    revisadas = [api, *([web] if web.is_dir() else [])]
    nombrados = {
        raiz.relative_to(RAIZ_REPO).as_posix(): archivos
        for raiz in revisadas
        if (archivos := archivos_que_nombran(raiz, NOMBRES_DE_ADMINISTRACION))
    }
    assert nombrados == {}, "Estos archivos nombran BD_ADMIN_URL o BD_CLAVE_POSTGRES (el superusuario del clúster local)"


def test_el_detector_encuentra_los_nombres_y_no_entra_en_node_modules_ni_next(tmp_path: Path) -> None:
    for ruta, contenido in {
        "paquete/modulo.py": "import os\nurl = os.environ['BD_ADMIN_URL']\n",
        "pagina/acceso.ts": "const clave = process.env.BD_CLAVE_POSTGRES;\n",
        "paquete/limpio.py": "import os\nurl = os.environ['BD_API_URL']\n",
        "node_modules/dependencia/index.js": "BD_ADMIN_URL",
        ".next/server/pagina.js": "BD_CLAVE_POSTGRES",
        "paquete/__pycache__/modulo.cpython-314.pyc": "BD_ADMIN_URL",
    }.items():
        destino = tmp_path / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(contenido, encoding="utf-8")
    assert archivos_que_nombran(tmp_path, NOMBRES_DE_ADMINISTRACION) == ["pagina/acceso.ts", "paquete/modulo.py"]
