"""Estado del canal WhatsApp para el panel del fundador (B10): webhooks, mensajes enviados y últimos errores.

Solo guarda instantes, contadores y códigos de error (`WHATSAPP_400`, el `error.code` numérico de Meta, `FIRMA_INVALIDA`...):
nunca el número, el texto, la plantilla con sus variables ni la referencia.

TODO(definitiva): vive en la memoria de cada proceso (la API y el trabajador llevan cada uno el suyo y se pierde al reiniciar);
en la nube pasa a una tabla de plataforma o a las métricas del proveedor.
"""

from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Final

MAX_ERRORES: Final = 20


@dataclass
class EstadoWhatsapp:
    ultimo_webhook_en: datetime | None = None
    webhooks_validos: int = 0
    webhooks_rechazados: int = 0
    vinculos: int = 0
    salidas: int = 0
    enviados: int = 0
    errores: deque[tuple[datetime, str]] = field(default_factory=lambda: deque(maxlen=MAX_ERRORES))

    def webhook(self, *, valido: bool) -> None:
        if valido:
            self.ultimo_webhook_en = datetime.now(UTC)
            self.webhooks_validos += 1
        else:
            self.webhooks_rechazados += 1
            self.error("FIRMA_INVALIDA")

    def error(self, codigo: str) -> None:
        self.errores.appendleft((datetime.now(UTC), codigo[:60]))

    def reiniciar(self) -> None:
        """Solo para las pruebas."""
        self.__init__()  # type: ignore[misc]


ESTADO: Final = EstadoWhatsapp()
