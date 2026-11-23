"""El mensaje de correo, el resultado de enviarlo y los errores del adaptador (06 RF-ARQ-010; Tarea 7 de B1).

Un `ErrorCorreo` lleva solo su código: nunca una dirección, un enlace ni un texto del proveedor (06 RF-API-021.CA6), porque el
mensaje de una excepción termina en los registros y en el monitoreo.
"""

from dataclasses import dataclass, field
from typing import ClassVar, Literal
from uuid import UUID


@dataclass(frozen=True)
class Adjunto:
    """Un archivo adjunto (el PDF y el Excel de la OC). El contenido nunca va a un registro."""

    nombre: str
    tipo: str
    contenido: bytes = field(repr=False)


@dataclass(frozen=True)
class MensajeCorreo:
    """Un correo listo para enviar. `entidad`, `entidad_id` y `empresa_id` solo describen a qué pertenece."""

    plantilla: str
    destinatario: str
    asunto: str
    texto: str
    html: str
    enlaces: tuple[str, ...] = ()
    entidad: str | None = None
    entidad_id: UUID | None = None
    empresa_id: UUID | None = None
    clave_idempotencia: str | None = None
    adjuntos: tuple[Adjunto, ...] = ()
    responder_a: str | None = None
    """El correo de quien envía la OC: las respuestas del proveedor le llegan a esa persona (04 RF-COM-011.CA2)."""
    empresa_nombre: str | None = None
    """Nombre de la empresa cliente: va en el remitente de los pedidos («<Empresa> vía Abasto»), saneado."""
    baja: str | None = None
    """El enlace firmado de «dejar de recibir este tipo»: va en `List-Unsubscribe` (RFC 8058). Solo los correos no esenciales."""

    def __post_init__(self) -> None:
        from abasto_api.correo.plantillas import CATEGORIA_OPCIONAL  # noqa: PLC0415 -- evita un ciclo de importación

        if self.baja is not None and self.plantilla not in CATEGORIA_OPCIONAL:
            raise ValueError(f"La plantilla {self.plantilla} es esencial: no lleva enlace de baja.")


@dataclass(frozen=True)
class ResultadoEnvio:
    """Lo que devuelve el adaptador: `enviado` (con el id del proveedor) o `suprimido_en_pruebas` (nada salió)."""

    estado: Literal["enviado", "suprimido_en_pruebas"]
    proveedor_mensaje_id: str | None


class ErrorCorreo(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 7
    """Un envío falló. `codigo` es lo único que dice el mensaje."""

    CODIGO: ClassVar[str] = "ERROR_DE_CORREO"

    def __init__(self, codigo: str | None = None) -> None:
        self.codigo: str = codigo or type(self).CODIGO
        super().__init__(self.codigo)


class ErrorDestinatario(ErrorCorreo):
    """El destinatario no es una sola dirección simple."""

    CODIGO = "DESTINATARIO_INVALIDO"


class ErrorEnvioTemporal(ErrorCorreo):
    """Una falla que puede pasar sola: se reintenta con las esperas de 06 RF-ARQ-010.CA4."""

    CODIGO = "ENVIO_TEMPORAL"


class ErrorEnvioPermanente(ErrorCorreo):
    """Una falla que reintentar no arregla."""

    CODIGO = "ENVIO_PERMANENTE"


class ErrorProveedorNoDisponible(ErrorEnvioPermanente):
    """No hay proveedor de correo en este ambiente (el real llega en la fase nube de B1, D18)."""

    CODIGO = "PROVEEDOR_NO_DISPONIBLE"


class ErrorBuzon(ErrorEnvioTemporal):
    """El buzón de archivos no se pudo escribir."""

    CODIGO = "BUZON_NO_ESCRIBIBLE"
