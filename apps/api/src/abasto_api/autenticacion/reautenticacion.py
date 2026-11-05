"""Reautenticación para las acciones sensibles (06 RF-SEG-012.CA2 y CA3; D15).

Sin 2FA en la versión 1 (C3), la reautenticación es haber vuelto a escribir la contraseña (o haber vuelto a entrar con Google)
dentro de `reautenticacion_vigencia_minutos`. El instante viaja en el token firmado (`reauth_en`) y se guarda en el `detalle` de
la auditoría de la acción como `reautenticado_en`.
"""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from fastapi import Request

from abasto_api.autenticacion.contexto import ContextoSolicitud
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.tipos import ZONA_SANTIAGO


def verificar_reautenticacion(contexto: ContextoSolicitud, vigencia_minutos: int, ahora: datetime | None = None) -> datetime:
    """`reauth_en` si es de hace `vigencia_minutos` o menos; si falta o es más antiguo, 403 `REAUTENTICACION_REQUERIDA`."""
    instante = contexto.reauth_en
    momento = ahora if ahora is not None else datetime.now(UTC)
    if instante is None or momento - instante > timedelta(minutes=vigencia_minutos):
        raise ErrorAbasto(CodigoError.REAUTENTICACION_REQUERIDA)
    return instante


def exigir_reautenticacion() -> Callable[[Request], Awaitable[datetime]]:
    """Dependencia de FastAPI: exige una reautenticación vigente (vigencia de `ClavesSolicitud`) y devuelve su instante."""

    async def dependencia(solicitud: Request) -> datetime:
        claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
        return verificar_reautenticacion(
            solicitud.state.contexto_solicitud, claves.reautenticacion_vigencia_minutos, datetime.now(UTC)
        )

    return dependencia


def detalle_reautenticacion(instante: datetime) -> dict[str, str]:
    """Lo que se suma al `detalle` de `registrar_auditoria`: `reautenticado_en` en America/Santiago, con segundos."""
    return {"reautenticado_en": instante.astimezone(ZONA_SANTIAGO).isoformat(timespec="seconds")}
