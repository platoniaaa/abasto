"""Agenda propia de la reunión de puesta en marcha (01 RF-PLAT-074; decisión del fundador del 20-11-2026).

- Los horarios libres salen de las franjas semanales del fundador (hora de Santiago), menos feriados nacionales e
  irrenunciables, menos lo que devuelve `app.agenda_ocupados` (reuniones agendadas de todas las empresas y días bloqueados, sin
  decir de quién son). El cliente los calcula con su propia RLS: nunca lee reuniones de otra empresa.
- Que dos reuniones no se pisen lo garantiza la base (`ex_reunion_sin_choque`, 23P01 → 409 `HORARIO_NO_DISPONIBLE`), también
  con dos clientes a la vez; la lista de libres es solo para mostrar.
- Contra el abuso, el cliente tiene tope de reprogramaciones por reunión y de reuniones canceladas por solicitud
  (`LIMITE_DE_CAMBIOS`); cada cambio queda auditado. El fundador no tiene tope ni plazo.

TODO(definitiva): sincronizar con el calendario del fundador; límite de frecuencia por IP además del tope por solicitud.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Final
from uuid import UUID
from zoneinfo import ZoneInfo

from psycopg import Error as ErrorPsycopg
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import PLANES_CON_INTEGRACION

ZONA: Final = ZoneInfo("America/Santiago")
TOPE_REPROGRAMACIONES: Final = 3
"""Reprogramaciones que el cliente puede hacer de una misma reunión."""
TOPE_CANCELACIONES: Final = 3
"""Reuniones que el cliente puede cancelar en una misma solicitud antes de tener que hablar con el fundador."""
_EXCLUSION: Final = "23P01"
_ABIERTAS: Final = ("solicitada", "llamada_agendada")


def _no_disponible() -> ErrorAbasto:
    return ErrorAbasto(CodigoError.HORARIO_NO_DISPONIBLE, mensaje="Ese horario ya no está libre. Elige otro.")


async def configuracion(sesion: AsyncSession) -> dict[str, Any]:
    fila = (await sesion.execute(text("SELECT * FROM abasto.agenda_configuracion WHERE id = 1"))).mappings().one()
    franjas = (
        await sesion.execute(
            text("SELECT dia_semana, hora_inicio, hora_fin FROM abasto.agenda_franja ORDER BY dia_semana, hora_inicio")
        )
    ).mappings()
    return {**dict(fila), "franjas": [dict(f) for f in franjas]}


async def bloqueos(sesion: AsyncSession) -> list[dict[str, Any]]:
    filas = await sesion.execute(text("SELECT fecha_desde, fecha_hasta, motivo FROM abasto.agenda_bloqueo ORDER BY fecha_desde"))
    return [dict(f) for f in filas.mappings()]


def candidatos(
    franjas: Sequence[Mapping[str, Any]], duracion: int, margen: int, desde: date, hasta: date, feriados: set[date]
) -> list[tuple[datetime, datetime]]:
    """Inicios posibles en hora de Santiago, de `desde` a `hasta` (inclusive), cada `duracion + margen` dentro de cada franja.

    Una hora local que no existe (el salto de septiembre) o que se repite (abril) se omite: no hay ambigüedad en la invitación.
    """
    salida: list[tuple[datetime, datetime]] = []
    dia = desde
    paso = timedelta(minutes=duracion + margen)
    while dia <= hasta:
        if dia not in feriados:
            for franja in franjas:
                if int(franja["dia_semana"]) != dia.isoweekday():
                    continue
                inicio = datetime.combine(dia, franja["hora_inicio"])
                fin_franja = datetime.combine(dia, franja["hora_fin"])
                while inicio + timedelta(minutes=duracion) <= fin_franja:
                    local = inicio.replace(tzinfo=ZONA)
                    ida_vuelta = local.astimezone(UTC).astimezone(ZONA).replace(tzinfo=None)
                    ambigua = local.replace(fold=1).utcoffset() != local.utcoffset()
                    if ida_vuelta == inicio and not ambigua:
                        utc = local.astimezone(UTC)
                        salida.append((utc, utc + timedelta(minutes=duracion)))
                    inicio += paso
        dia += timedelta(days=1)
    return salida


async def horarios_libres(
    sesion: AsyncSession, *, ahora: datetime | None = None, con_anticipacion: bool = True, propia: UUID | None = None
) -> list[tuple[datetime, datetime]]:
    """Los horarios libres de la agenda. `propia` es la reunión que se mueve: su propio rango no cuenta como ocupado."""
    conf = await configuracion(sesion)
    momento = ahora or datetime.now(UTC)
    minimo = momento + timedelta(hours=int(conf["anticipacion_minima_horas"]) if con_anticipacion else 0)
    hoy = momento.astimezone(ZONA).date()
    ultimo = hoy + timedelta(days=int(conf["anticipacion_maxima_dias_corridos"]))
    feriados = set(
        (
            await sesion.execute(
                text("SELECT fecha FROM abasto.feriado WHERE tipo IN ('nacional', 'irrenunciable') AND fecha BETWEEN :d AND :h"),
                {"d": hoy, "h": ultimo},
            )
        ).scalars()
    )
    margen = timedelta(minutes=int(conf["margen_minutos"]))
    todos = [
        c
        for c in candidatos(conf["franjas"], int(conf["duracion_minutos"]), int(conf["margen_minutos"]), hoy, ultimo, feriados)
        if c[0] >= minimo
    ]
    if not todos:
        return []
    ocupados = [
        (r.lower, r.upper)
        for r in (
            await sesion.execute(
                text("SELECT o FROM app.agenda_ocupados(:d, :h) AS o"), {"d": todos[0][0], "h": todos[-1][1] + margen}
            )
        ).scalars()
    ]
    if propia is not None:
        rango = (await sesion.execute(text("SELECT bloqueo FROM abasto.reunion WHERE id = :id"), {"id": propia})).scalar()
        if rango is not None and (rango.lower, rango.upper) in ocupados:
            ocupados.remove((rango.lower, rango.upper))
    return [(i, f) for i, f in todos if not any(i < o_fin and o_ini < f + margen for o_ini, o_fin in ocupados)]


async def _exigir_libre(sesion: AsyncSession, inicia_en: datetime, *, con_anticipacion: bool, propia: UUID | None) -> datetime:
    libres = await horarios_libres(sesion, con_anticipacion=con_anticipacion, propia=propia)
    pedido = inicia_en.astimezone(UTC)
    for inicio, fin in libres:
        if inicio == pedido:
            return fin
    raise _no_disponible()


async def solicitud_habilitada(sesion: AsyncSession) -> dict[str, Any] | None:
    """La contratación Premium o Corporativo abierta de la empresa del contexto (sin ella, nada de la reunión)."""
    fila = (
        (
            await sesion.execute(
                text(
                    "SELECT id, empresa_id, estado, plan_codigo, contacto_nombre, contacto_correo "
                    "FROM abasto.solicitud_plan_pago "
                    "WHERE estado IN ('solicitada', 'llamada_agendada') AND plan_codigo = ANY(:planes) FOR UPDATE"
                ),
                {"planes": list(PLANES_CON_INTEGRACION)},
            )
        )
        .mappings()
        .first()
    )
    return dict(fila) if fila else None


async def exigir_habilitada(sesion: AsyncSession) -> dict[str, Any]:
    fila = await solicitud_habilitada(sesion)
    if fila is None:
        raise ErrorAbasto(
            CodigoError.FUNCION_NO_HABILITADA,
            mensaje="La reunión de puesta en marcha es para contrataciones Premium o Corporativo.",
        )
    return fila


_REUNION = text("SELECT * FROM abasto.reunion WHERE id = :id FOR UPDATE")
_VIGENTE = text("SELECT * FROM abasto.reunion WHERE solicitud_plan_pago_id = :s AND estado = 'agendada'")


async def reunion_vigente(sesion: AsyncSession, solicitud_id: UUID) -> dict[str, Any] | None:
    fila = (await sesion.execute(_VIGENTE, {"s": solicitud_id})).mappings().first()
    return dict(fila) if fila else None


async def _reunion(sesion: AsyncSession, reunion_id: UUID) -> dict[str, Any]:
    fila = (await sesion.execute(_REUNION, {"id": reunion_id})).mappings().first()
    if fila is None:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
    if fila["estado"] != "agendada":
        raise ErrorAbasto(CodigoError.TRANSICION_NO_PERMITIDA, mensaje="Esa reunión ya está cancelada.")
    return dict(fila)


async def _exigir_plazo(sesion: AsyncSession, fila: Mapping[str, Any]) -> None:
    horas = int((await sesion.execute(text("SELECT cambio_hasta_horas FROM abasto.agenda_configuracion"))).scalar_one())
    if fila["inicia_en"] - datetime.now(UTC) < timedelta(hours=horas):
        raise ErrorAbasto(
            CodigoError.CAMBIO_FUERA_DE_PLAZO,
            mensaje=f"Solo puedes cambiarla hasta {horas} horas antes. Escríbenos y lo vemos.",
            detalle={"horas": horas},
        )


def _limite(mensaje: str) -> ErrorAbasto:
    return ErrorAbasto(CodigoError.LIMITE_DE_CAMBIOS, mensaje=mensaje)


async def _con_exclusion(sesion: AsyncSession, sql: str, valores: Mapping[str, Any]) -> Any:
    """El choque con otra reunión (23P01) es 409 `HORARIO_NO_DISPONIBLE`; la transacción entera se deshace con el error."""
    try:
        return (await sesion.execute(text(sql), dict(valores))).scalar_one()
    except DBAPIError as error:
        if isinstance(error.orig, ErrorPsycopg) and error.orig.sqlstate == _EXCLUSION:
            raise _no_disponible() from None
        raise


def _foto(fila: Mapping[str, Any]) -> dict[str, object]:
    return {"id": str(fila["id"]), "estado": fila["estado"], "inicia_en": fila["inicia_en"].isoformat()}


_ADMINISTRADORES = text(
    "SELECT u.id, u.correo, u.nombre FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id "
    "WHERE m.empresa_id = :e AND m.estado = 'activa' AND m.rol = 'administrador' AND u.eliminado_en IS NULL ORDER BY u.correo"
)


async def _correo_invitado(sesion: AsyncSession, empresa_id: UUID, usuario_id: UUID, pedido: str | None) -> str:
    """A quién va la invitación: un Administrador activo de la empresa (revisión 12-12-2026 #17).

    Antes iba al correo que se escribía en el formulario (o al de contacto, que también se escribe): cualquiera mandaba
    invitaciones con la marca de Abasto a una dirección ajena. Sin correo pedido va a quien agenda, si es Administrador; si no,
    al primero. Un invitado de fuera de la empresa lo agrega el fundador."""
    administradores = (await sesion.execute(_ADMINISTRADORES, {"e": empresa_id})).all()
    if pedido:
        for fila in administradores:
            if str(fila.correo).lower() == pedido.strip().lower():
                return str(fila.correo)
        raise ErrorAbasto(
            CodigoError.VALIDACION,
            mensaje="La invitación va al correo de un Administrador de tu empresa. Elige uno o déjalo en blanco.",
        )
    propio = next((f for f in administradores if f.id == usuario_id), None)
    elegido = propio or (administradores[0] if administradores else None)
    if elegido is None:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Tu empresa no tiene un Administrador activo a quien invitar.")
    return str(elegido.correo)


async def _al_dia_el_invitado(sesion: AsyncSession, fila: Mapping[str, Any], usuario_id: UUID | None) -> None:
    """Antes de reprogramar o cancelar, el invitado vuelve a ser un Administrador activo (tercera vuelta de seguridad, N13).

    El correo se eligió al agendar; si esa persona dejó la empresa o ya no es Administradora, el cambio (con los datos de la
    reunión y el enlace de la videollamada) iba igual a su correo. Va a quien hace el cambio, si es Administrador, o al primero.
    Sin ningún Administrador activo (solo lo puede hacer el fundador) se deja el de antes: ver el plan de seguridad.

    Cuarta vuelta: también cambia el nombre («Con: …» del correo y del .ics iba con el de la persona anterior, T46), y lo
    llama el recordatorio de 24 horas (`sin quien_cambia`), que antes salía al correo guardado al agendar."""
    administradores = (await sesion.execute(_ADMINISTRADORES, {"e": fila["empresa_id"]})).all()
    await _cambiar_invitado(sesion, fila, administradores, usuario_id)


async def _cambiar_invitado(
    sesion: AsyncSession, fila: Mapping[str, Any], administradores: Sequence[Any], usuario_id: UUID | None
) -> None:
    correos = {str(f.correo).lower() for f in administradores}
    if not administradores or str(fila["persona_correo"]).lower() in correos:
        return
    propio = next((f for f in administradores if usuario_id is not None and f.id == usuario_id), None)
    elegido = propio or administradores[0]
    await sesion.execute(
        text("UPDATE abasto.reunion SET persona_correo = :c, persona_nombre = :n WHERE id = :id"),
        {"c": str(elegido.correo), "n": (elegido.nombre or "").strip() or str(elegido.correo), "id": fila["id"]},
    )


_IDS_ADMINISTRADORES = text(
    "SELECT usuario_id FROM abasto.membresia WHERE empresa_id = :e AND estado = 'activa' AND rol = 'administrador'"
)
_USUARIOS = text("SELECT id, correo, nombre FROM abasto.usuario WHERE id = ANY(:ids) AND eliminado_en IS NULL ORDER BY correo")


async def ids_de_administradores(sesion: AsyncSession, empresa_id: UUID) -> list[UUID]:
    """Los Administradores activos, leídos en el contexto de la empresa: el trabajador no lee membresías como plataforma."""
    return [f.usuario_id for f in await sesion.execute(_IDS_ADMINISTRADORES, {"e": empresa_id})]


async def invitado_al_dia(sesion: AsyncSession, reunion_id: UUID, administradores: Sequence[UUID]) -> None:
    """Para el recordatorio de 24 horas (cuarta vuelta): el invitado vuelve a ser un Administrador activo antes de escribirle."""
    fila = (await sesion.execute(_REUNION, {"id": reunion_id})).mappings().first()
    if fila is not None:
        personas = (await sesion.execute(_USUARIOS, {"ids": list(administradores)})).all()
        await _cambiar_invitado(sesion, dict(fila), personas, None)


async def agendar(
    sesion: AsyncSession, usuario_id: UUID, *, inicia_en: datetime, persona_nombre: str, persona_correo: str | None
) -> UUID:
    """RF-PLAT-074.CA2 y CA3: la solicitud pasa a `llamada_agendada` con `fecha_llamada` = el día de la reunión."""
    solicitud = await exigir_habilitada(sesion)
    if await reunion_vigente(sesion, solicitud["id"]):
        raise ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD, mensaje="Ya tienes una reunión agendada: cámbiala desde ahí.")
    canceladas = (
        await sesion.execute(
            text(
                "SELECT count(*) FROM abasto.reunion WHERE solicitud_plan_pago_id = :s AND estado = 'cancelada' "
                "AND cancelada_por = :u"
            ),
            {"s": solicitud["id"], "u": usuario_id},
        )
    ).scalar_one()
    if int(canceladas) >= TOPE_CANCELACIONES:
        raise _limite("Ya cancelaste varias reuniones. Escríbenos y la agendamos contigo.")
    termina_en = await _exigir_libre(sesion, inicia_en, con_anticipacion=True, propia=None)
    correo = await _correo_invitado(sesion, solicitud["empresa_id"], usuario_id, persona_correo)
    margen = int((await sesion.execute(text("SELECT margen_minutos FROM abasto.agenda_configuracion"))).scalar_one())
    reunion_id = await _con_exclusion(
        sesion,
        "INSERT INTO abasto.reunion (solicitud_plan_pago_id, inicia_en, termina_en, bloqueo, persona_nombre, persona_correo, "
        "enlace_videollamada) SELECT :s, :i, :t, tstzrange(:i, :t + make_interval(mins => :m)), :n, :c, enlace_videollamada "
        "FROM abasto.agenda_configuracion WHERE id = 1 RETURNING id",
        {
            "s": solicitud["id"],
            "i": inicia_en,
            "t": termina_en,
            "m": margen,
            "n": persona_nombre,
            "c": correo,
        },
    )
    await _pasar_solicitud(sesion, solicitud, "llamada_agendada", inicia_en)
    await registrar_auditoria(
        sesion, Accion.REUNION_AGENDADA, "reunion", reunion_id, None, {"id": str(reunion_id), "inicia_en": inicia_en.isoformat()}
    )
    return UUID(str(reunion_id))


async def _pasar_solicitud(sesion: AsyncSession, solicitud: Mapping[str, Any], estado: str, inicia_en: datetime | None) -> None:
    if solicitud["estado"] == estado:
        if inicia_en is not None:
            await sesion.execute(
                text("UPDATE abasto.solicitud_plan_pago SET fecha_llamada = :f WHERE id = :id"),
                {"f": inicia_en.astimezone(ZONA).date(), "id": solicitud["id"]},
            )
        return
    await sesion.execute(
        text(
            "UPDATE abasto.solicitud_plan_pago SET estado = :e, estado_cambiado_en = now(), fecha_llamada = :f, "
            "agendada_en = CASE WHEN :e = 'llamada_agendada' THEN now() END WHERE id = :id"
        ),
        {"e": estado, "f": inicia_en.astimezone(ZONA).date() if inicia_en else None, "id": solicitud["id"]},
    )
    await registrar_auditoria(
        sesion,
        Accion.SOLICITUD_PLAN_ESTADO_CAMBIADO,
        "solicitud_plan_pago",
        solicitud["id"],
        {"id": str(solicitud["id"]), "estado": solicitud["estado"]},
        {"id": str(solicitud["id"]), "estado": estado},
        {"empresa_id": str(solicitud["empresa_id"])},
        sin_empresa=bool((await sesion.execute(text("SELECT app.es_plataforma()"))).scalar()),
    )


async def reprogramar(
    sesion: AsyncSession,
    reunion_id: UUID,
    usuario_id: UUID,
    inicia_en: datetime,
    *,
    por_fundador: bool,
    motivo: str | None = None,
) -> None:
    """RF-PLAT-074.CA6. El cliente, con plazo y tope; el fundador, sin plazo ni anticipación mínima."""
    fila = await _reunion(sesion, reunion_id)
    if not por_fundador:
        await exigir_habilitada(sesion)
        await _exigir_plazo(sesion, fila)
        if int(fila["secuencia"]) >= TOPE_REPROGRAMACIONES:
            raise _limite("Ya cambiaste varias veces esta reunión. Escríbenos y la movemos contigo.")
    termina_en = await _exigir_libre(sesion, inicia_en, con_anticipacion=not por_fundador, propia=reunion_id)
    await _al_dia_el_invitado(sesion, fila, usuario_id)
    margen = int((await sesion.execute(text("SELECT margen_minutos FROM abasto.agenda_configuracion"))).scalar_one())
    await _con_exclusion(
        sesion,
        "UPDATE abasto.reunion SET inicia_en = :i, termina_en = :t, bloqueo = tstzrange(:i, :t + make_interval(mins => :m)), "
        "secuencia = secuencia + 1, reprogramada_en = now(), recordatorio_enviado_en = NULL WHERE id = :id RETURNING id",
        {"i": inicia_en, "t": termina_en, "m": margen, "id": reunion_id},
    )
    await sesion.execute(
        text("UPDATE abasto.solicitud_plan_pago SET fecha_llamada = :f WHERE id = :s"),
        {"f": inicia_en.astimezone(ZONA).date(), "s": fila["solicitud_plan_pago_id"]},
    )
    await registrar_auditoria(
        sesion,
        Accion.REUNION_REPROGRAMADA,
        "reunion",
        reunion_id,
        _foto(fila),
        {**_foto(fila), "inicia_en": inicia_en.isoformat()},
        {"empresa_id": str(fila["empresa_id"]), "motivo": motivo} if por_fundador else None,
        sin_empresa=por_fundador,
    )


async def _marcar_cancelada(sesion: AsyncSession, fila: Mapping[str, Any], usuario_id: UUID, motivo: str | None) -> None:
    await _al_dia_el_invitado(sesion, fila, usuario_id)
    await sesion.execute(
        text(
            "UPDATE abasto.reunion SET estado = 'cancelada', cancelada_en = now(), cancelada_por = :u, motivo_cancelacion = :m, "
            "secuencia = secuencia + 1 WHERE id = :id"
        ),
        {"u": usuario_id, "m": motivo, "id": fila["id"]},
    )


async def cancelar(sesion: AsyncSession, reunion_id: UUID, usuario_id: UUID, motivo: str | None, *, por_fundador: bool) -> None:
    """RF-PLAT-074.CA6: la solicitud vuelve a `solicitada` para agendar de nuevo."""
    fila = await _reunion(sesion, reunion_id)
    if not por_fundador:
        await exigir_habilitada(sesion)
        await _exigir_plazo(sesion, fila)
    await _marcar_cancelada(sesion, fila, usuario_id, motivo)
    solicitud = (
        (
            await sesion.execute(
                text("SELECT id, empresa_id, estado FROM abasto.solicitud_plan_pago WHERE id = :s FOR UPDATE"),
                {"s": fila["solicitud_plan_pago_id"]},
            )
        )
        .mappings()
        .one()
    )
    if solicitud["estado"] == "llamada_agendada":
        await _pasar_solicitud(sesion, dict(solicitud), "solicitada", None)
    await registrar_auditoria(
        sesion,
        Accion.REUNION_CANCELADA,
        "reunion",
        reunion_id,
        _foto(fila),
        {**_foto(fila), "estado": "cancelada"},
        {"empresa_id": str(fila["empresa_id"]), "motivo": motivo} if por_fundador else None,
        sin_empresa=por_fundador,
    )


async def cancelar_de_la_solicitud(sesion: AsyncSession, solicitud_id: UUID, usuario_id: UUID, *, motivo: str) -> UUID | None:
    """Al retirar o descartar la solicitud, su reunión agendada se cancela en la misma transacción. Devuelve su id o None."""
    fila = await reunion_vigente(sesion, solicitud_id)
    if fila is None:
        return None
    await _marcar_cancelada(sesion, fila, usuario_id, motivo)
    plataforma = bool((await sesion.execute(text("SELECT app.es_plataforma()"))).scalar())
    await registrar_auditoria(
        sesion,
        Accion.REUNION_CANCELADA,
        "reunion",
        fila["id"],
        _foto(fila),
        {**_foto(fila), "estado": "cancelada"},
        {"empresa_id": str(fila["empresa_id"]), "motivo": motivo},
        sin_empresa=plataforma,
    )
    return UUID(str(fila["id"]))


async def estado_cliente(sesion: AsyncSession) -> dict[str, Any]:
    """`GET /reunion_puesta_en_marcha`: `habilitada` en falso sin contratación Premium o Corporativo (la web no muestra nada)."""
    solicitud = await solicitud_habilitada(sesion)
    if solicitud is None:
        return {"habilitada": False, "solicitud": None, "reunion": None, "pendiente_agendar": False, "puede_cambiar": False}
    conf = await configuracion(sesion)
    reunion = await reunion_vigente(sesion, solicitud["id"])
    horas = int(conf["cambio_hasta_horas"])
    puede = reunion is not None and reunion["inicia_en"] - datetime.now(UTC) >= timedelta(hours=horas)
    return {
        "habilitada": True,
        "solicitud": {k: solicitud[k] for k in ("id", "estado", "plan_codigo", "contacto_nombre", "contacto_correo")},
        "reunion": _publica(reunion) if reunion else None,
        "pendiente_agendar": reunion is None,
        "puede_cambiar": puede,
        "cambio_hasta_horas": horas,
    }


def _publica(fila: Mapping[str, Any]) -> dict[str, Any]:
    campos = ("id", "estado", "inicia_en", "termina_en", "persona_nombre", "persona_correo", "enlace_videollamada", "revision")
    return {k: fila[k] for k in campos}


async def guardar_configuracion(
    sesion: AsyncSession,
    datos: Mapping[str, Any],
    franjas: Sequence[Mapping[str, Any]],
    bloqueos_nuevos: Sequence[Mapping[str, Any]],
) -> None:
    """RF-PLAT-074.CA1: reemplaza la configuración, las franjas y los bloqueos; audita el antes y el después."""
    por_dia: dict[int, list[tuple[time, time]]] = {}
    for f in franjas:
        por_dia.setdefault(int(f["dia_semana"]), []).append((f["hora_inicio"], f["hora_fin"]))
    for rangos in por_dia.values():
        rangos.sort()
        if any(a[1] > b[0] for a, b in zip(rangos, rangos[1:], strict=False)):
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Dos franjas del mismo día se pisan.")
    antes = await configuracion(sesion)
    await sesion.execute(
        text(
            "UPDATE abasto.agenda_configuracion SET duracion_minutos = :duracion_minutos, margen_minutos = :margen_minutos, "
            "anticipacion_minima_horas = :anticipacion_minima_horas, "
            "anticipacion_maxima_dias_corridos = :anticipacion_maxima_dias_corridos, cambio_hasta_horas = :cambio_hasta_horas, "
            "enlace_videollamada = :enlace_videollamada WHERE id = 1"
        ),
        dict(datos),
    )
    await sesion.execute(text("DELETE FROM abasto.agenda_franja"))
    await sesion.execute(text("DELETE FROM abasto.agenda_bloqueo"))
    for f in franjas:
        await sesion.execute(
            text(
                "INSERT INTO abasto.agenda_franja (dia_semana, hora_inicio, hora_fin) "
                "VALUES (:dia_semana, :hora_inicio, :hora_fin)"
            ),
            dict(f),
        )
    for b in bloqueos_nuevos:
        await sesion.execute(
            text(
                "INSERT INTO abasto.agenda_bloqueo (fecha_desde, fecha_hasta, motivo) "
                "VALUES (:fecha_desde, :fecha_hasta, :motivo)"
            ),
            dict(b),
        )

    def resumen(c: Mapping[str, Any]) -> dict[str, object]:
        return {k: str(v) for k, v in c.items() if k not in ("creado_en", "actualizado_en", "creado_por", "actualizado_por")}

    await registrar_auditoria(
        sesion,
        Accion.AGENDA_CONFIGURACION_CAMBIADA,
        "agenda_configuracion",
        None,
        resumen(antes),
        resumen(await configuracion(sesion)),
        sin_empresa=True,
    )


async def reuniones_del_panel(sesion: AsyncSession, *, incluir_canceladas: bool) -> list[dict[str, Any]]:
    """RF-PLAT-074.CA8: «Próximas reuniones» con empresa, plan, persona, hora y estado."""
    filas = await sesion.execute(
        text(
            "SELECT r.id, r.empresa_id, e.nombre_fantasia AS empresa, s.plan_codigo, r.persona_nombre, r.persona_correo, "
            "r.inicia_en, r.termina_en, r.estado, r.revision, r.solicitud_plan_pago_id FROM abasto.reunion r "
            "JOIN abasto.empresa e ON e.id = r.empresa_id JOIN abasto.solicitud_plan_pago s ON s.id = r.solicitud_plan_pago_id "
            "WHERE (:todas OR r.estado = 'agendada') AND r.termina_en > now() - interval '1 day' ORDER BY r.inicia_en"
        ),
        {"todas": incluir_canceladas},
    )
    return [dict(f) for f in filas.mappings()]
