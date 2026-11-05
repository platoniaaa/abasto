"""`registrar_auditoria`: la fila sale del contexto y vive o muere con la transacción (07 RF-BD-021; 06 RF-SEG-023)."""

import pytest
import sqlalchemy.exc
from sqlalchemy import text
from utiles_contexto import (
    SOLICITUD_A,
    abrir,
    contexto_de,
    contexto_de_cuenta,
    contexto_de_plataforma,
    crear_acceso_soporte,
    sqlstate_de,
)

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import DatoProhibidoEnAuditoria, registrar_auditoria

pytestmark = pytest.mark.bd
LEER = (
    "SELECT empresa_id, actor_usuario_id, actor_tipo, acceso_soporte_id, accion, entidad, entidad_id, antes, despues, "
    "detalle, traza_id, canal FROM abasto.auditoria WHERE id = %s"
)


async def test_contexto_guarda_actor_y_solicitud(motores_desechables, empresas_ab) -> None:
    a = empresas_ab.a
    async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
        fila = (
            await sesion.execute(
                text("SELECT current_setting('app.actor_tipo', true), current_setting('app.solicitud_id', true)")
            )
        ).one()
    assert tuple(fila) == ("usuario", SOLICITUD_A)


async def test_soporte_vigente_en_plataforma(motores_desechables, empresas_ab) -> None:
    async with abrir(motores_desechables.api, contexto_de_plataforma(empresas_ab.super_admin_id)) as sesion:
        assert (await sesion.execute(text("SELECT app.soporte_vigente()"))).scalar_one() is True


@pytest.mark.criterio("RF-SEG-023.CA1", "RF-PLAT-100.CA1")
async def test_fila_con_campos_del_contexto(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
        id_ = await registrar_auditoria(
            sesion,
            Accion.SUCURSAL_ACTUALIZADA,
            "sucursal",
            a.sucursal_id,
            antes={"id": a.sucursal_id, "nombre": "Casa matriz", "codigo": "CM"},
            despues={"id": a.sucursal_id, "nombre": "Local Centro", "codigo": "CM"},
        )
    assert conexion_desechable.execute(LEER, (id_,)).fetchone() == (
        a.empresa_id,
        a.administrador_id,
        "usuario",
        None,
        "sucursal.actualizada",
        "sucursal",
        a.sucursal_id,
        {"id": str(a.sucursal_id), "nombre": "Casa matriz"},
        {"id": str(a.sucursal_id), "nombre": "Local Centro"},
        None,
        SOLICITUD_A,
        "web",
    )
    assert conexion_desechable.execute("SELECT instante <= now() FROM abasto.auditoria WHERE id = %s", (id_,)).fetchone() == (
        True,
    )


@pytest.mark.criterio("RF-SEG-023.CA2", "RF-BD-021.CA1")
async def test_accion_revertida_revierte_la_fila(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    with pytest.raises(RuntimeError, match="falla después de auditar"):
        async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
            await sesion.execute(text("UPDATE abasto.sucursal SET nombre = 'Local Centro' WHERE id = :id"), {"id": a.sucursal_id})
            await registrar_auditoria(
                sesion,
                Accion.SUCURSAL_ACTUALIZADA,
                "sucursal",
                a.sucursal_id,
                {"nombre": "Casa matriz"},
                {"nombre": "Local Centro"},
            )
            raise RuntimeError("falla después de auditar")
    assert conexion_desechable.execute("SELECT nombre FROM abasto.sucursal WHERE id = %s", (a.sucursal_id,)).fetchone() == (
        "Casa matriz",
    )
    assert conexion_desechable.execute(
        "SELECT count(*) FROM abasto.auditoria WHERE entidad_id = %s", (a.sucursal_id,)
    ).fetchone() == (0,)


@pytest.mark.criterio("RF-SEG-023.CA2", "RF-BD-021.CA1")
async def test_fila_fallida_revierte_la_accion(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    conexion_desechable.execute("REVOKE INSERT ON abasto.auditoria FROM abasto_api")
    with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
        async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
            await sesion.execute(text("UPDATE abasto.sucursal SET nombre = 'Local Centro' WHERE id = :id"), {"id": a.sucursal_id})
            await registrar_auditoria(
                sesion,
                Accion.SUCURSAL_ACTUALIZADA,
                "sucursal",
                a.sucursal_id,
                {"nombre": "Casa matriz"},
                {"nombre": "Local Centro"},
            )
    assert sqlstate_de(error) == "42501"
    assert conexion_desechable.execute("SELECT nombre FROM abasto.sucursal WHERE id = %s", (a.sucursal_id,)).fetchone() == (
        "Casa matriz",
    )


@pytest.mark.criterio("RF-PLAT-100.CA3", "RF-BD-021.CA6")
async def test_actor_sistema_sin_usuario(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    for pieza, canal in (("api", "web"), ("trabajador", "trabajador")):
        contexto = contexto_de(a, a.administrador_id, "sistema", actor_tipo="sistema")
        async with abrir(getattr(motores_desechables, pieza), contexto) as sesion:
            id_ = await registrar_auditoria(
                sesion, Accion.ACCESO_SOPORTE_VENCIDO, "acceso_soporte", None, detalle={"motivo": "vencimiento"}
            )
        fila = conexion_desechable.execute(LEER, (id_,)).fetchone()
        assert (fila[0], fila[1], fila[2], fila[9], fila[11]) == (a.empresa_id, None, "sistema", {"motivo": "vencimiento"}, canal)


@pytest.mark.criterio("RF-BD-021.CA4")
async def test_super_admin_con_soporte(motores_desechables, empresas_ab) -> None:
    a, sa = empresas_ab.a, empresas_ab.super_admin_id
    acceso_id = await crear_acceso_soporte(motores_desechables.api, a, "lectura_escritura")
    soporte = contexto_de(a, sa, "soporte_escritura", actor_tipo="super_admin", acceso_soporte_id=acceso_id)
    async with abrir(motores_desechables.api, soporte) as sesion:
        id_ = await registrar_auditoria(
            sesion, Accion.SUCURSAL_ACTUALIZADA, "sucursal", a.sucursal_id, {"nombre": "Casa matriz"}, {"nombre": "Local Centro"}
        )
    async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
        fila = (
            await sesion.execute(
                text("SELECT empresa_id, actor_usuario_id, actor_tipo, acceso_soporte_id FROM abasto.auditoria WHERE id = :id"),
                {"id": id_},
            )
        ).one()
    assert tuple(fila) == (a.empresa_id, sa, "super_admin", acceso_id)


@pytest.mark.criterio("RF-BD-021.CA5", "RF-PLAT-100.CA4")
async def test_super_admin_en_plataforma_sin_empresa(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    async with abrir(motores_desechables.api, contexto_de_plataforma(empresas_ab.super_admin_id)) as sesion:
        id_ = await registrar_auditoria(
            sesion, Accion.EMPRESA_SUSPENDIDA, "empresa", a.empresa_id, {"estado": "activa"}, {"estado": "suspendida"}
        )
    fila = conexion_desechable.execute(LEER, (id_,)).fetchone()
    assert (fila[0], fila[2], fila[5], fila[6], fila[7], fila[8]) == (
        None,
        "super_admin",
        "empresa",
        a.empresa_id,
        {"id": str(a.empresa_id), "estado": "activa"},
        {"id": str(a.empresa_id), "estado": "suspendida"},
    )


@pytest.mark.criterio("RF-PLAT-100.CA4", "RF-BD-006.CA6")
async def test_cuenta_sin_empresa(motores_desechables, empresas_ab, conexion_desechable) -> None:
    ana, bruno = empresas_ab.a.administrador_id, empresas_ab.a.comprador_id
    async with abrir(motores_desechables.api, contexto_de_cuenta(ana)) as sesion:
        await registrar_auditoria(sesion, Accion.USUARIO_NOMBRE_CAMBIADO, "usuario", ana, sin_empresa=True)
    with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
        async with abrir(motores_desechables.api, contexto_de_cuenta(ana)) as sesion:
            await registrar_auditoria(sesion, Accion.USUARIO_NOMBRE_CAMBIADO, "usuario", bruno, sin_empresa=True)
    assert sqlstate_de(error) == "42501"
    assert conexion_desechable.execute(
        "SELECT empresa_id, entidad_id, actor_usuario_id FROM abasto.auditoria WHERE accion = 'usuario.nombre_cambiado'"
    ).fetchall() == [(None, ana, ana)]


@pytest.mark.criterio("RF-SEG-023.CA1")
async def test_ip_de_origen_solo_en_seguridad(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
        id_ = await registrar_auditoria(
            sesion,
            Accion.MEMBRESIA_ROL_CAMBIADO,
            "membresia",
            None,
            {"rol": "comprador"},
            {"rol": "administrador"},
            ip_origen="192.0.2.10",
        )
        with pytest.raises(ValueError, match="ip_origen solo va en las acciones de seguridad"):
            await registrar_auditoria(sesion, Accion.SUCURSAL_ACTUALIZADA, "sucursal", a.sucursal_id, ip_origen="192.0.2.10")
        with pytest.raises(ValueError, match="ip_origen va en el parámetro"):
            await registrar_auditoria(
                sesion, Accion.SUCURSAL_ACTUALIZADA, "sucursal", a.sucursal_id, detalle={"ip_origen": "192.0.2.10"}
            )
        with pytest.raises(ValueError, match="ip_origen va en el parámetro"):
            await registrar_auditoria(
                sesion, Accion.MEMBRESIA_ROL_CAMBIADO, "membresia", None, detalle={"ip_origen": "192.0.2.10"}
            )
    assert conexion_desechable.execute("SELECT detalle FROM abasto.auditoria WHERE id = %s", (id_,)).fetchone() == (
        {"ip_origen": "192.0.2.10"},
    )


@pytest.mark.criterio("RF-PLAT-100.CA2")
async def test_dato_prohibido_no_deja_fila(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a = empresas_ab.a
    with pytest.raises(DatoProhibidoEnAuditoria, match="token_hash"):
        async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
            await registrar_auditoria(
                sesion, Accion.INVITACION_CREADA, "invitacion", None, despues={"rol": "comprador", "token_hash": "ab12"}
            )
    assert conexion_desechable.execute("SELECT count(*) FROM abasto.auditoria WHERE accion = 'invitacion.creada'").fetchone() == (
        0,
    )


@pytest.mark.criterio("RF-BD-021.CA8")
async def test_soporte_lectura_registra_su_lectura(motores_desechables, empresas_ab, conexion_desechable) -> None:
    # Mecanismo de 07 RF-BD-021.CA8; la fila por petición en modo soporte está diferida a B2 (RF-ADM-041).
    a, sa = empresas_ab.a, empresas_ab.super_admin_id
    acceso_id = await crear_acceso_soporte(motores_desechables.api, a, "lectura")
    lectura = contexto_de(a, sa, "soporte_lectura", actor_tipo="super_admin", acceso_soporte_id=acceso_id)
    async with abrir(motores_desechables.api, lectura) as sesion:
        id_ = await registrar_auditoria(
            sesion,
            Accion.SOPORTE_LECTURA,
            "sucursal",
            a.sucursal_id,
            detalle={"metodo": "GET", "ruta": "/api/v1/sucursales/{id}"},
        )
    fila = conexion_desechable.execute(LEER, (id_,)).fetchone()
    assert (fila[2], fila[3], fila[4]) == ("super_admin", acceso_id, "soporte.lectura")
