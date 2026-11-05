"""Regla de importación de CI: qué paquetes no puede importar cada parte del código.

Cubre la pureza del motor (06 RF-ARQ-002.CA2), el aislamiento de `anthropic` en su adaptador (06 RF-ARQ-011.CA4), las llamadas
que el código de producción no puede hacer (`create_all`, `upgrade`; 07 RF-BD-027.CA4 y CA6) y la regla de sesiones: solo el
adaptador de base crea conexiones (06 RF-SEG-003.CA4) y nadie fija el contexto en la sesión (RF-ARQ-006.CA3).
"""

import ast
import re
from collections.abc import Sequence
from pathlib import Path

MODULOS_PROHIBIDOS_EN_MOTOR: tuple[str, ...] = (
    "sqlalchemy",
    "psycopg",
    "fastapi",
    "httpx",
    "anthropic",
    "boto3",
    "procrastinate",
    "abasto_api",
)


def importaciones_prohibidas(raiz: Path, prohibidos: Sequence[str], excluir: Sequence[str] = ()) -> list[tuple[str, str]]:
    """Busca importaciones prohibidas en cada `.py` bajo `raiz`.

    Devuelve pares (ruta relativa a `raiz`, en POSIX; módulo de primer nivel), sin repetir y ordenados.
    Se ignoran las importaciones relativas y las rutas que contienen alguno de los textos de `excluir`.
    Lanza `FileNotFoundError` si `raiz` no es un directorio existente: una ruta mal escrita o un paquete movido
    no debe contar como "sin importaciones prohibidas".
    """
    if not raiz.is_dir():
        raise FileNotFoundError(f"La raíz a revisar no existe o no es un directorio: {raiz}")
    encontradas: set[tuple[str, str]] = set()
    for archivo in raiz.rglob("*.py"):
        ruta = archivo.relative_to(raiz).as_posix()
        if any(texto in ruta for texto in excluir):
            continue
        # Se analizan los bytes para respetar la codificación declarada del archivo.
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            modulos: list[str] = []
            if isinstance(nodo, ast.Import):
                modulos = [alias.name for alias in nodo.names]
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module is not None:
                modulos = [nodo.module]
            for modulo in modulos:
                primer_nivel = modulo.split(".")[0]
                if primer_nivel in prohibidos:
                    encontradas.add((ruta, primer_nivel))
    return sorted(encontradas)


def llamadas_a(raiz: Path, nombres: Sequence[str]) -> list[tuple[str, str]]:
    """Busca llamadas `<algo>.<nombre>(` a alguno de `nombres` en cada `.py` bajo `raiz` (por ejemplo `metadata.create_all(`).

    Devuelve pares (ruta relativa a `raiz`, en POSIX; nombre llamado), sin repetir y ordenados. Una llamada a un nombre suelto
    (`create_all()` sin objeto) no cuenta: solo se buscan las llamadas a un método o a una función de un módulo.
    Lanza `FileNotFoundError` si `raiz` no es un directorio existente, por la misma razón que `importaciones_prohibidas`.
    """
    if not raiz.is_dir():
        raise FileNotFoundError(f"La raíz a revisar no existe o no es un directorio: {raiz}")
    encontradas: set[tuple[str, str]] = set()
    for archivo in raiz.rglob("*.py"):
        ruta = archivo.relative_to(raiz).as_posix()
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute) and nodo.func.attr in nombres:
                encontradas.add((ruta, nodo.func.attr))
    return sorted(encontradas)


ADAPTADOR_DE_BASE = "bd/adaptador.py"
"""Único módulo de `abasto_api` que puede crear motores, sesiones y conexiones."""

NOMBRES_DE_CONEXION: frozenset[str] = frozenset(
    {"create_async_engine", "create_engine", "async_sessionmaker", "sessionmaker", "PsycopgConnector"}
)
LLAMADAS_DE_SESION: frozenset[str] = frozenset({"AsyncSession", "Session"})
CONSTRUCTORES_DE_CONEXION: frozenset[tuple[str, str]] = frozenset({("psycopg", "connect"), ("AsyncConnection", "connect")})


def _archivos_python(raiz: Path) -> list[Path]:
    if not raiz.is_dir():
        raise FileNotFoundError(f"La raíz a revisar no existe o no es un directorio: {raiz}")
    return sorted(raiz.rglob("*.py"))


def _nombre_de_conexion(nodo: ast.AST) -> str | None:
    """El nombre prohibido que `nodo` usa para abrir una conexión, o `None`."""
    if isinstance(nodo, ast.Name) and nodo.id in NOMBRES_DE_CONEXION:
        return nodo.id
    if isinstance(nodo, ast.ImportFrom):
        for alias in nodo.names:
            if alias.name in NOMBRES_DE_CONEXION:
                return alias.name
            if nodo.module == "psycopg" and alias.name == "connect":
                return "psycopg.connect"
    if isinstance(nodo, ast.Attribute):
        if nodo.attr in NOMBRES_DE_CONEXION:
            return nodo.attr
        base = nodo.value
        propietario = base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else None
        if propietario is not None and (propietario, nodo.attr) in CONSTRUCTORES_DE_CONEXION:
            return f"{propietario}.{nodo.attr}"
    if isinstance(nodo, ast.Call):
        funcion = nodo.func
        llamada = funcion.id if isinstance(funcion, ast.Name) else funcion.attr if isinstance(funcion, ast.Attribute) else None
        if llamada in LLAMADAS_DE_SESION:
            return f"{llamada}("
    return None


def usos_de_conexion_fuera_del_adaptador(raiz: Path) -> list[tuple[str, str]]:
    """Pares (ruta relativa a `raiz`, nombre) de cada creación de motor, sesión o conexión fuera de `bd/adaptador.py`.

    Los nombres vigilados son `create_async_engine`, `create_engine`, `async_sessionmaker`, `sessionmaker`, `AsyncSession(`,
    `Session(`, `psycopg.connect`, `AsyncConnection.connect` y `PsycopgConnector`. Sin repetir y ordenados.
    """
    encontrados: set[tuple[str, str]] = set()
    for archivo in _archivos_python(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        if ruta == ADAPTADOR_DE_BASE:
            continue
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            if (nombre := _nombre_de_conexion(nodo)) is not None:
                encontrados.add((ruta, nombre))
    return sorted(encontrados)


_SET_DE_CONTEXTO = re.compile(r"\bSET\s+(?!LOCAL\b)(?:SESSION\s+)?\"?app\"?\.", re.IGNORECASE)
"""Un `SET` de una variable `app.*` (con o sin comillas) que no es `SET LOCAL`: solo `SET LOCAL` está en la lista blanca."""
_SALTO = "\n"
_SET_CONFIG = re.compile(r"set_config\s*\(", re.IGNORECASE)
_ULTIMO_ARGUMENTO_LOCAL = re.compile(r"(?:'true'|true)", re.IGNORECASE)
"""El único último argumento de `set_config` permitido: `true` o `'true'` literal. Un parámetro, `'f'`, `'off'` o `0::boolean`
pueden valer falso, así que se marcan."""


def _ultimo_argumento_de_llamada(texto: str, desde: int) -> str | None:
    """El texto del último argumento de la llamada cuyo `(` está justo antes de `desde`, tolerando paréntesis anidados.

    Devuelve `None` si la llamada no se cierra en `texto`.
    """
    profundidad = 1
    inicio_ultimo = desde
    for posicion in range(desde, len(texto)):
        caracter = texto[posicion]
        if caracter == "(":
            profundidad += 1
        elif caracter == ")":
            profundidad -= 1
            if profundidad == 0:
                return texto[inicio_ultimo:posicion]
        elif caracter == "," and profundidad == 1:
            inicio_ultimo = posicion + 1
    return None


def contexto_de_sesion(raiz: Path) -> list[tuple[str, int]]:
    """Pares (ruta relativa a `raiz`, línea) donde el código fija un `app.*` para toda la sesión.

    Es una lista blanca: se marca todo `SET` de una variable `app.*` (con o sin comillas, con o sin `SESSION`) que no sea
    `SET LOCAL`, y todo `set_config(...)` cuyo último argumento no sea literalmente `true` o `'true'` (un parámetro enlazado,
    `'f'`, `'off'` o `0::boolean` pueden valer falso), aunque sus argumentos tengan paréntesis anidados o ocupen varias líneas
    (se busca sobre el texto completo del archivo); también uno que no se cierra. El contexto de empresa va solo dentro de la
    transacción (`SET LOCAL` o `set_config(..., true)`), para que un pooler en modo sesión no lo filtre entre solicitudes.
    """
    encontrados: list[tuple[str, int]] = []
    for archivo in _archivos_python(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        texto = archivo.read_text(encoding="utf-8")
        lineas: set[int] = set()
        for coincidencia in _SET_DE_CONTEXTO.finditer(texto):
            lineas.add(texto.count(_SALTO, 0, coincidencia.start()) + 1)
        for coincidencia in _SET_CONFIG.finditer(texto):
            ultimo = _ultimo_argumento_de_llamada(texto, coincidencia.end())
            if ultimo is None or not _ULTIMO_ARGUMENTO_LOCAL.fullmatch(ultimo.strip()):
                lineas.add(texto.count(_SALTO, 0, coincidencia.start()) + 1)
        encontrados.extend((ruta, numero) for numero in lineas)
    return sorted(encontrados)


CARPETA_DE_ERRORES = "errores/"
"""Único lugar de `abasto_api` donde se arman respuestas de error a mano (07 RF-API-003.CA8)."""
ESTADO_DE_ERROR_MINIMO = 400


def _nombre_de_llamada(nodo: ast.Call) -> str | None:
    funcion = nodo.func
    return funcion.id if isinstance(funcion, ast.Name) else funcion.attr if isinstance(funcion, ast.Attribute) else None


def _es_texto_literal(nodo: ast.expr) -> bool:
    return (isinstance(nodo, ast.Constant) and isinstance(nodo.value, str)) or isinstance(nodo, ast.JoinedStr)


def _estado_de_error_literal(nodo: ast.Call) -> bool:
    """`JSONResponse(...)` con `status_code=<n>` (o `n` como segundo argumento) literal y `n >= 400`."""
    estados = [palabra.value for palabra in nodo.keywords if palabra.arg == "status_code"]
    if len(nodo.args) >= 2:
        estados.append(nodo.args[1])
    return any(
        isinstance(estado, ast.Constant) and isinstance(estado.value, int) and estado.value >= ESTADO_DE_ERROR_MINIMO
        for estado in estados
    )


def llamadas_a_error_sin_enum(raiz: Path) -> list[tuple[str, int]]:
    """Pares (ruta relativa a `raiz`, línea) donde el código emite un error sin pasar por el catálogo.

    Fuera de `errores/` se marca un `ErrorAbasto(` cuyo código (primer argumento o `codigo=`) es un texto literal en vez de un
    `CodigoError`, todo `HTTPException(` y todo `JSONResponse(` con un estado literal de 400 o más. Ordenados.
    """
    encontradas: list[tuple[str, int]] = []
    for archivo in _archivos_python(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        if ruta.startswith(CARPETA_DE_ERRORES):
            continue
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            if not isinstance(nodo, ast.Call):
                continue
            nombre = _nombre_de_llamada(nodo)
            if nombre == "HTTPException":
                marcada = True
            elif nombre == "ErrorAbasto":
                codigos = [*nodo.args[:1], *(palabra.value for palabra in nodo.keywords if palabra.arg == "codigo")]
                marcada = any(_es_texto_literal(codigo) for codigo in codigos)
            elif nombre == "JSONResponse":
                marcada = _estado_de_error_literal(nodo)
            else:
                marcada = False
            if marcada:
                encontradas.append((ruta, nodo.lineno))
    return sorted(encontradas)


METODOS_DE_TRANSACCION: frozenset[str] = frozenset({"begin", "begin_nested", "connect", "raw_connection"})
FUNCION_DE_CONTEXTO = "fijar_contexto"
MODULOS_QUE_CAMBIAN_CONTEXTO: frozenset[str] = frozenset({"empresas/crear.py", "invitaciones/aceptar.py"})
"""Únicos módulos (rutas relativas a `abasto_api`) que pueden llamar a `cambiar_contexto_a_sistema` (B2 suma el suyo)."""
CAMBIO_DE_CONTEXTO = "cambiar_contexto_a_sistema"


def transacciones_fuera_del_adaptador(raiz: Path) -> list[tuple[str, str]]:
    """Pares (ruta relativa a `raiz`, nombre) de lo que abre una transacción o fija el contexto fuera de `bd/adaptador.py`.

    Se marcan las llamadas a un método `.begin(`, `.begin_nested(`, `.connect(` o `.raw_connection(` y todo texto literal que
    contenga `fijar_contexto`, que se informa como `app.fijar_contexto` (06 RF-SEG-003.CA1 y CA4). Sin repetir y ordenados.
    """
    encontrados: set[tuple[str, str]] = set()
    for archivo in _archivos_python(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        if ruta == ADAPTADOR_DE_BASE:
            continue
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute) and nodo.func.attr in METODOS_DE_TRANSACCION:
                encontrados.add((ruta, f".{nodo.func.attr}("))
            elif isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and FUNCION_DE_CONTEXTO in nodo.value:
                encontrados.add((ruta, f"app.{FUNCION_DE_CONTEXTO}"))
    return sorted(encontrados)


def cambios_de_contexto_fuera_de_lugar(raiz: Path) -> list[tuple[str, str]]:
    """Pares (ruta relativa a `raiz`, nombre) de cada llamada a `cambiar_contexto_a_sistema` fuera de la lista blanca.

    El adaptador, que la define, queda fuera de la regla (07 RF-BD-004.CA7). Sin repetir y ordenados.
    """
    encontrados: set[tuple[str, str]] = set()
    for archivo in _archivos_python(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        if ruta == ADAPTADOR_DE_BASE or ruta in MODULOS_QUE_CAMBIAN_CONTEXTO:
            continue
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            if isinstance(nodo, ast.Call) and _nombre_de_llamada(nodo) == CAMBIO_DE_CONTEXTO:
                encontrados.add((ruta, CAMBIO_DE_CONTEXTO))
    return sorted(encontrados)


# --- Vigencia y auditoría (07 RF-BD-020.CA3, RF-BD-021.CA2; Tarea 4 de B1) ----------------------------------------------------

_VIGENCIA_REIMPLEMENTADA = re.compile(
    r"\bvigente_desde\b\s*(?:<=|>=|<|>|DESC\b)|\bORDER\s+BY\b[^\n]*\bvigente_desde\b", re.IGNORECASE
)
"""`vigente_desde` seguido de `<`, `<=`, `>`, `>=` o `DESC`, o con `ORDER BY` y `vigente_desde` en la misma línea."""
_INSERT_EN_AUDITORIA = re.compile(r"INSERT\s+INTO\s+abasto\.auditoria\b", re.IGNORECASE)


def reimplementaciones_de_vigencia(raiz: Path, excluir: Sequence[str] = ()) -> list[tuple[str, int]]:
    """Pares (ruta relativa a `raiz`, línea) de cada reimplementación de "lo vigente" de una tabla versionada.

    Quien necesita la configuración o el plan vigentes usa `app.configuracion_vigente` o `app.plan_vigente`; ninguna consulta
    compara ni ordena por `vigente_desde`. `excluir` son rutas relativas a `raiz` que no se revisan.
    """
    encontradas: list[tuple[str, int]] = []
    for archivo in _archivos_python(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        if ruta in excluir:
            continue
        for numero, linea in enumerate(archivo.read_text(encoding="utf-8").splitlines(), start=1):
            if _VIGENCIA_REIMPLEMENTADA.search(linea):
                encontradas.append((ruta, numero))
    return encontradas


def inserciones_en_auditoria(raiz: Path) -> list[str]:
    """Rutas (relativas a `raiz`, ordenadas) de los archivos con `INSERT INTO abasto.auditoria`, sin importar mayúsculas."""
    return [
        archivo.relative_to(raiz).as_posix()
        for archivo in _archivos_python(raiz)
        if _INSERT_EN_AUDITORIA.search(archivo.read_text(encoding="utf-8"))
    ]


ROLES_DE_PERMISO: frozenset[str] = frozenset(
    {"administrador", "comprador", "encargado_sucursal", "soporte_lectura", "soporte_escritura"}
)
"""Los valores de rol con que se decide un permiso (01 §3.5): compararlos con un literal es escribir una regla de permiso."""
ARCHIVOS_DE_LA_MATRIZ: frozenset[str] = frozenset({"permisos.py", "autenticacion/contexto.py"})
"""Los únicos módulos que pueden nombrar un rol: la matriz y quien arma C7 por rol (07 RF-BD-004.CA5)."""


def _nombra_un_rol(nodo: ast.expr) -> bool:
    """`True` si `nodo` es un literal de rol, o una colección literal (`in`, `not in`) que contiene alguno."""
    if isinstance(nodo, ast.Constant):
        return nodo.value in ROLES_DE_PERMISO
    if isinstance(nodo, ast.Tuple | ast.List | ast.Set):
        return any(_nombra_un_rol(elemento) for elemento in nodo.elts)
    return False


def reglas_de_permiso_fuera_de_la_matriz(raiz: Path) -> list[tuple[str, int]]:
    """Pares (ruta relativa a `raiz`, línea) de cada comparación (`==`, `!=`, `in`, `not in`) con un literal de rol.

    Los roles vigilados son `"administrador"`, `"comprador"`, `"encargado_sucursal"`, `"soporte_lectura"` y `"soporte_escritura"`.
    Se ignoran `permisos.py` y `autenticacion/contexto.py`: ahí vive la matriz (01 RNF-PLAT-003.CA1, D24) y se arma C7 por rol.
    """
    encontrados: set[tuple[str, int]] = set()
    for archivo in _archivos_python(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        if ruta in ARCHIVOS_DE_LA_MATRIZ:
            continue
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            if isinstance(nodo, ast.Compare) and any(_nombra_un_rol(operando) for operando in (nodo.left, *nodo.comparators)):
                encontrados.add((ruta, nodo.lineno))
    return sorted(encontrados)


# --- C6: el plan se lee solo en `planes.py` (07 RF-API-007.CA2 y CA6; Tarea 9 de B1) ------------------------------------------

ARCHIVO_DE_C6 = "planes.py"
"""El único módulo de `abasto_api` (fuera de `modelos/`) que lee el plan."""
CARPETA_DE_MODELOS = "modelos/"
_TEXTO_DE_PLAN = re.compile(r"\babasto\.plan\b|\bplan_asignado\b|\bapp\.plan_vigente\b")
_ACCION_DE_AUDITORIA = re.compile(r"(?:plan|plan_asignado)\.[a-z_]+")
"""El nombre de una acción auditada (`plan_asignado.creado`): nombra la entidad, no la lee."""
_MODELOS_DE_PLAN = frozenset({"Plan", "PlanAsignado"})
_CODIGOS_DE_PLAN = frozenset({"gratis", "pago"})
_LLAMADAS_CON_CLAVE_DE_PLAN = frozenset({"verificar_cupo", "exigir_funcion"})


def _docstrings_de(arbol: ast.AST) -> set[int]:
    """Los `id` de los nodos de texto que son docstring de un módulo, una clase o una función: no son código que lea el plan."""
    docstrings: set[int] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) and nodo.body:
            primero = nodo.body[0]
            if isinstance(primero, ast.Expr) and isinstance(primero.value, ast.Constant) and isinstance(primero.value.value, str):
                docstrings.add(id(primero.value))
    return docstrings


def _nombra_un_plan(nodo: ast.expr) -> bool:
    return isinstance(nodo, ast.Constant) and nodo.value in _CODIGOS_DE_PLAN


def usos_de_plan_fuera_de_c6(raiz: Path) -> list[tuple[str, int]]:
    """Pares (ruta relativa a `raiz`, línea) de cada lectura del plan fuera de `planes.py` y `modelos/`.

    Se marcan: importar `Plan` o `PlanAsignado` de `abasto_api.modelos…`, un texto (que no sea docstring ni el nombre de una
    acción auditada) que nombre `abasto.plan`,
    `plan_asignado` o `app.plan_vigente`, y una comparación con el literal `"gratis"` o `"pago"`. Quien necesita saber qué
    incluye el
    plan pide una función o un límite a C6 (`abasto_api/planes.py`), nunca pregunta por el plan (RF-PLAT-061.CA6).
    """
    encontrados: set[tuple[str, int]] = set()
    for archivo in _archivos_python(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        if ruta == ARCHIVO_DE_C6 or ruta.startswith(CARPETA_DE_MODELOS):
            continue
        arbol = ast.parse(archivo.read_bytes(), filename=ruta)
        docstrings = _docstrings_de(arbol)
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and (nodo.module or "").startswith("abasto_api.modelos"):
                if any(alias.name in _MODELOS_DE_PLAN for alias in nodo.names):
                    encontrados.add((ruta, nodo.lineno))
            elif isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and id(nodo) not in docstrings:
                if _TEXTO_DE_PLAN.search(nodo.value) and not _ACCION_DE_AUDITORIA.fullmatch(nodo.value):
                    encontrados.add((ruta, nodo.lineno))
            elif isinstance(nodo, ast.Compare) and any(_nombra_un_plan(operando) for operando in (nodo.left, *nodo.comparators)):
                encontrados.add((ruta, nodo.lineno))
    return sorted(encontrados)


def llamadas_a_verificar_cupo(raiz: Path) -> list[tuple[str, str]]:
    """Pares (ruta relativa a `raiz`, valor de la clave) de cada llamada a `verificar_cupo` o `exigir_funcion`.

    La clave es el atributo del segundo argumento (`ClaveLimite.LIMITE_USUARIOS` da `limite_usuarios`; `ClaveFuncion.CONECTORES`,
    `conectores`). Una prueba compara cada par con la tabla "Dónde se comprueba cada límite o función" de 07 (RF-API-007.CA6).
    """
    encontrados: set[tuple[str, str]] = set()
    for archivo in _archivos_python(raiz):
        ruta = archivo.relative_to(raiz).as_posix()
        for nodo in ast.walk(ast.parse(archivo.read_bytes(), filename=ruta)):
            if not (isinstance(nodo, ast.Call) and _nombre_de_llamada(nodo) in _LLAMADAS_CON_CLAVE_DE_PLAN):
                continue
            if len(nodo.args) >= 2:
                clave = nodo.args[1]
                if isinstance(clave, ast.Attribute):
                    encontrados.add((ruta, clave.attr.lower()))
                elif isinstance(clave, ast.Constant) and isinstance(clave.value, str):
                    encontrados.add((ruta, clave.value))
    return sorted(encontrados)
