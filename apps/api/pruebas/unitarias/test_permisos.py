"""La matriz única de permisos (Tarea 8 de B1; 01 §3.5, RF-PLAT-040 y 042, RNF-PLAT-003.CA1)."""

from enum import StrEnum

import pytest
from utiles_auth import contexto_c7_de_prueba
from utiles_especificacion import tabla_markdown

from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.permisos import (
    FILA_DE_01,
    MATRIZ,
    PARCIALES_SA,
    Accion,
    Actor,
    TipoAccion,
    actor_de,
    construir_matriz,
    permitido,
    verificar_permiso,
)
from infra.rutas import RUTAS_CAPITULOS

COLUMNAS_01 = {
    "SA sin acceso": Actor.SUPER_ADMIN,
    "Soporte L": Actor.SOPORTE_L,
    "Soporte LE": Actor.SOPORTE_LE,
    "Administrador": Actor.ADMINISTRADOR,
    "Comprador": Actor.COMPRADOR,
    "Encargado": Actor.ENCARGADO,
}


def _celda_permite(columna: str, celda: str) -> bool | None:
    """True/False, o None si es una celda parcial del super-admin."""
    if celda.startswith("No") or celda == "—":
        return False
    if columna == "SA sin acceso" and celda not in ("Sí", "Los suyos"):
        return None
    return True  # "Sí", "Ver", "Solo las suyas", "Los suyos", "Sí, con …", "Según 00 §9" (00 §9 "Usar Abastin": Sí, Sí, Sí)


@pytest.mark.criterio("RNF-PLAT-003.CA1", "RF-PLAT-040.CA1")
def test_matriz_igual_a_la_tabla_de_01() -> None:
    filas = tabla_markdown(RUTAS_CAPITULOS["01"], "3.5 Roles y permisos")
    assert sorted(f["Acción"] for f in filas) == sorted(FILA_DE_01.values())
    accion_de = {texto: accion for accion, texto in FILA_DE_01.items()}
    for fila in filas:
        accion = accion_de[fila["Acción"]]
        for columna, actor in COLUMNAS_01.items():
            permite = _celda_permite(columna, fila[columna])
            assert permitido(accion, actor) is bool(permite), (accion, columna, fila[columna])
            if permite is None:
                assert permitido(PARCIALES_SA[accion], Actor.SUPER_ADMIN)


@pytest.mark.criterio("RNF-PLAT-003.CA1")
def test_celdas_parciales_del_super_admin() -> None:
    assert set(PARCIALES_SA) == {
        Accion.EMPRESA_VER,
        Accion.SUCURSALES_VER,
        Accion.USUARIOS_VER,
        Accion.USUARIOS_GESTIONAR,
        Accion.PLAN_VER,
        Accion.SOLICITUD_PLAN_GESTIONAR,
        Accion.EMPRESA_BORRADO_PEDIR,
        Accion.SOPORTE_AUTORIZAR,
        Accion.AUDITORIA_VER,
    }
    assert {MATRIZ[a] for a in set(PARCIALES_SA.values())} == {frozenset({Actor.SUPER_ADMIN})}


@pytest.mark.criterio("RF-PLAT-042.CA2")
def test_encargado_lee_maestros_y_no_los_cambia() -> None:
    assert permitido(Accion.PRODUCTOS_VER, Actor.ENCARGADO) and permitido(Accion.PROVEEDORES_VER, Actor.ENCARGADO)
    assert not permitido(Accion.PRODUCTOS_EDITAR, Actor.ENCARGADO) and not permitido(Accion.PROVEEDORES_EDITAR, Actor.ENCARGADO)
    assert MATRIZ[Accion.PRODUCTOS_EDITAR] == frozenset({Actor.SOPORTE_LE, Actor.ADMINISTRADOR, Actor.COMPRADOR})  # 00 §9


@pytest.mark.criterio("RF-PLAT-040.CA4")
def test_regla_por_defecto() -> None:
    class Nueva(StrEnum):
        APROBAR = "x.aprobar"
        BORRAR = "x.borrar"
        OTRA = "x.otra"

    matriz = construir_matriz(
        Nueva, explicitas={}, tipos={Nueva.APROBAR: TipoAccion.APROBACION, Nueva.BORRAR: TipoAccion.BORRADO}
    )
    assert matriz[Nueva.OTRA] == frozenset({Actor.ADMINISTRADOR, Actor.SOPORTE_LE})
    assert matriz[Nueva.APROBAR] == matriz[Nueva.BORRAR] == frozenset({Actor.ADMINISTRADOR})
    assert set(MATRIZ) == set(Accion)


@pytest.mark.criterio("RF-PLAT-040.CA1", "RF-PLAT-040.CA5")
@pytest.mark.parametrize("accion", list(Accion))
def test_un_solo_control_de_permiso(
    accion,
) -> None:  # la confirmación de propuestas de B7 llama a verificar_permiso con la acción del cambio
    for rol, actor in (
        ("administrador", Actor.ADMINISTRADOR),
        ("comprador", Actor.COMPRADOR),
        ("encargado_sucursal", Actor.ENCARGADO),
        ("plataforma", Actor.SUPER_ADMIN),
    ):
        contexto = contexto_c7_de_prueba(rol=rol)  # ayudante de utiles_auth: ContextoC7 con ese rol
        assert actor_de(contexto) is actor
        if permitido(accion, actor):
            verificar_permiso(contexto, accion)
        else:
            with pytest.raises(ErrorAbasto) as error:
                verificar_permiso(contexto, accion)
            assert (error.value.codigo, error.value.detalle) == (CodigoError.SIN_PERMISO, {"accion": accion.value})
