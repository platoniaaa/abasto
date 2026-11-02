"""La excepción con la que el código de la API emite un error del catálogo (07 RF-API-003)."""

from collections.abc import Mapping, Sequence

from pydantic import BaseModel, ConfigDict

from abasto_api.errores.catalogo import MENSAJE_POR_DEFECTO, SERVICIOS_NO_DISPONIBLES, CodigoCampo, CodigoError


class CampoInvalido(BaseModel):
    """Un campo de la solicitud que no es válido: su ruta JSON, qué falla y qué decirle a la persona."""

    model_config = ConfigDict(frozen=True)

    campo: str
    codigo: CodigoCampo
    mensaje: str


class ErrorAbasto(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 10
    """Un error con código del catálogo. Los manejadores lo convierten en el cuerpo único `{"error": {...}}`.

    `mensaje` es el texto para la persona; si falta, se usa el del código (`MENSAJE_POR_DEFECTO`) y, si el código no tiene uno,
    se lanza `ValueError`; también si un `SERVICIO_NO_DISPONIBLE` no trae `detalle.servicio`. `alertar` pide que el monitoreo
    reciba el error aunque no sea un 500. Los textos nunca llevan SQL, trazas ni nombres de tablas.
    """

    def __init__(
        self,
        codigo: CodigoError,
        mensaje: str | None = None,
        detalle: Mapping[str, object] | None = None,
        campos: Sequence[CampoInvalido] = (),
        reintentar_en_segundos: int | None = None,
        alertar: bool = False,
    ) -> None:
        if mensaje is None and codigo not in MENSAJE_POR_DEFECTO:
            raise ValueError(f"El código {codigo.value} no tiene un mensaje por defecto: pasa `mensaje`.")
        if codigo is CodigoError.SERVICIO_NO_DISPONIBLE and (detalle or {}).get("servicio") not in SERVICIOS_NO_DISPONIBLES:
            raise ValueError(
                "SERVICIO_NO_DISPONIBLE exige `detalle.servicio`: base, almacenamiento, ia o correo (RF-API-003.CA7)."
            )
        super().__init__(codigo.value)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalle: dict[str, object] = dict(detalle or {})
        self.campos: tuple[CampoInvalido, ...] = tuple(campos)
        self.reintentar_en_segundos = reintentar_en_segundos
        self.alertar = alertar
        if mensaje is None:
            self.texto("")  # falla ahora, y no al responder, si al `detalle` le falta una clave de la plantilla

    def texto(self, traza_id: str) -> str:
        """El mensaje para la persona; una plantilla se completa con `traza_id` (como `solicitud_id`) y el `detalle`."""
        if self.mensaje is not None:
            return self.mensaje
        plantilla = MENSAJE_POR_DEFECTO[self.codigo]
        try:
            return plantilla.format(**{**self.detalle, "solicitud_id": traza_id})
        except KeyError as falta:
            raise ValueError(f"El detalle de {self.codigo.value} no trae {falta.args[0]!r}, que usa su mensaje.") from None
