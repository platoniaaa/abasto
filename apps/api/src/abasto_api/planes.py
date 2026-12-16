"""C6, las funciones y los límites del plan (00 §10.2 C6; 01 RF-PLAT-060 a 063; 07 RF-API-007).

Es el único módulo de `abasto_api` que lee `plan`, `plan_asignado` o llama a `app.plan_vigente` (una prueba de `calidad` lo
exige).
Ninguna parte del código pregunta "¿el plan es Pago?": pide una función (`funcion_habilitada`, `exigir_funcion`) o un límite
(`limite`, `uso`, `verificar_cupo`). Nada se guarda entre llamadas: cada función vuelve a consultar la base, así que un cambio del
plan o de los límites propios rige en la consulta siguiente (RF-PLAT-061.CA8, RNF-PLAT-001.CA2).

Los límites efectivos son los de la versión vigente del plan con los `limites_propios` de la empresa encima; si la empresa
tiene una
solicitud de plan de pago en `integrando`, responde con el plan `pago` sin cambiar el plan asignado (RF-PLAT-061.CA5).
"""

import json
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Final
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import Row, RowMapping, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.avisos.emision import ContenidoEvento, emitir_evento
from abasto_api.bd.adaptador import RolContexto
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import empresa_actual, obtener_registrador
from abasto_motor.explicacion import n as numero_es_cl

_REGISTRO = obtener_registrador("api")

Valor = int | Decimal | None
"""Un límite: `int` o `Decimal` (tope de IA); `None` = sin límite (los límites nuevos en Premium y Corporativo)."""
Uso = int | Decimal
Contador = Callable[[AsyncSession], Awaitable[Uso]]


class ClaveFuncion(StrEnum):
    """Las funciones que enciende o apaga el plan (00 §7)."""

    RED_MULTISUCURSAL = "red_multisucursal"
    ABASTIN_PERMANENTE = "abastin_permanente"
    ONBOARDING_CONVERSACIONAL = "onboarding_conversacional"
    CONECTORES = "conectores"
    CANALES_MENSAJERIA = "canales_mensajeria"
    COBRO_EN_LINEA = "cobro_en_linea"
    PORTAL_B2B = "portal_b2b"
    ENVIO_PEDIDOS_PROVEEDOR = "envio_pedidos_proveedor"
    """Abasto envía o carga el pedido al proveedor por la persona (Premium; T2 de confianza, 25-11-2026)."""
    AVISOS_EXTERNOS = "avisos_externos"
    """Los avisos no obligatorios salen también por correo y WhatsApp (Premium); en Gratis quedan en la bandeja."""


class ClaveLimite(StrEnum):
    """Los límites que fija el plan (00 §7). Los cuatro últimos son los límites suaves de Gratis (25-11-2026)."""

    LIMITE_SUCURSALES = "limite_sucursales"
    LIMITE_USUARIOS = "limite_usuarios"
    LIMITE_PRODUCTOS = "limite_productos"
    IA_TOPE_MENSUAL_USD = "ia_tope_mensual_usd"
    LIMITE_PROVEEDORES = "limite_proveedores"
    LIMITE_CARGAS_MES = "limite_cargas_mes"
    LIMITE_MENSAJES_ABASTIN_MES = "limite_mensajes_abastin_mes"
    HISTORIAL_MESES = "historial_meses"


CLAVES_DE_CUPO: Final[frozenset[ClaveLimite]] = frozenset({ClaveLimite.LIMITE_SUCURSALES, ClaveLimite.LIMITE_USUARIOS})
"""Los límites que detienen con 409 (`verificar_cupo`): solo agregar una sucursal o un usuario. Desde el 25-11-2026 productos,
proveedores, cargas y mensajes son suaves (`cupo_suave`): nunca bloquean lo básico. El tope de IA es de B7."""

CLAVES_SUAVES: Final[tuple[ClaveLimite, ...]] = (
    ClaveLimite.LIMITE_SUCURSALES,
    ClaveLimite.LIMITE_USUARIOS,
    ClaveLimite.LIMITE_PRODUCTOS,
    ClaveLimite.LIMITE_PROVEEDORES,
    ClaveLimite.LIMITE_CARGAS_MES,
    ClaveLimite.LIMITE_MENSAJES_ABASTIN_MES,
    ClaveLimite.HISTORIAL_MESES,
)
"""Los siete topes que muestra `/plan` («Lo que usas»), en ese orden."""

CLAVES_QUE_SE_AVISAN: Final[frozenset[ClaveLimite]] = frozenset(
    {
        ClaveLimite.LIMITE_PRODUCTOS,
        ClaveLimite.LIMITE_PROVEEDORES,
        ClaveLimite.LIMITE_CARGAS_MES,
        ClaveLimite.LIMITE_MENSAJES_ABASTIN_MES,
    }
)
"""Los límites que, alcanzados, dejan algo en pausa y por eso se avisan (franja de la web, Abasto y el resumen del fundador).
Sucursales y usuarios llenos son lo normal en Gratis (se detiene solo al agregar) y el historial se alcanza solo con el tiempo."""

TEXTO_LIMITE_ALCANZADO: Final = "Tu empresa llegó al límite de {recurso} de su plan: {uso} de {limite}."
RECURSO: Final[Mapping[ClaveLimite, tuple[str, str]]] = MappingProxyType(
    {
        ClaveLimite.LIMITE_SUCURSALES: ("sucursal activa", "sucursales activas"),
        ClaveLimite.LIMITE_USUARIOS: ("usuario", "usuarios"),
        ClaveLimite.LIMITE_PRODUCTOS: ("producto", "productos"),
        ClaveLimite.LIMITE_PROVEEDORES: ("proveedor", "proveedores"),
        ClaveLimite.LIMITE_CARGAS_MES: ("carga de Excel del mes", "cargas de Excel del mes"),
        ClaveLimite.LIMITE_MENSAJES_ABASTIN_MES: ("mensaje con Abasto del mes", "mensajes con Abasto del mes"),
        ClaveLimite.HISTORIAL_MESES: ("mes de historial", "meses de historial"),
    }
)
"""Cómo se llama lo que se cuenta, en singular y en plural."""

TEXTO_CUPO: Final[Mapping[ClaveLimite, str]] = MappingProxyType(
    {
        ClaveLimite.LIMITE_SUCURSALES: "Ya tienes todas las sucursales de tu plan. Para agregar otra, cambia de plan.",
        ClaveLimite.LIMITE_USUARIOS: "Ya tienes todos los usuarios de tu plan. Para invitar a otra persona, cambia de plan.",
        ClaveLimite.LIMITE_PRODUCTOS: (
            "Tu plan gratis calcula {limite} productos (los críticos y los que más vendes). Los demás se guardan; con Premium "
            "entran todos."
        ),
        ClaveLimite.LIMITE_PROVEEDORES: (
            "Tu plan gratis optimiza {limite} proveedores. Los demás se guardan y siguen en tus sugerencias."
        ),
        ClaveLimite.LIMITE_CARGAS_MES: (
            "Ya usaste tus {limite} cargas de este mes. Guardé el archivo: puedes confirmarlo desde el {fecha}, o antes si pasas "
            "a Premium. Tu stock lo puedes seguir subiendo sin límite."
        ),
        ClaveLimite.LIMITE_MENSAJES_ABASTIN_MES: (
            "Llegamos a los {limite} mensajes de este mes en el plan gratis. Tus sugerencias, órdenes y datos siguen funcionando "
            "igual. El {fecha} vuelvo a conversar, o antes con Premium."
        ),
        ClaveLimite.HISTORIAL_MESES: "Ves los últimos {limite} meses. Guardamos todo tu historial; con Premium lo ves completo.",
    }
)
"""El texto visible de cada cupo alcanzado (T2 de confianza). `{fecha}` es el día 1 del mes siguiente."""

EVENTO_LIMITE_ALCANZADO: Final = "empresa.limite_alcanzado"
PLAN_POR_DEFECTO: Final = "gratis"
FILA_PLAN_ASIGNADO: Final = "plan_asignado"
"""La tabla que el alta de una empresa llena con el plan (`empresas/crear.py` la nombra sin leer el plan)."""
PLAN_DE_INTEGRACION: Final = "pago"
PLAN_DE_ALTA: Final = "gratis"
"""Decisión del fundador del 25-11-2026: toda empresa nueva parte en Gratis para siempre, sin fecha de término."""
PLAN_PRUEBA: Final = "prueba"
"""El plan de la prueba que existió hasta el 25-11-2026; ya no se asigna (sus empresas pasan a Gratis por comando)."""
ZONA_DE_LOS_CUPOS: Final = ZoneInfo("America/Santiago")
"""El mes de los cupos mensuales (cargas y mensajes) es el de Chile continental."""
DIAS_DE_PUESTA_EN_MARCHA: Final = 7
"""Las cargas de los primeros 7 días corridos desde el alta no cuentan (elegido por Claude, ajustable)."""
PLAN_CORPORATIVO: Final = "corporativo"
PLANES_ELEGIBLES: Final = ("una_sucursal", PLAN_DE_INTEGRACION, PLAN_CORPORATIVO)
"""Los planes de pago que se pueden asignar. Cambio del fundador del 18-11-2026: Gratis (la prueba), Premium (`pago`) y
Corporativo; «1 sucursal» sigue en la base."""
PLANES_OFRECIDOS: Final = (PLAN_DE_INTEGRACION, PLAN_CORPORATIVO)
"""Los que se ofrecen en la portada y en /plan. TODO(definitiva): «1 sucursal» vuelve si el fundador lo decide."""
PLANES_CON_INTEGRACION: Final = (PLAN_DE_INTEGRACION, PLAN_CORPORATIVO)
"""Los que se contratan con puesta en marcha y pasan por la integración (RF-PLAT-070)."""
CLAVE_DIAS_DE_PRUEBA: Final = "prueba_dias"
CLAVE_EXTENSION_MAXIMA: Final = "prueba_extension_max_dias"
"""Máximo de días con que el fundador extiende la prueba de una vez (`configuracion_plataforma`)."""
_NIVEL_DE_PLAN: Final = {"una_sucursal": 0, PLAN_DE_INTEGRACION: 1, PLAN_CORPORATIVO: 2}


def nivel_de_plan(codigo: str | None) -> int:
    """El orden de los planes de pago, de menor a mayor; -1 si el plan no es de pago."""
    return _NIVEL_DE_PLAN.get(codigo or "", -1)


_AVISO_DE_USUARIOS: Final = ", contando las invitaciones pendientes"


class PlanAsignadoFaltante(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 9
    """Una empresa sin `plan_asignado` vigente (RF-PLAT-061.CA7). Va al monitoreo; la persona sigue con el plan Gratis."""


class UsoNoDisponible(ValueError):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 9
    """El contexto no ve toda la empresa (sin empresa, o Encargado), así que contar el uso daría un número falso (T9-2)."""


@dataclass(frozen=True)
class PlanEfectivo:
    """Lo que C6 responde para la empresa del contexto.

    `codigo` es el plan con que responde (`pago` si hay una solicitud en `integrando`); `codigo_asignado` es el del plan asignado
    vigente, o `None` si la empresa no tiene.
    """

    codigo: str
    codigo_asignado: str | None
    limites: Mapping[ClaveLimite, Valor]
    funciones: Mapping[ClaveFuncion, bool]
    plan_asignado_id: UUID | None
    por_integracion: bool
    prueba_vence_en: datetime | None = None
    prueba_vencida: bool = False
    termina_en: datetime | None = None
    """El cliente canceló: el plan de pago sigue hasta este instante y después es Gratis. Nulo si no canceló o si ya terminó."""


@dataclass(frozen=True)
class ResumenC6:
    """Lo que `GET /api/v1/sesion` muestra del plan; `uso` es `None` si el rol no ve toda la empresa (T9-2)."""

    plan_codigo: str
    funciones: Mapping[ClaveFuncion, bool]
    limites: Mapping[ClaveLimite, Valor]
    uso: Mapping[ClaveLimite, Uso] | None
    prueba_vence_en: datetime | None = None
    prueba_vencida: bool = False
    cupos: tuple[Cupo, ...] = ()
    """Los siete topes de `CLAVES_SUAVES` con su uso; vacío para el Encargado (no ve toda la empresa)."""


_CONTEXTO = text("SELECT app.empresa_actual(), app.rol_actual()")
_TERMINO = "coalesce(pa.termina_en <= now(), false)"
"""El cliente canceló y ya pasó lo que había pagado (spec 2026-12-16): la fila sigue vigente (`hasta` nulo) pero la empresa está
en Gratis. Toda lectura del plan vigente usa `_CODIGO_VIGENTE` y no `p.codigo`."""
_CODIGO_VIGENTE = f"CASE WHEN {_TERMINO} THEN 'gratis' ELSE p.codigo END"
_PROPIOS_VIGENTES = f"CASE WHEN {_TERMINO} THEN '{{}}'::jsonb ELSE pa.limites_propios END"
_ASIGNADO = text(
    f"SELECT pa.id, {_PROPIOS_VIGENTES}, {_CODIGO_VIGENTE}, pa.vence_en, "  # noqa: S608 -- solo constantes
    f"CASE WHEN {_TERMINO} THEN NULL ELSE pa.termina_en END FROM abasto.plan_asignado pa "
    "JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = app.empresa_actual() AND pa.hasta IS NULL"
)
_INTEGRANDO = text(
    "SELECT plan_codigo FROM abasto.solicitud_plan_pago WHERE empresa_id = app.empresa_actual() AND estado = 'integrando' LIMIT 1"
)
_DIAS_DE_PRUEBA = text("SELECT (app.configuracion_vigente(:clave))::int")
_VERSION_VIGENTE = text("SELECT * FROM app.plan_vigente(:codigo)")
_BLOQUEAR_PLAN_ASIGNADO = text(
    "SELECT id FROM abasto.plan_asignado WHERE empresa_id = app.empresa_actual() AND hasta IS NULL FOR UPDATE"
)
_BLOQUEAR_EMPRESA = text("SELECT id FROM abasto.empresa WHERE id = app.empresa_actual() FOR UPDATE")
# Un plan con término que ya pasó se cierra en su término, no hoy: después de ese instante la empresa estaba en Gratis.
_CERRAR_PLAN_ASIGNADO = text(
    "UPDATE abasto.plan_asignado SET hasta = least(now(), termina_en) WHERE empresa_id = :empresa_id AND hasta IS NULL"
)
_CREAR_PLAN_ASIGNADO = text(
    "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, vence_en, limites_propios, precio_acordado_clp, forma_cobro, "
    "activado_por, solicitud_plan_pago_id, motivo, termina_en, termino_pedido_en) "
    "VALUES (:empresa_id, :plan_id, now(), :vence_en, CAST(:limites AS jsonb), :precio, :forma_cobro, :activado_por, :solicitud, "
    ":motivo, :termina_en, :termino_pedido_en) "
    "RETURNING id"
)
_CONTAR_SUCURSALES = text(
    "SELECT count(*) FROM abasto.sucursal WHERE empresa_id = app.empresa_actual() AND activa AND eliminado_en IS NULL"
)
_CONTAR_USUARIOS = text(
    "SELECT (SELECT count(*) FROM abasto.membresia WHERE empresa_id = app.empresa_actual() AND estado = 'activa') "
    "+ (SELECT count(*) FROM abasto.invitacion WHERE empresa_id = app.empresa_actual() AND estado = 'pendiente' "
    "AND vence_en > clock_timestamp())"
)
_CONTAR_MEMBRESIAS_ACTIVAS = text(
    "SELECT count(*) FROM abasto.membresia WHERE empresa_id = app.empresa_actual() AND estado = 'activa'"
)
_SQLSTATE_CHECK = "23514"
_AVISADAS = "_abasto_plan_faltante_avisado"


async def _contexto(sesion: AsyncSession) -> tuple[UUID, str | None]:
    """La empresa y el rol de la transacción en curso; `UsoNoDisponible` si no hay empresa."""
    empresa, rol = (await sesion.execute(_CONTEXTO)).one()
    if empresa is None:
        raise UsoNoDisponible("C6 exige un contexto de empresa")
    return UUID(str(empresa)), None if rol is None else str(rol)


async def _version_vigente(sesion: AsyncSession, codigo: str) -> RowMapping:
    """La versión vigente del plan `codigo` (`app.plan_vigente`); `RuntimeError` si no hay (ninguna fila, o una con `id` nulo)."""
    fila = (await sesion.execute(_VERSION_VIGENTE, {"codigo": codigo})).mappings().first()
    if fila is None or fila["id"] is None:
        raise RuntimeError(f"No hay versión vigente del plan {codigo}")
    return fila


def _como_valor(clave: ClaveLimite, valor: object) -> Valor:
    """Un valor de límite como `int` (sucursales, usuarios, productos) o `Decimal` (tope de IA); `None` es sin límite."""
    if valor is None:
        return None
    if clave is ClaveLimite.IA_TOPE_MENSUAL_USD:
        return valor if isinstance(valor, Decimal) else Decimal(str(valor))
    return int(Decimal(str(valor)))


def _avisar_plan_faltante(sesion: AsyncSession, empresa_id: UUID) -> None:
    """Deja una línea de registro y manda `PlanAsignadoFaltante` al monitoreo, una vez por sesión (RF-PLAT-061.CA7)."""
    avisadas: set[UUID] = sesion.info.setdefault(_AVISADAS, set())
    if empresa_id in avisadas:
        return
    avisadas.add(empresa_id)
    _REGISTRO.error("La empresa no tiene plan asignado vigente", extra={"empresa_id": str(empresa_id)})
    marca = empresa_actual.set(str(empresa_id))
    try:
        capturar_excepcion(PlanAsignadoFaltante(f"La empresa {empresa_id} no tiene plan asignado vigente"))
    finally:
        empresa_actual.reset(marca)


async def plan_efectivo(sesion: AsyncSession) -> PlanEfectivo:
    """El plan con que responde C6 para la empresa del contexto, consultado de nuevo en cada llamada (sin caché)."""
    empresa_id, _rol = await _contexto(sesion)
    asignado = (await sesion.execute(_ASIGNADO)).first()
    if asignado is None:
        _avisar_plan_faltante(sesion, empresa_id)
        plan_asignado_id: UUID | None = None
        codigo_asignado: str | None = None
        propios: Mapping[str, object] = {}
        vence_en: datetime | None = None
        termina_en: datetime | None = None
    else:
        plan_asignado_id = UUID(str(asignado[0]))
        propios = dict(asignado[1] or {})
        codigo_asignado = str(asignado[2])
        vence_en = asignado[3]
        termina_en = asignado[4]
    integrando = (await sesion.execute(_INTEGRANDO)).scalar()
    # Quien canceló un plan mayor y contrató uno menor sigue con el que pagó hasta su último día (spec 2026-12-16).
    por_integracion = integrando is not None and nivel_de_plan(str(integrando)) > nivel_de_plan(codigo_asignado)
    codigo = str(integrando) if por_integracion else (codigo_asignado or PLAN_POR_DEFECTO)
    # Inerte desde 2026-11-25 (Gratis para siempre): ninguna empresa queda en solo lectura, ni siquiera una en `prueba` vencida
    # antes de correr `pasar-prueba-a-gratis`. El término se sigue informando; el código se borra en una rama futura.
    prueba_vence_en = vence_en if codigo_asignado == PLAN_PRUEBA else None
    vencida = False
    version = await _version_vigente(sesion, codigo)
    limites = {
        clave: _como_valor(clave, propios[clave.value] if clave.value in propios else version[clave.value])
        for clave in ClaveLimite
    }
    funciones = {clave: bool(version[clave.value]) for clave in ClaveFuncion}
    return PlanEfectivo(
        codigo=codigo,
        codigo_asignado=codigo_asignado,
        limites=MappingProxyType(limites),
        funciones=MappingProxyType(funciones),
        plan_asignado_id=plan_asignado_id,
        por_integracion=por_integracion,
        prueba_vence_en=prueba_vence_en,
        prueba_vencida=vencida,
        termina_en=termina_en,
    )


async def prueba_vencida(sesion: AsyncSession) -> bool:
    """Siempre `False` desde el 25-11-2026 (Gratis para siempre). Se deja por compatibilidad con main; inerte."""
    return (await plan_efectivo(sesion)).prueba_vencida


async def dias_de_prueba(sesion: AsyncSession) -> int:
    """Los días de la prueba, de `configuracion_plataforma` (no fijos en el código)."""
    dias = (await sesion.execute(_DIAS_DE_PRUEBA, {"clave": CLAVE_DIAS_DE_PRUEBA})).scalar()
    if dias is None:
        raise RuntimeError(f"Falta la clave {CLAVE_DIAS_DE_PRUEBA} en configuracion_plataforma")
    return int(dias)


async def funcion_habilitada(sesion: AsyncSession, clave: ClaveFuncion) -> bool:
    """`True` si el plan efectivo de la empresa enciende la función."""
    return (await plan_efectivo(sesion)).funciones[clave]


async def limite(sesion: AsyncSession, clave: ClaveLimite) -> Valor:
    """El límite efectivo de la empresa: sus límites propios sobre los de la versión vigente del plan."""
    return (await plan_efectivo(sesion)).limites[clave]


async def exigir_funcion(sesion: AsyncSession, clave: ClaveFuncion) -> None:
    """403 `FUNCION_NO_HABILITADA` si el plan efectivo no enciende la función."""
    if not await funcion_habilitada(sesion, clave):
        raise ErrorAbasto(CodigoError.FUNCION_NO_HABILITADA, detalle={"funcion": clave.value})


_ASIGNADO_PARA_CAMBIAR = text(
    f"SELECT pa.id, {_CODIGO_VIGENTE} AS codigo, pa.precio_acordado_clp, pa.forma_cobro, "  # noqa: S608 -- solo constantes
    f"{_PROPIOS_VIGENTES} AS limites_propios, pa.termina_en, pa.termino_pedido_en "
    "FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = :e AND pa.hasta IS NULL FOR UPDATE OF pa"
)


async def asignado_vigente_para_cambiar(sesion: AsyncSession, empresa_id: UUID) -> RowMapping | None:
    """El plan asignado vigente de la empresa (código, precio, cobro y límites propios), bloqueado para que el panel lo cambie."""
    return (await sesion.execute(_ASIGNADO_PARA_CAMBIAR, {"e": empresa_id})).mappings().first()


_PRECIO_VIGENTE = text(
    f"SELECT {_CODIGO_VIGENTE} AS codigo, pa.precio_acordado_clp "  # noqa: S608 -- solo constantes
    "FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = app.empresa_actual() AND pa.hasta IS NULL"
)


async def precio_acordado_vigente(sesion: AsyncSession) -> tuple[str, Decimal | None] | None:
    """`(código, precio mensual en pesos)` del plan de pago vigente de la empresa del contexto; `None` si no tiene uno de pago."""
    fila = (await sesion.execute(_PRECIO_VIGENTE)).first()
    return None if fila is None or not es_plan_elegible(fila.codigo) else (str(fila.codigo), fila.precio_acordado_clp)


# --- cobro mensual y cancelación (docs/superpowers/specs/2026-11-27-cobro.md): el plan se lee aquí, en C6 (RF-PLAT-061.CA6)

_ASIGNADO_PARA_CANCELAR = text(
    f"SELECT pa.id, {_CODIGO_VIGENTE} AS codigo, pa.termina_en, "  # noqa: S608 -- solo constantes
    "pa.termino_pedido_en FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = app.empresa_actual() AND pa.hasta IS NULL FOR UPDATE OF pa"
)
_COBRO_VIGENTE = text(
    f"SELECT {_CODIGO_VIGENTE} AS codigo, pa.forma_cobro, pa.termina_en "  # noqa: S608 -- solo constantes
    "FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = app.empresa_actual() AND pa.hasta IS NULL"
)
_CONTRATADOS_EN_UF = text(
    """
    SELECT p.codigo AS plan_codigo, s.condiciones ->> 'mensual_uf' AS mensual_uf,
           coalesce((s.condiciones ->> 'iva_incluido')::boolean, false) AS iva_incluido, count(*) AS empresas
      FROM abasto.plan_asignado pa
      JOIN abasto.plan p ON p.id = pa.plan_id
      JOIN abasto.empresa e ON e.id = pa.empresa_id
      LEFT JOIN abasto.solicitud_plan_pago s ON s.id = pa.solicitud_plan_pago_id
     WHERE pa.hasta IS NULL AND pa.termina_en IS NULL AND e.estado = 'activa' AND pa.forma_cobro = 'transferencia'
       AND pa.precio_acordado_clp IS NULL
       AND p.codigo = ANY(CAST(:planes AS text[]))
     GROUP BY 1, 2, 3
     ORDER BY 1, 2
    """
)
_CANDIDATO_A_COBRO = text(
    """
    SELECT pa.id AS plan_asignado_id, p.codigo, pa.precio_acordado_clp
      FROM abasto.plan_asignado pa
      JOIN abasto.plan p ON p.id = pa.plan_id
      JOIN abasto.empresa e ON e.id = pa.empresa_id
     WHERE pa.empresa_id = app.empresa_actual() AND pa.hasta IS NULL AND e.estado = 'activa'
       -- Canceló: sigue hasta lo que pagó y no se le cobra más (spec 2026-12-16), aunque el término caiga en un mes nuevo.
       AND pa.termina_en IS NULL
       AND pa.forma_cobro = 'transferencia'
       AND p.codigo = ANY(CAST(:planes AS text[]))
       -- La empresa ya tenía un plan de pago al empezar el mes (no es el primer mes, que no se cobra). Se mira el plan que
       -- regía ese instante y no el vigente: si el fundador cambia las condiciones el día 1 antes de que corra el trabajo, el
       -- vigente nace ese día y el mes no se cobraría nunca (revisión 12-12-2026 #33). El precio es el del vigente.
       AND EXISTS (
           SELECT 1 FROM abasto.plan_asignado pini JOIN abasto.plan p2 ON p2.id = pini.plan_id
            WHERE pini.empresa_id = pa.empresa_id AND pini.forma_cobro = 'transferencia'
              AND p2.codigo = ANY(CAST(:planes AS text[]))
              AND pini.desde < (CAST(:periodo AS date)::timestamp AT TIME ZONE 'America/Santiago')
              AND (pini.hasta IS NULL OR pini.hasta > (CAST(:periodo AS date)::timestamp AT TIME ZONE 'America/Santiago'))
           )
       -- …y no lo ha dejado desde entonces: si canceló (al instante o al fin de lo pagado) y volvió a contratar este mes, su
       -- primera transferencia ya lo paga.
       AND NOT EXISTS (
           SELECT 1 FROM abasto.plan_asignado corte JOIN abasto.plan p3 ON p3.id = corte.plan_id
            WHERE corte.empresa_id = pa.empresa_id AND corte.hasta <= pa.desde
              AND corte.hasta > (CAST(:periodo AS date)::timestamp AT TIME ZONE 'America/Santiago')
              AND (corte.hasta = corte.termina_en OR p3.codigo <> ALL(CAST(:planes AS text[]))))
       AND NOT EXISTS (
           SELECT 1 FROM abasto.solicitud_plan_pago s
            WHERE s.empresa_id = pa.empresa_id AND s.estado = 'activo'
              AND (s.periodicidad = 'anual'
                   -- Contratada este mes: su primera transferencia ya lo paga, también si subió de plan sin pasar por Gratis.
                   OR s.activada_en >= (CAST(:periodo AS date)::timestamp AT TIME ZONE 'America/Santiago')
                   OR (s.transferencia_confirmar_antes_de IS NOT NULL AND s.transferencia_confirmada_en IS NULL)))
       AND NOT EXISTS (SELECT 1 FROM abasto.cobro c WHERE c.empresa_id = pa.empresa_id AND c.periodo = :periodo)
    """
)


_CANDADO_DEL_PLAN = text("SELECT pg_advisory_xact_lock(hashtext('abasto.plan_asignado:' || app.empresa_actual()::text))")


async def bloquear_plan_de_la_empresa(sesion: AsyncSession) -> None:
    """Candado de la transacción sobre el plan de la empresa del contexto: cancelar el plan y emitir el cobro del mes se
    serializan (el trabajador no tiene `UPDATE` en `plan_asignado`, así que no puede tomar `FOR SHARE`)."""
    await sesion.execute(_CANDADO_DEL_PLAN)


async def asignado_vigente_para_cancelar(sesion: AsyncSession) -> Row[Any] | None:
    """El plan asignado vigente de la empresa del contexto (código y término), bloqueado para que el cliente lo cancele o se
    arrepienta."""
    await bloquear_plan_de_la_empresa(sesion)
    return (await sesion.execute(_ASIGNADO_PARA_CANCELAR)).first()


_HUBO_FACTURA = text(
    "SELECT EXISTS (SELECT 1 FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = app.empresa_actual() AND (pa.hasta IS NULL OR pa.hasta > :desde) AND pa.forma_cobro = 'factura' "
    "AND pa.precio_acordado_clp IS DISTINCT FROM 0 AND p.codigo = ANY(CAST(:planes AS text[])))"
)


async def hubo_factura_desde(sesion: AsyncSession, desde: datetime) -> bool:
    """Si desde `desde` la empresa del contexto tuvo algún plan de pago cobrado con factura (y con precio)."""
    parametros = {"desde": desde, "planes": list(PLANES_ELEGIBLES)}
    return bool((await sesion.execute(_HUBO_FACTURA, parametros)).scalar_one())


_PROGRAMAR_TERMINO = text(
    "UPDATE abasto.plan_asignado SET termina_en = CAST(:termina_en AS timestamptz), "
    "termino_pedido_en = CASE WHEN CAST(:termina_en AS timestamptz) IS NULL THEN NULL ELSE now() END "
    "WHERE id = :id AND empresa_id = app.empresa_actual() AND hasta IS NULL"
)


async def programar_termino(sesion: AsyncSession, plan_asignado_id: UUID, termina_en: datetime | None) -> None:
    """El plan de pago vigente de la empresa del contexto sigue hasta `termina_en` y después es Gratis; nulo quita el término.

    Con la fila bloqueada por `asignado_vigente_para_cancelar`."""
    await sesion.execute(_PROGRAMAR_TERMINO, {"id": plan_asignado_id, "termina_en": termina_en})


@dataclass(frozen=True)
class CanceladoQueCorre:
    """Un plan de pago que el cliente canceló y que sigue hasta `termina_en` (o seguía, si lo cerró un cambio de plan)."""

    codigo: str
    precio_acordado_clp: Decimal | None
    forma_cobro: str | None
    limites_propios: Mapping[str, Any]
    solicitud_plan_pago_id: UUID | None
    termina_en: datetime
    termino_pedido_en: datetime


_CANCELADO = (
    "SELECT p.codigo, pa.precio_acordado_clp, pa.forma_cobro, pa.limites_propios, pa.solicitud_plan_pago_id, pa.termina_en, "
    "pa.termino_pedido_en FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = :e AND pa.termina_en > now() AND "
)
_CANCELADO_QUE_CORRE = text(_CANCELADO + "pa.hasta IS NULL")
_CANCELADO_QUE_CERRO = text(_CANCELADO + "pa.hasta = :cierre")


async def cancelado_que_corre(sesion: AsyncSession, empresa_id: UUID) -> CanceladoQueCorre | None:
    """El plan vigente de `empresa_id`, si el cliente lo canceló y todavía no llega a su término."""
    fila = (await sesion.execute(_CANCELADO_QUE_CORRE, {"e": empresa_id})).mappings().first()
    return None if fila is None else CanceladoQueCorre(**fila)


async def cancelado_que_cerro(sesion: AsyncSession, empresa_id: UUID, cierre: datetime) -> CanceladoQueCorre | None:
    """El plan cancelado que cerró la activación de otro en el instante `cierre`, si sus días pagados todavía no terminan."""
    fila = (await sesion.execute(_CANCELADO_QUE_CERRO, {"e": empresa_id, "cierre": cierre})).mappings().first()
    return None if fila is None else CanceladoQueCorre(**fila)


async def cobro_vigente(sesion: AsyncSession) -> Row[Any] | None:
    """`codigo`, `forma_cobro` y `termina_en` del plan asignado vigente de la empresa del contexto, sin bloquear (los avisos del
    cobro mensual y la pantalla de cancelar)."""
    return (await sesion.execute(_COBRO_VIGENTE)).first()


async def contratados_en_uf(sesion: AsyncSession, planes: list[str]) -> list[Row[Any]]:
    """Por plan y precio en UF aceptado al contratar, cuántas empresas activas pagan por transferencia sin precio acordado en
    pesos (el panel de cobros del fundador)."""
    return list((await sesion.execute(_CONTRATADOS_EN_UF, {"planes": planes})).all())


async def candidato_a_cobro(sesion: AsyncSession, planes: list[str], periodo: date) -> Row[Any] | None:
    """El plan asignado de la empresa del contexto al que le corresponde el cobro de `periodo`, si le corresponde.

    Toma antes el candado del plan: una cancelación en curso termina primero y esta lectura ya la ve (el INSERT del cobro va en
    la misma transacción, con el candado tomado)."""
    await bloquear_plan_de_la_empresa(sesion)
    return (await sesion.execute(_CANDIDATO_A_COBRO, {"planes": planes, "periodo": periodo})).first()


async def contador_cero(sesion: AsyncSession) -> Uso:
    """El contador de lo que aún no se cuenta (D32): `ia_tope_mensual_usd` hasta que B7 registre el suyo."""
    return 0


def inicio_del_mes(ahora: datetime | None = None) -> datetime:
    """El primer instante del mes en curso en Chile continental (el de los cupos mensuales)."""
    local = (ahora or datetime.now(ZONA_DE_LOS_CUPOS)).astimezone(ZONA_DE_LOS_CUPOS)
    return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def primero_del_mes_siguiente(ahora: datetime | None = None) -> date:
    """El día en que vuelven los cupos mensuales: el 1 del mes siguiente (hora de Chile)."""
    inicio = inicio_del_mes(ahora).date()
    return date(inicio.year + 1, 1, 1) if inicio.month == 12 else date(inicio.year, inicio.month + 1, 1)


_CONTAR_PRODUCTOS = text("SELECT count(*) FROM abasto.producto WHERE empresa_id = app.empresa_actual() AND eliminado_en IS NULL")
_CONTAR_PROVEEDORES = text(
    "SELECT count(*) FROM abasto.proveedor WHERE empresa_id = app.empresa_actual() AND eliminado_en IS NULL"
)
_CONTAR_CARGAS_MES = text(
    "SELECT count(*) FROM abasto.carga_previa c JOIN abasto.empresa e ON e.id = c.empresa_id "
    "WHERE c.empresa_id = app.empresa_actual() AND c.estado = 'confirmada' AND c.tipo IN ('ventas', 'productos') "
    "AND c.actualizado_en >= :desde AND c.actualizado_en >= e.creado_en + make_interval(days => :gracia)"
)
"""Las cargas de ventas o productos confirmadas este mes, sin las de la puesta en marcha (stock y proveedores no cuentan)."""
_CONTAR_MENSAJES_MES = text(
    "SELECT count(*) FROM abasto.mensaje m JOIN abasto.conversacion c ON c.id = m.conversacion_id "
    "WHERE m.empresa_id = app.empresa_actual() AND m.rol = 'usuario' AND c.tipo = 'asesor' AND m.creado_en >= :desde"
)
"""Los mensajes de toda la empresa este mes en conversaciones con el asesor; `onboarding` y `carga` no cuentan."""
_PRIMERA_VENTA = text("SELECT min(fecha) FROM abasto.venta WHERE empresa_id = app.empresa_actual()")
_EN_PUESTA_EN_MARCHA = text(
    "SELECT now() < creado_en + make_interval(days => :gracia) FROM abasto.empresa WHERE id = app.empresa_actual()"
)


async def _contar_sucursales(sesion: AsyncSession) -> Uso:
    return int((await sesion.execute(_CONTAR_SUCURSALES)).scalar_one())


async def _contar_usuarios(sesion: AsyncSession) -> Uso:
    return int((await sesion.execute(_CONTAR_USUARIOS)).scalar_one())


async def _contar_productos(sesion: AsyncSession) -> Uso:
    return int((await sesion.execute(_CONTAR_PRODUCTOS)).scalar_one())


async def _contar_proveedores(sesion: AsyncSession) -> Uso:
    return int((await sesion.execute(_CONTAR_PROVEEDORES)).scalar_one())


async def _contar_cargas_mes(sesion: AsyncSession) -> Uso:
    parametros = {"desde": inicio_del_mes(), "gracia": DIAS_DE_PUESTA_EN_MARCHA}
    return int((await sesion.execute(_CONTAR_CARGAS_MES, parametros)).scalar_one())


async def _contar_mensajes_mes(sesion: AsyncSession) -> Uso:
    """El cupo es de la empresa: `conversacion_usuario` deja ver a cada persona solo sus conversaciones, así que se cuenta
    como `sistema` (salvo soporte, que ya ve todas)."""
    _empresa_id, rol = await _contexto(sesion)
    parametros = {"desde": inicio_del_mes()}
    if rol in (RolContexto.SOPORTE_LECTURA, RolContexto.SOPORTE_ESCRITURA):
        return int((await sesion.execute(_CONTAR_MENSAJES_MES, parametros)).scalar_one())
    async with _viendo_toda_la_empresa(sesion):
        return int((await sesion.execute(_CONTAR_MENSAJES_MES, parametros)).scalar_one())


async def _contar_meses_de_historial(sesion: AsyncSession) -> Uso:
    """Cuántos meses de ventas tiene guardados la empresa (desde el mes de la venta más antigua hasta el actual, ambos)."""
    primera: date | None = (await sesion.execute(_PRIMERA_VENTA)).scalar()
    if primera is None:
        return 0
    hoy = datetime.now(ZONA_DE_LOS_CUPOS).date()
    return max((hoy.year - primera.year) * 12 + hoy.month - primera.month + 1, 0)


async def en_puesta_en_marcha(sesion: AsyncSession) -> bool:
    """`True` en los primeros `DIAS_DE_PUESTA_EN_MARCHA` días corridos desde el alta: las cargas no gastan el cupo del mes."""
    return bool((await sesion.execute(_EN_PUESTA_EN_MARCHA, {"gracia": DIAS_DE_PUESTA_EN_MARCHA})).scalar())


_CONTADORES: dict[ClaveLimite, Contador] = {
    ClaveLimite.LIMITE_SUCURSALES: _contar_sucursales,
    ClaveLimite.LIMITE_USUARIOS: _contar_usuarios,
    ClaveLimite.LIMITE_PRODUCTOS: _contar_productos,
    ClaveLimite.IA_TOPE_MENSUAL_USD: contador_cero,
    ClaveLimite.LIMITE_PROVEEDORES: _contar_proveedores,
    ClaveLimite.LIMITE_CARGAS_MES: _contar_cargas_mes,
    ClaveLimite.LIMITE_MENSAJES_ABASTIN_MES: _contar_mensajes_mes,
    ClaveLimite.HISTORIAL_MESES: _contar_meses_de_historial,
}
CONTADORES: Final[Mapping[ClaveLimite, Contador]] = MappingProxyType(_CONTADORES)
"""Una vista de solo lectura del registro de contadores."""


def registrar_contador(clave: ClaveLimite, contador: Contador, *, reemplazar: bool = False) -> None:
    """Registra el contador de `clave`. `ValueError` si ya tiene uno y no se pidió `reemplazar` (B7 reemplaza el de D32)."""
    if clave in _CONTADORES and not reemplazar:
        raise ValueError(f"El límite {clave.value} ya tiene contador; usa reemplazar=True para cambiarlo")
    _CONTADORES[clave] = contador


async def _exigir_contexto_completo(sesion: AsyncSession) -> None:
    """`UsoNoDisponible` si el contexto no ve toda la empresa: sin empresa, o con rol de Encargado."""
    _empresa_id, rol = await _contexto(sesion)
    if rol == RolContexto.ENCARGADO_SUCURSAL:
        raise UsoNoDisponible("El contexto del Encargado no ve toda la empresa")


async def _uso_de(sesion: AsyncSession, clave: ClaveLimite) -> Uso:
    return await _CONTADORES[clave](sesion)


async def uso(sesion: AsyncSession, clave: ClaveLimite) -> Uso:
    """Cuánto usa la empresa de ese límite, contado en el momento de la consulta.

    Exige un contexto que vea toda la empresa: sin empresa o con rol de Encargado la RLS recortaría la cuenta, y se lanza
    `UsoNoDisponible` (T9-2).
    """
    await _exigir_contexto_completo(sesion)
    return await _uso_de(sesion, clave)


@dataclass(frozen=True)
class Cupo:
    """El estado de un límite suave: cuánto permite (`None` = sin límite), cuánto se usa y el texto si se alcanzó."""

    clave: ClaveLimite
    limite: int | None
    usado: int
    alcanzado: bool
    texto: str | None


_ALCANZA_AL_LLENARSE: Final = frozenset(
    {
        ClaveLimite.LIMITE_SUCURSALES,
        ClaveLimite.LIMITE_USUARIOS,
        ClaveLimite.LIMITE_CARGAS_MES,
        ClaveLimite.LIMITE_MENSAJES_ABASTIN_MES,
    }
)
"""Los cupos que se gastan: al llegar al tope ya no queda para el siguiente. Productos, proveedores e historial se alcanzan
solo al pasarlo (hasta el tope, todo entra)."""


def texto_de_cupo(clave: ClaveLimite, tope: int) -> str:
    """El texto visible de un cupo alcanzado, con el límite y la fecha en que vuelve (día 1 del mes siguiente)."""
    return TEXTO_CUPO[clave].format(limite=numero_es_cl(tope, 0), fecha=primero_del_mes_siguiente().strftime("%d-%m-%Y"))


def _armar_cupo(clave: ClaveLimite, tope: Valor, usado: int, n: int) -> Cupo:
    """`n > 0`: ¿pasan `n` unidades más? `n = 0`: el estado que se muestra (lleno o pasado, según `_ALCANZA_AL_LLENARSE`)."""
    if tope is None:
        return Cupo(clave=clave, limite=None, usado=usado, alcanzado=False, texto=None)
    maximo = int(tope)
    if n > 0:
        alcanzado = usado + n > maximo
    else:
        alcanzado = usado >= maximo if clave in _ALCANZA_AL_LLENARSE else usado > maximo
    return Cupo(clave, maximo, usado, alcanzado, texto_de_cupo(clave, maximo) if alcanzado else None)


_AVISO_DE_CRUCE = text(
    "SELECT EXISTS (SELECT 1 FROM abasto.notificacion WHERE empresa_id = app.empresa_actual() AND evento = :evento "
    "AND agrupacion_clave = :marca)"
)
_CUPOS_AVISADOS = "_abasto_cupos_avisados"


@asynccontextmanager
async def _viendo_toda_la_empresa(sesion: AsyncSession) -> AsyncIterator[None]:
    """Cuenta como `sistema` si el rol no ve toda la empresa (Encargado) o la fila buscada es de otra persona (la bandeja).

    Usa `contexto_de_sistema_temporal`, que vuelve al contexto anterior al salir. Si ya es `sistema` (un trabajo), no cambia nada.
    """
    from abasto_api.bd.adaptador import contexto_de_sistema_temporal  # noqa: PLC0415 -- adaptador importa poco de aquí

    _empresa_id, rol = await _contexto(sesion)
    if rol == RolContexto.SISTEMA:
        yield
        return
    async with contexto_de_sistema_temporal(sesion):
        yield


async def _cruce_ya_avisado(sesion: AsyncSession, marca: str) -> bool:
    async with _viendo_toda_la_empresa(sesion):
        return bool((await sesion.execute(_AVISO_DE_CRUCE, {"evento": EVENTO_LIMITE_ALCANZADO, "marca": marca})).scalar())


async def _uso_suave(sesion: AsyncSession, clave: ClaveLimite) -> int:
    """El uso para un cupo suave: con el Encargado se cuenta como sistema (su RLS recortaría la cuenta)."""
    _empresa_id, rol = await _contexto(sesion)
    if rol != RolContexto.ENCARGADO_SUCURSAL:
        return int(await _uso_de(sesion, clave))
    async with _viendo_toda_la_empresa(sesion):
        return int(await _uso_de(sesion, clave))


async def registrar_cruce(sesion: AsyncSession, clave: ClaveLimite, tope: int, usado: int) -> None:
    """`empresa.limite_alcanzado`, una vez por mes y clave: el aviso se agrupa con `limite:<clave>:<mes>` y, si ese aviso ya
    existe, no se vuelve a emitir (no reaparece como no leído en cada corrida)."""
    marca = f"limite:{clave.value}:{inicio_del_mes():%Y-%m}"
    avisados: set[str] = sesion.info.setdefault(_CUPOS_AVISADOS, set())
    if marca in avisados:
        return
    avisados.add(marca)
    if await _cruce_ya_avisado(sesion, marca):
        return
    await emitir_evento(
        sesion,
        EVENTO_LIMITE_ALCANZADO,
        ContenidoEvento(proceso_id=marca, texto=TEXTO_LIMITE_ALCANZADO.format(recurso=RECURSO[clave][1], uso=usado, limite=tope)),
    )


async def cupo_suave(sesion: AsyncSession, clave: ClaveLimite, n: int = 1) -> Cupo:
    """El estado del límite `clave` si se suman `n` unidades (`n = 0`: el estado actual). Nunca lanza por el límite.

    Si con las `n` unidades se llega al tope o se pasa, deja el aviso `empresa.limite_alcanzado`, una vez por mes y clave. Cuenta
    en la misma transacción que la escritura, sin bloquear fila: dos cargas simultáneas pueden pasar juntas, y es aceptable
    porque el límite es suave (sucursales y usuarios siguen con `verificar_cupo`, que sí bloquea). `UsoNoDisponible` si el
    contexto no ve toda la empresa, salvo el Encargado, cuyo uso se cuenta como sistema.
    """
    if n < 0:
        raise ValueError("n no puede ser negativo")
    tope = await limite(sesion, clave)
    usado = await _uso_suave(sesion, clave)
    cupo = _armar_cupo(clave, tope, usado, n)
    if cupo.limite is not None and (cupo.alcanzado or usado + n >= cupo.limite):
        await registrar_cruce(sesion, clave, cupo.limite, usado + n)
    return cupo


async def cupos_del_plan(sesion: AsyncSession) -> tuple[Cupo, ...]:
    """Los siete topes de `CLAVES_SUAVES` con su uso, sin avisar nada (para `/plan` y el aviso de la web)."""
    efectivo = await plan_efectivo(sesion)
    return tuple([_armar_cupo(clave, efectivo.limites[clave], int(await uso(sesion, clave)), 0) for clave in CLAVES_SUAVES])


async def desde_historial(sesion: AsyncSession) -> date | None:
    """Desde qué día se muestra lo ya cerrado (órdenes, cargas, gráficos); `None` = sin filtro (Premium y Corporativo).

    Con 3 meses, en noviembre se ve desde el 1 de septiembre. Solo recorta la vista: la base guarda todo y el motor y los
    indicadores calculan con la historia completa.
    """
    meses = (await plan_efectivo(sesion)).limites[ClaveLimite.HISTORIAL_MESES]
    if meses is None:
        return None
    inicio = inicio_del_mes().date()
    total = inicio.year * 12 + inicio.month - 1 - max(int(meses) - 1, 0)
    return date(total // 12, total % 12 + 1, 1)


async def resumen_c6(sesion: AsyncSession) -> ResumenC6:
    """Plan, funciones, límites y uso para `GET /api/v1/sesion`; `uso` es `None` para el Encargado (T9-2)."""
    _empresa_id, rol = await _contexto(sesion)
    efectivo = await plan_efectivo(sesion)
    usos: Mapping[ClaveLimite, Uso] | None = None
    cupos: tuple[Cupo, ...] = ()
    if rol != RolContexto.ENCARGADO_SUCURSAL:
        usos = MappingProxyType({clave: await _uso_de(sesion, clave) for clave in ClaveLimite})
        cupos = tuple(_armar_cupo(clave, efectivo.limites[clave], int(usos[clave]), 0) for clave in CLAVES_SUAVES)
    return ResumenC6(
        plan_codigo=efectivo.codigo,
        funciones=efectivo.funciones,
        limites=efectivo.limites,
        uso=usos,
        prueba_vence_en=efectivo.prueba_vence_en,
        prueba_vencida=efectivo.prueba_vencida,
        cupos=cupos,
    )


async def _bloquear_fila_de_cupo(sesion: AsyncSession) -> UUID | None:
    """`SELECT … FOR UPDATE` de la fila vigente de `plan_asignado` de la empresa; sin ella, de la fila de `empresa` (T9-6).

    Devuelve el id de la fila bloqueada. El bloqueo dura hasta el fin de la transacción: la otra solicitud espera, y al seguir ve
    (en `READ COMMITTED`) lo que la primera confirmó.
    """
    fila = (await sesion.execute(_BLOQUEAR_PLAN_ASIGNADO)).first()
    if fila is None:
        fila = (await sesion.execute(_BLOQUEAR_EMPRESA)).first()
    return None if fila is None else UUID(str(fila[0]))


def _mensaje_de_limite(clave: ClaveLimite, tope: int | Decimal, actual: Uso) -> str:
    singular, plural = RECURSO[clave]
    recurso = singular if tope == 1 else plural
    aclaracion = _AVISO_DE_USUARIOS if clave is ClaveLimite.LIMITE_USUARIOS else ""
    return f"Tu plan permite hasta {tope} {recurso} y ya tienes {actual}{aclaracion}."


async def verificar_cupo(sesion: AsyncSession, clave: ClaveLimite, n: int = 1) -> None:
    """409 `LIMITE_PLAN_EXCEDIDO` si sumar `n` unidades pasaría el límite; si lo deja justo en él, avisa a los Administradores.

    Bloquea la fila vigente de `plan_asignado` antes de contar, así que dos solicitudes simultáneas no pasan juntas (07
    RF-API-007.CA3). Va después de los controles de estado y antes de escribir, en la misma transacción. El aviso
    `empresa.limite_alcanzado` sale solo en el cruce (`uso < límite <= uso + n`, T9-5). `ValueError` si `clave` no es un cupo o
    `n < 1`.
    """
    if clave not in CLAVES_DE_CUPO:
        raise ValueError(f"{clave.value} no es un límite de cupo")
    if n < 1:
        raise ValueError("n debe ser al menos 1")
    await _exigir_contexto_completo(sesion)  # falla antes de bloquear si el contexto no ve toda la empresa
    bloqueada = await _bloquear_fila_de_cupo(sesion)
    tope = await limite(sesion, clave)
    if tope is None:  # sin límite (solo podría venir de un plan futuro: sucursales y usuarios son NOT NULL)
        return
    actual = await uso(sesion, clave)
    if actual + n > tope:
        raise ErrorAbasto(
            CodigoError.LIMITE_PLAN_EXCEDIDO,
            mensaje=_mensaje_de_limite(clave, tope, actual),
            detalle={"clave": clave.value, "limite": tope, "uso": actual},
        )
    if actual < tope <= actual + n:
        await emitir_evento(
            sesion,
            EVENTO_LIMITE_ALCANZADO,
            ContenidoEvento(
                proceso_id=str(uuid4()),
                texto=TEXTO_LIMITE_ALCANZADO.format(recurso=RECURSO[clave][1], uso=actual + n, limite=tope),
                entidad=None if bloqueada is None else "plan_asignado",
                entidad_id=bloqueada,
            ),
        )


@dataclass(frozen=True)
class CupoMembresias:
    """El límite de usuarios de la empresa y cuántas membresías activas tiene (sin las invitaciones pendientes)."""

    limite: int
    activas: int


async def contar_membresias_con_bloqueo(sesion: AsyncSession) -> CupoMembresias:
    """El cupo de usuarios para aceptar una invitación, con la fila vigente de `plan_asignado` bloqueada (T12-8).

    Aceptar convierte en membresía una invitación que ya contaba, así que `verificar_cupo` (que suma `n` al uso, con las
    pendientes) daría un rechazo falso: aquí se cuentan solo las membresías `activa`. Bloquea igual que `verificar_cupo`, así que
    dos aceptaciones a la vez no pasan juntas. `UsoNoDisponible` en los mismos casos: sin empresa o con el rol de Encargado.
    """
    await _exigir_contexto_completo(sesion)
    await _bloquear_fila_de_cupo(sesion)
    tope = await limite(sesion, ClaveLimite.LIMITE_USUARIOS)
    activas = int((await sesion.execute(_CONTAR_MEMBRESIAS_ACTIVAS)).scalar_one())
    if tope is None:
        raise RuntimeError("limite_usuarios no puede ser nulo")
    return CupoMembresias(limite=int(tope), activas=activas)


def _json_de_limites(limites: Mapping[str, Valor] | None) -> str:
    return json.dumps(dict(limites or {}), default=float)


async def asignar_plan(
    sesion: AsyncSession,
    empresa_id: UUID,
    codigo: str,
    motivo: str,
    *,
    limites_propios: Mapping[str, Valor] | None = None,
    activado_por: UUID | None = None,
    precio_acordado_clp: Decimal | None = None,
    forma_cobro: str | None = None,
    solicitud_plan_pago_id: UUID | None = None,
    vence_en: datetime | None = None,
    termina_en: datetime | None = None,
    termino_pedido_en: datetime | None = None,
) -> UUID:
    """Cierra el `plan_asignado` vigente de `empresa_id` (`hasta = now()`) y crea el nuevo con la versión vigente de `codigo`.

    Todo en la transacción de `sesion`. Es la única escritura de `plan_asignado` de `abasto_api`: la Tarea 10 la llama al crear la
    empresa y B2 al cambiar de plan. `ValueError` si el vigente se creó en esta misma transacción (el CHECK `hasta > desde` lo
    rechaza), cosa que nadie debe provocar.
    """
    version = await _version_vigente(sesion, codigo)
    try:
        await sesion.execute(_CERRAR_PLAN_ASIGNADO, {"empresa_id": empresa_id})
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == _SQLSTATE_CHECK:
            raise ValueError("El plan asignado se creó en esta misma transacción") from error
        raise
    parametros: dict[str, Any] = {
        "empresa_id": empresa_id,
        "plan_id": version["id"],
        "limites": _json_de_limites(limites_propios),
        "precio": precio_acordado_clp,
        "forma_cobro": forma_cobro,
        "activado_por": activado_por,
        "solicitud": solicitud_plan_pago_id,
        "motivo": motivo,
        "vence_en": vence_en,
        "termina_en": termina_en,
        "termino_pedido_en": termino_pedido_en,
    }
    return UUID(str((await sesion.execute(_CREAR_PLAN_ASIGNADO, parametros)).scalar_one()))


# --- B2: panel del fundador (01 RF-ADM-003.CA2, RF-ADM-011, RF-ADM-012). Leen y cambian el plan de una empresa desde el
# contexto de plataforma; siguen aquí porque este es el único módulo que nombra el plan.

_ASIGNADO_DE = text(
    f"SELECT {_CODIGO_VIGENTE} FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "  # noqa: S608 -- constantes
    "WHERE pa.empresa_id = :empresa_id AND pa.hasta IS NULL"
)
_HISTORIAL = text(
    """
    SELECT pa.id, p.codigo AS plan_codigo, p.nombre AS plan_nombre, pa.desde, pa.hasta, pa.vence_en, pa.termina_en,
           pa.precio_acordado_clp,
           pa.forma_cobro,
           pa.limites_propios, pa.activado_por, pa.motivo
      FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id
     WHERE pa.empresa_id = :empresa_id
     ORDER BY pa.desde DESC
    """
)


def es_plan_sin_pago(codigo: str | None) -> bool:
    """`True` si la empresa aún no tiene plan de pago: Gratis (el de antes del 17-11-2026), la prueba, o sin plan asignado."""
    return codigo is None or codigo in (PLAN_POR_DEFECTO, PLAN_PRUEBA)


def es_plan_elegible(codigo: str) -> bool:
    """`True` si el código es uno de los dos planes de pago que la empresa puede elegir."""
    return codigo in PLANES_ELEGIBLES


def es_plan_pago(codigo: str | None) -> bool:
    """`True` si el código es el del plan al que lleva la integración (Pago)."""
    return codigo == PLAN_DE_INTEGRACION


async def plan_asignado_de(sesion: AsyncSession, empresa_id: UUID) -> str | None:
    """El código del plan asignado vigente de `empresa_id`, leído desde el contexto de plataforma."""
    return (await sesion.execute(_ASIGNADO_DE, {"empresa_id": empresa_id})).scalar()


async def historial_de_planes(sesion: AsyncSession, empresa_id: UUID) -> list[RowMapping]:
    """Los planes asignados de `empresa_id`, del más nuevo al más viejo (01 RF-ADM-003.CA2)."""
    return list((await sesion.execute(_HISTORIAL, {"empresa_id": empresa_id})).mappings().all())


async def activar_plan_pago(
    sesion: AsyncSession,
    empresa_id: UUID,
    *,
    activado_por: UUID,
    solicitud_plan_pago_id: UUID,
    precio_acordado_clp: Decimal | None,
    forma_cobro: str,
    limites_propios: Mapping[str, Valor] | None,
    motivo: str,
    codigo: str = PLAN_DE_INTEGRACION,
) -> UUID:
    """Cierra el plan vigente y asigna el plan de pago elegido (01 RF-ADM-012.CA2), en la transacción de `sesion`."""
    if not es_plan_elegible(codigo):
        raise ValueError(f"{codigo} no es un plan de pago")
    return await asignar_plan(
        sesion,
        empresa_id,
        codigo,
        motivo,
        limites_propios=limites_propios,
        activado_por=activado_por,
        precio_acordado_clp=precio_acordado_clp,
        forma_cobro=forma_cobro,
        solicitud_plan_pago_id=solicitud_plan_pago_id,
    )


_PRUEBA_VIGENTE_DE = text(
    "SELECT pa.vence_en FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = :empresa_id AND pa.hasta IS NULL AND p.codigo = :codigo"
)


async def extender_prueba(
    sesion: AsyncSession, empresa_id: UUID, dias: int, *, activado_por: UUID, motivo: str
) -> tuple[UUID, datetime]:
    """El fundador alarga la prueba de `empresa_id` en `dias` días, contados desde su término o desde hoy si ya venció.

    Cierra la fila vigente y abre otra con el nuevo término, así queda la historia. 409 `TRANSICION_NO_PERMITIDA` si la empresa
    no está en prueba; 422 `DURACION_FUERA_DE_RANGO` si `dias` pasa de `prueba_extension_max_dias`. Desde el contexto de
    plataforma. Devuelve la fila nueva y el nuevo término.
    """
    maximo = (await sesion.execute(_DIAS_DE_PRUEBA, {"clave": CLAVE_EXTENSION_MAXIMA})).scalar()
    if maximo is None:
        raise RuntimeError(f"Falta la clave {CLAVE_EXTENSION_MAXIMA} en configuracion_plataforma")
    if not 1 <= dias <= maximo:
        raise ErrorAbasto(
            CodigoError.DURACION_FUERA_DE_RANGO,
            mensaje=f"La prueba se extiende entre 1 y {maximo} días de una vez.",
            detalle={"maximo": maximo},
        )
    actual = (await sesion.execute(_PRUEBA_VIGENTE_DE, {"empresa_id": empresa_id, "codigo": PLAN_PRUEBA})).first()
    if actual is None:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta empresa ya no está en prueba.")
    desde: datetime = max(actual[0], datetime.now(actual[0].tzinfo)) if actual[0] is not None else datetime.now().astimezone()
    vence_en = desde + timedelta(days=dias)
    nuevo = await asignar_plan(
        sesion, empresa_id, PLAN_PRUEBA, motivo, activado_por=activado_por, precio_acordado_clp=Decimal(0), vence_en=vence_en
    )
    return nuevo, vence_en


_EN_PLAN = text(
    "SELECT pa.empresa_id FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "JOIN abasto.empresa e ON e.id = pa.empresa_id "
    f"WHERE pa.hasta IS NULL AND {_CODIGO_VIGENTE} = :codigo AND e.estado <> 'eliminada' ORDER BY e.creado_en, e.id"  # noqa: S608
)


_PROPIOS_PARA_CAMBIAR = text(
    f"SELECT {_PROPIOS_VIGENTES} FROM abasto.plan_asignado pa WHERE pa.empresa_id = :e AND pa.hasta IS NULL FOR UPDATE"  # noqa: S608
)


async def limites_propios_para_cambiar(sesion: AsyncSession, empresa_id: UUID) -> dict[str, Any]:
    """Los `limites_propios` del plan asignado vigente de `empresa_id` (bloqueado), desde el contexto de plataforma."""
    return dict((await sesion.execute(_PROPIOS_PARA_CAMBIAR, {"e": empresa_id})).scalar() or {})


async def limites_del_plan(sesion: AsyncSession, codigo: str) -> Mapping[ClaveLimite, Valor]:
    """Los límites de la versión vigente del plan `codigo` (sin los límites propios de ninguna empresa)."""
    version = await _version_vigente(sesion, codigo)
    return MappingProxyType({clave: _como_valor(clave, version[clave.value]) for clave in ClaveLimite})


async def empresas_en_plan(sesion: AsyncSession, codigo: str) -> tuple[UUID, ...]:
    """Las empresas no eliminadas cuyo plan vigente es `codigo` (desde el contexto de plataforma)."""
    return tuple(UUID(str(f.empresa_id)) for f in (await sesion.execute(_EN_PLAN, {"codigo": codigo})).all())


_CATALOGO = text(
    "SELECT v.codigo, v.nombre, v.limite_sucursales, v.limite_usuarios, v.limite_productos, v.red_multisucursal, "
    "v.canales_mensajeria, v.conectores "
    "FROM unnest(CAST(:codigos AS text[])) WITH ORDINALITY AS c (codigo, orden) "
    "CROSS JOIN LATERAL app.plan_vigente(c.codigo) v ORDER BY c.orden"
)


async def planes_elegibles(sesion: AsyncSession) -> list[dict[str, Any]]:
    """Los planes de pago que se ofrecen, con su versión vigente (nombre y límites salen de la base, no del código)."""
    return [dict(f) for f in (await sesion.execute(_CATALOGO, {"codigos": list(PLANES_OFRECIDOS)})).mappings()]


# --- tope mensual de gasto de IA por plan, configurable desde /plataforma (decisión del fundador del 18-11-2026)

PLANES_CON_TOPE_IA: Final = ("prueba", "gratis", "una_sucursal", "pago", "corporativo")
TOPE_IA_MAXIMO_USD: Final = Decimal(10000)
_COLUMNAS_PLAN: Final = (
    "codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, red_multisucursal, abastin_permanente, conectores, "
    "canales_mensajeria, cobro_en_linea, onboarding_conversacional, portal_b2b, precio_mensual_clp, limite_proveedores, "
    "limite_cargas_mes, limite_mensajes_abastin_mes, historial_meses, envio_pedidos_proveedor, avisos_externos"
)
_TOPES = text(
    "SELECT c.codigo, v.nombre, v.ia_tope_mensual_usd, "
    "(SELECT count(*) FROM abasto.plan p WHERE p.codigo = c.codigo) AS revision "
    "FROM unnest(CAST(:codigos AS text[])) WITH ORDINALITY AS c (codigo, orden) "
    "CROSS JOIN LATERAL app.plan_vigente(c.codigo) v WHERE v.id IS NOT NULL ORDER BY c.orden"
)
_NUEVA_VERSION_TOPE = text(
    f"INSERT INTO abasto.plan ({_COLUMNAS_PLAN}, ia_tope_mensual_usd, vigente_desde, motivo) "
    f"SELECT {_COLUMNAS_PLAN}, :tope, now(), :motivo FROM app.plan_vigente(:codigo)"
)


async def topes_ia(sesion: AsyncSession) -> list[dict[str, Any]]:
    """El tope mensual de IA (USD) de la versión vigente de cada plan, desde el contexto de plataforma.

    `revision` (la del `If-Match`) es cuántas versiones tiene el plan: la tabla solo crece, así que sube con cada cambio.
    """
    return [
        {
            "codigo": f.codigo,
            "nombre": f.nombre,
            "ia_tope_mensual_usd": float(f.ia_tope_mensual_usd),
            "revision": int(f.revision),
        }
        for f in await sesion.execute(_TOPES, {"codigos": list(PLANES_CON_TOPE_IA)})
    ]


async def cambiar_tope_ia(
    sesion: AsyncSession, codigo: str, tope: Decimal, motivo: str, revision_vista: int | None = None
) -> list[dict[str, Any]]:
    """Una versión nueva del plan con el tope cambiado (la tabla es de solo inserción) y la auditoría con el antes y el después.

    Rige en la consulta siguiente de cada empresa del plan; los `limites_propios` de una empresa siguen encima.
    """
    from abasto_api.auditoria.acciones import Accion as AccionAuditada  # noqa: PLC0415
    from abasto_api.auditoria.registro import registrar_auditoria  # noqa: PLC0415

    if codigo not in PLANES_CON_TOPE_IA:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Ese plan no existe.")
    if not Decimal(0) <= tope <= TOPE_IA_MAXIMO_USD:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"El tope va de 0 a {TOPE_IA_MAXIMO_USD} USD al mes.")
    vigentes = {t["codigo"]: t for t in await topes_ia(sesion)}
    if revision_vista is not None and codigo in vigentes:
        from abasto_api.revision_fila import comprobar_revision  # noqa: PLC0415

        comprobar_revision(vigentes[codigo]["revision"], revision_vista)
    antes = {c: t["ia_tope_mensual_usd"] for c, t in vigentes.items()}
    nuevo = float(tope.quantize(Decimal("0.01")))
    if antes.get(codigo) != nuevo:
        await sesion.execute(_NUEVA_VERSION_TOPE, {"codigo": codigo, "tope": tope.quantize(Decimal("0.01")), "motivo": motivo})
        await registrar_auditoria(
            sesion,
            AccionAuditada.PLAN_TOPE_IA_CAMBIADO,
            "plan",
            None,
            {"codigo": codigo, "ia_tope_mensual_usd": antes.get(codigo)},
            {"codigo": codigo, "ia_tope_mensual_usd": nuevo},
            {"codigo": codigo, "motivo": motivo},
            sin_empresa=True,
        )
    return await topes_ia(sesion)
