"""La reautenticación de las acciones de equipo (06 RF-SEG-012.CA1; D15; T12-3; Tarea 12 de B1).

La ruta calcula `Reautenticacion.de(...)` con la regla de la Tarea 10 y se la pasa al servicio, que decide si la acción la
exige: depende del cuerpo y del rol actual de la membresía, así que se evalúa con las filas ya bloqueadas.
"""

from dataclasses import dataclass
from datetime import datetime

from abasto_api.autenticacion.contexto import ContextoSolicitud
from abasto_api.autenticacion.reautenticacion import detalle_reautenticacion
from abasto_api.claves import ClavesSolicitud
from abasto_api.cuentas.sesion import reautenticacion_vigente
from abasto_api.errores import CodigoError, ErrorAbasto


@dataclass(frozen=True)
class Reautenticacion:
    """Si la persona volvió a escribir su contraseña (o a entrar con Google) dentro de la vigencia, y cuándo."""

    vigente: bool
    en: datetime | None

    @classmethod
    def de(cls, identidad: ContextoSolicitud, claves: ClavesSolicitud, ahora: datetime) -> Reautenticacion:
        return cls(vigente=reautenticacion_vigente(identidad.reauth_en, claves, ahora), en=identidad.reauth_en)

    def exigir(self) -> None:
        """403 `REAUTENTICACION_REQUERIDA` si no hay una reautenticación vigente."""
        if not self.vigente:
            raise ErrorAbasto(CodigoError.REAUTENTICACION_REQUERIDA)

    def detalle(self) -> dict[str, str]:
        """`{"reautenticado_en": ...}` en America/Santiago, con segundos, para el `detalle` de la auditoría."""
        assert self.en is not None, "se audita solo después de exigir una reautenticación vigente"
        return detalle_reautenticacion(self.en)
