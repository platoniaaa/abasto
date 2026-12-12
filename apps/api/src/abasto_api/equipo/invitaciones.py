"""Invitaciones: crear, listar, reenviar, revocar, consultar y aceptar (01 RF-PLAT-030 a RF-PLAT-032; 07 RF-API-008; Tarea 12).

Cada función corre dentro de la `sesion_de_empresa` de la ruta y no confirma. Las decisiones del plan (T12-1 a T12-14) se citan
donde se aplican. El orden de los controles dentro del servicio es el de 07 RF-API-007.CA1: reautenticación (T12-3), revisión
(412), estado de la entidad (409) y límite del plan (409); la tasa por empresa se consume al final, justo antes de escribir
(T12-12).
"""

import hashlib
import secrets
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import ColumnElement, Row, Select, Table, and_, case, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.avisos.emision import ContenidoEvento, emitir_evento
from abasto_api.bd.adaptador import cambiar_contexto_a_sistema
from abasto_api.equipo import membresias, mensajes
from abasto_api.equipo.reautenticacion import Reautenticacion
from abasto_api.equipo.sucursales import ROL_ENCARGADO, sucursales_activas, validar_sucursales
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.equipo import (
    CrearInvitacion,
    InvitacionAceptada,
    InvitacionPublica,
    InvitacionSalida,
    PersonaBreve,
)
from abasto_api.modelos import Invitacion, Usuario
from abasto_api.paginacion import EspecificacionLista
from abasto_api.permisos import Accion as AccionPermiso
from abasto_api.planes import ClaveLimite, contar_membresias_con_bloqueo
from abasto_api.planes import verificar_cupo as verificar_cupo  # re-exportado: la prueba de carrera lo reemplaza aquí
from abasto_api.revision_fila import actualizar_con_revision, comprobar_revision

EVENTO_ACEPTADA = "invitacion.aceptada"
ROL_ADMINISTRADOR = "administrador"

invitacion = cast(Table, Invitacion.__table__)
usuario = cast(Table, Usuario.__table__)

ESTADO_EFECTIVO: ColumnElement[str] = case(
    (and_(invitacion.c.estado == "pendiente", invitacion.c.vence_en <= func.clock_timestamp()), "vencida"),
    else_=invitacion.c.estado,
)
"""El estado que ve la persona: `vencida` si está `pendiente` y su `vence_en` ya pasó, aunque la tarea diaria (B3) aún no la
cambie en la base (T12-6). Lo usan la lista, su filtro `estado`, la lectura, revocar y reenviar."""

ESPECIFICACION_INVITACIONES = EspecificacionLista(
    campos_orden={"creado_en": invitacion.c.creado_en, "vence_en": invitacion.c.vence_en},
    orden_defecto="-creado_en",
    filtros={"estado": ESTADO_EFECTIVO, "rol": invitacion.c.rol},
    rangos={},
    campos_q=[invitacion.c.correo],
    columna_id=invitacion.c.id,
)

_COLUMNAS = (
    invitacion.c.id,
    invitacion.c.correo,
    invitacion.c.rol,
    invitacion.c.sucursal_ids,
    ESTADO_EFECTIVO.label("estado_efectivo"),
    invitacion.c.vence_en,
    invitacion.c.invitada_por,
    usuario.c.nombre.label("invitada_por_nombre"),
    invitacion.c.correo_enviado_en,
    invitacion.c.correo_error,
    invitacion.c.aceptada_en,
    invitacion.c.revocada_en,
    invitacion.c.creado_en,
    invitacion.c.revision,
)

_VENCIMIENTO = text(
    "SELECT now() + make_interval("
    "days => CAST(app.configuracion_vigente('invitacion_vigencia_dias_corridos') #>> '{}' AS integer))"
)
_MIEMBRO = text(
    "SELECT m.id, m.estado, e.nombre_fantasia FROM abasto.membresia m "
    "JOIN abasto.usuario u ON u.id = m.usuario_id JOIN abasto.empresa e ON e.id = m.empresa_id "
    "WHERE m.empresa_id = app.empresa_actual() AND u.correo = :correo"
)
_PENDIENTE = text(
    "SELECT id, vence_en > clock_timestamp() AS vigente FROM abasto.invitacion "
    "WHERE empresa_id = app.empresa_actual() AND correo = :correo AND estado = 'pendiente' FOR UPDATE"
)
_PASAR_A_VENCIDA = text("UPDATE abasto.invitacion SET estado = 'vencida' WHERE id = :id")
_INSERTAR = text(
    "INSERT INTO abasto.invitacion (empresa_id, correo, rol, sucursal_ids, token_hash, invitada_por, vence_en) "
    "VALUES (app.empresa_actual(), :correo, :rol, CAST(:sucursal_ids AS uuid[]), :token_hash, app.usuario_actual(), :vence_en) "
    "ON CONFLICT (empresa_id, correo) WHERE estado = 'pendiente' DO NOTHING RETURNING id"
)
_BLOQUEAR = text(
    "SELECT id, correo, rol, sucursal_ids, estado, vence_en, vence_en <= clock_timestamp() AS vencida_ahora, revision "
    "FROM abasto.invitacion WHERE id = :id FOR UPDATE"
)
_BUSCAR = text(
    "SELECT invitacion_id, empresa_id, correo, rol, empresa_nombre, invitada_por_nombre, vence_en "
    "FROM app.buscar_invitacion(:hash)"
)
_BLOQUEAR_AL_ACEPTAR = text(
    "SELECT id, rol, sucursal_ids, invitada_por, estado, vence_en > clock_timestamp() AS vigente "
    "FROM abasto.invitacion WHERE id = :id FOR UPDATE"
)
_EMPRESA = text("SELECT nombre_fantasia, estado FROM abasto.empresa WHERE id = app.empresa_actual()")
_MEMBRESIA_DE_LA_PERSONA = text(
    "SELECT id, estado FROM abasto.membresia WHERE empresa_id = app.empresa_actual() AND usuario_id = app.usuario_actual()"
)
_INSERTAR_MEMBRESIA = text(
    "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol, estado, invitacion_id) "
    "VALUES (app.empresa_actual(), app.usuario_actual(), :rol, 'activa', :invitacion_id) RETURNING id"
)
_INSERTAR_SUCURSAL = text(
    "INSERT INTO abasto.membresia_sucursal (empresa_id, membresia_id, sucursal_id) "
    "VALUES (app.empresa_actual(), :membresia_id, :sucursal_id)"
)
_MARCAR_ACEPTADA = text(
    "UPDATE abasto.invitacion SET estado = 'aceptada', aceptada_en = now(), aceptada_por = app.usuario_actual(), "
    "membresia_id = :membresia_id WHERE id = :id"
)
_FIJAR_ULTIMA_EMPRESA = text("UPDATE abasto.usuario SET ultima_empresa_id = app.empresa_actual() WHERE id = app.usuario_actual()")
_NOMBRE_DE_LA_PERSONA = text("SELECT nombre FROM abasto.usuario WHERE id = app.usuario_actual()")


def hash_de_token(token: str) -> str:
    """SHA-256 hexadecimal del texto UTF-8 del token: lo único que guarda la base (D25)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def token_hash_provisional() -> str:
    """Un valor aleatorio que nadie conoce: ocupa `token_hash` hasta que el trabajador pone el definitivo, y deja sin efecto el
    enlace anterior (D25, T12-7)."""
    return secrets.token_hex(32)


def _correo_estado(correo_enviado_en: datetime | None, correo_error: str | None) -> str:
    if correo_enviado_en is not None:
        return "enviado"
    return "pendiente" if correo_error is None else "fallido"


def a_salida(fila: Row[Any]) -> InvitacionSalida:
    """La invitación de una fila de `consulta_de_invitaciones`, sin `token_hash` ni `correo_error` (07 RF-API-008.CA6)."""
    return InvitacionSalida(
        id=fila.id,
        correo=fila.correo,
        rol=fila.rol,
        sucursal_ids=list(fila.sucursal_ids),
        estado=fila.estado_efectivo,
        vence_en=fila.vence_en,
        invitada_por=None if fila.invitada_por is None else PersonaBreve(id=fila.invitada_por, nombre=fila.invitada_por_nombre),
        correo_estado=_correo_estado(fila.correo_enviado_en, fila.correo_error),  # type: ignore[arg-type]
        correo_enviado_en=fila.correo_enviado_en,
        aceptada_en=fila.aceptada_en,
        revocada_en=fila.revocada_en,
        creado_en=fila.creado_en,
        revision=fila.revision,
    )


def consulta_de_invitaciones() -> Select[Any]:
    """Las invitaciones de la empresa del contexto con su estado efectivo y el nombre de quien invitó."""
    return select(*_COLUMNAS).select_from(invitacion.outerjoin(usuario, usuario.c.id == invitacion.c.invitada_por))


async def leer_invitacion(sesion: AsyncSession, invitacion_id: UUID) -> InvitacionSalida:
    """La invitación; 404 `NO_ENCONTRADO` si no existe en la empresa."""
    fila = (await sesion.execute(consulta_de_invitaciones().where(invitacion.c.id == invitacion_id))).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    return a_salida(fila)


def _transicion_no_permitida(estado: str, accion: str) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.TRANSICION_NO_PERMITIDA,
        mensaje=mensajes.TRANSICION_INVITACION.format(estado=estado),
        detalle={"estado_actual": estado, "accion": accion},
    )


def _estado_efectivo(estado: str, vencida_ahora: bool) -> str:
    return "vencida" if estado == "pendiente" and vencida_ahora else estado


async def _vencimiento(sesion: AsyncSession) -> datetime:
    """`now()` más `invitacion_vigencia_dias_corridos` (7) días corridos."""
    valor: datetime = (await sesion.execute(_VENCIMIENTO)).scalar_one()
    return valor


async def _exigir_que_no_sea_miembro(sesion: AsyncSession, correo: str) -> None:
    """409 `YA_ES_MIEMBRO` si el correo ya tiene una membresía en la empresa; `detalle` deja ofrecer «Reactivar» (T12-4)."""
    miembro = (await sesion.execute(_MIEMBRO, {"correo": correo})).first()
    if miembro is None:
        return
    plantilla = mensajes.YA_ES_MIEMBRO_ACTIVA if miembro.estado == "activa" else mensajes.YA_ES_MIEMBRO_DESACTIVADA
    raise ErrorAbasto(
        CodigoError.YA_ES_MIEMBRO,
        mensaje=plantilla.format(correo=correo, empresa=miembro.nombre_fantasia),
        detalle={"membresia_id": str(miembro.id), "estado": miembro.estado},
    )


def _pendiente_existe(correo: str, invitacion_id: UUID) -> ErrorAbasto:
    return ErrorAbasto(
        CodigoError.INVITACION_PENDIENTE_EXISTE,
        mensaje=mensajes.INVITACION_PENDIENTE.format(correo=correo),
        detalle={"invitacion_id": str(invitacion_id)},
    )


async def _resolver_pendiente(sesion: AsyncSession, correo: str) -> None:
    """Con una pendiente vigente para el correo, 409 `INVITACION_PENDIENTE_EXISTE`; con una vencida, la pasa a `vencida` en
    esta transacción (el único parcial de `invitacion` lo exige, T12-6)."""
    existente = (await sesion.execute(_PENDIENTE, {"correo": correo})).first()
    if existente is None:
        return
    if existente.vigente:
        raise _pendiente_existe(correo, existente.id)
    await sesion.execute(_PASAR_A_VENCIDA, {"id": existente.id})


async def _insertar_invitacion(sesion: AsyncSession, valores: Mapping[str, object]) -> UUID:
    """Inserta la invitación. Si otra transacción ganó la carrera por el mismo correo, el único parcial de pendientes la deja
    sin fila (`ON CONFLICT DO NOTHING`, que evita un `SAVEPOINT` fuera del adaptador) y responde 409
    `INVITACION_PENDIENTE_EXISTE` con el id de la que ganó."""
    nueva = (await sesion.execute(_INSERTAR, valores)).scalar_one_or_none()
    if nueva is not None:
        return UUID(str(nueva))
    ganadora = (await sesion.execute(_PENDIENTE, {"correo": valores["correo"]})).first()
    if ganadora is None:  # la ganadora venció o cambió de estado entre las dos sentencias: que reintente
        raise ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD, mensaje="Intenta de nuevo en unos segundos.")
    raise _pendiente_existe(str(valores["correo"]), ganadora.id)


async def _crear(
    sesion: AsyncSession,
    *,
    correo: str,
    rol: str,
    sucursal_ids: list[UUID],
    detalle: Mapping[str, object] | None,
    consumir_tasa: Callable[[], None],
) -> UUID:
    """Del paso 3 al 8 de `crear_invitacion`; lo comparte el reenvío de una invitación ya `vencida` en la base."""
    await _exigir_que_no_sea_miembro(sesion, correo)
    await _resolver_pendiente(sesion, correo)
    await verificar_cupo(sesion, ClaveLimite.LIMITE_USUARIOS, 1)
    consumir_tasa()
    vence_en = await _vencimiento(sesion)
    nueva = await _insertar_invitacion(
        sesion,
        {
            "correo": correo,
            "rol": rol,
            "sucursal_ids": sucursal_ids,
            "token_hash": token_hash_provisional(),
            "vence_en": vence_en,
        },
    )
    # T12-13: la auditoría no guarda el correo invitado; está en la fila de `invitacion`, que la retención anonimiza.
    await registrar_auditoria(
        sesion,
        Accion.INVITACION_CREADA,
        "invitacion",
        nueva,
        None,
        {"rol": rol, "sucursal_ids": sucursal_ids, "estado": "pendiente", "vence_en": vence_en},
        detalle,
    )
    return nueva


async def crear_invitacion(
    sesion: AsyncSession, datos: CrearInvitacion, reautenticacion: Reautenticacion, consumir_tasa: Callable[[], None]
) -> UUID:
    """Crea la invitación `pendiente` y devuelve su id; la ruta encola el correo después de confirmar (T12-7)."""
    if datos.rol == ROL_ADMINISTRADOR:
        reautenticacion.exigir()
    sucursal_ids = await validar_sucursales(sesion, datos.rol, datos.sucursal_ids)
    return await _crear(
        sesion,
        correo=datos.correo,
        rol=datos.rol,
        sucursal_ids=sucursal_ids,
        detalle=reautenticacion.detalle() if datos.rol == ROL_ADMINISTRADOR else None,
        consumir_tasa=consumir_tasa,
    )


async def reenviar_invitacion(
    sesion: AsyncSession,
    invitacion_id: UUID,
    revision: int,
    consumir_tasa: Callable[[], None],
    reautenticacion: Reautenticacion | None = None,
) -> tuple[UUID, bool]:
    """Reenvía la invitación: la misma fila con otro vencimiento y otro token, o una nueva si ya estaba `vencida` en la base.

    Devuelve el id y si es una fila nueva (T12-6). Aceptada o revocada, 409 `TRANSICION_NO_PERMITIDA`. Una invitación de
    Administrador pide la misma reautenticación que crearla (T12-3; revisión 12-12-2026 #38): reenviarla abre otra vez la
    puerta al rol más alto.
    """
    fila = (await sesion.execute(_BLOQUEAR, {"id": invitacion_id})).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(fila.revision, revision)
    efectivo = _estado_efectivo(fila.estado, fila.vencida_ahora)
    if efectivo in ("aceptada", "revocada"):
        raise _transicion_no_permitida(efectivo, "reenviar")
    detalle = None
    if fila.rol == ROL_ADMINISTRADOR:
        if reautenticacion is None:
            raise ErrorAbasto(CodigoError.REAUTENTICACION_REQUERIDA)
        reautenticacion.exigir()
        detalle = reautenticacion.detalle()
    if fila.estado == "vencida":  # la tarea diaria (B3) ya la cerró: 00 §6.8 no tiene `vencida → pendiente`
        activas = await sucursales_activas(sesion, list(fila.sucursal_ids)) if fila.rol == ROL_ENCARGADO else []
        if fila.rol == ROL_ENCARGADO and not activas:
            raise ErrorAbasto(CodigoError.ENCARGADO_SIN_SUCURSAL)
        nueva = await _crear(
            sesion, correo=fila.correo, rol=fila.rol, sucursal_ids=activas, detalle=detalle, consumir_tasa=consumir_tasa
        )
        return nueva, True
    if efectivo == "vencida":  # `pendiente` con el plazo cumplido: ya no cuenta en el límite, así que vuelve a contar
        await verificar_cupo(sesion, ClaveLimite.LIMITE_USUARIOS, 1)
    consumir_tasa()
    vence_en = await _vencimiento(sesion)
    await actualizar_con_revision(
        sesion,
        invitacion,
        invitacion_id,
        revision,
        {"token_hash": token_hash_provisional(), "vence_en": vence_en, "correo_enviado_en": None, "correo_error": None},
    )
    await registrar_auditoria(
        sesion,
        Accion.INVITACION_REENVIADA,
        "invitacion",
        invitacion_id,
        {"vence_en": fila.vence_en},
        {"vence_en": vence_en},
        detalle,
    )
    return invitacion_id, False


async def revocar_invitacion(sesion: AsyncSession, invitacion_id: UUID, revision: int) -> None:
    """Revoca una invitación `pendiente`: su enlace deja de servir y libera el cupo. Otro estado, 409."""
    fila = (await sesion.execute(_BLOQUEAR, {"id": invitacion_id})).first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    comprobar_revision(fila.revision, revision)
    efectivo = _estado_efectivo(fila.estado, fila.vencida_ahora)
    if efectivo != "pendiente":
        raise _transicion_no_permitida(efectivo, "revocar")
    await actualizar_con_revision(
        sesion,
        invitacion,
        invitacion_id,
        revision,
        {
            "estado": "revocada",
            "revocada_en": func.now(),
            "revocada_por": func.app.usuario_actual(),
            "token_hash": token_hash_provisional(),
        },
    )
    await registrar_auditoria(
        sesion, Accion.INVITACION_REVOCADA, "invitacion", invitacion_id, {"estado": "pendiente"}, {"estado": "revocada"}
    )


def _no_vigente(detalle: Mapping[str, object] | None = None, mensaje: str = mensajes.INVITACION_NO_VIGENTE) -> ErrorAbasto:
    return ErrorAbasto(CodigoError.INVITACION_NO_VIGENTE, mensaje=mensaje, detalle=detalle)


async def consultar_invitacion(sesion: AsyncSession, token: str) -> InvitacionPublica:
    """Los datos de la página de la invitación (T12-1); 409 `INVITACION_NO_VIGENTE` si el token no sirve."""
    fila = (await sesion.execute(_BUSCAR, {"hash": hash_de_token(token)})).first()
    if fila is None:
        raise _no_vigente()
    return InvitacionPublica(
        correo=fila.correo,
        rol=fila.rol,
        empresa_nombre=fila.empresa_nombre,
        invitada_por_nombre=fila.invitada_por_nombre,
        vence_en=fila.vence_en,
    )


def _empresa_no_disponible(empresa: str, estado: str) -> ErrorAbasto:
    codigo = CodigoError.EMPRESA_SUSPENDIDA if estado == "suspendida" else CodigoError.EMPRESA_POR_ELIMINAR
    return ErrorAbasto(codigo, mensaje=mensajes.EMPRESA_NO_DISPONIBLE.format(empresa=empresa), detalle={"estado": estado})


async def aceptar_invitacion(
    sesion: AsyncSession, token: str, correo_de_la_sesion: str, es_super_admin: bool
) -> InvitacionAceptada:
    """Convierte la invitación en membresía en una sola transacción (01 RF-PLAT-031.CA3). No crea ninguna empresa.

    Corre en el contexto de la persona sin empresa y, una vez que la invitación dice cuál es la empresa, cambia a `sistema` en
    esa empresa hasta el fin de la transacción: es una de las tres operaciones que pueden hacerlo (07 RF-BD-004.CA7). El
    `actor_tipo` sigue siendo `usuario`. En todo rechazo, la invitación sigue `pendiente`.
    """
    if es_super_admin:
        raise ErrorAbasto(
            CodigoError.SIN_PERMISO,
            mensaje=mensajes.SUPER_ADMIN_SIN_MEMBRESIAS,
            detalle={"accion": AccionPermiso.CUENTA_PROPIA.value},
        )
    encontrada = (await sesion.execute(_BUSCAR, {"hash": hash_de_token(token)})).first()
    if encontrada is None:
        raise _no_vigente()
    if str(encontrada.correo).lower() != correo_de_la_sesion.lower():
        raise ErrorAbasto(CodigoError.CORREO_NO_COINCIDE, mensaje=mensajes.CORREO_NO_COINCIDE)
    empresa_id: UUID = encontrada.empresa_id
    await cambiar_contexto_a_sistema(sesion, empresa_id)

    fila = (await sesion.execute(_BLOQUEAR_AL_ACEPTAR, {"id": encontrada.invitacion_id})).first()
    if fila is None or fila.estado != "pendiente" or not fila.vigente:  # una revocación o aceptación confirmó mientras tanto
        raise _no_vigente()
    empresa = (await sesion.execute(_EMPRESA)).one()
    if empresa.estado in ("suspendida", "por_eliminar"):
        raise _empresa_no_disponible(empresa.nombre_fantasia, empresa.estado)
    if empresa.estado != "activa":
        raise _no_vigente()
    propia = (await sesion.execute(_MEMBRESIA_DE_LA_PERSONA)).first()
    if propia is not None:
        raise ErrorAbasto(
            CodigoError.YA_ES_MIEMBRO,
            mensaje=mensajes.YA_ES_MIEMBRO_ACTIVA.format(correo=encontrada.correo, empresa=empresa.nombre_fantasia),
            detalle={"membresia_id": str(propia.id), "estado": propia.estado},
        )
    activas = await sucursales_activas(sesion, list(fila.sucursal_ids)) if fila.rol == ROL_ENCARGADO else []
    if fila.rol == ROL_ENCARGADO and not activas:
        raise _no_vigente({"motivo": "sucursales_inactivas"}, mensajes.SUCURSALES_INACTIVAS)
    cupo = await contar_membresias_con_bloqueo(sesion)
    if cupo.activas >= cupo.limite:
        raise ErrorAbasto(
            CodigoError.LIMITE_PLAN_EXCEDIDO,
            mensaje=mensajes.EMPRESA_NO_DISPONIBLE.format(empresa=empresa.nombre_fantasia),
            detalle={"clave": ClaveLimite.LIMITE_USUARIOS.value, "limite": cupo.limite, "uso": cupo.activas},
        )

    membresia_id = UUID(
        str((await sesion.execute(_INSERTAR_MEMBRESIA, {"rol": fila.rol, "invitacion_id": fila.id})).scalar_one())
    )
    for sucursal_id in activas:
        await sesion.execute(_INSERTAR_SUCURSAL, {"membresia_id": membresia_id, "sucursal_id": sucursal_id})
    await sesion.execute(_MARCAR_ACEPTADA, {"id": fila.id, "membresia_id": membresia_id})
    await sesion.execute(_FIJAR_ULTIMA_EMPRESA)
    await registrar_auditoria(
        sesion,
        Accion.INVITACION_ACEPTADA,
        "invitacion",
        fila.id,
        {"estado": "pendiente"},
        {"estado": "aceptada", "membresia_id": membresia_id},
    )
    nombre = (await sesion.execute(_NOMBRE_DE_LA_PERSONA)).scalar_one_or_none()
    await emitir_evento(
        sesion,
        EVENTO_ACEPTADA,
        ContenidoEvento(
            proceso_id=f"{EVENTO_ACEPTADA}:{fila.id}",
            texto=f"{nombre or 'Una persona'} aceptó tu invitación a {empresa.nombre_fantasia}.",
            entidad="invitacion",
            entidad_id=fila.id,
            personas=() if fila.invitada_por is None else (fila.invitada_por,),
        ),
    )
    return InvitacionAceptada(membresia=await membresias.leer_membresia(sesion, membresia_id), empresa_id=empresa_id)
