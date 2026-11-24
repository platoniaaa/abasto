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
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Final
from uuid import UUID, uuid4

from sqlalchemy import RowMapping, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.avisos.emision import ContenidoEvento, emitir_evento
from abasto_api.bd.adaptador import RolContexto
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.registros import empresa_actual, obtener_registrador

_REGISTRO = obtener_registrador("api")

Valor = int | Decimal
Contador = Callable[[AsyncSession], Awaitable[Valor]]


class ClaveFuncion(StrEnum):
    """Las funciones que enciende o apaga el plan (00 §7)."""

    RED_MULTISUCURSAL = "red_multisucursal"
    ABASTIN_PERMANENTE = "abastin_permanente"
    ONBOARDING_CONVERSACIONAL = "onboarding_conversacional"
    CONECTORES = "conectores"
    CANALES_MENSAJERIA = "canales_mensajeria"
    COBRO_EN_LINEA = "cobro_en_linea"
    PORTAL_B2B = "portal_b2b"


class ClaveLimite(StrEnum):
    """Los límites que fija el plan (00 §7)."""

    LIMITE_SUCURSALES = "limite_sucursales"
    LIMITE_USUARIOS = "limite_usuarios"
    LIMITE_PRODUCTOS = "limite_productos"
    IA_TOPE_MENSUAL_USD = "ia_tope_mensual_usd"


CLAVES_DE_CUPO: Final[frozenset[ClaveLimite]] = frozenset(
    {ClaveLimite.LIMITE_SUCURSALES, ClaveLimite.LIMITE_USUARIOS, ClaveLimite.LIMITE_PRODUCTOS}
)
"""Los límites que suman unidades. El tope mensual de IA es de B7 (`TOPE_IA_ALCANZADO`) y no pasa por `verificar_cupo`."""

TEXTO_LIMITE_ALCANZADO: Final = "Tu empresa llegó al límite de {recurso} de su plan: {uso} de {limite}."
RECURSO: Final[Mapping[ClaveLimite, tuple[str, str]]] = MappingProxyType(
    {
        ClaveLimite.LIMITE_SUCURSALES: ("sucursal activa", "sucursales activas"),
        ClaveLimite.LIMITE_USUARIOS: ("usuario", "usuarios"),
        ClaveLimite.LIMITE_PRODUCTOS: ("producto", "productos"),
    }
)
"""Cómo se llama lo que se cuenta, en singular y en plural."""

EVENTO_LIMITE_ALCANZADO: Final = "empresa.limite_alcanzado"
PLAN_POR_DEFECTO: Final = "gratis"
FILA_PLAN_ASIGNADO: Final = "plan_asignado"
"""La tabla que el alta de una empresa llena con el plan (`empresas/crear.py` la nombra sin leer el plan)."""
PLAN_DE_INTEGRACION: Final = "pago"
PLAN_DE_ALTA: Final = "prueba"
"""Decisión del fundador del 17-11-2026 (00 §7.2): toda empresa nueva parte en la prueba, con todo y fecha de término."""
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


@dataclass(frozen=True)
class ResumenC6:
    """Lo que `GET /api/v1/sesion` muestra del plan; `uso` es `None` si el rol no ve toda la empresa (T9-2)."""

    plan_codigo: str
    funciones: Mapping[ClaveFuncion, bool]
    limites: Mapping[ClaveLimite, Valor]
    uso: Mapping[ClaveLimite, Valor] | None
    prueba_vence_en: datetime | None = None
    prueba_vencida: bool = False


_CONTEXTO = text("SELECT app.empresa_actual(), app.rol_actual()")
_ASIGNADO = text(
    "SELECT pa.id, pa.limites_propios, p.codigo, pa.vence_en FROM abasto.plan_asignado pa "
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
_CERRAR_PLAN_ASIGNADO = text("UPDATE abasto.plan_asignado SET hasta = now() WHERE empresa_id = :empresa_id AND hasta IS NULL")
_CREAR_PLAN_ASIGNADO = text(
    "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde, vence_en, limites_propios, precio_acordado_clp, forma_cobro, "
    "activado_por, solicitud_plan_pago_id, motivo) "
    "VALUES (:empresa_id, :plan_id, now(), :vence_en, CAST(:limites AS jsonb), :precio, :forma_cobro, :activado_por, :solicitud, "
    ":motivo) "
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
    """Un valor de límite como `int` (sucursales, usuarios, productos) o `Decimal` (tope de IA)."""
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
    else:
        plan_asignado_id = UUID(str(asignado[0]))
        propios = dict(asignado[1] or {})
        codigo_asignado = str(asignado[2])
        vence_en = asignado[3]
    integrando = (await sesion.execute(_INTEGRANDO)).scalar()
    por_integracion = integrando is not None and codigo_asignado != integrando
    codigo = str(integrando) if por_integracion else (codigo_asignado or PLAN_POR_DEFECTO)
    # La prueba vencida deja la empresa en solo lectura hasta que elija plan; una solicitud en integración ya le da el plan.
    prueba_vence_en = vence_en if codigo_asignado == PLAN_DE_ALTA else None
    vencida = prueba_vence_en is not None and not por_integracion and prueba_vence_en <= datetime.now(prueba_vence_en.tzinfo)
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
    )


async def prueba_vencida(sesion: AsyncSession) -> bool:
    """`True` si la empresa del contexto terminó su prueba sin plan de pago: queda en solo lectura (00 §7.2, 17-11-2026)."""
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
    "SELECT pa.id, p.codigo, pa.precio_acordado_clp, pa.forma_cobro, pa.limites_propios "
    "FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = :e AND pa.hasta IS NULL FOR UPDATE OF pa"
)


async def asignado_vigente_para_cambiar(sesion: AsyncSession, empresa_id: UUID) -> RowMapping | None:
    """El plan asignado vigente de la empresa (código, precio, cobro y límites propios), bloqueado para que el panel lo cambie."""
    return (await sesion.execute(_ASIGNADO_PARA_CAMBIAR, {"e": empresa_id})).mappings().first()


_PRECIO_VIGENTE = text(
    "SELECT p.codigo, pa.precio_acordado_clp FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = app.empresa_actual() AND pa.hasta IS NULL"
)


async def precio_acordado_vigente(sesion: AsyncSession) -> tuple[str, Decimal | None] | None:
    """`(código, precio mensual en pesos)` del plan de pago vigente de la empresa del contexto; `None` si no tiene uno de pago."""
    fila = (await sesion.execute(_PRECIO_VIGENTE)).first()
    return None if fila is None or not es_plan_elegible(fila.codigo) else (str(fila.codigo), fila.precio_acordado_clp)


async def contador_cero(sesion: AsyncSession) -> Valor:
    """El contador de lo que aún no existe (D32): `limite_productos` e `ia_tope_mensual_usd` hasta que B3 y B7 registren el
    suyo."""
    return 0


async def _contar_sucursales(sesion: AsyncSession) -> Valor:
    return int((await sesion.execute(_CONTAR_SUCURSALES)).scalar_one())


async def _contar_usuarios(sesion: AsyncSession) -> Valor:
    return int((await sesion.execute(_CONTAR_USUARIOS)).scalar_one())


_CONTADORES: dict[ClaveLimite, Contador] = {
    ClaveLimite.LIMITE_SUCURSALES: _contar_sucursales,
    ClaveLimite.LIMITE_USUARIOS: _contar_usuarios,
    ClaveLimite.LIMITE_PRODUCTOS: contador_cero,
    ClaveLimite.IA_TOPE_MENSUAL_USD: contador_cero,
}
CONTADORES: Final[Mapping[ClaveLimite, Contador]] = MappingProxyType(_CONTADORES)
"""Una vista de solo lectura del registro de contadores."""


def registrar_contador(clave: ClaveLimite, contador: Contador, *, reemplazar: bool = False) -> None:
    """Registra el contador de `clave`. `ValueError` si ya tiene uno y no se pidió `reemplazar` (B3 y B7 reemplazan el de D32)."""
    if clave in _CONTADORES and not reemplazar:
        raise ValueError(f"El límite {clave.value} ya tiene contador; usa reemplazar=True para cambiarlo")
    _CONTADORES[clave] = contador


async def _exigir_contexto_completo(sesion: AsyncSession) -> None:
    """`UsoNoDisponible` si el contexto no ve toda la empresa: sin empresa, o con rol de Encargado."""
    _empresa_id, rol = await _contexto(sesion)
    if rol == RolContexto.ENCARGADO_SUCURSAL:
        raise UsoNoDisponible("El contexto del Encargado no ve toda la empresa")


async def _uso_de(sesion: AsyncSession, clave: ClaveLimite) -> Valor:
    return await _CONTADORES[clave](sesion)


async def uso(sesion: AsyncSession, clave: ClaveLimite) -> Valor:
    """Cuánto usa la empresa de ese límite, contado en el momento de la consulta.

    Exige un contexto que vea toda la empresa: sin empresa o con rol de Encargado la RLS recortaría la cuenta, y se lanza
    `UsoNoDisponible` (T9-2).
    """
    await _exigir_contexto_completo(sesion)
    return await _uso_de(sesion, clave)


async def resumen_c6(sesion: AsyncSession) -> ResumenC6:
    """Plan, funciones, límites y uso para `GET /api/v1/sesion`; `uso` es `None` para el Encargado (T9-2)."""
    _empresa_id, rol = await _contexto(sesion)
    efectivo = await plan_efectivo(sesion)
    usos: Mapping[ClaveLimite, Valor] | None = None
    if rol != RolContexto.ENCARGADO_SUCURSAL:
        usos = MappingProxyType({clave: await _uso_de(sesion, clave) for clave in ClaveLimite})
    return ResumenC6(
        plan_codigo=efectivo.codigo,
        funciones=efectivo.funciones,
        limites=efectivo.limites,
        uso=usos,
        prueba_vence_en=efectivo.prueba_vence_en,
        prueba_vencida=efectivo.prueba_vencida,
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


def _mensaje_de_limite(clave: ClaveLimite, tope: Valor, actual: Valor) -> str:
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
    }
    return UUID(str((await sesion.execute(_CREAR_PLAN_ASIGNADO, parametros)).scalar_one()))


# --- B2: panel del fundador (01 RF-ADM-003.CA2, RF-ADM-011, RF-ADM-012). Leen y cambian el plan de una empresa desde el
# contexto de plataforma; siguen aquí porque este es el único módulo que nombra el plan.

_ASIGNADO_DE = text(
    "SELECT p.codigo FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "WHERE pa.empresa_id = :empresa_id AND pa.hasta IS NULL"
)
_HISTORIAL = text(
    """
    SELECT pa.id, p.codigo AS plan_codigo, p.nombre AS plan_nombre, pa.desde, pa.hasta, pa.vence_en, pa.precio_acordado_clp,
           pa.forma_cobro,
           pa.limites_propios, pa.activado_por, pa.motivo
      FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id
     WHERE pa.empresa_id = :empresa_id
     ORDER BY pa.desde DESC
    """
)


def es_plan_sin_pago(codigo: str | None) -> bool:
    """`True` si la empresa aún no tiene plan de pago: Gratis (el de antes del 17-11-2026), la prueba, o sin plan asignado."""
    return codigo is None or codigo in (PLAN_POR_DEFECTO, PLAN_DE_ALTA)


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
    actual = (await sesion.execute(_PRUEBA_VIGENTE_DE, {"empresa_id": empresa_id, "codigo": PLAN_DE_ALTA})).first()
    if actual is None:
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esta empresa ya no está en prueba.")
    desde: datetime = max(actual[0], datetime.now(actual[0].tzinfo)) if actual[0] is not None else datetime.now().astimezone()
    vence_en = desde + timedelta(days=dias)
    nuevo = await asignar_plan(
        sesion, empresa_id, PLAN_DE_ALTA, motivo, activado_por=activado_por, precio_acordado_clp=Decimal(0), vence_en=vence_en
    )
    return nuevo, vence_en


_EN_PLAN = text(
    "SELECT pa.empresa_id FROM abasto.plan_asignado pa JOIN abasto.plan p ON p.id = pa.plan_id "
    "JOIN abasto.empresa e ON e.id = pa.empresa_id "
    "WHERE pa.hasta IS NULL AND p.codigo = :codigo AND e.estado <> 'eliminada' ORDER BY e.creado_en, e.id"
)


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
    "canales_mensajeria, cobro_en_linea, onboarding_conversacional, portal_b2b, precio_mensual_clp"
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
