"""La matriz única de permisos por acción y actor (01 §3.5, RF-PLAT-040 y RNF-PLAT-003.CA1; 00 §9; D24).

Hay una sola matriz, `MATRIZ`, y ninguna ruta ni pantalla escribe una regla de permiso fuera de ella
(`infra.ci.importaciones.reglas_de_permiso_fuera_de_la_matriz` lo vigila). La web lee su exportación,
`apps/web/src/lib/permisos.generado.json`, que una prueba de `calidad` compara con la matriz.

Los miembros de `Accion` son una lista cerrada: ninguna otra tarea agrega ni renombra miembros sin cambiar el plan. Una acción
que llegue sin fila (de 02 a 05) se resuelve con la regla por defecto de 01 RF-PLAT-040.CA4 (`construir_matriz`).

Uso: `uv run python -m abasto_api.permisos --exportar` escribe la exportación; `--verificar` sale con 1 si está desactualizada.
"""

import argparse
import json
import sys
from collections.abc import Awaitable, Callable, Mapping
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Any

from fastapi import Request

from abasto_api.bd.adaptador import ContextoC7, RolContexto
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.ubicaciones import RAIZ_API

RAIZ_REPO: Path = RAIZ_API.parents[1]


class Actor(StrEnum):
    """Quién pide la acción, según 01 §3.5: el super-admin (con o sin acceso de soporte) y los tres roles de una empresa."""

    SUPER_ADMIN = "super_admin"
    SOPORTE_L = "soporte_lectura"
    SOPORTE_LE = "soporte_escritura"
    ADMINISTRADOR = "administrador"
    COMPRADOR = "comprador"
    ENCARGADO = "encargado_sucursal"


class TipoAccion(StrEnum):
    """El tipo que decide la regla por defecto de 01 RF-PLAT-040.CA4."""

    APROBACION = "aprobacion"
    GESTION_USUARIOS = "gestion_usuarios"
    AUTORIZACION_SOPORTE = "autorizacion_soporte"
    BORRADO = "borrado"
    OTRA = "otra"


class Accion(StrEnum):
    """Lo que se pide; el nombre es el valor en mayúsculas con `.` cambiado por `_`. Lista cerrada (28)."""

    EMPRESA_VER = "empresa.ver"
    EMPRESA_EDITAR = "empresa.editar"
    SUCURSALES_VER = "sucursales.ver"
    SUCURSALES_GESTIONAR = "sucursales.gestionar"
    USUARIOS_VER = "usuarios.ver"
    USUARIOS_GESTIONAR = "usuarios.gestionar"
    USUARIOS_CONFIRMAR_CAMBIO_CORREO = "usuarios.confirmar_cambio_correo"
    PLAN_VER = "plan.ver"
    SOLICITUD_PLAN_GESTIONAR = "solicitud_plan.gestionar"
    PLATAFORMA_PLANES_GESTIONAR = "plataforma.planes_gestionar"
    PLATAFORMA_EMPRESAS_SUSPENDER = "plataforma.empresas_suspender"
    EMPRESA_EXPORTAR = "empresa.exportar"
    EMPRESA_BORRADO_PEDIR = "empresa.borrado_pedir"
    EMPRESA_BORRADO_CANCELAR = "empresa.borrado_cancelar"
    SOPORTE_AUTORIZAR = "soporte.autorizar"
    AUDITORIA_VER = "auditoria.ver"
    CUENTA_PROPIA = "cuenta.propia"
    PLATAFORMA_PANEL = "plataforma.panel"
    ABASTIN_USAR = "abastin.usar"
    PLATAFORMA_EMPRESAS_VER = "plataforma.empresas_ver"
    PLATAFORMA_ALTA_ASISTIDA = "plataforma.alta_asistida"
    PLATAFORMA_SOLICITUDES_GESTIONAR = "plataforma.solicitudes_gestionar"
    PLATAFORMA_BORRADO_PROGRAMAR = "plataforma.borrado_programar"
    PLATAFORMA_SOPORTE_PEDIR = "plataforma.soporte_pedir"
    PLATAFORMA_AUDITORIA_VER = "plataforma.auditoria_ver"
    PRODUCTOS_VER = "productos.ver"
    PRODUCTOS_EDITAR = "productos.editar"
    PROVEEDORES_VER = "proveedores.ver"
    PROVEEDORES_EDITAR = "proveedores.editar"
    ORDENES_COMPRA_EDITAR = "ordenes_compra.editar"
    ORDENES_COMPRA_APROBAR = "ordenes_compra.aprobar"
    ORDENES_COMPRA_ENVIAR = "ordenes_compra.enviar"
    ORDENES_COMPRA_DESCARGAR_SISTEMA = "ordenes_compra.descargar_sistema"
    RECEPCIONES_REGISTRAR = "recepciones.registrar"
    TRASLADOS_EDITAR = "traslados.editar"
    TRASLADOS_APROBAR = "traslados.aprobar"
    TRASLADOS_DESPACHAR = "traslados.despachar"
    TRASLADOS_RECIBIR = "traslados.recibir"
    MOTOR_VER = "motor.ver"
    MOTOR_EDITAR = "motor.editar"
    EQUIVALENCIAS_EDITAR = "equivalencias.editar"
    NO_REPONER_EDITAR = "no_reponer.editar"
    SOLICITUDES_SUCURSAL_CREAR = "solicitudes_sucursal.crear"
    SOLICITUDES_SUCURSAL_RESOLVER = "solicitudes_sucursal.resolver"
    COMPRAS_CALZADAS_EDITAR = "compras_calzadas.editar"


FILA_DE_01: Mapping[Accion, str] = MappingProxyType(
    {
        Accion.EMPRESA_VER: "Ver datos de la empresa",
        Accion.EMPRESA_EDITAR: "Editar datos de la empresa",
        Accion.SUCURSALES_VER: "Ver sucursales",
        Accion.SUCURSALES_GESTIONAR: "Crear, editar, desactivar, reactivar o eliminar sucursales; asignar bodega central",
        Accion.USUARIOS_VER: "Ver usuarios e invitaciones",
        Accion.USUARIOS_GESTIONAR: ("Invitar, reenviar, revocar; cambiar rol o sucursales; desactivar o reactivar membresías"),
        Accion.USUARIOS_CONFIRMAR_CAMBIO_CORREO: (
            "Confirmar o rechazar el cambio de correo asistido de otro Administrador de la empresa"
        ),
        Accion.PLAN_VER: 'Ver "Plan y uso"',
        Accion.SOLICITUD_PLAN_GESTIONAR: "Pedir o retirar la solicitud de plan Pago",
        Accion.PLATAFORMA_PLANES_GESTIONAR: "Activar Pago, cambiar condiciones, bajar a Gratis",
        Accion.PLATAFORMA_EMPRESAS_SUSPENDER: "Suspender o reactivar la empresa",
        Accion.EMPRESA_BORRADO_PEDIR: "Pedir el borrado de la empresa",
        Accion.EMPRESA_BORRADO_CANCELAR: "Cancelar el borrado",
        Accion.SOPORTE_AUTORIZAR: "Autorizar, rechazar o revocar un acceso de soporte",
        Accion.AUDITORIA_VER: "Ver la auditoría de la empresa",
        Accion.CUENTA_PROPIA: "Bandeja, preferencias y perfil propios",
        Accion.PLATAFORMA_PANEL: (
            "Panel, planes, configuración de plataforma, alertas, alta asistida, restablecer 2FA, cambio de correo asistido"
        ),
        Accion.ABASTIN_USAR: "Usar Abastín y confirmar propuestas",
    }
)
"""La primera celda de cada una de las 18 filas de 01 §3.5, por acción."""

PARCIALES_SA: Mapping[Accion, Accion] = MappingProxyType(
    {
        Accion.EMPRESA_VER: Accion.PLATAFORMA_EMPRESAS_VER,
        Accion.SUCURSALES_VER: Accion.PLATAFORMA_EMPRESAS_VER,
        Accion.USUARIOS_VER: Accion.PLATAFORMA_EMPRESAS_VER,
        Accion.PLAN_VER: Accion.PLATAFORMA_EMPRESAS_VER,
        Accion.USUARIOS_GESTIONAR: Accion.PLATAFORMA_ALTA_ASISTIDA,
        Accion.SOLICITUD_PLAN_GESTIONAR: Accion.PLATAFORMA_SOLICITUDES_GESTIONAR,
        Accion.EMPRESA_BORRADO_PEDIR: Accion.PLATAFORMA_BORRADO_PROGRAMAR,
        Accion.SOPORTE_AUTORIZAR: Accion.PLATAFORMA_SOPORTE_PEDIR,
        Accion.AUDITORIA_VER: Accion.PLATAFORMA_AUDITORIA_VER,
    }
)
"""Las celdas parciales del super-admin en 01 §3.5 ("Resumen de la ficha", "Solo los Administradores", "En el panel", ...) no dan
la acción de empresa: se modelan como acciones de plataforma. Cada acción de empresa apunta aquí a la que le toca."""

TIPO: Mapping[Accion, TipoAccion] = MappingProxyType(
    {
        Accion.USUARIOS_GESTIONAR: TipoAccion.GESTION_USUARIOS,
        Accion.USUARIOS_CONFIRMAR_CAMBIO_CORREO: TipoAccion.GESTION_USUARIOS,
        Accion.SOPORTE_AUTORIZAR: TipoAccion.AUTORIZACION_SOPORTE,
        Accion.EMPRESA_BORRADO_PEDIR: TipoAccion.BORRADO,
        Accion.EMPRESA_BORRADO_CANCELAR: TipoAccion.BORRADO,
        Accion.ORDENES_COMPRA_APROBAR: TipoAccion.APROBACION,
        Accion.TRASLADOS_APROBAR: TipoAccion.APROBACION,
    }
)
"""El tipo de las acciones que no son `OTRA`."""

TEXTO_DE_ACCION: Mapping[Accion, str] = MappingProxyType(
    {
        Accion.EMPRESA_VER: "ver los datos de la empresa",
        Accion.EMPRESA_EDITAR: "editar los datos de la empresa",
        Accion.SUCURSALES_VER: "ver las sucursales",
        Accion.SUCURSALES_GESTIONAR: "cambiar las sucursales",
        Accion.USUARIOS_VER: "ver los usuarios y las invitaciones",
        Accion.USUARIOS_GESTIONAR: "gestionar los usuarios y las invitaciones",
        Accion.USUARIOS_CONFIRMAR_CAMBIO_CORREO: "confirmar el cambio de correo",
        Accion.PLAN_VER: "ver el plan y su uso",
        Accion.SOLICITUD_PLAN_GESTIONAR: "pedir el plan Pago",
        Accion.PLATAFORMA_PLANES_GESTIONAR: "cambiar el plan de una empresa",
        Accion.PLATAFORMA_EMPRESAS_SUSPENDER: "suspender o reactivar una empresa",
        Accion.EMPRESA_EXPORTAR: "descargar todos los datos de la empresa",
        Accion.EMPRESA_BORRADO_PEDIR: "pedir el borrado de la empresa",
        Accion.EMPRESA_BORRADO_CANCELAR: "cancelar el borrado de la empresa",
        Accion.SOPORTE_AUTORIZAR: "autorizar el acceso de soporte",
        Accion.AUDITORIA_VER: "ver la auditoría",
        Accion.CUENTA_PROPIA: "ver tus avisos y tu perfil",
        Accion.PLATAFORMA_PANEL: "ver esta página",
        Accion.ABASTIN_USAR: "usar Abasto",
        Accion.PLATAFORMA_EMPRESAS_VER: "ver las empresas en el panel",
        Accion.PLATAFORMA_ALTA_ASISTIDA: "hacer un alta asistida",
        Accion.PLATAFORMA_SOLICITUDES_GESTIONAR: "gestionar las solicitudes de plan",
        Accion.PLATAFORMA_BORRADO_PROGRAMAR: "programar el borrado de una empresa",
        Accion.PLATAFORMA_SOPORTE_PEDIR: "pedir un acceso de soporte",
        Accion.PLATAFORMA_AUDITORIA_VER: "ver la auditoría de plataforma",
        Accion.PRODUCTOS_VER: "ver los productos",
        Accion.PRODUCTOS_EDITAR: "editar los productos",
        Accion.PROVEEDORES_VER: "ver los proveedores",
        Accion.PROVEEDORES_EDITAR: "editar los proveedores",
        Accion.ORDENES_COMPRA_EDITAR: "armar o cambiar órdenes de compra",
        Accion.ORDENES_COMPRA_APROBAR: "aprobar órdenes de compra",
        Accion.ORDENES_COMPRA_ENVIAR: "enviar órdenes de compra",
        Accion.ORDENES_COMPRA_DESCARGAR_SISTEMA: "descargar órdenes de compra para tu sistema",
        Accion.RECEPCIONES_REGISTRAR: "registrar recepciones",
        Accion.TRASLADOS_EDITAR: "armar o anular traslados",
        Accion.TRASLADOS_APROBAR: "aprobar traslados",
        Accion.TRASLADOS_DESPACHAR: "preparar y despachar traslados",
        Accion.TRASLADOS_RECIBIR: "recibir traslados",
        Accion.MOTOR_VER: "ver las políticas y la configuración del motor",
        Accion.MOTOR_EDITAR: "cambiar las políticas y la configuración del motor",
        Accion.EQUIVALENCIAS_EDITAR: "cambiar las equivalencias de productos",
        Accion.NO_REPONER_EDITAR: "marcar un producto como No reponer",
        Accion.SOLICITUDES_SUCURSAL_CREAR: "pedir productos para una sucursal",
        Accion.SOLICITUDES_SUCURSAL_RESOLVER: "aceptar o rechazar los pedidos de las sucursales",
        Accion.COMPRAS_CALZADAS_EDITAR: "registrar compras para pedidos de clientes",
    }
)

_SA, _SL, _SLE, _ADM, _COM, _ENC = (
    Actor.SUPER_ADMIN,
    Actor.SOPORTE_L,
    Actor.SOPORTE_LE,
    Actor.ADMINISTRADOR,
    Actor.COMPRADOR,
    Actor.ENCARGADO,
)

EXPLICITAS: Mapping[Accion, frozenset[Actor]] = MappingProxyType(
    {
        Accion.EMPRESA_VER: frozenset({_SL, _SLE, _ADM, _COM}),
        Accion.EMPRESA_EDITAR: frozenset({_SLE, _ADM}),
        Accion.SUCURSALES_VER: frozenset({_SL, _SLE, _ADM, _COM, _ENC}),
        Accion.SUCURSALES_GESTIONAR: frozenset({_SLE, _ADM}),
        Accion.USUARIOS_VER: frozenset({_SL, _SLE, _ADM}),
        Accion.USUARIOS_GESTIONAR: frozenset({_ADM}),
        Accion.USUARIOS_CONFIRMAR_CAMBIO_CORREO: frozenset({_ADM}),
        Accion.PLAN_VER: frozenset({_SL, _SLE, _ADM}),
        Accion.SOLICITUD_PLAN_GESTIONAR: frozenset({_ADM}),
        Accion.PLATAFORMA_PLANES_GESTIONAR: frozenset({_SA}),
        Accion.PLATAFORMA_EMPRESAS_SUSPENDER: frozenset({_SA}),
        # 06 RF-SEG-032.CA1: solo el Administrador; el soporte nunca se lleva los datos de la empresa.
        Accion.EMPRESA_EXPORTAR: frozenset({_ADM}),
        Accion.EMPRESA_BORRADO_PEDIR: frozenset({_ADM}),
        Accion.EMPRESA_BORRADO_CANCELAR: frozenset({_SA, _ADM}),
        Accion.SOPORTE_AUTORIZAR: frozenset({_ADM}),
        Accion.AUDITORIA_VER: frozenset({_SL, _SLE, _ADM}),
        Accion.CUENTA_PROPIA: frozenset({_SA, _ADM, _COM, _ENC}),
        Accion.PLATAFORMA_PANEL: frozenset({_SA}),
        Accion.ABASTIN_USAR: frozenset({_ADM, _COM, _ENC}),
        Accion.PLATAFORMA_EMPRESAS_VER: frozenset({_SA}),
        Accion.PLATAFORMA_ALTA_ASISTIDA: frozenset({_SA}),
        Accion.PLATAFORMA_SOLICITUDES_GESTIONAR: frozenset({_SA}),
        Accion.PLATAFORMA_BORRADO_PROGRAMAR: frozenset({_SA}),
        Accion.PLATAFORMA_SOPORTE_PEDIR: frozenset({_SA}),
        Accion.PLATAFORMA_AUDITORIA_VER: frozenset({_SA}),
        Accion.PRODUCTOS_VER: frozenset({_SL, _SLE, _ADM, _COM, _ENC}),
        Accion.PRODUCTOS_EDITAR: frozenset({_SLE, _ADM, _COM}),
        Accion.PROVEEDORES_VER: frozenset({_SL, _SLE, _ADM, _COM, _ENC}),
        Accion.PROVEEDORES_EDITAR: frozenset({_SLE, _ADM}),
        # 00 §9: crear y editar OC y pedir aprobación (Administrador y Comprador); aprobar, solo el Administrador; enviar,
        # los dos; registrar recepciones, también el Encargado en sus sucursales (la RLS S recorta las demás). El soporte no
        # opera compras.
        Accion.ORDENES_COMPRA_EDITAR: frozenset({_ADM, _COM}),
        Accion.ORDENES_COMPRA_APROBAR: frozenset({_ADM}),
        Accion.ORDENES_COMPRA_ENVIAR: frozenset({_ADM, _COM}),
        # 00 §9 «Descargar OC para su sistema (una o varias)»: Administrador, Comprador y Encargado (sus sucursales, por la RLS);
        # el soporte no, porque es una exportación de datos de la empresa (06 RF-SEG-032.CA1: el soporte no se lleva los datos).
        Accion.ORDENES_COMPRA_DESCARGAR_SISTEMA: frozenset({_ADM, _COM, _ENC}),
        Accion.RECEPCIONES_REGISTRAR: frozenset({_ADM, _COM, _ENC}),
        # Traslados (decisión del fundador del 18-11-2026): el Comprador y el Administrador los arman desde lo sugerido; solo el
        # Administrador aprueba; el Encargado del origen prepara y despacha y el del destino recibe (la API revisa la sucursal).
        Accion.TRASLADOS_EDITAR: frozenset({_ADM, _COM}),
        Accion.TRASLADOS_APROBAR: frozenset({_ADM}),
        Accion.TRASLADOS_DESPACHAR: frozenset({_ADM, _ENC}),
        Accion.TRASLADOS_RECIBIR: frozenset({_ADM, _ENC}),
        # Políticas (03 RF-MOT-076.CA1) y configuración del motor (RF-MOT-141.CA1): las cambia el Administrador (y el soporte LE),
        # el Comprador las ve y el Encargado no ve esas pantallas. Equivalencias (02 RF-DAT-140): las cambia el Administrador (y
        # el soporte LE); se ven con `productos.ver`.
        Accion.MOTOR_VER: frozenset({_SL, _SLE, _ADM, _COM}),
        Accion.MOTOR_EDITAR: frozenset({_SLE, _ADM}),
        Accion.EQUIVALENCIAS_EDITAR: frozenset({_SLE, _ADM}),
        # Flexibilidad (decisión del fundador del bloque 4): el Comprador y el Administrador marcan «No reponer», registran
        # compras calzadas y resuelven los pedidos de sucursal; el Encargado pide productos para su sucursal (la API y la RLS S
        # revisan que sea suya), pero no aprueba órdenes.
        Accion.NO_REPONER_EDITAR: frozenset({_SLE, _ADM, _COM}),
        Accion.SOLICITUDES_SUCURSAL_CREAR: frozenset({_SLE, _ADM, _COM, _ENC}),
        Accion.SOLICITUDES_SUCURSAL_RESOLVER: frozenset({_SLE, _ADM, _COM}),
        Accion.COMPRAS_CALZADAS_EDITAR: frozenset({_SLE, _ADM, _COM}),
    }
)
"""Los actores de cada acción, tal como los dan 01 §3.5 y 00 §9 (las seis columnas de la tabla del plan)."""

_SOLO_ADMINISTRADOR = frozenset(
    {TipoAccion.APROBACION, TipoAccion.GESTION_USUARIOS, TipoAccion.AUTORIZACION_SOPORTE, TipoAccion.BORRADO}
)


def construir_matriz(
    acciones: type[StrEnum], explicitas: Mapping[Any, frozenset[Actor]], tipos: Mapping[Any, TipoAccion]
) -> Mapping[Any, frozenset[Actor]]:
    """La matriz de `acciones`: la fila explícita si la hay; si no, la regla por defecto de 01 RF-PLAT-040.CA4.

    Sin fila, la acción es del Administrador y del super-admin con Soporte LE; y solo del Administrador si es una aprobación, una
    gestión de usuarios, una autorización de soporte o un borrado (nunca del super-admin).
    """
    matriz: dict[Any, frozenset[Actor]] = {}
    for accion in acciones:
        if accion in explicitas:
            matriz[accion] = explicitas[accion]
        elif tipos.get(accion, TipoAccion.OTRA) in _SOLO_ADMINISTRADOR:
            matriz[accion] = frozenset({Actor.ADMINISTRADOR})
        else:
            matriz[accion] = frozenset({Actor.ADMINISTRADOR, Actor.SOPORTE_LE})
    return MappingProxyType(matriz)


_sin_fila = [a for a in Accion if a not in EXPLICITAS and a not in TIPO]
if _sin_fila:  # pragma: no cover -- se ve al importar
    raise RuntimeError(f"Estas acciones no tienen fila explícita ni tipo: {', '.join(a.value for a in _sin_fila)}")

MATRIZ: Mapping[Accion, frozenset[Actor]] = construir_matriz(Accion, EXPLICITAS, TIPO)


def actor_de(contexto: ContextoC7) -> Actor | None:
    """El actor del contexto: `plataforma` es el super-admin; los roles de empresa y de soporte, por su valor.

    `usuario` y `sistema` no son actores de la matriz.
    """
    if contexto.rol is RolContexto.PLATAFORMA:
        return Actor.SUPER_ADMIN
    if contexto.rol in (RolContexto.USUARIO, RolContexto.SISTEMA):
        return None
    return Actor(contexto.rol.value)


def permitido(accion: Accion, actor: Actor | None) -> bool:
    """`True` si la matriz da la acción a ese actor."""
    return actor is not None and actor in MATRIZ[accion]


def verificar_permiso(contexto: ContextoC7, accion: Accion) -> None:
    """403 `SIN_PERMISO` si el actor del contexto no puede la acción. Sin datos del recurso (01 RF-PLAT-040.CA2).

    Es el único control de permiso: la confirmación de una propuesta de Abasto lo llama con la acción del cambio
    (RF-PLAT-040.CA5).
    """
    actor = actor_de(contexto)
    if actor is Actor.SOPORTE_L and not permitido(accion, actor) and permitido(accion, Actor.SOPORTE_LE):
        # 01 RF-ADM-041.CA3: el alcance de lectura rechaza toda escritura con su propio código.
        raise ErrorAbasto(
            CodigoError.SOPORTE_SOLO_LECTURA,
            mensaje="Tu acceso de soporte es solo para ver: no puedes cambiar nada.",
            detalle={"accion": accion.value},
        )
    if not permitido(accion, actor):
        raise ErrorAbasto(
            CodigoError.SIN_PERMISO,
            mensaje=f"No tienes permiso para {TEXTO_DE_ACCION[accion]}. Pídeselo a un Administrador de tu empresa.",
            detalle={"accion": accion.value},
        )


def exigir_permiso(accion: Accion) -> Callable[[Request], Awaitable[None]]:
    """Dependencia de FastAPI: comprueba `accion` con el contexto que dejó la dependencia de contexto de la ruta."""

    async def dependencia(solicitud: Request) -> None:
        verificar_permiso(solicitud.state.contexto_solicitud.contexto, accion)

    return dependencia


RUTA_EXPORTACION: Path = RAIZ_REPO / "apps/web/src/lib/permisos.generado.json"
MENSAJE_DESACTUALIZADO = (
    'apps/web/src/lib/permisos.generado.json está desactualizado: corre "uv run python -m abasto_api.permisos --exportar"'
)


def exportar_matriz() -> str:
    """El JSON que lee la web: actores, matriz y textos, con claves ordenadas, sangría de 2 y salto de línea final."""
    datos = {
        "actores": [actor.value for actor in Actor],
        "matriz": {accion.value: [actor.value for actor in Actor if actor in MATRIZ[accion]] for accion in Accion},
        "textos": {accion.value: TEXTO_DE_ACCION[accion] for accion in Accion},
    }
    texto = json.dumps(datos, sort_keys=True, indent=2, ensure_ascii=False)
    return texto + "\n"


def principal(argumentos: list[str] | None = None) -> int:
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  # Windows usa cp1252 por defecto
    analizador = argparse.ArgumentParser(prog="abasto_api.permisos", description=__doc__)
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--exportar", action="store_true", help="escribe la exportación de la matriz")
    grupo.add_argument("--verificar", action="store_true", help="sale con 1 si la exportación está desactualizada")
    analizador.add_argument("--ruta", type=Path, default=RUTA_EXPORTACION, help="archivo de la exportación")
    datos = analizador.parse_args(argumentos)
    if datos.exportar:
        with datos.ruta.open("w", encoding="utf-8", newline="\n") as archivo:
            archivo.write(exportar_matriz())
        return 0
    if datos.ruta.is_file():
        with datos.ruta.open(encoding="utf-8", newline="") as archivo:
            if archivo.read() == exportar_matriz():
                return 0
    print(MENSAJE_DESACTUALIZADO, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(principal())
