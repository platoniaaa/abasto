"""Reautenticación para las acciones sensibles (06 RF-SEG-012.CA2 y CA3; D15).

Hasta B10 (C3), la reautenticación es haber vuelto a escribir la contraseña (o haber vuelto a entrar con Google)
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


# ---------------------------------------------------------------------------------------- B10: reautenticación con código

METODO_CODIGO = "codigo"
METODO_CONTRASENA = "contrasena"
ROL_ADMINISTRADOR = "administrador"
TEXTO_PIDE_CODIGO = "Escribe el código de tu app de segunda clave para confirmar esta acción."


def exige_codigo(contexto: ContextoSolicitud, obligatoria: bool) -> bool:
    """Quien tiene la segunda clave (o debe tenerla) confirma con el código de su app, no con la contraseña (06 RF-SEG-012).

    Tenerla es haber verificado un código en esta sesión (`mfa`) o tenerla encendida en la cuenta (`segundo_factor_activo`): quien
    la activó por su cuenta y entró con Google, que no pide el código, tampoco confirma con la contraseña (revisión A7)."""
    if contexto.mfa or contexto.segundo_factor_activo:
        return True
    return obligatoria and (contexto.es_super_admin or str(contexto.contexto.rol) == ROL_ADMINISTRADOR)


def verificar_reautenticacion_con_codigo(
    contexto: ContextoSolicitud, vigencia_minutos: int, obligatoria: bool, ahora: datetime | None = None
) -> tuple[datetime, str]:
    """El instante y el método de una reautenticación vigente para una acción delicada (B10).

    Vale un código TOTP (o de respaldo) verificado en la sesión hace `vigencia_minutos` o menos (`mfa_en`). Sin segunda clave, y
    si no se la exige, vale también la contraseña escrita de nuevo (`reauth_en`). Si no, 403 `REAUTENTICACION_REQUERIDA` con
    `detalle.metodo` = `codigo` o `contrasena`, para que la web pida lo que corresponde.
    """
    momento = ahora if ahora is not None else datetime.now(UTC)
    limite = timedelta(minutes=vigencia_minutos)
    if contexto.mfa_en is not None and momento - contexto.mfa_en <= limite:
        return contexto.mfa_en, METODO_CODIGO
    con_codigo = exige_codigo(contexto, obligatoria)
    if not con_codigo and contexto.reauth_en is not None and momento - contexto.reauth_en <= limite:
        return contexto.reauth_en, METODO_CONTRASENA
    raise ErrorAbasto(
        CodigoError.REAUTENTICACION_REQUERIDA,
        mensaje=TEXTO_PIDE_CODIGO if con_codigo else None,
        detalle={"metodo": METODO_CODIGO if con_codigo else METODO_CONTRASENA},
    )


def segunda_clave_obligatoria(solicitud: Request) -> bool:
    """Si la configuración de la API exige la segunda clave (`ABASTO_2FA_OBLIGATORIA`)."""
    return bool(getattr(getattr(solicitud.app.state, "config", None), "segunda_clave_obligatoria", False))


def exigir_reautenticacion_con_codigo() -> Callable[[Request], Awaitable[datetime]]:
    """Dependencia de FastAPI de las acciones delicadas de B10: cambiar canales, monto máximo, credenciales de integraciones,
    precios del panel y restablecer la segunda clave de otra persona. Deja el método en `solicitud.state.reautenticado_con`."""

    async def dependencia(solicitud: Request) -> datetime:
        claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
        instante, metodo = verificar_reautenticacion_con_codigo(
            solicitud.state.contexto_solicitud, claves.reautenticacion_vigencia_minutos, segunda_clave_obligatoria(solicitud)
        )
        solicitud.state.reautenticado_con = metodo
        solicitud.state.reautenticado_en = instante
        return instante

    return dependencia
