"""Auditoría, avisos, idempotencia y envíos de correo: columnas, índices y políticas (07 RF-BD-010, RF-BD-019, RF-BD-031)."""

from datetime import timedelta
from typing import Any, cast
from uuid import uuid4

import psycopg
import pytest
import sqlalchemy.exc
from sqlalchemy import CursorResult, text
from utiles_bd import columnas_de, indices_de
from utiles_contexto import abrir, contexto_de, contexto_de_plataforma, sqlstate_de

pytestmark = pytest.mark.bd
TZ, U, T, J = "timestamp with time zone", "uuid", "text", "jsonb"
COLUMNAS = {
    "auditoria": {
        "id": (U, False),
        "empresa_id": (U, True),
        "instante": (TZ, False),
        "actor_usuario_id": (U, True),
        "actor_tipo": (T, False),
        "acceso_soporte_id": (U, True),
        "accion": (T, False),
        "entidad": (T, False),
        "entidad_id": (U, True),
        "antes": (J, True),
        "despues": (J, True),
        "detalle": (J, True),
        "traza_id": (T, True),
        "canal": (T, False),
    },
    "notificacion": {
        "id": (U, False),
        "empresa_id": (U, False),
        "usuario_id": (U, False),
        "evento": (T, False),
        "entidad": (T, True),
        "entidad_id": (U, True),
        "texto": (T, False),
        "leida_en": (TZ, True),
        "requiere_correo": ("boolean", False),
        "enviada_por_correo_en": (TZ, True),
        "correo_intentos": ("smallint", False),
        "cantidad_agrupada": ("integer", False),
        "agrupacion_clave": (T, True),
        "creado_en": (TZ, False),
        "creado_por": (U, True),
    },
    "clave_idempotencia": {
        "id": (U, False),
        "empresa_id": (U, True),
        "usuario_id": (U, False),
        "clave": (T, False),
        "metodo": (T, False),
        "ruta": (T, False),
        "hash_cuerpo": (T, False),
        "estado": (T, False),
        "codigo_http": ("smallint", True),
        "respuesta": (J, True),
        "creado_en": (TZ, False),
        "vence_en": (TZ, False),
    },
    "envio_correo": {
        "id": (U, False),
        "empresa_id": (U, True),
        "plantilla": (T, False),
        "entidad": (T, True),
        "entidad_id": (U, True),
        "destinatario": ("abasto.correo", False),
        "estado": (T, False),
        "proveedor_mensaje_id": (T, True),
        "intentos": ("smallint", False),
        "ultimo_error": (T, True),
        # proto/correos: `tipo:empresa:sujeto:etapa`, única cuando no es nula (no manda dos veces la misma etapa).
        "clave_idempotencia": (T, True),
        "creado_en": (TZ, False),
        "creado_por": (U, True),
        "actualizado_en": (TZ, False),
        "actualizado_por": (U, True),
        # Rebotes (d9f1b3c5e7a2): tipo y fecha del rebote.
        "rebote_tipo": (T, True),
        "rebotado_en": (TZ, True),
        "revision": ("integer", False),
    },
}
INDICES = {
    "auditoria": {
        "(id)",
        "(empresa_id, instante DESC)",
        "(empresa_id, entidad, entidad_id)",
        "(actor_usuario_id, instante DESC)",
    },
    "notificacion": {
        "(id)",
        "(empresa_id, id)",
        "(empresa_id, usuario_id, leida_en, creado_en DESC)",
        "(creado_en) WHERE (requiere_correo AND (enviada_por_correo_en IS NULL))",
        "(empresa_id, usuario_id, evento, agrupacion_clave) WHERE (agrupacion_clave IS NOT NULL)",
    },
    "clave_idempotencia": {"(id)", "(usuario_id, clave)", "(vence_en)"},
    "envio_correo": {
        "(id)",
        "(empresa_id, entidad, entidad_id)",
        "(estado, creado_en)",
        "(proveedor_mensaje_id)",
        "(empresa_id, destinatario, rebotado_en) WHERE (estado = 'rebotado'::text)",
        "(clave_idempotencia) WHERE (clave_idempotencia IS NOT NULL)",
    },
}
CRITERIOS = {
    "auditoria": ("RF-SEG-023.CA1",),
    "notificacion": ("RF-BD-010.CA1",),
    "clave_idempotencia": ("RF-BD-019.CA1",),
    "envio_correo": ("RF-BD-031.CA1",),
}
CASOS = [pytest.param(t, marks=pytest.mark.criterio(*CRITERIOS[t])) for t in COLUMNAS]
CLAVE = "2b5f0a9e-6c1d-4e7f-9a3b-5c8d7e6f1a20"
HASH_VACIO = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


# Atada a su versión (columnas exactas); la compatibilidad anterior no la corre (28-11-2026: rebotes de envio_correo).
@pytest.mark.cabeza_propia
@pytest.mark.parametrize("tabla", CASOS)
def test_columnas_exactas(conexion_migrada, tabla: str) -> None:
    assert columnas_de(conexion_migrada, tabla) == COLUMNAS[tabla]


# Atada a su versión (índices exactos); la compatibilidad anterior no la corre (28-11-2026: rebotes de envio_correo).
@pytest.mark.cabeza_propia
@pytest.mark.parametrize("tabla", CASOS)
def test_indices_exactos(conexion_migrada, tabla: str) -> None:
    assert indices_de(conexion_migrada, tabla) == INDICES[tabla]


async def _empresas_visibles(motor, contexto, sql: str) -> list[object]:
    async with abrir(motor, contexto) as sesion:
        return [fila[0] for fila in (await sesion.execute(text(sql))).all()]


@pytest.mark.criterio("RF-BD-006.CA6")
async def test_politicas_de_auditoria(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a, b, sa = empresas_ab.a, empresas_ab.b, empresas_ab.super_admin_id
    for empresa_id in (a.empresa_id, b.empresa_id, None):
        conexion_desechable.execute(
            "INSERT INTO abasto.auditoria (empresa_id, actor_tipo, accion, entidad, canal) "
            "VALUES (%s, 'sistema', 'sucursal.creada', 'sucursal', 'script')",
            (empresa_id,),
        )
    leer = "SELECT empresa_id FROM abasto.auditoria WHERE accion = 'sucursal.creada'"  # la base trae la fila de la migración
    assert await _empresas_visibles(motores_desechables.api, contexto_de(a, a.administrador_id), leer) == [a.empresa_id]
    assert await _empresas_visibles(motores_desechables.api, contexto_de_plataforma(sa), leer) == [None]
    insertar = text(
        "INSERT INTO abasto.auditoria (empresa_id, actor_tipo, accion, entidad, canal) "
        "VALUES (:e, 'usuario', 'sucursal.creada', 'sucursal', 'web')"
    )
    async with abrir(motores_desechables.api, contexto_de_plataforma(sa)) as sesion:
        await sesion.execute(insertar, {"e": None})
    for contexto, empresa_id in (
        (contexto_de(a, a.administrador_id), b.empresa_id),
        (contexto_de(a, a.administrador_id), None),
        (contexto_de_plataforma(sa), a.empresa_id),
    ):
        with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
            async with abrir(motores_desechables.api, contexto) as sesion:
                await sesion.execute(insertar, {"e": empresa_id})
        assert sqlstate_de(error) == "42501"


@pytest.mark.criterio("RF-BD-010.CA1")
async def test_notificacion_personal_y_bandeja_de_plataforma(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a, b, sa = empresas_ab.a, empresas_ab.b, empresas_ab.super_admin_id
    for empresa_id, usuario_id, texto in (
        (a.empresa_id, a.administrador_id, "aviso-1"),
        (a.empresa_id, a.comprador_id, "aviso-2"),
        (b.empresa_id, b.administrador_id, "aviso-3"),
        (a.empresa_id, sa, "aviso-4"),
    ):
        conexion_desechable.execute(
            "INSERT INTO abasto.notificacion (empresa_id, usuario_id, evento, texto, requiere_correo) "
            "VALUES (%s, %s, 'invitacion.aceptada', %s, false)",
            (empresa_id, usuario_id, texto),
        )
    leer = "SELECT texto FROM abasto.notificacion ORDER BY texto"
    api = motores_desechables.api
    assert await _empresas_visibles(api, contexto_de(a, a.administrador_id), leer) == ["aviso-1"]
    assert await _empresas_visibles(api, contexto_de(a, a.comprador_id, "comprador"), leer) == ["aviso-2"]
    assert await _empresas_visibles(api, contexto_de(a, None, "sistema", actor_tipo="sistema"), leer) == [
        "aviso-1",
        "aviso-2",
        "aviso-4",
    ]
    assert await _empresas_visibles(api, contexto_de_plataforma(sa), leer) == ["aviso-4"]
    async with abrir(api, contexto_de_plataforma(sa)) as sesion:
        cambio = await sesion.execute(
            text("UPDATE abasto.notificacion SET leida_en = now() WHERE texto IN ('aviso-1', 'aviso-4')")
        )
    assert cast(CursorResult[Any], cambio).rowcount == 1


@pytest.mark.criterio("RF-BD-010.CA1")
def test_notificacion_agrupacion_unica(conexion_desechable, empresas_ab) -> None:
    a = empresas_ab.a
    insertar = (
        "INSERT INTO abasto.notificacion (empresa_id, usuario_id, evento, texto, requiere_correo, agrupacion_clave, "
        "cantidad_agrupada) VALUES (%s, %s, 'carga.aceptada', 'Se aceptó la carga', false, %s, %s)"
    )
    conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, "carga-1", 1))
    with pytest.raises(psycopg.errors.UniqueViolation):
        conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, "carga-1", 1))
    conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, None, 1))
    conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, None, 1))
    with pytest.raises(psycopg.errors.CheckViolation):
        conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, "carga-2", 0))


@pytest.mark.criterio("RF-BD-010.CA1")
def test_notificacion_columnas_que_cambian(conexion_migrada) -> None:
    esperado = {
        "abasto_api": {
            "leida_en": True,
            "texto": True,
            "cantidad_agrupada": True,
            "enviada_por_correo_en": False,
            "correo_intentos": False,
            "evento": False,
            "usuario_id": False,
        },
        "abasto_worker": {
            "leida_en": True,
            "texto": True,
            "cantidad_agrupada": True,
            "enviada_por_correo_en": True,
            "correo_intentos": True,
            "evento": False,
            "usuario_id": False,
        },
    }
    for rol, columnas in esperado.items():
        actual = {
            c: conexion_migrada.execute(
                "SELECT has_column_privilege(%s, 'abasto.notificacion', %s, 'UPDATE')", (rol, c)
            ).fetchone()[0]
            for c in columnas
        }
        assert actual == columnas, rol
        assert conexion_migrada.execute("SELECT has_table_privilege(%s, 'abasto.notificacion', 'DELETE')", (rol,)).fetchone() == (
            False,
        )


@pytest.mark.criterio("RF-BD-019.CA2")
def test_clave_idempotencia_unica_por_usuario(conexion_desechable, empresas_ab) -> None:
    a = empresas_ab.a
    insertar = (
        "INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado) "
        "VALUES (%s, %s, %s, 'POST', '/api/v1/sucursales', %s, 'en_curso')"
    )
    conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, CLAVE, HASH_VACIO))
    with pytest.raises(psycopg.errors.UniqueViolation) as error:
        conexion_desechable.execute(insertar, (a.empresa_id, a.administrador_id, CLAVE, HASH_VACIO))
    assert error.value.sqlstate == "23505"


@pytest.mark.criterio("RF-BD-019.CA1")
async def test_clave_idempotencia_del_usuario(motores_desechables, empresas_ab) -> None:
    a, b, sa, api = empresas_ab.a, empresas_ab.b, empresas_ab.super_admin_id, motores_desechables.api
    insertar = text(
        "INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado) "
        "VALUES (:e, :u, :c, 'POST', '/api/v1/sucursales', :h, 'en_curso')"
    )
    async with abrir(api, contexto_de(a, a.administrador_id)) as sesion:
        await sesion.execute(insertar, {"e": a.empresa_id, "u": a.administrador_id, "c": CLAVE, "h": HASH_VACIO})
    contar = "SELECT count(*) FROM abasto.clave_idempotencia"
    assert await _empresas_visibles(api, contexto_de(a, a.administrador_id), contar) == [1]
    assert await _empresas_visibles(api, contexto_de(a, a.comprador_id, "comprador"), contar) == [0]
    for empresa_id, usuario_id in ((b.empresa_id, a.administrador_id), (a.empresa_id, a.comprador_id)):
        with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
            async with abrir(api, contexto_de(a, a.administrador_id)) as sesion:
                await sesion.execute(insertar, {"e": empresa_id, "u": usuario_id, "c": str(uuid4()), "h": HASH_VACIO})
        assert sqlstate_de(error) == "42501"
    async with abrir(api, contexto_de_plataforma(sa)) as sesion:
        await sesion.execute(insertar, {"e": None, "u": sa, "c": CLAVE, "h": HASH_VACIO})


@pytest.mark.criterio("RF-BD-019.CA1")
def test_clave_idempotencia_vence_segun_configuracion(conexion_desechable, empresas_ab) -> None:
    a = empresas_ab.a
    fila = conexion_desechable.execute(
        "INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado) "
        "VALUES (%s, %s, %s, 'POST', '/api/v1/sucursales', %s, 'en_curso') RETURNING vence_en - creado_en",
        (a.empresa_id, a.administrador_id, CLAVE, HASH_VACIO),
    ).fetchone()
    assert fila == (timedelta(hours=24),)


@pytest.mark.criterio("RF-BD-031.CA3")
async def test_envio_correo_por_empresa_y_plataforma(motores_desechables, empresas_ab, conexion_desechable) -> None:
    a, b, sa = empresas_ab.a, empresas_ab.b, empresas_ab.super_admin_id
    for empresa_id in (a.empresa_id, b.empresa_id, None):
        conexion_desechable.execute(
            "INSERT INTO abasto.envio_correo (empresa_id, plantilla, destinatario, estado) "
            "VALUES (%s, 'invitacion', 'bruno@abasto.test', 'en_cola')",
            (empresa_id,),
        )
    leer = "SELECT empresa_id FROM abasto.envio_correo"
    sistema_a = contexto_de(a, None, "sistema", actor_tipo="sistema")
    assert await _empresas_visibles(motores_desechables.trabajador, sistema_a, leer) == [a.empresa_id]
    assert await _empresas_visibles(motores_desechables.api, contexto_de(a, a.administrador_id), leer) == [a.empresa_id]
    assert await _empresas_visibles(motores_desechables.api, contexto_de_plataforma(sa), leer) == [None]
    with pytest.raises(sqlalchemy.exc.ProgrammingError) as error:
        async with abrir(motores_desechables.api, contexto_de(a, a.administrador_id)) as sesion:
            await sesion.execute(
                text(
                    "INSERT INTO abasto.envio_correo (plantilla, destinatario, estado) "
                    "VALUES ('aviso', 'ana@abasto.test', 'en_cola')"
                )
            )
    assert sqlstate_de(error) == "42501"


@pytest.mark.criterio("RF-BD-031.CA1")
async def test_envio_correo_sigue_su_maquina(motores_desechables, empresas_ab) -> None:
    a = empresas_ab.a
    sistema_a = contexto_de(a, None, "sistema", actor_tipo="sistema")
    with pytest.raises(sqlalchemy.exc.ProgrammingError, match="TRANSICION_NO_PERMITIDA"):
        async with abrir(motores_desechables.trabajador, sistema_a) as sesion:
            await sesion.execute(
                text(
                    "INSERT INTO abasto.envio_correo (plantilla, destinatario, estado) "
                    "VALUES ('invitacion', 'bruno@abasto.test', 'enviado')"
                )
            )
    async with abrir(motores_desechables.trabajador, sistema_a) as sesion:
        id_ = (
            await sesion.execute(
                text(
                    "INSERT INTO abasto.envio_correo (plantilla, destinatario, estado) "
                    "VALUES ('invitacion', 'bruno@abasto.test', 'en_cola') RETURNING id"
                )
            )
        ).scalar_one()
        fila = (
            await sesion.execute(
                text(
                    "UPDATE abasto.envio_correo SET estado = 'enviado', proveedor_mensaje_id = 'buzon-0001', intentos = 1 "
                    "WHERE id = :id RETURNING estado, intentos, revision"
                ),
                {"id": id_},
            )
        ).one()
    assert tuple(fila) == ("enviado", 1, 2)
