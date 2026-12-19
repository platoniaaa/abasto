"""Ayudantes de las migraciones de Alembic.

Se importan como `migraciones.utiles`: `alembic.ini` pone `apps/api` en `sys.path` (`prepend_sys_path`) y las pruebas lo ponen
en el `pythonpath` de pytest. `migraciones` es un paquete de espacios de nombres (sin `__init__.py`, igual que
`apps/api/pruebas/migraciones`): no se le agrega ese archivo, porque dejaría de unir las dos carpetas. Los archivos de `versions/`
empiezan con dígitos y no se pueden importar; lo que una revisión comparte con otra o con las pruebas va aquí.
"""

import csv
import json
import re
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Connection

from abasto_api.auditoria.acciones import Accion
from abasto_api.semilla import valores_configuracion_semilla

ROL_DUENO = "abasto_owner"


def preparar_conexion(conexion: Connection, lock_timeout_segundos: int) -> None:
    """Deja la conexión de migraciones lista: `SET ROLE abasto_owner` y `SET lock_timeout` (07 RF-BD-027.CA1, RF-BD-028.CA4).

    Con el rol del dueño, todo objeto que cree una revisión queda a nombre de `abasto_owner`. Los dos ajustes valen para la
    sesión, así que se confirman aquí: una migración que falla deshace su transacción, pero no el rol ni el plazo.
    """
    segundos = int(lock_timeout_segundos)
    if segundos <= 0:
        raise ValueError("lock_timeout_segundos debe ser un entero positivo: 0 dejaría la espera de bloqueos sin límite.")
    conexion.exec_driver_sql(f"SET ROLE {ROL_DUENO}")
    conexion.exec_driver_sql(f"SET lock_timeout = '{segundos}s'")
    conexion.commit()


# --- Funciones de puerta -----------------------------------------------------------------------------------------------------

ROL_PUERTA = "abasto_puerta"
_FIRMA_DE_FUNCION = re.compile(r"app\.[a-z_]+\([a-z0-9_\[\], ]*\)")


def dar_a_la_puerta(conexion: Connection, firmas: Sequence[str]) -> None:
    """Pasa cada función de `firmas` (por ejemplo `app.sesion_vigente(text)`) a `abasto_puerta` sin dejarle privilegios de más.

    Una función de puerta se crea como `abasto_owner`: así el `CREATE TRIGGER` de un disparador de puerta, que exige `EXECUTE` a
    quien lo crea, ve la función. Después `ALTER FUNCTION ... OWNER TO` exige que el dueño nuevo tenga `CREATE` en `app`: este
    ayudante se lo da a `abasto_puerta` solo durante el cambio y se lo quita enseguida (decisión 5.8 del plan B1). Corre con el
    rol de la sesión (`abasto_migraciones`, miembro de `abasto_owner` y de `abasto_puerta`) y deja la sesión con `SET ROLE
    abasto_owner`, como la dejó `preparar_conexion`. Un `GRANT EXECUTE` a otros roles va antes: PostgreSQL lo conserva al cambiar
    el dueño.
    """
    for firma in firmas:
        if not _FIRMA_DE_FUNCION.fullmatch(firma):
            raise ValueError(f"No es la firma de una función de app: {firma!r}")
        conexion.exec_driver_sql("RESET ROLE")
        conexion.exec_driver_sql(f"GRANT CREATE ON SCHEMA app TO {ROL_PUERTA}")
        conexion.exec_driver_sql(f"ALTER FUNCTION {firma} OWNER TO {ROL_PUERTA}")
        conexion.exec_driver_sql(f"REVOKE EXECUTE ON FUNCTION {firma} FROM PUBLIC")
        conexion.exec_driver_sql(f"REVOKE CREATE ON SCHEMA app FROM {ROL_PUERTA}")
        conexion.exec_driver_sql(f"SET ROLE {ROL_DUENO}")


# --- Siembra de los datos de referencia (07 RF-BD-029) ---------------------------------------------------------------------

RUTA_DATOS = Path(__file__).resolve().parent / "datos"
CARPETA_REFERENCIA = RUTA_DATOS / "20261101_referencia"
VIGENTE_DESDE_INICIAL = "2026-11-01T00:00:00-03:00"
TABLAS_DE_REFERENCIA = ("transicion_permitida", "plan", "configuracion_plataforma", "feriado")
_NOMBRE_SQL = re.compile(r"[a-z][a-z0-9_]*")


def insertar_si_no_existe(conexion: Connection, tabla: str, filas: Sequence[Mapping[str, object]]) -> int:
    """`INSERT ... ON CONFLICT DO NOTHING` de `filas` en `abasto.<tabla>`; devuelve cuántas filas insertó.

    Cada fila trae las mismas columnas. Un valor de una columna `jsonb` se guarda como JSON (`None` es el JSON `null`, no NULL de
    SQL); en las demás columnas, `None` es NULL. Los nombres de tabla y de columna se validan antes de armar la sentencia.
    """
    if not filas:
        return 0
    if not _NOMBRE_SQL.fullmatch(tabla):
        raise ValueError(f"Nombre de tabla no válido: {tabla!r}")
    columnas = list(filas[0])
    for columna in columnas:
        if not _NOMBRE_SQL.fullmatch(columna):
            raise ValueError(f"Nombre de columna no válido: {columna!r}")
    filas_de_tipos = conexion.execute(
        text("SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = 'abasto' AND table_name = :t"),
        {"t": tabla},
    ).all()
    tipos = {str(nombre): str(tipo) for nombre, tipo in filas_de_tipos}
    desconocidas = [c for c in columnas if c not in tipos]
    if desconocidas:
        raise ValueError(f"abasto.{tabla} no tiene las columnas {desconocidas}")
    marcas = ", ".join(f"CAST(:{c} AS jsonb)" if tipos[c] == "jsonb" else f":{c}" for c in columnas)
    sentencia = text(f"INSERT INTO abasto.{tabla} ({', '.join(columnas)}) VALUES ({marcas}) ON CONFLICT DO NOTHING")
    insertadas = 0
    for fila in filas:
        parametros = {c: json.dumps(fila[c]) if tipos[c] == "jsonb" else fila[c] for c in columnas}
        insertadas += max(conexion.execute(sentencia, parametros).rowcount, 0)
    return insertadas


def _leer_csv(archivo: Path, nulos: Sequence[str] = ()) -> list[dict[str, object]]:
    with archivo.open(encoding="utf-8", newline="") as f:
        return [{c: (None if v == "" and c in nulos else v) for c, v in fila.items()} for fila in csv.DictReader(f)]


def _filas_de_referencia(carpeta: Path) -> dict[str, list[dict[str, object]]]:
    planes: list[dict[str, object]] = json.loads((carpeta / "planes.json").read_text(encoding="utf-8"))
    entradas: dict[str, dict[str, object]] = json.loads((carpeta / "configuracion_plataforma.json").read_text(encoding="utf-8"))
    return {
        "transicion_permitida": _leer_csv(carpeta / "transiciones.csv"),
        "plan": planes,
        "configuracion_plataforma": [
            {"clave": clave, "valor": e["valor"], "vigente_desde": VIGENTE_DESDE_INICIAL, "motivo": e["motivo"]}
            for clave, e in entradas.items()
        ],
        "feriado": _leer_csv(carpeta / "feriados_cl.csv", nulos=("region_codigo", "comuna")),
    }


def sembrar_referencia(conexion: Connection, carpeta: Path = CARPETA_REFERENCIA) -> int:
    """Siembra los planes, la configuración de plataforma, las transiciones y los feriados; devuelve cuántas filas insertó.

    Es idempotente: una fila que ya existe (por su clave natural) no se toca, así que una segunda corrida devuelve 0. Escribe con
    el rol de la conexión: la revisión de datos la llama con `abasto_migraciones` (BYPASSRLS), porque con `SET ROLE abasto_owner`
    la RLS forzada de estas tablas, que solo permite leer, rechazaría la inserción.
    """
    filas = _filas_de_referencia(carpeta)
    return sum(insertar_si_no_existe(conexion, tabla, filas[tabla]) for tabla in TABLAS_DE_REFERENCIA)


def huella_de_referencia(conexion: Connection) -> str:
    """Un `md5` de las cuatro tablas de referencia, ordenado, sin `id` ni las columnas de autoría ni de versión de fila.

    Dos bases con la misma referencia dan la misma huella. Hay que leerla con un rol que vea las filas (RLS forzada).
    """
    consulta = """
        SELECT md5(coalesce(string_agg(f, E'\n' ORDER BY f), '')) FROM (
            SELECT 'transicion|' || row(entidad, desde, hacia)::text AS f FROM abasto.transicion_permitida
            UNION ALL
            SELECT 'plan|' || row(codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, ia_tope_mensual_usd,
                   red_multisucursal, abastin_permanente, conectores, canales_mensajeria, cobro_en_linea,
                   onboarding_conversacional, precio_mensual_clp, extract(epoch FROM vigente_desde), motivo)::text
              FROM abasto.plan
            UNION ALL
            SELECT 'configuracion|' || row(clave, valor, extract(epoch FROM vigente_desde), motivo)::text
              FROM abasto.configuracion_plataforma
            UNION ALL
            SELECT 'feriado|' || row(fecha, nombre, tipo, region_codigo, comuna)::text FROM abasto.feriado
        ) filas
    """
    return str(conexion.execute(text(consulta)).scalar_one())


# --- Revisiones de datos de B1: siembra por lotes y auditoría de la migración (07 RF-BD-028.CA3, RF-BD-021.CA7) ----------------

CARPETA_B1_AVISOS = RUTA_DATOS / "20261102_b1_avisos"
VIGENTE_DESDE_B1 = "2026-11-02T00:00:00-03:00"
CARPETA_PRUEBA_30_DIAS = RUTA_DATOS / "20261117_prueba_30_dias"
CARPETA_PRUEBA_EXTENSION = RUTA_DATOS / "20261117_prueba_extension"
VIGENTE_DESDE_PRUEBA = "2026-11-17T00:00:00-03:00"
CARPETA_PRECIOS_PLANES = RUTA_DATOS / "20261118_precios_planes"
VIGENTE_DESDE_PRECIOS = "2026-11-18T00:00:00-03:00"
CARPETA_PREMIUM_CORPORATIVO = RUTA_DATOS / "20261118_premium_corporativo"
CARPETA_PORTAL_B2B_Y_PRECIOS = RUTA_DATOS / "20261118_portal_b2b_y_precios"
VIGENTE_DESDE_PORTAL_B2B = "2026-11-18T14:00:00-03:00"
VIGENTE_DESDE_PREMIUM = "2026-11-18T13:00:00-03:00"
CARPETA_TASAS_B10 = RUTA_DATOS / "20261120_tasas_b10"
VIGENTE_DESDE_TASAS_B10 = "2026-11-20T00:00:00-03:00"
CARPETA_TASAS_CANALES_REVISION = RUTA_DATOS / "20261120_tasas_canales_revision"
VIGENTE_DESDE_TASAS_CANALES_REVISION = "2026-11-20T00:00:00-03:00"
CARPETA_TASAS_WHATSAPP_ENLACE = RUTA_DATOS / "20261120_tasas_whatsapp_enlace"
VIGENTE_DESDE_TASAS_WHATSAPP_ENLACE = "2026-11-20T00:00:00-03:00"
CARPETA_GRATIS_PARA_SIEMPRE = RUTA_DATOS / "20261125_gratis_para_siempre"
VIGENTE_DESDE_GRATIS_PARA_SIEMPRE = "2026-11-25T11:00:00-03:00"
CARPETA_TASAS_REUNIONES = RUTA_DATOS / "20261212_tasas_reuniones"
VIGENTE_DESDE_TASAS_REUNIONES = "2026-12-12T00:00:00-03:00"


def lotes[T](filas: Sequence[T], tamano: int) -> Iterator[Sequence[T]]:
    """`filas` en trozos de `tamano` (el último puede ser menor). Lanza `ValueError` si `tamano` no es positivo."""
    if tamano <= 0:
        raise ValueError("El tamaño de lote debe ser positivo.")
    for inicio in range(0, len(filas), tamano):
        yield filas[inicio : inicio + tamano]


def sembrar_configuracion(conexion: Connection, carpeta: Path, vigente_desde: str) -> int:
    """Inserta `carpeta/configuracion_plataforma.json` en `configuracion_plataforma` con `vigente_desde`; devuelve las nuevas.

    El archivo es `{clave: {"valor": ..., "motivo": ...}}`. Inserta por lotes de `purga_lote_filas` con `insertar_si_no_existe`,
    así que correrlo otra vez devuelve 0. Escribe con el rol de la conexión: la revisión lo llama con `abasto_migraciones`.
    """
    entradas: dict[str, dict[str, object]] = json.loads((carpeta / "configuracion_plataforma.json").read_text(encoding="utf-8"))
    filas = [
        {"clave": clave, "valor": e["valor"], "vigente_desde": vigente_desde, "motivo": e["motivo"]}
        for clave, e in entradas.items()
    ]
    tamano = int(str(valores_configuracion_semilla()["purga_lote_filas"]))
    return sum(insertar_si_no_existe(conexion, "configuracion_plataforma", lote) for lote in lotes(filas, tamano))


def registrar_migracion_datos(conexion: Connection, revision: str, tabla: str, filas: int) -> None:
    """Deja la fila de `auditoria` que prueba que la revisión de datos corrió, aunque haya insertado 0 filas.

    Es del sistema, sin empresa ni persona (`actor_tipo = 'sistema'`), de canal `script`, con la revisión como traza y
    `detalle = {"revision": <id>, "filas": <n>}`. Toda revisión de datos posterior a la auditoría la llama.
    """
    conexion.execute(
        text(
            "INSERT INTO abasto.auditoria (empresa_id, actor_usuario_id, actor_tipo, accion, entidad, entidad_id, detalle, "
            "traza_id, canal) VALUES (NULL, NULL, 'sistema', :accion, :tabla, NULL, CAST(:detalle AS jsonb), :revision, 'script')"
        ),
        {
            "accion": Accion.MANTENCION_MIGRACION_DATOS.value,
            "tabla": tabla,
            "detalle": json.dumps({"revision": revision, "filas": filas}),
            "revision": revision,
        },
    )
