"""El catálogo de eventos de aviso: 01 §7.2 (entrega por defecto) y 00 §10.3 (a quién avisa cada uno) (Tarea 7 de B1, T7-h).

Son los 45 eventos de dominio. De cada uno están los destinos, si el correo sale por defecto y si es obligatorio (el correo no se
puede apagar). `correo.enviar` necesita saber si un evento es obligatorio: con la empresa suspendida o por eliminar, esos avisos
siguen saliendo a los Administradores (01 RF-PLAT-113.CA3). Una prueba compara las dos columnas con el texto de 01 y los nombres
con la tabla de 00.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class Destino(StrEnum):
    """A quiénes avisa un evento. Los tres últimos no se pueden resolver todavía (B2 y B10)."""

    ADMINISTRADORES = "administradores"
    COMPRADORES = "compradores"
    USUARIOS_DE_LA_EMPRESA = "usuarios_de_la_empresa"
    ENCARGADOS_DE_SUCURSALES = "encargados_de_sucursales"
    PERSONAS = "personas"
    SUPER_ADMIN = "super_admin"
    ADMINISTRADORES_DE_EMPRESAS_DEL_USUARIO = "administradores_de_empresas_del_usuario"
    DEMAS_ADMINISTRADORES_DE_EMPRESAS_DEL_USUARIO = "demas_administradores_de_empresas_del_usuario"
    SEGUN_QUIEN_MOVIO = "segun_quien_movio"


DESTINOS_NO_DISPONIBLES = frozenset(
    {
        Destino.ADMINISTRADORES_DE_EMPRESAS_DEL_USUARIO,
        Destino.DEMAS_ADMINISTRADORES_DE_EMPRESAS_DEL_USUARIO,
        Destino.SEGUN_QUIEN_MOVIO,
    }
)
"""Destinos de eventos de cuenta y de solicitudes de plan: llegan en B2 y en B10."""


class ErrorEventoDesconocido(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 7
    """El evento no está en el catálogo (la lista es cerrada, 00 §10.3)."""


class DestinoNoDisponible(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 7
    """El evento tiene un destino que B1 no puede resolver. Dice el evento, nunca datos de una persona."""


@dataclass(frozen=True)
class EventoAviso:
    """Un evento del catálogo."""

    evento: str
    destinos: tuple[Destino, ...]
    correo_por_defecto: bool
    obligatorio: bool


_A = Destino.ADMINISTRADORES
_C = Destino.COMPRADORES
_E = Destino.ENCARGADOS_DE_SUCURSALES
_P = Destino.PERSONAS
_U = Destino.USUARIOS_DE_LA_EMPRESA
_S = Destino.SUPER_ADMIN

# (evento, destinos, correo por defecto, obligatorio): los destinos de 00 §10.3 y 01 §7.2; las dos últimas columnas, de 01 §7.2.
_FILAS: tuple[tuple[str, tuple[Destino, ...], bool, bool], ...] = (
    ("carga.aceptada", (_P,), False, False),
    ("carga.rechazada", (_P,), True, False),
    ("carga.en_cuarentena", (_P, _A, _C), True, False),
    ("carga.inicial_completa", (_A,), True, False),
    ("datos.antiguos", (_A, _C, _E), True, False),
    ("carga.esperando_mapeo", (_A, _C), True, False),
    ("conector.correo_rechazado", (_A,), True, True),
    ("corrida.exitosa", (_U,), False, False),
    ("corrida.fallida", (_U, _S), True, False),
    ("oc.por_aprobar", (_A,), True, False),
    ("oc.aprobada", (_P,), True, False),
    ("oc.rechazada", (_P,), True, False),
    ("oc.atrasada", (_A, _C, _E), True, False),
    ("oc.envio_fallido", (_P,), True, True),
    ("oc.correo_pausado", (_A, _S), True, True),
    ("oc.recepcion_registrada", (_P,), False, False),
    ("oc.recepcion_por_confirmar", (_E, _P), False, False),
    ("traslado.enviado", (_E,), True, False),
    ("traslado.con_diferencia", (_A, _C), True, False),
    ("traslado.atrasado", (_A, _C, _E), True, False),
    ("solicitud.creada", (_A, _C), True, False),
    ("solicitud.resuelta", (_E,), True, False),
    ("linea_base.lista_para_congelar", (_A,), True, False),
    ("propuesta.creada", (_P,), False, False),
    ("proveedor.plazo_mayor", (_A, _C), False, False),
    ("ia.tope_cercano", (_A,), True, False),
    ("ia.tope_alcanzado", (_A, _S), True, False),
    ("empresa.creada", (_S,), False, False),
    ("empresa.sin_carga", (_S,), True, False),
    ("empresa.limite_alcanzado", (_A, _S), True, False),
    ("empresa.plan_cambiado", (_A,), True, True),
    ("empresa.suspendida", (_A,), True, True),
    ("empresa.reactivada", (_A,), True, True),
    ("empresa.borrado_programado", (_A, _S), True, True),
    ("empresa.borrado_cancelado", (_A, _S), True, True),
    ("empresa.borrado_fallido", (_S,), True, True),
    ("invitacion.aceptada", (_P,), False, False),
    ("solicitud_plan.creada", (_S,), True, True),
    ("solicitud_plan.actualizada", (Destino.SEGUN_QUIEN_MOVIO,), True, True),
    ("acceso_soporte.solicitado", (_A,), True, True),
    ("acceso_soporte.autorizado", (_A, _S), True, True),
    ("acceso_soporte.terminado", (_A, _S), True, True),
    ("usuario.2fa_restablecida", (Destino.ADMINISTRADORES_DE_EMPRESAS_DEL_USUARIO,), True, True),
    ("usuario.cambio_correo_pedido", (Destino.DEMAS_ADMINISTRADORES_DE_EMPRESAS_DEL_USUARIO,), True, True),
    ("usuario.correo_cambiado", (Destino.ADMINISTRADORES_DE_EMPRESAS_DEL_USUARIO,), True, True),
)

CATALOGO: Mapping[str, EventoAviso] = {fila[0]: EventoAviso(*fila) for fila in _FILAS}
"""Los 45 eventos de 01 §7.2, por nombre."""

SOLO_BANDEJA: frozenset[str] = frozenset({"oc.recepcion_por_confirmar"})
"""Eventos que solo quedan en la bandeja del panel: nunca piden correo (ni se ofrecen en las preferencias de correo), aunque el
plan mande avisos por correo. La pregunta de recepción no sale por correo ni WhatsApp (04 RF-COM-035.CA4)."""


def verificar_destinos(evento: str) -> EventoAviso:
    """La definición del evento. Lanza `ErrorEventoDesconocido` si no está y `DestinoNoDisponible` si un destino llega después."""
    definicion = CATALOGO.get(evento)
    if definicion is None:
        raise ErrorEventoDesconocido(f"El evento {evento} no está en el catálogo de avisos.")
    if DESTINOS_NO_DISPONIBLES.intersection(definicion.destinos):
        raise DestinoNoDisponible(f"El evento {evento} tiene destinatarios que llegan en B2 y B10.")
    return definicion
