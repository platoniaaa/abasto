"""La ficha del proveedor: sus datos, lo que falta, el costo de pedir y cada cuánto conviene pedirle (confianza T3).

`faltantes` es pura. Los cambios llegan con la revisión que vio la persona (`If-Match`) y se auditan sin guardar el contacto,
el correo, el WhatsApp ni el portal (06 RF-SEG-023): solo si hay uno y si quedó uno, y el `origen` (la persona en la ficha o
una propuesta de Abasto que ella confirmó). La frecuencia óptima la calcula el motor (`abasto_motor.frecuencia`) con lo
que guardó la última corrida y el costo de pedir de hoy; Abasto la **sugiere** y solo cambia `cada_dias_habiles` cuando la
persona la acepta.
"""

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Final, Literal
from uuid import UUID

from pydantic import Field, ValidationError, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api import planes
from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import motor_entrada, proveedor_confirma
from abasto_api.compras.productos import marcar_cambio
from abasto_api.correo.lista_permitida import validar_destinatario
from abasto_api.correo.mensaje import ErrorDestinatario
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.esquemas.tipos import CANTIDAD_MAXIMA, MONTO_CLP_MAXIMO
from abasto_api.rut import RutInvalido, normalizar_rut
from abasto_motor.arbol import configuracion_desde
from abasto_motor.frecuencia import Frecuencia, calcular_frecuencias
from abasto_motor.motor import Entrada

TEXTO_CONFLICTO: Final = "Alguien cambió este proveedor mientras tanto. Revisa los datos nuevos."
TEXTO_COSTO_PEDIR: Final = (
    "Lo que te cuesta cada pedido: el flete, o lo que gastas en ir a buscarlo (bencina, tiempo, peajes). Abasto no puede "
    "calcularlo: si lo pones, te digo cada cuánto conviene pedir."
)
TEXTO_PROXIMO_CALCULO: Final = "Desde tu próximo cálculo, las sugerencias usarán esta frecuencia."
TEXTO_SIN_PRINCIPAL: Final = "{codigo} quedó sin proveedor principal. Ponle uno para que Abasto sepa a quién pedírselo."
FORMAS_ENVIO: Final = ("despacho", "retiro")
MAX_DIAS_HABILES_FRECUENCIA: Final = 60
PLAZO_MAXIMO_DIAS: Final = 365
LARGO_CODIGO: Final = 120
LARGO_NOMBRE: Final = 200
TEXTO_REPETIDO: Final = "Ya tienes un proveedor con el código {codigo}. Búscalo en Proveedores para cambiarlo."

_TELEFONO: Final = re.compile(r"^\+?[0-9 ()\-.]+$")
_SIN_DATO_PERSONAL: Final = ("contacto_nombre", "contacto_telefono", "correo_pedidos", "whatsapp_pedidos", "portal_url")
"""Columnas que la auditoría no guarda: solo si había un valor y si quedó uno (06 RF-SEG-023)."""
_NO_NULAS: Final = frozenset(
    {
        "nombre",
        "plazo_declarado_dias_corridos",
        "monto_minimo_clp",
        "moq_defecto",
        "multiplo_defecto",
        "canal_pedido",
        "es_importado",
    }
)


# ------------------------------------------------------------------------------------------------------------- faltantes


@dataclass(frozen=True)
class Faltante:
    campo: str
    importancia: Literal["necesario", "util"]
    texto: str


_DATO_DEL_CANAL: Final = {"correo": "correo_pedidos", "whatsapp": "whatsapp_pedidos", "portal": "portal_url"}


def faltantes(p: Mapping[str, Any]) -> list[Faltante]:
    """Lo que le falta a la ficha, primero lo necesario para calcular y pedir; después lo útil."""
    salida: list[Faltante] = []
    if p.get("plazo_declarado_dias_corridos") is None:
        salida.append(Faltante("plazo", "necesario", "Cuántos días se demora en entregarte desde que le pides."))
    if not p.get("dias_pedido") and not p.get("cada_dias_habiles"):
        salida.append(Faltante("dias_pedido", "necesario", "Qué días le haces pedidos, o cada cuántos días."))
    canal = str(p.get("canal_pedido") or "correo")
    if not p.get(_DATO_DEL_CANAL.get(canal, "correo_pedidos")):
        dato = {"correo": "el correo de pedidos", "whatsapp": "el WhatsApp de pedidos", "portal": "la dirección del portal"}
        salida.append(Faltante("canal", "necesario", f"Por dónde le pides: falta {dato.get(canal, dato['correo'])}."))
    # 0 es el valor de partida: cuenta como «sin monto mínimo» solo cuando alguien lo dijo (ficha, Abasto o planilla).
    if not p.get("monto_minimo_clp") and not p.get("monto_minimo_respondido"):
        salida.append(Faltante("monto_minimo", "util", "Si tiene monto mínimo de compra."))
    if p.get("costo_flete_clp") is None:
        salida.append(Faltante("costo_pedir", "util", "Cuánto te cuesta cada pedido (el flete, o ir a buscarlo)."))
    if not p.get("contacto_nombre") or not p.get("contacto_telefono"):
        salida.append(Faltante("contacto", "util", "Con quién hablas allá y a qué número."))
    if not p.get("dias_despacho"):
        salida.append(Faltante("dias_despacho", "util", "Qué días despacha."))
    if not p.get("forma_envio"):
        salida.append(Faltante("forma_envio", "util", "Si te lo despachan o lo vas a buscar."))
    return salida


_PUNTOS_TOTALES: Final = 3 * 2 + 5
"""Tres datos necesarios valen 2 cada uno y cinco útiles valen 1."""


def completo_pct(lista: Sequence[Faltante]) -> int:
    """Necesarios × 2 + útiles, de 0 a 100."""
    perdidos = sum(2 if f.importancia == "necesario" else 1 for f in lista)
    return round(100 * (_PUNTOS_TOTALES - perdidos) / _PUNTOS_TOTALES)


# ------------------------------------------------------------------------------------------------------------ el cambio


def _dias(valor: list[int] | None) -> list[int] | None:
    if valor is None:
        return None
    if any(d < 1 or d > 7 for d in valor):
        raise ValueError("Los días van de 1 (lunes) a 7 (domingo).")
    if len(set(valor)) != len(valor):
        raise ValueError("No repitas días.")
    return sorted(valor)


class CambioProveedor(ModeloEntrada):
    """Los datos de la ficha que se cambian; los que no vienen quedan igual y `null` borra un dato opcional. El código no se
    cambia: la planilla identifica al proveedor por código."""

    nombre: Annotated[str | None, Field(max_length=LARGO_NOMBRE)] = None
    rut: Annotated[str | None, Field(max_length=20)] = None
    """Opcional: sale en las OC «para tu sistema». Acepta puntos y guion; se guarda como `76123451-K`."""
    contacto_nombre: Annotated[str | None, Field(max_length=120)] = None
    contacto_telefono: Annotated[str | None, Field(max_length=30)] = None
    correo_pedidos: Annotated[str | None, Field(max_length=254)] = None
    canal_pedido: Literal["correo", "whatsapp", "portal"] | None = None
    whatsapp_pedidos: Annotated[str | None, Field(max_length=30)] = None
    portal_url: Annotated[str | None, Field(max_length=500)] = None
    plazo_declarado_dias_corridos: Annotated[int | None, Field(ge=0, le=PLAZO_MAXIMO_DIAS)] = None
    dias_pedido: Annotated[list[int] | None, Field(max_length=7)] = None
    dias_despacho: Annotated[list[int] | None, Field(max_length=7)] = None
    cada_dias_habiles: Annotated[int | None, Field(ge=1, le=MAX_DIAS_HABILES_FRECUENCIA)] = None
    """Días hábiles enteros: el motor no pide cada 2,5 días."""
    monto_minimo_clp: Annotated[Decimal | None, Field(ge=0, le=MONTO_CLP_MAXIMO)] = None
    moq_defecto: Annotated[Decimal | None, Field(ge=0, le=CANTIDAD_MAXIMA)] = None
    multiplo_defecto: Annotated[Decimal | None, Field(gt=0, le=CANTIDAD_MAXIMA)] = None
    forma_envio: Literal["despacho", "retiro"] | None = None
    costo_pedir_clp: Annotated[Decimal | None, Field(ge=0, le=MONTO_CLP_MAXIMO)] = None
    """El costo de cada pedido (flete o ir a buscarlo); se guarda en `costo_flete_clp`."""
    es_importado: bool | None = None
    origen: Literal["persona", "abastin_confirmado"] = "persona"

    @field_validator("dias_pedido", "dias_despacho")
    @classmethod
    def _validar_dias(cls, valor: list[int] | None) -> list[int] | None:
        return _dias(valor)


_COLUMNA: Final = {"costo_pedir_clp": "costo_flete_clp"}
CAMPO_DE_COLUMNA: Final = {v: k for k, v in _COLUMNA.items()}
"""Columna → nombre del campo en la API (la tarjeta de Abasto vuelve a mandar los cambios al `PATCH`)."""


def _campos() -> tuple[str, ...]:
    return tuple(c for c in CambioProveedor.model_fields if c != "origen")


def _telefono(valor: str) -> str:
    limpio = valor.strip()
    digitos = sum(c.isdigit() for c in limpio)
    if not _TELEFONO.match(limpio) or not 8 <= digitos <= 12:
        raise ErrorAbasto(
            CodigoError.VALIDACION, mensaje="Escribe el teléfono con su número completo, por ejemplo +56 9 1234 5678."
        )
    return limpio


def _correo(valor: str) -> str:
    try:
        return validar_destinatario(valor)
    except ErrorDestinatario:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Escribe un solo correo, por ejemplo pedidos@proveedor.cl.") from None


TEXTO_RUT_INVALIDO: Final = "Revisa el RUT: no es válido."


def _rut(valor: str) -> str:
    try:
        return normalizar_rut(valor)
    except RutInvalido:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=TEXTO_RUT_INVALIDO) from None


def _texto(valor: str | None) -> str | None:
    return valor.strip() or None if valor is not None else None


def normalizar(
    cambio: CambioProveedor, actual: Mapping[str, Any], *, portal_disponible: bool
) -> tuple[dict[str, Any], list[str]]:
    """Las columnas que cambian (con su valor ya normalizado) y los errores en palabras, sin lanzar.

    Lo usan la ruta (que responde 422 con el primer error) y la herramienta de Abasto (que devuelve los errores para que la
    persona corrija). Solo cuentan los campos que vienen en el cuerpo.
    """
    cambios: dict[str, Any] = {}
    errores: list[str] = []
    for campo in _campos():
        if campo not in cambio.model_fields_set:
            continue
        columna = _COLUMNA.get(campo, campo)
        valor = getattr(cambio, campo)
        try:
            if valor is None and columna in _NO_NULAS:
                raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Ese dato no se puede dejar vacío.")
            if campo == "nombre":
                valor = _texto(valor)
                if valor is None:
                    raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Escribe el nombre del proveedor.")
            elif campo == "rut":
                valor = None if not _texto(valor) else _rut(str(valor))
            elif campo == "contacto_nombre":
                valor = _texto(valor)
            elif campo == "contacto_telefono":
                valor = None if not _texto(valor) else _telefono(str(valor))
            elif campo == "correo_pedidos":
                valor = None if not _texto(valor) else _correo(str(valor))
            elif campo == "whatsapp_pedidos":
                valor = proveedor_confirma.normalizar_whatsapp(valor)
            elif campo == "portal_url":
                valor = proveedor_confirma.normalizar_portal(valor)
            elif campo in ("dias_pedido", "dias_despacho"):
                valor = valor or None
        except ErrorAbasto as error:
            errores.append(error.mensaje or "Revisa ese dato.")
            continue
        # Decir «0» cuando nunca se había dicho también es un dato: deja el monto mínimo respondido.
        primera_respuesta = columna == "monto_minimo_clp" and not actual.get("monto_minimo_respondido")
        if valor != actual.get(columna) or primera_respuesta:
            cambios[columna] = valor
    canal = cambios.get("canal_pedido", actual.get("canal_pedido") or "correo")
    if {"canal_pedido", *_DATO_DEL_CANAL.values()} & cambios.keys():
        if canal == "portal" and "canal_pedido" in cambios and not portal_disponible:
            errores.append(proveedor_confirma.TEXTO_PORTAL_NO_DISPONIBLE)
        elif not {**actual, **cambios}.get(_DATO_DEL_CANAL[canal]):
            nombre = {"correo": "el correo de pedidos", "whatsapp": "el WhatsApp de pedidos", "portal": "la dirección del portal"}
            errores.append(f"Para pedir por {canal} falta {nombre[canal]}.")
    return cambios, errores


def errores_de_validacion(error: ValidationError) -> list[str]:
    """Los errores de Pydantic en palabras simples, con el campo."""
    salida = []
    for e in error.errors():
        campo = ".".join(str(x) for x in e.get("loc", ()))
        mensaje = str(e.get("msg", "")).removeprefix("Value error, ")
        salida.append(f"{campo}: {mensaje}" if campo else mensaje)
    return salida


def _para_auditoria(valores: Mapping[str, Any]) -> dict[str, Any]:
    salida: dict[str, Any] = {}
    for columna, valor in valores.items():
        if columna in _SIN_DATO_PERSONAL:
            salida[f"tiene_{columna}"] = valor is not None
        elif isinstance(valor, Decimal):
            salida[columna] = float(valor)
        else:
            salida[columna] = valor
    return salida


# ------------------------------------------------------------------------------------------------------------ lectura

_PROVEEDOR: Final = text(
    """
    SELECT id, revision, codigo, nombre, rut, contacto_nombre, contacto_telefono, correo_pedidos, canal_pedido, whatsapp_pedidos,
           portal_url, plazo_declarado_dias_corridos, dias_pedido, dias_despacho, cada_dias_habiles, monto_minimo_clp,
           moq_defecto, multiplo_defecto, forma_envio, costo_flete_clp, es_importado, monto_minimo_respondido
      FROM abasto.proveedor WHERE eliminado_en IS NULL AND (CAST(:id AS uuid) IS NULL OR id = :id)
     ORDER BY nombre, codigo
    """
)
_PRODUCTOS: Final = text(
    """
    SELECT pp.producto_id, pp.revision, p.codigo, coalesce(p.descripcion, p.codigo) AS nombre, pp.moq, pp.multiplo,
           pp.es_principal
      FROM abasto.producto_proveedor pp JOIN abasto.producto p ON p.id = pp.producto_id AND p.eliminado_en IS NULL
     WHERE pp.proveedor_id = :id AND pp.eliminado_en IS NULL
     ORDER BY p.codigo
    """
)
_CORRIDA_VIGENTE: Final = text("SELECT id, fecha_corte FROM abasto.corrida_motor ORDER BY creado_en DESC, id LIMIT 1")


async def proveedor(sesion: AsyncSession, proveedor_id: UUID, *, bloquear: bool = False) -> dict[str, Any]:
    """La fila del proveedor; 404 si no existe en la empresa (la RLS oculta los de otra) o está borrado."""
    consulta = _PROVEEDOR if not bloquear else text(str(_PROVEEDOR).replace("ORDER BY nombre, codigo", "FOR UPDATE"))
    fila = (await sesion.execute(consulta, {"id": proveedor_id})).mappings().first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return dict(fila)


async def todos(sesion: AsyncSession) -> list[dict[str, Any]]:
    return [dict(f) for f in (await sesion.execute(_PROVEEDOR, {"id": None})).mappings()]


async def productos(sesion: AsyncSession, proveedor_id: UUID) -> list[dict[str, Any]]:
    return [dict(f) for f in (await sesion.execute(_PRODUCTOS, {"id": proveedor_id})).mappings()]


async def optimizados(sesion: AsyncSession) -> set[UUID] | None:
    """Los proveedores con ficha completa (frecuencia y ayuda de Abasto): los de mayor compra anual hasta el límite del plan.

    `None` = todos (sin límite). La compra anual sale de la última corrida (Σ dd × costo); desempate por nombre (T2).
    """
    tope = await planes.limite(sesion, planes.ClaveLimite.LIMITE_PROVEEDORES)
    if tope is None:
        return None
    filas = await sesion.execute(
        text(
            """
            WITH c AS (SELECT id FROM abasto.corrida_motor ORDER BY creado_en DESC, id LIMIT 1),
                 v AS (SELECT r.proveedor_id, sum(r.dd * coalesce(r.costo_unitario_clp, 0)) AS valor
                         FROM abasto.resultado_motor r JOIN c ON c.id = r.corrida_id
                        WHERE r.proveedor_id IS NOT NULL GROUP BY 1)
            SELECT p.id FROM abasto.proveedor p LEFT JOIN v ON v.proveedor_id = p.id
             WHERE p.eliminado_en IS NULL ORDER BY coalesce(v.valor, 0) DESC, p.nombre, p.id LIMIT :n
            """
        ),
        {"n": int(tope)},
    )
    return {f.id for f in filas}


def texto_fuera_del_plan(tope: int) -> str:
    return planes.texto_de_cupo(planes.ClaveLimite.LIMITE_PROVEEDORES, tope)


async def frecuencias(sesion: AsyncSession, proveedor_id: UUID | None = None) -> dict[UUID, Frecuencia]:
    """La frecuencia óptima de cada proveedor, de su sucursal con más compra; con lo que guardó la última corrida.

    El costo de pedir, la frecuencia de hoy y los días de pedido se leen ahora: cambiar el costo de pedir cambia el óptimo sin
    recalcular. Sin corrida, vacío.
    """
    corrida = (await sesion.execute(_CORRIDA_VIGENTE)).first()
    if corrida is None:
        return {}
    filas_bd = await sesion.execute(
        text(
            """
            SELECT r.proveedor_id, r.sucursal_id, r.dd, r.costo_unitario_clp, r.revision_dias_habiles,
                   p.vida_util_dias_corridos, r.banda_historia
              FROM abasto.resultado_motor r JOIN abasto.producto p ON p.id = r.producto_id
             WHERE r.corrida_id = :c AND r.proveedor_id IS NOT NULL
               AND (CAST(:p AS uuid) IS NULL OR r.proveedor_id = :p)
            """
        ),
        {"c": corrida.id, "p": proveedor_id},
    )
    cals = await motor_entrada.calendarios(sesion)
    provs = await motor_entrada.leer_proveedores(sesion, cals, corrida.fecha_corte)
    vigente = await motor_entrada.configuracion_vigente(sesion)
    cfg = configuracion_desde(vigente[1] if vigente else {})
    filas = []
    for f in filas_bd:
        prov = provs.get(str(f.proveedor_id))
        if prov is None:
            continue
        cal = cals.get(str(f.sucursal_id))
        filas.append(
            {
                "proveedor_id": str(f.proveedor_id),
                "sucursal_id": str(f.sucursal_id),
                "dd": float(f.dd),
                "costo_unitario_clp": float(f.costo_unitario_clp or 0),
                "h_anio": float(cal.h_anio(corrida.fecha_corte)) if cal else None,
                "revision_dias_habiles": float(f.revision_dias_habiles) if f.revision_dias_habiles else None,
                "revision_por_defecto": not (prov.cada_dias_habiles or prov.dias_pedido),
                "vida_util_dias_corridos": f.vida_util_dias_corridos,
                "banda_historia": f.banda_historia,
            }
        )
    entrada = Entrada(corrida.fecha_corte, [], provs, cals, None, configuracion=cfg)
    salida: dict[UUID, Frecuencia] = {}
    for fr in calcular_frecuencias(entrada, filas):
        clave = UUID(fr.proveedor_id)
        if clave not in salida or fr.valor_anual_clp > salida[clave].valor_anual_clp:
            salida[clave] = fr
    return salida


# ------------------------------------------------------------------------------------------------------------ escritura


def comprobar(actual: Mapping[str, Any], revision: int) -> None:
    """412 con el texto de la ficha si la revisión que vio la persona ya no es la actual (p. ej. una tarjeta vieja)."""
    if int(actual["revision"]) != revision:
        raise ErrorAbasto(
            CodigoError.REVISION_DESACTUALIZADA, mensaje=TEXTO_CONFLICTO, detalle={"revision_actual": int(actual["revision"])}
        )


async def cambiar(sesion: AsyncSession, proveedor_id: UUID, revision: int, cambio: CambioProveedor) -> None:
    """Guarda los datos de la ficha. Sin cambios reales no toca la fila (la revisión no sube)."""
    actual = await proveedor(sesion, proveedor_id, bloquear=True)
    comprobar(actual, revision)
    cambios, errores = normalizar(cambio, actual, portal_disponible=await proveedor_confirma.portal_disponible(sesion))
    if errores:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=errores[0], detalle={"errores": errores})
    if not cambios:
        return
    asignaciones = ", ".join(
        f"{c} = CAST(:{c} AS smallint[])" if c in ("dias_pedido", "dias_despacho") else f"{c} = :{c}" for c in cambios
    )
    if "monto_minimo_clp" in cambios:
        asignaciones += ", monto_minimo_respondido = true"
    await sesion.execute(text(f"UPDATE abasto.proveedor SET {asignaciones} WHERE id = :id"), {"id": proveedor_id, **cambios})  # noqa: S608 -- columnas de la lista fija
    await registrar_auditoria(
        sesion,
        AccionAuditada.PROVEEDOR_CAMBIADO,
        "proveedor",
        proveedor_id,
        _para_auditoria({c: actual.get(c) for c in cambios}),
        _para_auditoria(cambios),
        {"origen": cambio.origen},
    )


class NuevoProveedor(CambioProveedor):
    """Un proveedor nuevo, como una fila de la planilla de proveedores: código, nombre y plazo; lo demás es de la ficha."""

    codigo: Annotated[str, Field(max_length=LARGO_CODIGO)]
    nombre: Annotated[str, Field(max_length=LARGO_NOMBRE)]
    plazo_declarado_dias_corridos: Annotated[int, Field(ge=0, le=PLAZO_MAXIMO_DIAS)]
    origen: Literal["persona"] = "persona"
    """Solo la persona crea proveedores: Abasto no tiene esta ruta."""

    @field_validator("codigo")
    @classmethod
    def _codigo(cls, valor: str) -> str:
        limpio = valor.strip().upper()
        if not limpio:
            raise ValueError("No puede quedar vacío.")
        return limpio


_VALORES_DE_PARTIDA: Final[dict[str, Any]] = {
    "canal_pedido": "correo",
    "monto_minimo_clp": Decimal(0),
    "moq_defecto": Decimal(0),
    "multiplo_defecto": Decimal(1),
    "es_importado": False,
    "monto_minimo_respondido": False,
}
"""Los valores con que la planilla deja un proveedor nuevo (y los `DEFAULT` de la tabla)."""


async def crear(sesion: AsyncSession, nuevo: NuevoProveedor) -> UUID:
    """Crea el proveedor con la validación de la ficha. 409 si el código ya existe; el plan nunca lo detiene (T2): pasado el
    límite se guarda igual, deja el aviso del mes y su ficha dice que no se optimiza."""
    repetido = (
        await sesion.execute(
            text("SELECT 1 FROM abasto.proveedor WHERE upper(btrim(codigo)) = :c AND eliminado_en IS NULL"),
            {"c": nuevo.codigo},
        )
    ).first()
    if repetido is not None:
        raise ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD, mensaje=TEXTO_REPETIDO.format(codigo=nuevo.codigo))
    cambios, errores = normalizar(
        nuevo, _VALORES_DE_PARTIDA, portal_disponible=await proveedor_confirma.portal_disponible(sesion)
    )
    if errores:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=errores[0], detalle={"errores": errores})
    await planes.cupo_suave(sesion, planes.ClaveLimite.LIMITE_PROVEEDORES, 1)
    valores = {"codigo": nuevo.codigo, **cambios}
    if "monto_minimo_clp" in cambios:
        valores["monto_minimo_respondido"] = True
    columnas = ", ".join(valores)
    marcas = ", ".join(f"CAST(:{c} AS smallint[])" if c in ("dias_pedido", "dias_despacho") else f":{c}" for c in valores)
    proveedor_id: UUID = (
        await sesion.execute(
            text(f"INSERT INTO abasto.proveedor ({columnas}) VALUES ({marcas}) RETURNING id"),  # noqa: S608 -- columnas fijas
            valores,
        )
    ).scalar_one()
    await registrar_auditoria(
        sesion, AccionAuditada.PROVEEDOR_CREADO, "proveedor", proveedor_id, None, _para_auditoria(valores), {"origen": "persona"}
    )
    return proveedor_id


async def aceptar_frecuencia(sesion: AsyncSession, proveedor_id: UUID, revision: int) -> int:
    """Guarda la frecuencia óptima como `cada_dias_habiles` (redondeada a días enteros, al menos 1)."""
    actual = await proveedor(sesion, proveedor_id, bloquear=True)
    comprobar(actual, revision)
    if (opt := await optimizados(sesion)) is not None and proveedor_id not in opt:
        tope = await planes.limite(sesion, planes.ClaveLimite.LIMITE_PROVEEDORES)
        raise ErrorAbasto(CodigoError.FUNCION_NO_HABILITADA, mensaje=texto_fuera_del_plan(int(tope or 0)))
    fr = (await frecuencias(sesion, proveedor_id)).get(proveedor_id)
    if fr is None or fr.revision_optima_dias_habiles is None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Pon tu costo de pedir y te digo cada cuánto conviene pedir.")
    dias = max(1, math.floor(fr.revision_optima_dias_habiles + 0.5))
    await sesion.execute(
        text("UPDATE abasto.proveedor SET cada_dias_habiles = :d WHERE id = :id"), {"id": proveedor_id, "d": dias}
    )
    antes = actual["cada_dias_habiles"]
    await registrar_auditoria(
        sesion,
        AccionAuditada.PROVEEDOR_FRECUENCIA_ACEPTADA,
        "proveedor",
        proveedor_id,
        {"cada_dias_habiles": float(antes) if antes is not None else None},
        {"cada_dias_habiles": dias},
        {"revision_optima_dias_habiles": fr.revision_optima_dias_habiles, "ahorro_anual_clp": fr.ahorro_anual_clp},
    )
    return dias


class CambioProducto(ModeloEntrada):
    moq: Annotated[Decimal | None, Field(ge=0, le=CANTIDAD_MAXIMA)] = None
    multiplo: Annotated[Decimal | None, Field(gt=0, le=CANTIDAD_MAXIMA)] = None
    es_principal: bool | None = None


class NuevoProducto(CambioProducto):
    """El producto que se agrega, por su id o por su código (la pantalla lo pide por código)."""

    producto_id: UUID | None = None
    codigo: Annotated[str | None, Field(max_length=120)] = None


_PRODUCTO_PROVEEDOR: Final = text(
    """
    SELECT pp.id, pp.revision, pp.moq, pp.multiplo, pp.es_principal, p.codigo
      FROM abasto.producto_proveedor pp JOIN abasto.producto p ON p.id = pp.producto_id
     WHERE pp.proveedor_id = :pv AND pp.producto_id = :p AND pp.eliminado_en IS NULL
       FOR UPDATE OF pp
    """
)


async def _desmarcar_principal(sesion: AsyncSession, producto_id: UUID, salvo: UUID | None) -> None:
    await sesion.execute(
        text(
            "UPDATE abasto.producto_proveedor SET es_principal = false WHERE producto_id = :p AND es_principal "
            "AND eliminado_en IS NULL AND (CAST(:salvo AS uuid) IS NULL OR id <> :salvo)"
        ),
        {"p": producto_id, "salvo": salvo},
    )


async def cambiar_producto(
    sesion: AsyncSession, proveedor_id: UUID, producto_id: UUID, revision: int, cambio: CambioProducto
) -> None:
    """MOQ, múltiplo o proveedor principal de un producto de este proveedor. Marcar principal desmarca al anterior."""
    await proveedor(sesion, proveedor_id)
    fila = (await sesion.execute(_PRODUCTO_PROVEEDOR, {"pv": proveedor_id, "p": producto_id})).mappings().first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if int(fila["revision"]) != revision:
        raise ErrorAbasto(
            CodigoError.REVISION_DESACTUALIZADA, mensaje=TEXTO_CONFLICTO, detalle={"revision_actual": int(fila["revision"])}
        )
    columnas: tuple[str, ...] = ("moq", "multiplo", "es_principal")
    cambios: dict[str, Any] = {
        c: getattr(cambio, c) for c in columnas if c in cambio.model_fields_set and getattr(cambio, c) != fila[c]
    }
    if cambios.get("es_principal") is None and "es_principal" in cambios:
        del cambios["es_principal"]
    if not cambios:
        return
    if cambios.get("es_principal"):
        await _desmarcar_principal(sesion, producto_id, fila["id"])
    asignaciones = ", ".join(f"{c} = :{c}" for c in cambios)
    await sesion.execute(
        text(f"UPDATE abasto.producto_proveedor SET {asignaciones} WHERE id = :id"), {"id": fila["id"], **cambios}
    )  # noqa: S608 -- columnas fijas
    await marcar_cambio(sesion, producto_id)
    await registrar_auditoria(
        sesion,
        AccionAuditada.PRODUCTO_PROVEEDOR_CAMBIADO,
        "producto_proveedor",
        fila["id"],
        _para_auditoria({c: fila[c] for c in cambios}),
        _para_auditoria(cambios),
    )
    if cambios.get("es_principal"):
        from abasto_api.compras import calzadas  # noqa: PLC0415 -- evita el ciclo al importar

        await calzadas.reintentar_pendientes(sesion, producto_id)


async def asociar_producto(sesion: AsyncSession, proveedor_id: UUID, nuevo: NuevoProducto) -> None:
    """Agrega un producto existente a los que provee; si el producto no tiene principal, queda como principal."""
    await proveedor(sesion, proveedor_id)
    producto = (
        await sesion.execute(
            text(
                "SELECT id FROM abasto.producto WHERE eliminado_en IS NULL AND (id = :p OR (CAST(:p AS uuid) IS NULL "
                "AND codigo_normalizado = upper(btrim(CAST(:c AS text)))))"
            ),
            {"p": nuevo.producto_id, "c": nuevo.codigo or ""},
        )
    ).first()
    if producto is None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="No encontré ese producto. Revisa el código.")
    producto_id: UUID = producto.id
    ya = (await sesion.execute(_PRODUCTO_PROVEEDOR, {"pv": proveedor_id, "p": producto_id})).first()
    if ya is not None:
        raise ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD, mensaje="Ese producto ya está en este proveedor.")
    tiene_principal = (
        await sesion.execute(
            text("SELECT 1 FROM abasto.producto_proveedor WHERE producto_id = :p AND es_principal AND eliminado_en IS NULL"),
            {"p": producto_id},
        )
    ).first() is not None
    principal = nuevo.es_principal if nuevo.es_principal is not None else not tiene_principal
    if principal:
        await _desmarcar_principal(sesion, producto_id, None)
    nuevo_id = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.producto_proveedor (producto_id, proveedor_id, moq, multiplo, es_principal) "
                "VALUES (:p, :pv, :moq, :mult, :pr) RETURNING id"
            ),
            {"p": producto_id, "pv": proveedor_id, "moq": nuevo.moq, "mult": nuevo.multiplo, "pr": principal},
        )
    ).scalar_one()
    await marcar_cambio(sesion, producto_id)
    await registrar_auditoria(
        sesion,
        AccionAuditada.PRODUCTO_PROVEEDOR_ASOCIADO,
        "producto_proveedor",
        nuevo_id,
        None,
        {"proveedor_id": str(proveedor_id), "producto_id": str(producto_id), "es_principal": principal},
    )
    if principal:
        from abasto_api.compras import calzadas  # noqa: PLC0415 -- evita el ciclo al importar

        await calzadas.reintentar_pendientes(sesion, producto_id)


async def quitar_producto(sesion: AsyncSession, proveedor_id: UUID, producto_id: UUID) -> str | None:
    """Borrado lógico de la asociación. Si era el principal, devuelve el aviso: el producto queda sin principal."""
    await proveedor(sesion, proveedor_id)
    fila = (await sesion.execute(_PRODUCTO_PROVEEDOR, {"pv": proveedor_id, "p": producto_id})).mappings().first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    await sesion.execute(text("UPDATE abasto.producto_proveedor SET eliminado_en = now() WHERE id = :id"), {"id": fila["id"]})
    await marcar_cambio(sesion, producto_id)
    await registrar_auditoria(
        sesion,
        AccionAuditada.PRODUCTO_PROVEEDOR_QUITADO,
        "producto_proveedor",
        fila["id"],
        {"proveedor_id": str(proveedor_id), "producto_id": str(producto_id), "es_principal": fila["es_principal"]},
        None,
    )
    return TEXTO_SIN_PRINCIPAL.format(codigo=fila["codigo"]) if fila["es_principal"] else None
