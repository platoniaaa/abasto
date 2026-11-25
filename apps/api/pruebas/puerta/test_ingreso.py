"""Ingreso: último acceso, actividad de la empresa, inicio de sesión del super-admin y bloqueo por intentos (Tarea 5 de B1)."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from utiles_puerta import Conexiones, auditoria_de, insertar_sesion_ba, usuario_por_auth


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-004.CA8")
def test_iniciar_sesion_fija_ultimo_acceso_y_actividad_de_la_empresa(conexiones: Conexiones, ingreso: SimpleNamespace) -> None:
    antes = conexiones.admin.execute("SELECT clock_timestamp()").fetchall()[0][0]
    insertar_sesion_ba(conexiones.auth, ingreso.beto_auth, organizacion=ingreso.uno)
    assert usuario_por_auth(conexiones.admin, ingreso.beto_auth).ultimo_acceso_en >= antes
    assert conexiones.admin.execute(
        "SELECT ultima_actividad_en >= %s FROM abasto.empresa WHERE id = %s", (antes, ingreso.uno)
    ).fetchone() == (True,)
    assert conexiones.admin.execute(
        "SELECT ultima_actividad_en FROM abasto.empresa WHERE id = %s", (ingreso.dos,)
    ).fetchone() == (ingreso.actividad_inicial,)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-004.CA8")
def test_sesion_sin_organizacion_solo_fija_ultimo_acceso(conexiones: Conexiones, ingreso: SimpleNamespace) -> None:
    insertar_sesion_ba(conexiones.auth, ingreso.ana_auth)
    assert usuario_por_auth(conexiones.admin, ingreso.ana_auth).ultimo_acceso_en is not None
    assert conexiones.admin.execute(
        "SELECT count(*) FROM abasto.empresa WHERE ultima_actividad_en <> %s", (ingreso.actividad_inicial,)
    ).fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-004.CA8")
def test_elegir_la_empresa_activa_fija_su_actividad(conexiones: Conexiones, ingreso: SimpleNamespace) -> None:
    sid = insertar_sesion_ba(conexiones.auth, ingreso.ana_auth)
    conexiones.auth.execute('UPDATE better_auth.session SET "activeOrganizationId" = %s WHERE id = %s', (str(ingreso.dos), sid))
    assert conexiones.admin.execute(
        "SELECT id FROM abasto.empresa WHERE ultima_actividad_en <> %s", (ingreso.actividad_inicial,)
    ).fetchall() == [(ingreso.dos,)]


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-004.CA8")
def test_super_admin_no_mueve_la_actividad_de_empresas(conexiones: Conexiones, ingreso: SimpleNamespace) -> None:
    insertar_sesion_ba(conexiones.auth, ingreso.sa_auth, organizacion=ingreso.uno)
    assert conexiones.admin.execute(
        "SELECT count(*) FROM abasto.empresa WHERE ultima_actividad_en <> %s", (ingreso.actividad_inicial,)
    ).fetchone() == (0,)


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA5")
def test_inicio_de_sesion_del_super_admin_queda_en_auditoria(conexiones: Conexiones, ingreso: SimpleNamespace) -> None:
    insertar_sesion_ba(conexiones.auth, ingreso.sa_auth)
    [fila] = auditoria_de(conexiones.admin, "super_admin.inicio_sesion")
    assert (fila.empresa_id, fila.actor_tipo, fila.actor_usuario_id, fila.entidad, fila.entidad_id, fila.detalle, fila.canal) == (
        None,
        "super_admin",
        ingreso.sa.id,
        "usuario",
        ingreso.sa.id,
        {"resultado": "exitoso"},
        "web",
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA5")
def test_inicio_de_sesion_de_otra_persona_no_se_audita(conexiones: Conexiones, ingreso: SimpleNamespace) -> None:
    insertar_sesion_ba(conexiones.auth, ingreso.ana_auth, organizacion=ingreso.uno)
    assert auditoria_de(conexiones.admin, "super_admin.inicio_sesion") == []


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA5")
def test_intento_fallido_del_super_admin_queda_en_auditoria(conexiones: Conexiones, ingreso: SimpleNamespace) -> None:
    conexiones.auth.execute("INSERT INTO better_auth.bloqueo_ingreso (auth_user_id, intentos) VALUES (%s, 1)", (ingreso.sa_auth,))
    conexiones.auth.execute("UPDATE better_auth.bloqueo_ingreso SET intentos = 2 WHERE auth_user_id = %s", (ingreso.sa_auth,))
    filas = auditoria_de(conexiones.admin, "super_admin.inicio_sesion")
    assert [(f.actor_tipo, f.actor_usuario_id, f.entidad_id, f.detalle) for f in filas] == [
        ("sistema", None, ingreso.sa.id, {"resultado": "fallido", "intentos": 1}),
        ("sistema", None, ingreso.sa.id, {"resultado": "fallido", "intentos": 2}),
    ]


@pytest.mark.bd
def test_bloqueo_por_intentos_de_un_administrador_queda_en_cada_empresa(conexiones: Conexiones, ingreso: SimpleNamespace) -> None:
    for auth_id in (ingreso.ana_auth, ingreso.beto_auth):
        conexiones.auth.execute(
            "INSERT INTO better_auth.bloqueo_ingreso (auth_user_id, intentos, bloqueado_hasta) "
            "VALUES (%s, 10, now() + interval '15 minutes')",
            (auth_id,),
        )
    filas = auditoria_de(conexiones.admin, "sesion.bloqueo_por_intentos")
    assert sorted((f.empresa_id, f.actor_tipo, f.entidad, f.entidad_id, f.detalle) for f in filas) == sorted(
        [
            (ingreso.uno, "sistema", "usuario", ingreso.ana.id, {"intentos": 10}),
            (ingreso.dos, "sistema", "usuario", ingreso.ana.id, {"intentos": 10}),
        ]
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-004.CA8", "RF-ADM-001.CA5")
def test_una_sesion_que_nace_vencida_no_es_un_ingreso(conexiones: Conexiones, ingreso: SimpleNamespace) -> None:
    """Con la segunda clave, el cambio de contraseña abre una sesión ya vencida: la persona todavía no entró."""
    vencida = datetime.now(UTC) - timedelta(seconds=1)
    antes = usuario_por_auth(conexiones.admin, ingreso.beto_auth).ultimo_acceso_en
    insertar_sesion_ba(conexiones.auth, ingreso.beto_auth, organizacion=ingreso.uno, expira_en=vencida)
    insertar_sesion_ba(conexiones.auth, ingreso.sa_auth, expira_en=vencida)
    assert usuario_por_auth(conexiones.admin, ingreso.beto_auth).ultimo_acceso_en == antes
    assert auditoria_de(conexiones.admin, "super_admin.inicio_sesion") == []
    assert conexiones.admin.execute(
        "SELECT count(*) FROM abasto.empresa WHERE ultima_actividad_en <> %s", (ingreso.actividad_inicial,)
    ).fetchone() == (0,)
