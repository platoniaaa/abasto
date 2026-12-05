"""Ayudantes de las pruebas que leen documentos del repositorio."""

import re
from collections.abc import Sequence
from itertools import product
from pathlib import Path

CLAVES_EXCLUIDAS_C3: frozenset[str] = frozenset({"codigos_respaldo_2fa_cantidad"})
"""Claves P de 00 §8 que no se siembran en B0: la 2FA de Abasto queda fuera hasta B10 (C3), y la clave se siembra en B10."""

ESTADO_INICIAL = "_nueva"

_SEPARADOR_DE_CELDAS = re.compile(r"(?<!\\)\|")
_TOKEN_ENTRE_COMILLAS = re.compile(r"`([^`]+)`")
_NOMBRE_DE_CLAVE = re.compile(r"[a-z][a-z0-9_]*")
_ESTADO = re.compile(r"[a-z][a-z0-9_]*")

# Encabezado de la sección de 00 → tabla de 07 de las máquinas de §6.1 a §6.7 (decisión 4 del plan: la entidad es la tabla).
_ENTIDAD_DE_SECCION_6: dict[str, str] = {
    "6.1 Orden de compra": "orden_compra",
    "6.2 Traslado (plan Pago)": "traslado",
    "6.3 Carga de archivo": "carga_archivo",
    "6.4 Corrida del motor": "corrida_motor",
    "6.5 Solicitud de plan de pago": "solicitud_plan_pago",
    "6.6 Acceso de soporte": "acceso_soporte",
    "6.7 Empresa": "empresa",
}
# Las frases de §6.8 que no siguen el patrón `a → b | c` se listan a mano: `onboarding` nace `no_iniciado` o `no_aplica` y
# `compra_calzada`, `pendiente` o `en_orden`.
_CREACION_A_MANO_6_8: dict[str, tuple[str, ...]] = {
    "onboarding": ("no_iniciado", "no_aplica"),
    "compra_calzada": ("pendiente", "en_orden"),
}


def _celdas(linea: str) -> list[str]:
    r"""Las celdas de una fila Markdown; una barra escapada (`\|`) es texto de la celda y no la separa."""
    return [celda.strip().replace("\\|", "|") for celda in _SEPARADOR_DE_CELDAS.split(linea.strip().strip("|"))]


def tabla_markdown(ruta: Path, titulo: str) -> list[dict[str, str]]:
    """La primera tabla Markdown bajo el encabezado `titulo`, como una lista de filas `{columna: celda}`.

    El encabezado es una línea que empieza con `#` y cuyo texto es exactamente `titulo`. La tabla termina en la primera línea
    que no empieza con `|`. Lanza `ValueError` si no hay encabezado o no hay tabla bajo él.
    """
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    inicio = next(
        (i for i, linea in enumerate(lineas) if linea.startswith("#") and linea.lstrip("#").strip() == titulo),
        None,
    )
    if inicio is None:
        raise ValueError(f"No hay un encabezado «{titulo}» en {ruta.name}")
    filas = iter(lineas[inicio + 1 :])
    for linea in filas:
        if linea.startswith("|"):
            break
        if linea.startswith("#"):
            raise ValueError(f"No hay una tabla bajo «{titulo}» en {ruta.name}")
    else:
        raise ValueError(f"No hay una tabla bajo «{titulo}» en {ruta.name}")
    columnas = _celdas(linea)
    resultado: list[dict[str, str]] = []
    next(filas)  # la línea de guiones
    for linea in filas:
        if not linea.startswith("|"):
            break
        celdas = _celdas(linea)
        resultado.append(dict(zip(columnas, celdas, strict=False)))
    return resultado


def _lineas_de(ruta: Path) -> list[str]:
    return ruta.read_text(encoding="utf-8").splitlines()


def _tabla_desde(lineas: list[str], inicio: int) -> list[dict[str, str]]:
    """La tabla Markdown cuya fila de títulos es `lineas[inicio]`, como filas `{columna: celda}`."""
    columnas = _celdas(lineas[inicio])
    filas: list[dict[str, str]] = []
    for linea in lineas[inicio + 2 :]:
        if not linea.startswith("|"):
            break
        filas.append(dict(zip(columnas, _celdas(linea), strict=False)))
    return filas


def _rango_de_seccion(lineas: list[str], prefijo: str) -> range:
    inicio = next(i for i, linea in enumerate(lineas) if linea.startswith(prefijo))
    fin = next((i for i in range(inicio + 1, len(lineas)) if lineas[i].startswith("## ")), len(lineas))
    return range(inicio, fin)


def claves_p_de_00(ruta: Path) -> set[str]:
    """Las claves de nivel P de 00 §8: las de las tablas de §8.1 a §8.6 con "Dónde" = `P` y todas las de §8.7.

    Una fila puede traer varias claves en su primera celda, cada una entre comillas invertidas. §8.7 es toda P por la regla de su
    párrafo. Un nombre con comodín (`tasa_*`) es un patrón y no una clave: sus claves concretas las lee
    `claves_tasa_de_06` de la tabla de 06 RF-SEG-017 (decisión 18 del plan).
    """
    lineas = _lineas_de(ruta)
    claves: set[str] = set()
    seccion = ""
    for i in _rango_de_seccion(lineas, "## 8. Umbrales"):
        if lineas[i].startswith("### "):
            seccion = lineas[i][4:].split(" ", 1)[0]
        if lineas[i].startswith("| Clave |"):
            for fila in _tabla_desde(lineas, i):
                if seccion == "8.7" or fila.get("Dónde") == "P":
                    claves.update(t for t in _TOKEN_ENTRE_COMILLAS.findall(fila["Clave"]) if _NOMBRE_DE_CLAVE.fullmatch(t))
    return claves


_LIMITE_DE_TASA = re.compile(r"(\d+) por (?:minuto|hora|día)")


def claves_tasa_de_06(ruta: Path) -> dict[str, int]:
    """Clave `tasa_*` → límite por defecto, tomados de la tabla de 06 RF-SEG-017 (columnas de límite y de clave).

    Una fila puede traer dos claves y dos límites ("20 por minuto y 300 por día"), que se emparejan en orden. Las filas cuya clave
    es "(regla de Better Auth)" no son configuración de plataforma y se omiten. Lanza `ValueError` si una fila no empareja.
    """
    resultado: dict[str, int] = {}
    for fila in tabla_markdown(ruta, "RF-SEG-017 · Límites de tasa"):
        claves = [t for t in _TOKEN_ENTRE_COMILLAS.findall(fila["Clave de configuración"]) if t.startswith("tasa_")]
        if not claves:
            if "Better Auth" not in fila["Clave de configuración"]:
                raise ValueError(f"06 RF-SEG-017: la fila {fila!r} no tiene clave `tasa_*` ni es una regla de Better Auth.")
            continue
        limites = [int(n) for n in _LIMITE_DE_TASA.findall(fila["Límite por defecto"])]
        if len(claves) != len(limites):
            raise ValueError(f"06 RF-SEG-017: la fila {fila!r} tiene {len(claves)} claves y {len(limites)} límites.")
        resultado.update(zip(claves, limites, strict=True))
    return resultado


def _estados(texto: str) -> list[str]:
    return _ESTADO.findall(texto.replace("`", " "))


def _transiciones_de_tabla(entidad: str, filas: list[dict[str, str]]) -> set[tuple[str, str, str]]:
    resultado: set[tuple[str, str, str]] = set()
    for fila in filas:
        desde_texto, hacia_texto = fila["Desde"], fila["Hacia"]
        desde = [ESTADO_INICIAL] if desde_texto.startswith("(nuev") else _TOKEN_ENTRE_COMILLAS.findall(desde_texto)
        hacia = _TOKEN_ENTRE_COMILLAS.findall(hacia_texto)
        if not desde or not hacia:
            raise ValueError(f"00 §6, {entidad}: la fila {fila!r} no tiene estados de origen y de destino.")
        resultado.update((entidad, d, h) for d, h in product(desde, hacia))
    return resultado


def _transiciones_de_clausula(entidad: str, clausula: str) -> tuple[set[tuple[str, str, str]], list[str] | None]:
    """Las transiciones de una cláusula `a → b | c`, `a ↔ b` o `a | b → c`, y sus estados de partida (None si no es cadena)."""
    grupos = re.split(r"\s*[→↔]\s*", clausula)
    if len(grupos) < 2:
        return set(), None
    bidireccional = "↔" in clausula
    resultado: set[tuple[str, str, str]] = set()
    for origen, destino in zip(grupos, grupos[1:], strict=False):
        for d, h in product(_estados(origen), _estados(destino)):
            resultado.add((entidad, d, h))
            if bidireccional:
                resultado.add((entidad, h, d))
    return resultado, _estados(grupos[0])


def _transiciones_de_6_8(filas: list[dict[str, str]]) -> set[tuple[str, str, str]]:
    resultado: set[tuple[str, str, str]] = set()
    for fila in filas:
        entidad = _TOKEN_ENTRE_COMILLAS.findall(fila["Entidad"])[0]
        iniciales: list[str] | None = None
        for clausula in fila["Estados"].split(";"):
            transiciones, partida = _transiciones_de_clausula(entidad, clausula)
            resultado |= transiciones
            if iniciales is None:
                iniciales = partida
        if entidad in _CREACION_A_MANO_6_8:
            iniciales = list(_CREACION_A_MANO_6_8[entidad])
        if not iniciales:
            raise ValueError(f"00 §6.8, {entidad}: no se pudo leer el estado inicial.")
        resultado.update((entidad, ESTADO_INICIAL, estado) for estado in iniciales)
    return resultado


def transiciones_de_00(ruta: Path) -> set[tuple[str, str, str]]:
    """Todas las transiciones `(entidad, desde, hacia)` de 00 §6.1 a §6.8, con `_nueva` como origen de las de creación.

    §6.1 a §6.7 se leen de sus tablas Desde/Hacia (una celda puede traer varios estados). §6.8 se lee de la columna Estados
    (`→`, `↔` y `|`), y su estado de creación es el primero de la primera cláusula, salvo lo que se lista a mano arriba.
    """
    resultado: set[tuple[str, str, str]] = set()
    for titulo, entidad in _ENTIDAD_DE_SECCION_6.items():
        resultado |= _transiciones_de_tabla(entidad, tabla_markdown(ruta, titulo))
    resultado |= _transiciones_de_6_8(tabla_markdown(ruta, "6.8 Máquinas simples"))
    return resultado


def entidades_canonicas(ruta: Path) -> set[str]:
    """Los nombres de las entidades canónicas de 00 §5: la primera celda de las tablas "Entidad" de §5.1 a §5.6 y las técnicas."""
    lineas = _lineas_de(ruta)
    tecnicas = {"clave_idempotencia", "correlativo", "transicion_permitida"}
    entidades: set[str] = set()
    for i in _rango_de_seccion(lineas, "## 5. Entidades"):
        if lineas[i].startswith("| Entidad |"):
            for fila in _tabla_desde(lineas, i):
                entidades.update(_TOKEN_ENTRE_COMILLAS.findall(fila["Entidad"]))
        elif lineas[i].startswith("**Tablas técnicas de 07**"):
            entidades.update(t for t in _TOKEN_ENTRE_COMILLAS.findall(lineas[i]) if t in tecnicas)
    return entidades


def secciones_de_tablas_07(ruta: Path) -> dict[str, str]:
    """Cada tabla de 07 §3.4 → su sección ("3.4.1" a "3.4.9"), según la línea `**`tabla`** · ...` que abre su especificación."""
    lineas = _lineas_de(ruta)
    inicio = next(i for i, linea in enumerate(lineas) if linea.startswith("### 3.4 "))
    fin = next(i for i in range(inicio + 1, len(lineas)) if lineas[i].startswith("### "))
    secciones: dict[str, str] = {}
    actual = ""
    for linea in lineas[inicio:fin]:
        encabezado = re.match(r"#### (3\.4\.\d+) ", linea)
        if encabezado:
            actual = encabezado.group(1)
            continue
        tabla = re.match(r"\*\*`([a-z][a-z0-9_]*)`\*\*", linea)
        if tabla and actual:
            secciones.setdefault(tabla.group(1), actual)
    return secciones


def funciones_puerta(ruta_07: Path) -> set[str]:
    """Los nombres `esquema.nombre` de las funciones `SECURITY DEFINER` permitidas: la primera columna de 07 §3.3.4."""
    filas = tabla_markdown(ruta_07, "3.3.4 Funciones `SECURITY DEFINER` permitidas (normativa)")
    funciones: set[str] = set()
    for fila in filas:
        nombre = fila["Función"].strip("`").partition("(")[0]
        if not re.fullmatch(r"[a-z_]+\.[a-z_]+", nombre):
            raise ValueError(f"No es el nombre de una función de 07 §3.3.4: {fila['Función']!r}")
        funciones.add(nombre)
    return funciones


def execute_de_funciones_puerta(ruta_07: Path) -> dict[str, frozenset[str]]:
    """Nombre `esquema.nombre` -> roles de la columna EXECUTE de 07 §3.3.4.

    Son los que van entre comillas invertidas; "(trigger)" da un conjunto vacío.
    """
    filas = tabla_markdown(ruta_07, "3.3.4 Funciones `SECURITY DEFINER` permitidas (normativa)")
    return {
        fila["Función"].strip("`").partition("(")[0]: frozenset(_TOKEN_ENTRE_COMILLAS.findall(fila["EXECUTE"])) for fila in filas
    }


def criterio_de(ruta: Path, id_: str, ca: str) -> str:
    """El texto del criterio `ca` (por ejemplo `CA2`) del requisito `id_` (por ejemplo `RF-ARQ-004`), sin numeración ni etiqueta.

    El requisito empieza en su encabezado `#### <id_> ·` y termina en el siguiente `#### `. Lanza `ValueError` si no está.
    """
    lineas = _lineas_de(ruta)
    inicio = next((i for i, linea in enumerate(lineas) if linea.startswith(f"#### {id_} ")), None)
    if inicio is None:
        raise ValueError(f"No hay un requisito {id_} en {ruta.name}")
    patron = re.compile(rf"\s*\d+\.\s+\*\*{re.escape(ca)} \([^)]*\)\.\*\*\s*(.*)")
    for linea in lineas[inicio + 1 :]:
        if linea.startswith("#### "):
            break
        coincidencia = patron.fullmatch(linea)
        if coincidencia:
            return coincidencia.group(1)
    raise ValueError(f"El requisito {id_} de {ruta.name} no tiene el criterio {ca}")


_CODIGO_DE_ERROR = re.compile(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*")
_LARGO_MINIMO_DE_CODIGO = 4


def codigos_del_catalogo_07(ruta: Path) -> set[str]:
    """Los códigos de la primera columna de las tablas entre `#### RF-API-003` y `#### RF-API-004` (07), con su nombre exacto."""
    lineas = _lineas_de(ruta)
    inicio = next(i for i, linea in enumerate(lineas) if linea.startswith("#### RF-API-003"))
    fin = next(i for i in range(inicio + 1, len(lineas)) if lineas[i].startswith("#### RF-API-004"))
    codigos: set[str] = set()
    for linea in lineas[inicio:fin]:
        if linea.startswith("| `"):
            codigos.update(_TOKEN_ENTRE_COMILLAS.findall(_celdas(linea)[0]))
    return codigos


def _es_codigo(token: str) -> bool:
    return len(token) >= _LARGO_MINIMO_DE_CODIGO and _CODIGO_DE_ERROR.fullmatch(token) is not None


def codigos_citados(rutas: Sequence[Path]) -> set[str]:
    """Los tokens con forma de código de error (`MAYUSCULAS_CON_GUION_BAJO`, 4 caracteres o más) entre comillas invertidas.

    Se leen en las líneas que contienen "respond" o "rechaz" (sin distinguir mayúsculas) y la fila "Códigos de error" de 01 §6.1.
    """
    citados: set[str] = set()
    for ruta in rutas:
        for linea in _lineas_de(ruta):
            minuscula = linea.lower()
            if "respond" in minuscula or "rechaz" in minuscula or linea.startswith("| Códigos de error |"):
                citados.update(t for t in _TOKEN_ENTRE_COMILLAS.findall(linea) if _es_codigo(t))
    return citados


# ---------------------------------------------------------------- tablas y políticas de 07 (Tarea 3 de B1)

_TITULO_DE_TABLA = re.compile(r"\*\*`([a-z][a-z0-9_]*)`\*\*(.*)")
_ETIQUETA_DE_BLOQUE = re.compile(r"\[(T|AE|AI|BL)\]")
_BLOQUES_DE_COLUMNAS: dict[str, dict[str, tuple[str, bool]]] = {
    "T": {"empresa_id": ("uuid", False)},
    "AE": {
        "creado_en": ("timestamptz", False),
        "creado_por": ("uuid", True),
        "actualizado_en": ("timestamptz", False),
        "actualizado_por": ("uuid", True),
        "revision": ("integer", False),
    },
    "AI": {"creado_en": ("timestamptz", False), "creado_por": ("uuid", True)},
    "BL": {"eliminado_en": ("timestamptz", True)},
}


def columnas_de_07(ruta: Path, tabla: str) -> dict[str, tuple[str, bool]]:
    """Columna → (tipo, admite nulos) de la tabla de 07 §3.4 cuyo título abre `**`<tabla>`** ·`, según RF-BD-001.

    Los bloques [T], [AE], [AI] y [BL] de la línea de título se expanden; `id uuid` no nulo se agrega salvo que el título diga
    "PK `(...)`". Una fila con varios nombres y un solo tipo reparte el tipo; con tantos tipos como nombres, los empareja.
    Lanza `ValueError` si no encuentra la tabla, su tabla de columnas o una fila que no se pueda repartir.
    """
    lineas = _lineas_de(ruta)
    inicio = next(
        (i for i, linea in enumerate(lineas) if (m := _TITULO_DE_TABLA.match(linea)) is not None and m.group(1) == tabla), None
    )
    if inicio is None:
        raise ValueError(f"No hay una tabla `{tabla}` en {ruta.name}")
    titulo = lineas[inicio]
    columnas: dict[str, tuple[str, bool]] = {}
    if "PK `(" not in titulo:
        columnas["id"] = ("uuid", False)
    for etiqueta in _ETIQUETA_DE_BLOQUE.findall(titulo):
        columnas.update(_BLOQUES_DE_COLUMNAS[etiqueta])
    posicion = inicio + 1
    while posicion < len(lineas) and not lineas[posicion].startswith("|"):
        if lineas[posicion].startswith(("#", "**`")):
            raise ValueError(f"La tabla `{tabla}` de {ruta.name} no tiene columnas")
        posicion += 1
    if posicion >= len(lineas):
        raise ValueError(f"La tabla `{tabla}` de {ruta.name} no tiene columnas")
    for fila in _tabla_desde(lineas, posicion):
        nombres = _TOKEN_ENTRE_COMILLAS.findall(fila["Columna"])
        tipos = _TOKEN_ENTRE_COMILLAS.findall(fila["Tipo"])
        if len(tipos) == 1:
            tipos = tipos * len(nombres)
        if len(tipos) != len(nombres):
            raise ValueError(f"07, `{tabla}`: la fila {fila['Columna']!r} tiene {len(nombres)} nombres y {len(tipos)} tipos.")
        nulo = fila["Nulo"].strip().lower() in {"sí", "si"}
        columnas.update({nombre: (tipo, nulo) for nombre, tipo in zip(nombres, tipos, strict=True)})
    return columnas


def _sentencias_sql(texto: str) -> list[str]:
    """Las sentencias de un bloque SQL: sin las líneas de comentario y separadas por `;`."""
    sin_comentarios = "\n".join(linea for linea in texto.splitlines() if not linea.lstrip().startswith("--"))
    return [s.strip() for s in sin_comentarios.split(";") if s.strip()]


def _bloques_sql(lineas: list[str]) -> list[str]:
    bloques: list[str] = []
    actual: list[str] | None = None
    for linea in lineas:
        if linea.startswith("```sql"):
            actual = []
        elif linea.startswith("```") and actual is not None:
            bloques.append("\n".join(actual))
            actual = None
        elif actual is not None:
            actual.append(linea)
    return bloques


def patron_rls_07(ruta: Path) -> dict[str, str]:
    """Sufijo (`empresa`, `soporte`, `sucursal`, `padre`, `usuario`...) → la sentencia `CREATE POLICY` del patrón.

    Sale de los bloques SQL de 07 RF-BD-005, escritos sobre la tabla `t`: cada política `t_<sufijo>`. Lanza `ValueError` si no
    encuentra el requisito o ninguna política.
    """
    lineas = _lineas_de(ruta)
    inicio = next((i for i, linea in enumerate(lineas) if linea.startswith("#### RF-BD-005 ")), None)
    if inicio is None:
        raise ValueError(f"No hay un requisito RF-BD-005 en {ruta.name}")
    fin = next((i for i in range(inicio + 1, len(lineas)) if lineas[i].startswith("#### ")), len(lineas))
    patron: dict[str, str] = {}
    for bloque in _bloques_sql(lineas[inicio:fin]):
        for sentencia in _sentencias_sql(bloque):
            coincidencia = re.match(r"CREATE POLICY t_([a-z_]+) ON abasto\.t\b", sentencia)
            if coincidencia:
                patron[coincidencia.group(1)] = sentencia
    if not patron:
        raise ValueError(f"RF-BD-005 de {ruta.name} no trae políticas del patrón")
    return patron


TITULO_POLITICAS_ESPECIALES = "Texto de las políticas de plataforma y especiales (normativo)"


def politicas_especiales_07(ruta: Path) -> dict[str, tuple[str, str]]:
    """Nombre de política → (tabla, sentencia) del bloque normativo de 07 §3.3.5 con el título `TITULO_POLITICAS_ESPECIALES`.

    Lanza `ValueError` si no encuentra el título, su bloque SQL o una sentencia que no sea una política.
    """
    lineas = _lineas_de(ruta)
    inicio = next(
        (i for i, linea in enumerate(lineas) if TITULO_POLITICAS_ESPECIALES in linea and linea.startswith(("**", "#"))), None
    )
    if inicio is None:
        raise ValueError(f"No hay un bloque «{TITULO_POLITICAS_ESPECIALES}» en {ruta.name}")
    fin = next((i for i in range(inicio + 1, len(lineas)) if lineas[i].startswith("#")), len(lineas))
    bloques = _bloques_sql(lineas[inicio:fin])
    if not bloques:
        raise ValueError(f"El bloque «{TITULO_POLITICAS_ESPECIALES}» de {ruta.name} no trae SQL")
    especiales: dict[str, tuple[str, str]] = {}
    for sentencia in _sentencias_sql(bloques[0]):
        coincidencia = re.match(r"CREATE POLICY ([a-z_]+) ON abasto\.([a-z_]+)\b", sentencia)
        if coincidencia is None:
            raise ValueError(f"No es una política: {sentencia[:60]!r}")
        especiales[coincidencia.group(1)] = (coincidencia.group(2), sentencia)
    return especiales


# ---------------------------------------------------------------- Tarea 4: acciones auditadas

ACCIONES_EXCLUIDAS_C3: frozenset[str] = frozenset(
    {
        "usuario.2fa_activada",
        "usuario.2fa_desactivada",
        "usuario.2fa_bloqueo",
        "usuario.codigos_respaldo_regenerados",
    }
)
"""Acciones de la 2FA que la web registra (Better Auth) y aún no audita la API; `usuario.2fa_restablecida` llegó en B10."""

_COLUMNA_ACCION_DE_01 = "`accion`"
_TITULO_ACCIONES_DE_01 = "7.1 Acciones auditadas de este capítulo"
_LINEA_ACCIONES_DE_07 = "Acciones auditadas propias de este capítulo"


def acciones_de_seguridad_de_06(ruta_06: Path) -> set[str]:
    """Las acciones entre comillas invertidas de 06 RF-SEG-023.CA6 (con las de la 2FA, que el llamador resta si corresponde)."""
    return set(_TOKEN_ENTRE_COMILLAS.findall(criterio_de(ruta_06, "RF-SEG-023", "CA6")))


def acciones_de_la_especificacion(ruta_01: Path, ruta_06: Path, ruta_07: Path) -> set[str]:
    """Las acciones auditadas que fijan los capítulos: la columna `accion` de 01 §7.1, 06 RF-SEG-023.CA6 y la línea "Acciones
    auditadas propias de este capítulo" de 07 (sin los patrones con `<`, como `mantencion.<script>`)."""
    acciones: set[str] = set()
    for fila in tabla_markdown(ruta_01, _TITULO_ACCIONES_DE_01):
        acciones.update(_TOKEN_ENTRE_COMILLAS.findall(fila[_COLUMNA_ACCION_DE_01]))
    acciones |= acciones_de_seguridad_de_06(ruta_06)
    linea = next(linea for linea in _lineas_de(ruta_07) if _LINEA_ACCIONES_DE_07 in linea)
    acciones.update(t for t in _TOKEN_ENTRE_COMILLAS.findall(linea) if "<" not in t)
    return acciones


# --- Controles por ruta y lugares de los límites de 07 (Tarea 9 de B1) ---------------------------------------------------------

_RUTA_DE_API = re.compile(r"^(GET|POST|PATCH|PUT|DELETE) (/api/v1/\S+)$")
_CONTROL_DE_07 = re.compile(r"\b(Idem|Rev)\b")
_PARAMETRO_DE_RUTA = re.compile(r"\{[^}]*\}")
_ENCABEZADO_MAPA_DE_07 = "#### RF-API-008"
_FIN_MAPA_DE_07 = "### 3.13"
_TITULO_LUGARES_DE_07 = "**Dónde se comprueba cada límite o función (normativo):**"
_TRABAJO_DE_07 = re.compile(r"^[a-z][a-z_]*\.[a-z][a-z_]*$")


def normalizar_ruta(ruta: str) -> str:
    """La ruta con cada `{parámetro}` reducido a `{}` (así la escribe 07 y así la compara la prueba con la de FastAPI)."""
    return _PARAMETRO_DE_RUTA.sub("{}", ruta)


def controles_de_07(ruta_07: Path) -> dict[tuple[str, str], set[str]]:
    """`(método, ruta normalizada)` -> `{"Idem", "Rev"}` de cada ruta de las tablas de §3.12 (desde RF-API-008) cuya última
    columna "Control" pide alguno. Solo se leen las filas con una o más rutas completas entre comillas invertidas
    (`` `POST /api/v1/...` ``); las filas abreviadas de otros recursos no entran."""
    lineas = _lineas_de(ruta_07)
    inicio = next(i for i, linea in enumerate(lineas) if linea.startswith(_ENCABEZADO_MAPA_DE_07))
    fin = next(i for i, linea in enumerate(lineas) if i > inicio and linea.startswith(_FIN_MAPA_DE_07))
    mapa: dict[tuple[str, str], set[str]] = {}
    for linea in lineas[inicio:fin]:
        if not linea.startswith("| `"):
            continue
        celdas = _celdas(linea)
        pedidos = set(_CONTROL_DE_07.findall(celdas[-1]))
        if not pedidos:
            continue
        for token in _TOKEN_ENTRE_COMILLAS.findall(celdas[0]):
            ruta = _RUTA_DE_API.match(token)
            if ruta is not None:
                mapa[(ruta.group(1), normalizar_ruta(ruta.group(2)))] = set(pedidos)
    return mapa


def excepciones_de_if_match_en_07(ruta_07: Path) -> frozenset[tuple[str, str]]:
    """Las rutas que RF-API-006.CA2 exceptúa de `If-Match`: las que siguen a "se exceptúa" en su texto."""
    texto = criterio_de(ruta_07, "RF-API-006", "CA2")
    despues = texto.split("se exceptúa", 1)[1]
    encontradas = (_RUTA_DE_API.match(token) for token in _TOKEN_ENTRE_COMILLAS.findall(despues))
    return frozenset((m.group(1), m.group(2)) for m in encontradas if m is not None)


def lugares_de_07(ruta_07: Path) -> dict[str, set[str]]:
    """Clave de límite o función -> módulos donde se comprueba, de la tabla "Dónde se comprueba cada límite o función".

    Una ruta (`POST /api/v1/membresias/{id}/activar`) va a `rutas/<primer segmento después de /api/v1/>.py` y un trabajo
    (`cargas.procesar`) a `trabajos/<nombre antes del punto>.py`. Una clave sin rutas ni trabajos queda con el conjunto vacío.
    """
    lineas = _lineas_de(ruta_07)
    inicio = next(i for i, linea in enumerate(lineas) if linea.startswith(_TITULO_LUGARES_DE_07))
    lugares: dict[str, set[str]] = {}
    for linea in lineas[inicio + 1 :]:
        if linea.strip() and not linea.startswith("|"):
            if lugares:
                break
            continue
        if not linea.startswith("| `"):
            continue
        celdas = _celdas(linea)
        claves = [t for t in _TOKEN_ENTRE_COMILLAS.findall(celdas[0]) if _NOMBRE_DE_CLAVE.fullmatch(t)]
        modulos: set[str] = set()
        for token in _TOKEN_ENTRE_COMILLAS.findall(celdas[1]):
            ruta = _RUTA_DE_API.match(token)
            if ruta is not None:
                modulos.add(f"rutas/{ruta.group(2).removeprefix('/api/v1/').split('/')[0]}.py")
            elif _TRABAJO_DE_07.match(token):
                modulos.add(f"trabajos/{token.split('.')[0]}.py")
        for clave in claves:
            lugares[clave] = set(modulos)
    return lugares


RUTA_07: Path = Path(__file__).resolve().parents[3] / "docs" / "requerimientos" / "07-modelo-de-datos-y-api.md"
"""El capítulo 07 (modelo de datos y API) del repositorio."""


def texto_del_criterio(ruta: Path, id_: str, ca: str) -> str:
    """El texto del criterio `ca` del requisito `id_` (lo mismo que `criterio_de`, con el nombre de la Tarea 10 de B1)."""
    return criterio_de(ruta, id_, ca)


def tablas_entre_comillas(texto: str) -> set[str]:
    """Los nombres entre comillas invertidas de `texto` que son tablas del esquema `abasto` en `Base.metadata`."""
    from abasto_api.modelos import Base  # aquí y no arriba: importa todos los modelos

    tablas = {tabla.name for tabla in Base.metadata.tables.values() if tabla.schema == "abasto"}
    return {nombre for nombre in _TOKEN_ENTRE_COMILLAS.findall(texto) if nombre in tablas}
