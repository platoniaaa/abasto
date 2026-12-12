"""El contexto C7 de cada solicitud: sesión, tasa, términos, empresa activa y estado (06 RF-ARQ-005, RF-SEG-003; 07 RF-API-002).

Ningún valor de C7 sale del cuerpo, la ruta ni los parámetros: la persona sale de `app.sesion_vigente(sid)`, la empresa del `emp`
del token firmado y el rol, de la membresía que la base devuelve. El contexto se resuelve con dos transacciones de solo lectura,
sin datos de negocio, antes de la transacción de la ruta:

1. "sesión", con `rol = 'usuario'` y sin empresa ni persona: solo llama a `app.sesion_vigente`.
2. "membresía", con la persona ya resuelta y, si hay `emp`, con `empresa_id = emp`, `rol = 'encargado_sucursal'` y
   `sucursal_ids = ()` (el contexto de menos privilegio): lee la fila propia de `usuario`, la `membresia`, la `empresa` y
   `terminos_version_vigente`.

Un Encargado con membresía activa necesita una tercera lectura: la RLS de `membresia_sucursal` solo deja ver las sucursales
permitidas por el contexto y el de la membresía no trae ninguna. La segunda transacción lee además las sucursales activas de la
empresa (`sucursal` solo se filtra por empresa) y la tercera se abre con el mismo rol `encargado_sucursal`, cuya lista son esas
sucursales: ve únicamente las `membresia_sucursal` de sucursales activas, sin usar nunca el rol `sistema` (07 RF-BD-004).

Cada dependencia deja el resultado en `solicitud.state.contexto_solicitud`. Todas las fallas se emiten antes de abrir la
transacción de negocio de la ruta.
"""

import logging
from collections.abc import Awaitable, Callable, Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal
from uuid import UUID

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from abasto_api.autenticacion.token import ClaimsToken, token_de_la_solicitud
from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.planes import prueba_vencida
from abasto_api.plataforma import soporte
from abasto_api.registros import empresa_actual, usuario_actual
from abasto_api.solicitud import solicitud_o_nueva

EstadoEmpresa = Literal["activa", "suspendida", "por_eliminar", "eliminada"]
ROL_RESOLUCION_MEMBRESIA: Final = "encargado_sucursal"
"""El rol con que se abre la transacción de membresía: el de menos privilegio del catálogo (07 RF-BD-004.CA5)."""

RUTAS_PUBLICAS: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", "/api/v1/salud"),
        ("GET", "/api/v1/salud/lista"),
        ("GET", "/api/v1/salud/trabajador"),
        ("GET", "/api/v1/openapi.json"),
        ("GET", "/api/v1/docs"),
        ("GET", "/api/v1/docs/oauth2-redirect"),
        # Precios de los planes y enlace de agenda para la página pública: solo lectura, sin datos de empresas.
        # TODO(definitiva): agregarla a la lista de rutas públicas de 07 RF-API-002.CA1.
        ("GET", "/api/v1/precios"),
    }
)
"""Las rutas que no piden token (07 RF-API-002.CA1). Las "Público (token)" de 07 §3.12 se agregan con
`registrar_ruta_publica_con_token` desde la tarea que las crea."""

_PUBLICAS_CON_TOKEN: set[tuple[str, str]] = set()

RUTAS_CON_TERMINOS_PENDIENTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", "/api/v1/sesion"),
        ("POST", "/api/v1/usuarios/yo/aceptar_terminos"),
        ("POST", "/api/v1/usuarios/yo/eliminar"),
        ("GET", "/api/v1/empresa/eliminacion"),
        ("POST", "/api/v1/empresa/cancelar_eliminacion"),
        ("POST", "/api/v1/empresa/exportar"),
    }
)
"""Las únicas rutas que responden aunque los términos estén pendientes (07 RF-API-002.CA5): quien no acepta una versión nueva
puede irse, llevarse los datos de su empresa y cancelar un borrado antes de que venza el plazo."""

_REGISTRO = logging.getLogger("abasto_api.autenticacion.contexto")
_AccionPlataforma: Final = "plataforma.panel"


def registrar_ruta_publica_con_token(metodo: str, ruta: str) -> None:
    """Anota una ruta "Público (token)" (07 §3.12): no exige sesión, y se vigila que lo haga por su propio token."""
    _PUBLICAS_CON_TOKEN.add((metodo, ruta))


def rutas_publicas_con_token() -> frozenset[tuple[str, str]]:
    """Las rutas anotadas con `registrar_ruta_publica_con_token`."""
    return frozenset(_PUBLICAS_CON_TOKEN)


@dataclass(frozen=True)
class ContextoSolicitud:
    """Lo que la API sabe de quien llama, ya verificado: el C7 y los datos que usan los controles siguientes."""

    contexto: ContextoC7
    usuario_id: UUID
    auth_user_id: str
    sid: str
    es_super_admin: bool
    terminos_pendientes: bool
    terminos_version_vigente: str
    reauth_en: datetime | None
    ultimo_acceso_en: datetime | None
    membresia_id: UUID | None
    empresa_estado: EstadoEmpresa | None
    eliminacion_programada_en: datetime | None
    emp: UUID | None = None
    """La empresa activa del token (`emp`), también si la membresía no está activa."""
    sa: bool = False
    """La marca de super-admin del token (`sa`)."""
    mfa: bool = False
    """B10: el token trae `mfa` y la sesión tiene el segundo factor verificado en la base (06 RF-SEG-011.CA9)."""
    mfa_en: datetime | None = None
    """El instante del último código verificado en la sesión (de la base): la reautenticación con código."""
    segundo_factor_activo: bool = False
    """La persona tiene la segunda clave encendida (`twoFactorEnabled`, de la base): confirma con el código (revisión A7)."""


@dataclass(frozen=True)
class _Lectura:
    """Lo que devuelve la transacción de membresía."""

    es_super_admin: bool
    terminos_version: str | None
    ultimo_acceso_en: datetime | None
    terminos_vigente: str
    membresia_id: UUID | None
    rol: str | None
    membresia_estado: str | None
    empresa_estado: EstadoEmpresa | None
    eliminacion_programada_en: datetime | None
    sucursales_activas: tuple[UUID, ...] = ()
    """Las sucursales activas de la empresa; solo se leen si la membresía activa es de un Encargado."""


_SESION_VIGENTE = text(
    "SELECT auth_user_id, organizacion_activa_id, usuario_id, segundo_factor_verificado_en, segundo_factor_activo "
    "FROM app.sesion_vigente(CAST(:sid AS text))"
)
_LECTURA = text(
    """
    SELECT u.es_super_admin, u.terminos_version, u.ultimo_acceso_en,
           coalesce(app.configuracion_vigente('terminos_version_vigente') #>> '{}', '') AS terminos_vigente,
           m.id AS membresia_id, m.rol, m.estado AS membresia_estado,
           e.estado AS empresa_estado, e.eliminacion_programada_en
      FROM abasto.usuario u
      LEFT JOIN abasto.membresia m ON m.usuario_id = u.id AND m.empresa_id = CAST(:empresa_id AS uuid)
      LEFT JOIN abasto.empresa e ON e.id = m.empresa_id
     WHERE u.id = CAST(:usuario_id AS uuid)
    """
)
_SUCURSALES_ACTIVAS = text(
    "SELECT id FROM abasto.sucursal WHERE empresa_id = CAST(:empresa_id AS uuid) AND activa AND eliminado_en IS NULL ORDER BY id"
)
_SUCURSALES = text(
    """
    SELECT ms.sucursal_id
      FROM abasto.membresia_sucursal ms
      JOIN abasto.sucursal s ON s.empresa_id = ms.empresa_id AND s.id = ms.sucursal_id
     WHERE ms.membresia_id = CAST(:membresia_id AS uuid) AND s.activa AND s.eliminado_en IS NULL
     ORDER BY ms.sucursal_id
    """
)


def _contexto_c7(
    *,
    empresa_id: UUID | None,
    usuario_id: UUID | None,
    rol: RolContexto,
    sucursal_ids: Literal["todas"] | tuple[UUID, ...],
    es_plataforma: bool = False,
    actor_tipo: ActorTipo = ActorTipo.USUARIO,
) -> ContextoC7:
    return ContextoC7(
        empresa_id=empresa_id,
        usuario_id=usuario_id,
        rol=rol,
        sucursal_ids=sucursal_ids,
        acceso_soporte_id=None,
        es_plataforma=es_plataforma,
        actor_tipo=actor_tipo,
        solicitud_id=solicitud_o_nueva(),
    )


async def _consultar_sesion(solicitud: Request, claims: ClaimsToken) -> tuple[UUID, datetime | None, bool]:
    """Transacción "sesión": `app.sesion_vigente(sid)`. Devuelve el `usuario_id`, el instante del segundo factor verificado en
    la sesión y si la persona tiene la segunda clave encendida, o lanza 401 `SESION_INVALIDA`."""
    contexto = _contexto_c7(empresa_id=None, usuario_id=None, rol=RolContexto.USUARIO, sucursal_ids=TODAS)
    async with adaptador.sesion_de_empresa(solicitud.app.state.motores.api, contexto) as sesion:
        fila = (await sesion.execute(_SESION_VIGENTE, {"sid": claims.sid})).first()
    motivo = None
    if fila is None:
        motivo = "la sesión no existe o venció"
    elif fila.auth_user_id != claims.sub:
        motivo = "la sesión es de otra persona"
    elif fila.usuario_id is None:
        motivo = "la persona fue eliminada"
    elif (fila.organizacion_activa_id or None) != (None if claims.emp is None else str(claims.emp)):
        motivo = "la empresa activa de la sesión no es la del token"
    if motivo is not None:
        _REGISTRO.warning("Sesión rechazada: %s", motivo)
        raise ErrorAbasto(CodigoError.SESION_INVALIDA)
    assert fila is not None
    return UUID(str(fila.usuario_id)), fila.segundo_factor_verificado_en, bool(fila.segundo_factor_activo)


async def _consumir_tasa_general(solicitud: Request, usuario_id: UUID) -> None:
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    clave = "tasa_api_lectura_por_minuto" if solicitud.method in ("GET", "HEAD") else "tasa_api_escritura_por_minuto"
    solicitud.app.state.limitador.consumir(claves.limite(clave), str(usuario_id))


def _es_contexto_invalido(error: DBAPIError) -> bool:
    return "CONTEXTO_INVALIDO" in str(getattr(error, "orig", error))


async def _leer(sesion: AsyncSession, usuario_id: UUID, empresa_id: UUID | None) -> _Lectura | None:
    fila = (await sesion.execute(_LECTURA, {"usuario_id": usuario_id, "empresa_id": empresa_id})).first()
    if fila is None:
        return None
    activas: tuple[UUID, ...] = ()
    if empresa_id is not None and fila.rol == ROL_RESOLUCION_MEMBRESIA and fila.membresia_estado == "activa":
        filas = (await sesion.execute(_SUCURSALES_ACTIVAS, {"empresa_id": empresa_id})).all()
        activas = tuple(UUID(str(f.id)) for f in filas)
    return _Lectura(
        es_super_admin=bool(fila.es_super_admin),
        terminos_version=fila.terminos_version,
        ultimo_acceso_en=fila.ultimo_acceso_en,
        terminos_vigente=str(fila.terminos_vigente),
        membresia_id=None if fila.membresia_id is None else UUID(str(fila.membresia_id)),
        rol=fila.rol,
        membresia_estado=fila.membresia_estado,
        empresa_estado=fila.empresa_estado,
        eliminacion_programada_en=fila.eliminacion_programada_en,
        sucursales_activas=activas,
    )


async def _consultar_membresia(motor: AsyncEngine, usuario_id: UUID, empresa_id: UUID | None) -> _Lectura | None:
    """Transacción "membresía". Sin empresa, con `rol = 'usuario'`; con empresa, con el contexto de menos privilegio.

    Devuelve `None` si la base rechaza el contexto (`CONTEXTO_INVALIDO`: por ejemplo, un super-admin con una empresa).
    """
    if empresa_id is None:
        contexto = _contexto_c7(empresa_id=None, usuario_id=usuario_id, rol=RolContexto.USUARIO, sucursal_ids=TODAS)
    else:
        contexto = _contexto_c7(
            empresa_id=empresa_id, usuario_id=usuario_id, rol=RolContexto(ROL_RESOLUCION_MEMBRESIA), sucursal_ids=()
        )
    try:
        async with adaptador.sesion_de_empresa(motor, contexto) as sesion:
            return await _leer(sesion, usuario_id, empresa_id)
    except DBAPIError as error:
        if _es_contexto_invalido(error):
            return None
        raise


async def _sucursales_del_encargado(
    motor: AsyncEngine, usuario_id: UUID, empresa_id: UUID, membresia_id: UUID, activas: tuple[UUID, ...]
) -> tuple[UUID, ...]:
    """Las sucursales activas de la membresía de un Encargado (nunca `"todas"`; vacía si no tiene ninguna).

    Se abre con el rol del propio Encargado y con las sucursales activas de la empresa como lista: la RLS deja pasar solo
    `membresia_sucursal` de esas sucursales y la consulta filtra por la membresía. Sin sucursales activas no abre nada.
    """
    if not activas:
        return ()
    contexto = _contexto_c7(
        empresa_id=empresa_id, usuario_id=usuario_id, rol=RolContexto(ROL_RESOLUCION_MEMBRESIA), sucursal_ids=activas
    )
    async with adaptador.sesion_de_empresa(motor, contexto) as sesion:
        filas = (await sesion.execute(_SUCURSALES, {"membresia_id": membresia_id})).all()
    return tuple(UUID(str(fila.sucursal_id)) for fila in filas)


def _error_de_terminos(vigente: str) -> ErrorAbasto:
    return ErrorAbasto(CodigoError.TERMINOS_PENDIENTES, detalle={"terminos_version_vigente": vigente})


def _instante(valor: datetime) -> str:
    """Un instante con el formato de `Instante` (America/Santiago, sin fracción de segundo)."""
    return valor.astimezone(ZONA_SANTIAGO).isoformat(timespec="seconds")


def _exigir_membresia_activa(lectura: _Lectura | None) -> _Lectura:
    """La lectura si es de una membresía activa de una empresa que existe; si no, 403 `SIN_EMPRESA_ACTIVA` o
    `MEMBRESIA_DESACTIVADA`."""
    if lectura is None or lectura.membresia_id is None or lectura.empresa_estado is None or lectura.empresa_estado == "eliminada":
        raise ErrorAbasto(CodigoError.SIN_EMPRESA_ACTIVA)
    if lectura.membresia_estado != "activa":
        raise ErrorAbasto(CodigoError.MEMBRESIA_DESACTIVADA)
    return lectura


def faltan_terminos(aceptada: str | None, vigente: str) -> bool:
    """Si la persona debe aceptar los términos (01 RF-PLAT-007.CA3).

    Quien aceptó una versión posterior a la vigente no la acepta otra vez: entre publicar la web con un texto nuevo y activarlo
    (`abasto-admin activar-terminos`), quien se registra acepta el texto nuevo, que es el que ve.
    """
    if aceptada == vigente:
        return False
    if aceptada is not None and aceptada.isdecimal() and vigente.isdecimal():
        return int(aceptada) < int(vigente)
    return True


def _verificar_estado(lectura: _Lectura, admitir: Mapping[EstadoEmpresa, frozenset[str]] | None) -> None:
    """Membresía y estado de la empresa de una ruta de empresa (07 RF-API-002.CA2 y CA6)."""
    _exigir_membresia_activa(lectura)
    assert lectura.empresa_estado is not None
    estado = lectura.empresa_estado
    if estado == "activa" or lectura.rol in (admitir or {}).get(estado, frozenset()):
        return
    if estado == "suspendida":
        raise ErrorAbasto(CodigoError.EMPRESA_SUSPENDIDA, detalle={"estado": "suspendida"})
    detalle: dict[str, object] = {"estado": "por_eliminar"}
    if lectura.eliminacion_programada_en is not None:
        detalle["eliminacion_programada_en"] = _instante(lectura.eliminacion_programada_en)
    raise ErrorAbasto(CodigoError.EMPRESA_POR_ELIMINAR, detalle=detalle)


# Decisión del fundador del 17-11-2026 (00 §7.2): con la prueba vencida la empresa queda en solo lectura, sin perder datos, hasta
# elegir plan. Lo único que se puede cambiar es lo que lleva a elegirlo o a pedir ayuda.
_RUTAS_CON_PRUEBA_VENCIDA: tuple[str, ...] = (
    "/api/v1/solicitudes_plan_pago",
    "/api/v1/accesos_soporte",
    "/api/v1/notificaciones",  # marcar leído lo propio no cambia datos de la empresa
    # Con la prueba vencida también se puede uno llevar sus datos e irse (06 RF-SEG-032; 01 RF-PLAT-081 y 082).
    "/api/v1/empresa/exportar",
    "/api/v1/empresa/solicitar_eliminacion",
    "/api/v1/empresa/cancelar_eliminacion",
    "/api/v1/reunion_puesta_en_marcha",  # quien contrató con la prueba vencida agenda su reunión (01 RF-PLAT-074)
)
MENSAJE_PRUEBA_VENCIDA = (
    "Tu prueba de Abasto terminó. Puedes ver todo, pero para seguir cambiando datos elige un plan en Plan y soporte."
)


async def _exigir_prueba_vigente(motor: AsyncEngine, contexto: ContextoC7) -> None:
    """403 `PRUEBA_VENCIDA` si la prueba terminó y la empresa aún no tiene plan de pago (07 §catálogo de errores).

    TODO(definitiva): leerlo en la misma transacción de membresía.
    """
    async with adaptador.sesion_de_empresa(motor, contexto) as sesion:
        vencida = await prueba_vencida(sesion)
    if vencida:
        raise ErrorAbasto(CodigoError.PRUEBA_VENCIDA, mensaje=MENSAJE_PRUEBA_VENCIDA)


ROL_CON_SEGUNDO_FACTOR: Final = "administrador"
"""El rol que, con la 2FA obligatoria, necesita `mfa` en el token (00 §9; 06 RF-SEG-011; 07 RF-API-002.CA5)."""


def segundo_factor_exigible(solicitud: Request, activo: bool) -> bool:
    """Si esta sesión debe traer el código de la segunda clave: cuando la 2FA es obligatoria (`ABASTO_2FA_OBLIGATORIA`) o cuando
    la persona la activó en su cuenta. Lo segundo cierra el ingreso con Google o Microsoft, que el plugin de Better Auth no
    detiene (revisión 12-12-2026 #12): quien activó la segunda clave la pone también al entrar con Google."""
    config = getattr(solicitud.app.state, "config", None)
    return bool(getattr(config, "segunda_clave_obligatoria", False)) or activo


def _exigir_segundo_factor(solicitud: Request, mfa: bool, activo: bool = False) -> None:
    """403 `SEGUNDO_FACTOR_REQUERIDO` si la segunda clave es exigible (`segundo_factor_exigible`) y la sesión no trae el código.

    Defensa en profundidad: la web ya no deja pasar sin la segunda clave, pero un token sin `mfa` no abre el panel ni las rutas
    de un Administrador aunque llegue directo a la API.
    """
    if segundo_factor_exigible(solicitud, activo) and not mfa:
        raise ErrorAbasto(CodigoError.SEGUNDO_FACTOR_REQUERIDO)


RUTAS_DE_USUARIO_SIN_SEGUNDO_FACTOR: Final = frozenset({"/api/v1/usuarios/yo/aceptar_terminos", "/api/v1/sesion/dispositivo"})
"""Las mutaciones de usuario que un Administrador sin la segunda clave verificada puede hacer: aceptar los términos no cambia
nada delicado y la web lo pide antes de la pantalla de la segunda clave. Anotar el dispositivo solo guarda su HMAC y avisa a la
persona por correo: justo una sesión sin el código (contraseña robada, o Google sin la segunda clave) debe avisar."""
_ADMINISTRA_ALGUNA = text(
    "SELECT EXISTS (SELECT 1 FROM app.empresas_del_usuario(app.usuario_actual()) WHERE rol = :rol) AS administra"
)


async def _exigir_segundo_factor_en_mutacion_de_usuario(
    solicitud: Request, motor: AsyncEngine, contexto: ContextoC7, es_super_admin: bool, mfa: bool, activo: bool = False
) -> None:
    """Revisión de seguridad A6: las rutas de usuario o de sesión no tienen empresa, pero quien administra alguna (o la
    plataforma) no cambia su perfil, su empresa activa ni elimina su cuenta con una sesión sin la segunda clave (por ejemplo, un
    ingreso con Google, que el plugin de Better Auth no detiene). Solo en métodos que escriben y si la segunda clave es exigible:
    a quien la activó (`activo`) siempre; con la 2FA obligatoria, a quien administra alguna empresa o la plataforma."""
    if not segundo_factor_exigible(solicitud, activo) or mfa:
        return
    if solicitud.method in ("GET", "HEAD", "OPTIONS") or solicitud.url.path in RUTAS_DE_USUARIO_SIN_SEGUNDO_FACTOR:
        return
    # Quien activó su segunda clave la pone siempre, sea cual sea su rol (revisión 12-12-2026 #7). La excepción de «no
    # administra» es solo de la regla de 2FA obligatoria por rol.
    if not es_super_admin and not activo:
        async with adaptador.sesion_de_empresa(motor, contexto) as sesion:
            administra = (await sesion.execute(_ADMINISTRA_ALGUNA, {"rol": ROL_CON_SEGUNDO_FACTOR})).scalar_one()
        if not administra:
            return
    raise ErrorAbasto(CodigoError.SEGUNDO_FACTOR_REQUERIDO)


Ambito = Literal["usuario", "sesion", "empresa", "plataforma"]


async def _resolver(
    solicitud: Request,
    ambito: Ambito,
    *,
    terminos_pendientes: bool = False,
    admitir: Mapping[EstadoEmpresa, frozenset[str]] | None = None,
) -> ContextoSolicitud:
    """El único camino de las cinco dependencias. Una segunda llamada en la misma solicitud devuelve lo ya resuelto."""
    existente: ContextoSolicitud | None = getattr(solicitud.state, "contexto_solicitud", None)
    if existente is not None:
        if solicitud.state.contexto_ambito != (ambito, terminos_pendientes):
            # Dos dependencias de contexto distintas en la misma ruta: la segunda no puede heredar lo que verificó la primera.
            raise RuntimeError("La ruta usa dos dependencias de contexto distintas.")
        return existente
    claims = await solicitud.app.state.verificador.verificar(token_de_la_solicitud(solicitud))
    usuario_id, segundo_factor_en, segundo_factor_activo = await _consultar_sesion(solicitud, claims)
    mfa = claims.mfa and segundo_factor_en is not None
    empresa_actual.set(None if claims.emp is None else str(claims.emp))
    usuario_actual.set(str(usuario_id))
    await _consumir_tasa_general(solicitud, usuario_id)

    # Sin `emp`, o con un super-admin (que no trabaja en una empresa sin soporte, B2), la lectura va sin empresa para que los
    # términos pendientes se comprueben antes de SIN_EMPRESA_ACTIVA (07 RF-API-007.CA1; D35).
    con_empresa = ambito in ("empresa", "sesion") and claims.emp is not None
    motor = solicitud.app.state.motores.api
    lectura = await _consultar_membresia(motor, usuario_id, claims.emp if con_empresa and not claims.sa else None)
    if lectura is None and ambito != "sesion" and con_empresa and not claims.sa:
        raise ErrorAbasto(CodigoError.SIN_EMPRESA_ACTIVA)  # la base rechazó el contexto de esa empresa
    if lectura is None and ambito == "sesion":
        lectura = await _consultar_membresia(motor, usuario_id, None)
    if lectura is None:  # la persona no se ve a sí misma: la sesión no corresponde a una cuenta usable
        raise ErrorAbasto(CodigoError.SESION_INVALIDA)

    pendientes = faltan_terminos(lectura.terminos_version, lectura.terminos_vigente)
    if pendientes and not terminos_pendientes:
        raise _error_de_terminos(lectura.terminos_vigente)
    actor = ActorTipo.SUPER_ADMIN if lectura.es_super_admin else ActorTipo.USUARIO

    contexto: ContextoC7
    empresa_estado: EstadoEmpresa | None = None
    membresia_id: UUID | None = None
    programada: datetime | None = None
    if ambito == "plataforma":
        if not lectura.es_super_admin:
            raise ErrorAbasto(
                CodigoError.SIN_PERMISO,
                mensaje="No tienes permiso para ver esta página.",
                detalle={"accion": _AccionPlataforma},
            )
        _exigir_segundo_factor(solicitud, mfa, segundo_factor_activo)
        contexto = _contexto_c7(
            empresa_id=None,
            usuario_id=usuario_id,
            rol=RolContexto.PLATAFORMA,
            sucursal_ids=TODAS,
            es_plataforma=True,
            actor_tipo=ActorTipo.SUPER_ADMIN,
        )
    elif ambito == "empresa" and lectura.es_super_admin and solicitud.headers.get(soporte.CABECERA):
        # Modo soporte (B2; 01 RF-ADM-041; 07 RF-API-002.CA3): empresa y alcance salen del acceso autorizado, no del token.
        _exigir_segundo_factor(solicitud, mfa, segundo_factor_activo)
        acceso = await soporte.resolver(
            motor,
            _contexto_c7(
                empresa_id=None,
                usuario_id=usuario_id,
                rol=RolContexto.PLATAFORMA,
                sucursal_ids=TODAS,
                es_plataforma=True,
                actor_tipo=ActorTipo.SUPER_ADMIN,
            ),
            usuario_id,
            solicitud.headers[soporte.CABECERA],
        )
        contexto = soporte.contexto_de_soporte(acceso, usuario_id, solicitud_o_nueva())
        empresa_estado = "activa"
        empresa_actual.set(str(acceso.empresa_id))
        if solicitud.method in ("GET", "HEAD"):
            await soporte.registrar_lectura(motor, contexto, solicitud.method, solicitud.url.path)
    elif ambito == "empresa":
        if claims.emp is None:
            raise ErrorAbasto(CodigoError.SIN_EMPRESA_ACTIVA)
        # El super-admin no es miembro de ninguna empresa: entra solo en modo soporte, con su encabezado.
        if claims.sa:
            raise ErrorAbasto(
                CodigoError.SIN_PERMISO,
                mensaje="Esta cuenta administra la plataforma y no tiene acceso a los datos de esta empresa.",
            )
        _verificar_estado(lectura, admitir)
        assert lectura.membresia_id is not None and lectura.rol is not None
        if lectura.rol == ROL_CON_SEGUNDO_FACTOR or segundo_factor_activo:  # quien la activó, la pone (revisión #12)
            _exigir_segundo_factor(solicitud, mfa, segundo_factor_activo)
        sucursales: Literal["todas"] | tuple[UUID, ...] = TODAS
        if lectura.rol == ROL_RESOLUCION_MEMBRESIA:
            sucursales = await _sucursales_del_encargado(
                motor, usuario_id, claims.emp, lectura.membresia_id, lectura.sucursales_activas
            )
        contexto = _contexto_c7(
            empresa_id=claims.emp,
            usuario_id=usuario_id,
            rol=RolContexto(lectura.rol),
            sucursal_ids=sucursales,
            actor_tipo=actor,
        )
        membresia_id, empresa_estado, programada = lectura.membresia_id, lectura.empresa_estado, lectura.eliminacion_programada_en
        if solicitud.method not in ("GET", "HEAD") and not solicitud.url.path.startswith(_RUTAS_CON_PRUEBA_VENCIDA):
            await _exigir_prueba_vigente(motor, contexto)
    else:
        contexto = _contexto_c7(
            empresa_id=None, usuario_id=usuario_id, rol=RolContexto.USUARIO, sucursal_ids=TODAS, actor_tipo=actor
        )
        await _exigir_segundo_factor_en_mutacion_de_usuario(
            solicitud, motor, contexto, lectura.es_super_admin, mfa, segundo_factor_activo
        )
        if ambito == "sesion" and lectura.membresia_estado == "activa":
            membresia_id, empresa_estado, programada = (
                lectura.membresia_id,
                lectura.empresa_estado,
                lectura.eliminacion_programada_en,
            )

    resuelto = ContextoSolicitud(
        contexto=contexto,
        usuario_id=usuario_id,
        auth_user_id=claims.sub,
        sid=claims.sid,
        es_super_admin=lectura.es_super_admin,
        terminos_pendientes=pendientes,
        terminos_version_vigente=lectura.terminos_vigente,
        reauth_en=claims.reauth_en,
        ultimo_acceso_en=lectura.ultimo_acceso_en,
        membresia_id=membresia_id,
        empresa_estado=empresa_estado,
        eliminacion_programada_en=programada,
        emp=claims.emp,
        sa=claims.sa,
        mfa=mfa,
        mfa_en=segundo_factor_en if mfa else None,
        segundo_factor_activo=segundo_factor_activo,
    )
    solicitud.state.contexto_solicitud = resuelto
    solicitud.state.contexto_ambito = (ambito, terminos_pendientes)
    return resuelto


async def armar_contexto_de_empresa(motor: AsyncEngine, identidad: ContextoSolicitud, empresa_id: UUID) -> ContextoC7:
    """El C7 de la membresía activa de la persona en `empresa_id`, sin mirar el estado de la empresa.

    Lanza 403 `SIN_EMPRESA_ACTIVA` (sin membresía, o empresa eliminada) o `MEMBRESIA_DESACTIVADA`. Es el mismo contexto que arma
    `contexto_de_empresa`, para quien necesita una transacción en otra empresa que la del token (la sesión, la auditoría).
    """
    lectura = _exigir_membresia_activa(await _consultar_membresia(motor, identidad.usuario_id, empresa_id))
    assert lectura.membresia_id is not None and lectura.rol is not None
    sucursales: Literal["todas"] | tuple[UUID, ...] = TODAS
    if lectura.rol == ROL_RESOLUCION_MEMBRESIA:
        sucursales = await _sucursales_del_encargado(
            motor, identidad.usuario_id, empresa_id, lectura.membresia_id, lectura.sucursales_activas
        )
    return _contexto_c7(
        empresa_id=empresa_id,
        usuario_id=identidad.usuario_id,
        rol=RolContexto(lectura.rol),
        sucursal_ids=sucursales,
        actor_tipo=ActorTipo.USUARIO,
    )


async def contexto_de_usuario(solicitud: Request) -> ContextoSolicitud:
    """Ruta de la persona, sin empresa (rol `usuario`): sesión → tasa → términos."""
    return await _resolver(solicitud, "usuario")


async def contexto_de_usuario_con_terminos_pendientes(solicitud: Request) -> ContextoSolicitud:
    """Igual que `contexto_de_usuario`, sin el control de términos. Solo para `RUTAS_CON_TERMINOS_PENDIENTES`."""
    return await _resolver(solicitud, "usuario", terminos_pendientes=True)


async def contexto_de_sesion(solicitud: Request) -> ContextoSolicitud:
    """Solo `GET /api/v1/sesion`: no rechaza por términos, empresa activa ni estado de la empresa.

    Deja `empresa_estado` y `membresia_id` en `None` si no hay membresía activa.
    """
    return await _resolver(solicitud, "sesion", terminos_pendientes=True)


async def contexto_de_cambio_de_empresa(solicitud: Request) -> ContextoSolicitud:
    """Solo `POST /api/v1/sesion/empresa_activa`: como `contexto_de_sesion`, pero exige los términos al día.

    No rechaza por el estado de la empresa ni por su membresía: la ruta la valida y deja guardada la preferencia.
    """
    return await _resolver(solicitud, "sesion")


async def contexto_de_empresa(solicitud: Request) -> ContextoSolicitud:
    """Ruta de empresa: sesión → tasa → términos → empresa activa → estado `activa`."""
    return await _resolver(solicitud, "empresa")


def contexto_de_empresa_admitiendo(
    estados: Mapping[EstadoEmpresa, frozenset[str]], *, terminos_pendientes: bool = False
) -> Callable[[Request], Awaitable[ContextoSolicitud]]:
    """Como `contexto_de_empresa`, y admite además esos estados de la empresa para esos roles (07 RF-API-002.CA6).

    Con `terminos_pendientes` no exige los términos: solo para `RUTAS_CON_TERMINOS_PENDIENTES`.
    """

    async def dependencia(solicitud: Request) -> ContextoSolicitud:
        return await _resolver(solicitud, "empresa", terminos_pendientes=terminos_pendientes, admitir=estados)

    dependencia.admite_terminos_pendientes = terminos_pendientes  # type: ignore[attr-defined]
    return dependencia


async def contexto_de_plataforma(solicitud: Request) -> ContextoSolicitud:
    """Ruta del panel: sesión → tasa → términos → `usuario.es_super_admin`; si no, 403 `SIN_PERMISO` (07 RF-API-002.CA4)."""
    return await _resolver(solicitud, "plataforma")


def abrir_transaccion(solicitud: Request, contexto: ContextoSolicitud) -> AbstractAsyncContextManager[AsyncSession]:
    """La transacción de la ruta con el contexto resuelto: la única forma en que una ruta abre la suya (Tareas 9 a 13)."""
    motor = solicitud.app.state.motores.api
    if contexto.contexto.es_plataforma:
        return adaptador.sesion_de_plataforma(motor, contexto.contexto)
    return adaptador.sesion_de_empresa(motor, contexto.contexto)


def abrir_lectura(solicitud: Request, contexto: ContextoSolicitud) -> AbstractAsyncContextManager[AsyncSession]:
    """La transacción de una ruta de empresa que solo lee y necesita que todas sus sentencias vean la misma foto de la base
    (`REPEATABLE READ`). El mismo contexto y la misma RLS que `abrir_transaccion`."""
    return adaptador.sesion_de_lectura(solicitud.app.state.motores.api, contexto.contexto)


async def identidad_de_persona(motor: AsyncEngine, usuario_id: UUID, empresa_id: UUID) -> ContextoSolicitud:
    """La identidad de una persona en su empresa sin token: para el webhook de WhatsApp o Teams, que ya validó el remitente.

    Exige la membresía activa, la empresa `activa` y los términos al día, igual que una ruta de empresa. No hay sesión (`sid`
    vacío) ni reautenticación: con esta identidad solo se responde un aviso de un solo uso.
    """
    lectura = _exigir_membresia_activa(await _consultar_membresia(motor, usuario_id, empresa_id))
    _verificar_estado(lectura, None)
    if faltan_terminos(lectura.terminos_version, lectura.terminos_vigente):
        raise _error_de_terminos(lectura.terminos_vigente)
    assert lectura.membresia_id is not None and lectura.rol is not None
    sucursales: Literal["todas"] | tuple[UUID, ...] = TODAS
    if lectura.rol == ROL_RESOLUCION_MEMBRESIA:
        sucursales = await _sucursales_del_encargado(
            motor, usuario_id, empresa_id, lectura.membresia_id, lectura.sucursales_activas
        )
    contexto = _contexto_c7(empresa_id=empresa_id, usuario_id=usuario_id, rol=RolContexto(lectura.rol), sucursal_ids=sucursales)
    await _exigir_prueba_vigente(motor, contexto)
    return ContextoSolicitud(
        contexto=contexto,
        usuario_id=usuario_id,
        auth_user_id="",
        sid="",
        es_super_admin=lectura.es_super_admin,
        terminos_pendientes=False,
        terminos_version_vigente=lectura.terminos_vigente,
        reauth_en=None,
        ultimo_acceso_en=lectura.ultimo_acceso_en,
        membresia_id=lectura.membresia_id,
        empresa_estado=lectura.empresa_estado,
        eliminacion_programada_en=lectura.eliminacion_programada_en,
        emp=empresa_id,
    )


def contexto_sin_empresa() -> ContextoC7:
    """El contexto mínimo (`usuario`, sin empresa ni persona) con que se llaman las funciones de puerta del webhook."""
    return _contexto_c7(empresa_id=None, usuario_id=None, rol=RolContexto.USUARIO, sucursal_ids=TODAS)
