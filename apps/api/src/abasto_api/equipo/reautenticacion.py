"""La reautenticación de las acciones de equipo (06 RF-SEG-012.CA1; D15; T12-3; Tarea 12 de B1).

La ruta calcula `Reautenticacion.de(...)` con la regla de la Tarea 10 y se la pasa al servicio, que decide si la acción la
exige: depende del cuerpo y del rol actual de la membresía, así que se evalúa con las filas ya bloqueadas.
"""

from dataclasses import dataclass
from datetime import datetime

from abasto_api.autenticacion.contexto import ContextoSolicitud
from abasto_api.autenticacion.reautenticacion import detalle_reautenticacion, verificar_reautenticacion_con_codigo
from abasto_api.claves import ClavesSolicitud
from abasto_api.errores import CodigoError, ErrorAbasto


@dataclass(frozen=True)
class Reautenticacion:
    """Si la persona se reautenticó dentro de la vigencia, y cuándo.

    Con la regla de B10 (`verificar_reautenticacion_con_codigo`): quien tiene la segunda clave activa, o debe tenerla, confirma
    con el código de su app; los demás, con la contraseña (o volviendo a entrar con Google)."""

    vigente: bool
    en: datetime | None
    error: ErrorAbasto | None = None

    @classmethod
    def de(
        cls, identidad: ContextoSolicitud, claves: ClavesSolicitud, ahora: datetime, *, obligatoria: bool = False
    ) -> Reautenticacion:
        try:
            instante, _metodo = verificar_reautenticacion_con_codigo(
                identidad, claves.reautenticacion_vigencia_minutos, obligatoria, ahora
            )
        except ErrorAbasto as error:
            return cls(vigente=False, en=None, error=error)
        return cls(vigente=True, en=instante)

    def exigir(self) -> None:
        """403 `REAUTENTICACION_REQUERIDA` (con `detalle.metodo`) si no hay una reautenticación vigente."""
        if not self.vigente:
            raise self.error or ErrorAbasto(CodigoError.REAUTENTICACION_REQUERIDA)

    def detalle(self) -> dict[str, str]:
        """`{"reautenticado_en": ...}` en America/Santiago, con segundos, para el `detalle` de la auditoría."""
        assert self.en is not None, "se audita solo después de exigir una reautenticación vigente"
        return detalle_reautenticacion(self.en)
