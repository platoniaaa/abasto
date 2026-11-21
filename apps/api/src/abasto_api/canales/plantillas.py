"""Las plantillas de WhatsApp que usa el envío (B10). Son exactamente las de `infra/whatsapp/plantillas.json`, el archivo que se
manda a aprobación de Meta con `infra/whatsapp/registrar_plantillas.py`; `infra/whatsapp/pruebas/test_plantillas.py` falla si
el nombre, la categoría, el idioma, la cantidad de variables o los botones no calzan.

Un mensaje que inicia Abasto solo sale por plantilla aprobada. Las respuestas dentro de las 24 horas siguientes a un mensaje de la
persona (la bienvenida al vincular, la confirmación de «salir») van como texto libre (`plantilla=None` en `MensajeCanal`).
"""

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Plantilla:
    nombre: str
    categoria: str
    variables: int
    respuestas_rapidas: tuple[str, ...] = ()
    """El prefijo del `payload` de cada botón de respuesta rápida, en orden (`dale:<referencia>`, `no:<referencia>`)."""
    copiar_codigo: bool = False
    """Plantilla de autenticación con botón «Copiar código»: el código va también como parámetro del botón."""


IDIOMA: Final = "es"
"""Meta no ofrece `es_CL`; las plantillas van en español (`es`)."""

APROBACION_OC: Final = Plantilla("abastin_aprobacion_oc", "UTILITY", 4, ("dale", "no"))
RESUMEN_MATUTINO: Final = Plantilla("abastin_resumen_matutino", "UTILITY", 3)
ORDEN_ATRASADA: Final = Plantilla("abastin_orden_atrasada", "UTILITY", 4)
NOVEDAD_OC: Final = Plantilla("abastin_novedad_oc", "UTILITY", 3)
CODIGO_VINCULACION: Final = Plantilla("abastin_codigo_vinculacion", "AUTHENTICATION", 1, copiar_codigo=True)
OC_PROVEEDOR: Final = Plantilla("abastin_oc_proveedor", "UTILITY", 6)

TODAS: Final = {
    p.nombre: p for p in (APROBACION_OC, RESUMEN_MATUTINO, ORDEN_ATRASADA, NOVEDAD_OC, CODIGO_VINCULACION, OC_PROVEEDOR)
}
