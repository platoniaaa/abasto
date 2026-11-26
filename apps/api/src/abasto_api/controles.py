"""El orden único de los controles de cada ruta y las listas de dependencias que lo aplican (07 RF-API-007.CA1; D35).

Cada ruta aplica los controles siempre en el mismo orden y responde con el primero que falla. Las dependencias de FastAPI de una
lista corren en el orden en que están escritas, y el cuerpo (422) lo valida FastAPI después de todas ellas; la revisión (412), el
estado de la entidad (409) y el límite del plan (409) van dentro de la ruta.

La tasa general por usuario va justo después de la sesión (necesita al usuario y debe frenar antes de leer la base); las tasas por
empresa van como dependencia de su ruta, después del permiso; la reautenticación incondicional va después del permiso, y la que
depende del cuerpo (dar el rol Administrador, Tarea 12) se comprueba después del cuerpo y antes de la revisión.
"""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING

from fastapi import params

from abasto_api.permisos import Accion, exigir_permiso

if TYPE_CHECKING:
    from abasto_api.autenticacion.contexto import EstadoEmpresa


class Control(StrEnum):
    """Cada control de una ruta, en el orden de `ORDEN_DE_CONTROLES`."""

    SESION = "sesion"
    TASA = "tasa"
    SEGUNDO_FACTOR = "segundo_factor"
    TERMINOS = "terminos"
    EMPRESA_ACTIVA = "empresa_activa"
    ESTADO_EMPRESA = "estado_empresa"
    FUNCION_PLAN = "funcion_plan"
    PERMISO = "permiso"
    REAUTENTICACION = "reautenticacion"
    EXISTENCIA = "existencia"
    ENCABEZADOS = "encabezados"
    CUERPO = "cuerpo"
    REVISION = "revision"
    ESTADO_ENTIDAD = "estado_entidad"
    LIMITE_PLAN = "limite_plan"


ORDEN_DE_CONTROLES: tuple[Control, ...] = tuple(Control)

ETIQUETA_07: Mapping[Control, str] = MappingProxyType(
    {
        Control.SESION: "sesión (401)",
        Control.SEGUNDO_FACTOR: "segundo factor (403)",
        Control.TERMINOS: "términos pendientes (403)",
        Control.EMPRESA_ACTIVA: "empresa activa o acceso de soporte (403)",
        Control.ESTADO_EMPRESA: "estado de la empresa (403)",
        Control.FUNCION_PLAN: "función del plan (403)",
        Control.PERMISO: "rol, sucursal y solo lectura (403)",
        Control.EXISTENCIA: "existencia (404)",
        Control.ENCABEZADOS: "encabezados `Idempotency-Key` e `If-Match` (428)",
        Control.CUERPO: "cuerpo (422)",
        Control.REVISION: "revisión (412)",
        Control.ESTADO_ENTIDAD: "estado de la entidad (409)",
        Control.LIMITE_PLAN: "límite del plan (409)",
    }
)
"""El texto de cada tramo de 07 RF-API-007.CA1. Sin `TASA` ni `REAUTENTICACION`, que 07 no ubica (D35)."""

CONTROLES_DIFERIDOS: Mapping[Control, str] = MappingProxyType({Control.SEGUNDO_FACTOR: "B10 (C3)"})
"""Controles que existen en el orden pero no se aplican en esta versión, con el bloque que los trae."""


def dependencias_de_empresa(
    accion: Accion,
    *,
    admitir: Mapping[EstadoEmpresa, frozenset[str]] | None = None,
    terminos_pendientes: bool = False,
    funcion: Callable[..., Awaitable[None]] | None = None,
    reautenticar: bool = False,
    existencia: Callable[..., Awaitable[object]] | None = None,
    encabezados: Sequence[Callable[..., Awaitable[object]]] = (),
) -> list[params.Depends]:
    """Las dependencias de una ruta de empresa, en el orden de `ORDEN_DE_CONTROLES`.

    Sesión, tasa, términos, empresa activa y estado (`contexto_de_empresa`, o `contexto_de_empresa_admitiendo(admitir)` si la ruta
    admite empresas en otro estado; con `terminos_pendientes` no exige los términos), función del plan (`funcion`, de la Tarea 9),
    permiso, reautenticación, existencia y encabezados (de la Tarea 9). El cuerpo lo valida FastAPI después;
    revisión, estado de la entidad y límite van en la ruta.
    """
    from fastapi import Depends

    from abasto_api.autenticacion.contexto import contexto_de_empresa, contexto_de_empresa_admitiendo
    from abasto_api.autenticacion.reautenticacion import exigir_reautenticacion_con_codigo

    if admitir is None and not terminos_pendientes:
        contexto: Callable[..., Awaitable[object]] = contexto_de_empresa
    else:
        contexto = contexto_de_empresa_admitiendo(admitir or {}, terminos_pendientes=terminos_pendientes)
    lista: list[params.Depends] = [Depends(contexto)]
    if funcion is not None:
        lista.append(Depends(funcion))
    lista.append(Depends(exigir_permiso(accion)))
    if reautenticar:
        lista.append(Depends(exigir_reautenticacion_con_codigo()))
    if existencia is not None:
        lista.append(Depends(existencia))
    lista.extend(Depends(encabezado) for encabezado in encabezados)
    return lista


def dependencias_de_usuario(*, terminos_pendientes: bool = False) -> list[params.Depends]:
    """Las dependencias de una ruta de usuario sin empresa (rol `usuario`); con `terminos_pendientes` no exige los términos."""
    from fastapi import Depends

    from abasto_api.autenticacion.contexto import contexto_de_usuario, contexto_de_usuario_con_terminos_pendientes

    return [Depends(contexto_de_usuario_con_terminos_pendientes if terminos_pendientes else contexto_de_usuario)]


def dependencias_de_plataforma(accion: Accion, *, reautenticar: bool = False) -> list[params.Depends]:
    """Las dependencias de una ruta del panel: contexto de plataforma, permiso y, si se pide, reautenticación."""
    from fastapi import Depends

    from abasto_api.autenticacion.contexto import contexto_de_plataforma
    from abasto_api.autenticacion.reautenticacion import exigir_reautenticacion_con_codigo

    lista: list[params.Depends] = [Depends(contexto_de_plataforma), Depends(exigir_permiso(accion))]
    if reautenticar:
        lista.append(Depends(exigir_reautenticacion_con_codigo()))
    return lista
