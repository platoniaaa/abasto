"""Correos de la contratación al fundador y al cliente (01 RF-PLAT-073.CA4; decisión del fundador del 18-11-2026).

Cada cambio de una solicitud o de la contratación (contratar, retirar, agendar, integrar, activar, descartar, confirmar la
transferencia, suspender, reactivar, bajar de plan, cambiar condiciones) manda la plantilla `contratacion` a los super-admin y
al cliente (el correo de contacto de la solicitud, o los Administradores de la empresa). Se manda después de confirmar la
transacción y a lo mejor posible: si el buzón falla, el cambio ya quedó y solo se registra el tipo del error.

TODO(definitiva): pasar por la cola `correo.enviar` con su fila de `envio_correo` y sus reintentos (06 RF-ARQ-010), en vez de
llamar al adaptador desde la ruta.
"""

from collections.abc import Sequence
from uuid import UUID

from fastapi import Request
from sqlalchemy import text

from abasto_api.bd.adaptador import sesion_de_plataforma
from abasto_api.correo.dependencias import adaptador_de_correo
from abasto_api.correo.mensaje import MensajeCorreo
from abasto_api.correo.plantillas import renderizar
from abasto_api.registros import obtener_registrador
from abasto_api.solicitud import solicitud_o_nueva
from abasto_api.trabajos.contexto import contexto_de_plataforma_de_trabajo

PLANTILLA = "contratacion"
_REGISTRO = obtener_registrador("api")
_EMPRESA = text("SELECT nombre_fantasia FROM abasto.empresa WHERE id = :e")
_FUNDADORES = text("SELECT correo FROM abasto.usuario WHERE es_super_admin AND eliminado_en IS NULL ORDER BY correo")
_ADMINISTRADORES = text(
    "SELECT u.correo FROM abasto.membresia m JOIN abasto.usuario u ON u.id = m.usuario_id "
    "WHERE m.empresa_id = :e AND m.estado = 'activa' AND m.rol = 'administrador' AND u.eliminado_en IS NULL "
    "ORDER BY u.correo"
)


FALTA_PAGO_CONTACTO = "Falta tu pago; un Administrador puede verlo en Plan y soporte."
FALTA_PAGO_ADMINISTRADOR = "Falta tu pago: el monto y los datos para transferir están en Plan y soporte."
"""Los datos del banco van solo en el correo del ciclo a los Administradores y en la pantalla, nunca al contacto."""

Aviso = tuple[str, str, str]
"""(destinatario, título, detalle)."""


async def _mandar(
    solicitud: Request, empresa_id: UUID, empresa: str, avisos: Sequence[Aviso], entidad: str, entidad_id: UUID | None
) -> None:
    """Uno por dirección (si se repite, el último). Un destinatario que falla no detiene a los demás; se registra cuántos."""
    adaptador = adaptador_de_correo(solicitud)
    por_direccion = {destinatario.lower(): (destinatario, titulo, detalle) for destinatario, titulo, detalle in avisos}
    errores: list[str] = []
    for destinatario, titulo, detalle in por_direccion.values():
        try:
            asunto, cuerpo, html = renderizar(PLANTILLA, {"titulo": titulo, "empresa": empresa, "detalle": detalle})
            await adaptador.enviar(
                MensajeCorreo(
                    plantilla=PLANTILLA,
                    destinatario=destinatario,
                    asunto=asunto,
                    texto=cuerpo,
                    html=html,
                    entidad=entidad,
                    entidad_id=entidad_id,
                    empresa_id=empresa_id,
                )
            )
        except Exception as error:  # noqa: BLE001 -- el cambio ya está confirmado; los demás destinatarios siguen
            errores.append(type(error).__name__)
    if errores:
        tipos = ", ".join(sorted(set(errores)))
        _REGISTRO.error(f"no se pudo mandar el correo de contratación a {len(errores)} de {len(por_direccion)} ({tipos})")


async def avisar(
    solicitud: Request,
    empresa_id: UUID,
    *,
    al_fundador: str,
    al_cliente: str,
    detalle: str,
    correo_cliente: str | None = None,
    entidad: str = "solicitud_plan_pago",
    entidad_id: UUID | None = None,
) -> None:
    """Un correo al fundador (`al_fundador` es su título) y otro al cliente (`al_cliente`). Nunca lanza."""
    try:
        motor = solicitud.app.state.motores.api
        async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(solicitud_o_nueva())) as sesion:
            empresa = (await sesion.execute(_EMPRESA, {"e": empresa_id})).scalar() or "tu empresa"
            fundadores = [str(c) for c in (await sesion.execute(_FUNDADORES)).scalars()]
            clientes = (
                [correo_cliente]
                if correo_cliente
                else [str(c) for c in (await sesion.execute(_ADMINISTRADORES, {"e": empresa_id})).scalars()]
            )
        avisos = [(c, al_cliente, detalle) for c in clientes] + [(c, al_fundador, detalle) for c in fundadores]
        await _mandar(solicitud, empresa_id, str(empresa), avisos, entidad, entidad_id)
    except Exception as error:  # noqa: BLE001 -- el cambio ya está confirmado; el correo es un aviso
        _REGISTRO.error(f"no se pudo mandar el correo de contratación ({type(error).__name__})")


_DE_LA_SOLICITUD = text(
    "SELECT s.empresa_id, s.contacto_correo, e.nombre_fantasia AS empresa FROM abasto.solicitud_plan_pago s "
    "JOIN abasto.empresa e ON e.id = s.empresa_id WHERE s.id = :id"
)


async def avisar_solicitud(
    solicitud: Request,
    solicitud_id: UUID,
    *,
    al_fundador: str,
    al_cliente: str,
    detalle: str,
    administradores_avisados: bool | None = None,
    falta_pago: bool = False,
    al_contacto: bool = True,
) -> None:
    """`avisar` para un paso del panel sobre una solicitud: el cliente es su correo de contacto. Nunca lanza.

    Si el paso también manda un correo del ciclo a los Administradores, `administradores_avisados` dice si quedó en la cola: con
    `True` no reciben otro (tampoco el contacto que es Administrador); con `False` reciben este aviso en su lugar. Con
    `falta_pago` el aviso lo dice, sin los datos del banco. Sin `al_contacto`, el contacto que no es Administrador no lo recibe.
    """
    try:
        motor = solicitud.app.state.motores.api
        async with sesion_de_plataforma(motor, contexto_de_plataforma_de_trabajo(solicitud_o_nueva())) as sesion:
            fila = (await sesion.execute(_DE_LA_SOLICITUD, {"id": solicitud_id})).first()
            if fila is None:
                return
            fundadores = [str(c) for c in (await sesion.execute(_FUNDADORES)).scalars()]
            administradores = [str(c) for c in (await sesion.execute(_ADMINISTRADORES, {"e": fila.empresa_id})).scalars()]
        contacto = str(fila.contacto_correo)
        avisos: list[Aviso] = []
        es_administrador = contacto.lower() in {c.lower() for c in administradores}
        if al_contacto and (administradores_avisados is None or not es_administrador):
            avisos.append((contacto, al_cliente, f"{detalle} {FALTA_PAGO_CONTACTO}" if falta_pago else detalle))
        if administradores_avisados is False:
            para_ellos = f"{detalle} {FALTA_PAGO_ADMINISTRADOR}" if falta_pago else detalle
            avisos += [(c, al_cliente, para_ellos) for c in administradores]
        avisos += [(c, al_fundador, detalle) for c in fundadores]
        await _mandar(solicitud, UUID(str(fila.empresa_id)), str(fila.empresa), avisos, "solicitud_plan_pago", solicitud_id)
    except Exception as error:  # noqa: BLE001 -- el cambio ya está confirmado; el correo es un aviso
        _REGISTRO.error(f"no se pudo mandar el correo de contratación ({type(error).__name__})")
