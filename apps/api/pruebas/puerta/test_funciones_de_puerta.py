"""Funciones de puerta de `abasto_puerta` (07 RF-BD-007; Tarea 5 de B1). Los datos son sintéticos."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import psycopg
import pytest
from utiles_puerta import (
    CORREO_ANONIMO,
    INSTANTE_REAUTENTICACION,
    Conexiones,
    agregar_membresia,
    crear_empresa,
    desactivar_membresia,
    fijar_contexto,
    insertar_acceso_soporte,
    insertar_invitacion,
    insertar_sesion_ba,
    insertar_usuario_ba,
    marcar_super_admin,
    usuario_por_auth,
    usuario_por_id,
)


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-009.CA5", "RF-BD-007.CA1")
def test_sesion_vigente_entrega_solo_siete_columnas(conexiones: Conexiones) -> None:
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    ana = usuario_por_auth(conexiones.admin, ana_auth)
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    sid = insertar_sesion_ba(conexiones.auth, ana_auth, organizacion=empresa, reautenticado_en=INSTANTE_REAUTENTICACION)
    cursor = conexiones.api.execute("SELECT * FROM app.sesion_vigente(%s)", (sid,))
    assert cursor.description is not None
    assert [c.name for c in cursor.description] == [
        "auth_user_id",
        "organizacion_activa_id",
        "expira_en",
        "reautenticado_en",
        "usuario_id",
        "segundo_factor_verificado_en",  # B10 (06 RF-SEG-011.CA9), revisión `d5f7b9c1e3a4`
        "segundo_factor_activo",  # B10, revisión de seguridad A7 (`c0e2f4a6b8d1`)
    ]
    [(auth_user_id, organizacion, _, reautenticado_en, usuario_id, segundo_factor, activo)] = cursor.fetchall()
    assert segundo_factor is None and activo is False  # la sesión no verificó ningún código y la cuenta no tiene 2FA
    assert (auth_user_id, organizacion, reautenticado_en, usuario_id) == (
        ana_auth,
        str(empresa),
        INSTANTE_REAUTENTICACION,
        ana.id,
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-009.CA5")
def test_sesion_vencida_o_inexistente_da_0_filas(conexiones: Conexiones) -> None:
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    vencida = insertar_sesion_ba(conexiones.auth, ana_auth, expira_en=datetime.now(UTC) - timedelta(minutes=1))
    for sid in (vencida, "no-existe"):
        assert conexiones.api.execute("SELECT * FROM app.sesion_vigente(%s)", (sid,)).fetchall() == []


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-009.CA5")
@pytest.mark.parametrize("rol", ["api", "trabajador"])
@pytest.mark.parametrize(
    "tabla", ["user", "session", "account", "verification", "organization", "member", "jwks", "bloqueo_ingreso"]
)
def test_api_y_trabajador_no_leen_better_auth(conexiones: Conexiones, rol: str, tabla: str) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        getattr(conexiones, rol).execute(f'SELECT 1 FROM better_auth."{tabla}" LIMIT 1')


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-026.CA7", "RF-BD-007.CA5")
def test_empresas_del_usuario_ignora_miembros_que_better_auth_aun_tenga(conexiones: Conexiones) -> None:
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    ana = usuario_por_auth(conexiones.admin, ana_auth)
    otro = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "otro@abasto.test"))
    uno = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    dos = crear_empresa(conexiones.admin, "Distribuidora Prueba Dos SpA", otro.id, estado="suspendida")
    agregar_membresia(conexiones.admin, dos, ana.id, "comprador")
    tres = crear_empresa(conexiones.admin, "Repuestos Prueba Tres SpA", otro.id)
    desactivar_membresia(conexiones.admin, agregar_membresia(conexiones.admin, tres, ana.id, "comprador"))
    conexiones.admin.execute(
        'INSERT INTO better_auth.member (id, "organizationId", "userId", role, "createdAt") VALUES (%s, %s, %s, %s, now())',
        (uuid4().hex, str(tres), ana_auth, "comprador"),
    )
    cuatro = crear_empresa(conexiones.admin, "Bodega Prueba Cuatro SpA", otro.id)
    agregar_membresia(conexiones.admin, cuatro, ana.id, "comprador")
    conexiones.admin.execute(
        "UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', "
        "eliminacion_programada_en = now() WHERE id = %s",
        (cuatro,),
    )
    conexiones.admin.execute(
        "UPDATE abasto.empresa SET estado = 'eliminada', eliminacion_programada_en = NULL, eliminada_en = now() WHERE id = %s",
        (cuatro,),
    )
    cursor = conexiones.api.execute("SELECT * FROM app.empresas_del_usuario(%s)", (ana.id,))
    assert cursor.description is not None
    assert [c.name for c in cursor.description] == ["empresa_id", "nombre_fantasia", "estado", "rol"]
    assert cursor.fetchall() == [
        (dos, "Distribuidora Prueba Dos SpA", "suspendida", "comprador"),
        (uno, "Ferretería Prueba Uno SpA", "activa", "administrador"),
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA3")
def test_buscar_invitacion_devuelve_la_pendiente_vigente(conexiones: Conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    invitacion = insertar_invitacion(conexiones.admin, empresa, "eva@abasto.test", token_hash=sha256(b"vigente").hexdigest())
    cursor = conexiones.api.execute("SELECT * FROM app.buscar_invitacion(%s)", (sha256(b"vigente").hexdigest(),))
    assert cursor.description is not None
    # T12-1: además de la invitación, la empresa, el correo y el rol, trae lo que muestra su página.
    assert [c.name for c in cursor.description] == [
        "invitacion_id",
        "empresa_id",
        "correo",
        "rol",
        "empresa_nombre",
        "invitada_por_nombre",
        "vence_en",
    ]
    [fila] = cursor.fetchall()
    assert fila[:6] == (invitacion, empresa, "eva@abasto.test", "comprador", "Ferretería Prueba Uno SpA", None)
    assert fila[6] is not None


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA3")
@pytest.mark.parametrize("caso", ["revocada", "vencida", "pendiente_vencida", "inexistente"])
def test_buscar_invitacion_no_distingue_otros_estados(conexiones: Conexiones, caso: str) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    token_hash = sha256(caso.encode()).hexdigest()
    if caso == "pendiente_vencida":
        insertar_invitacion(
            conexiones.admin, empresa, "eva@abasto.test", token_hash=token_hash, vence_en=datetime.now(UTC) - timedelta(minutes=1)
        )
    elif caso != "inexistente":
        insertar_invitacion(conexiones.admin, empresa, "eva@abasto.test", token_hash=token_hash, estado=caso)
    assert conexiones.api.execute("SELECT * FROM app.buscar_invitacion(%s)", (token_hash,)).fetchall() == []


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA4")
def test_resolver_acceso_soporte_autorizado(conexiones: Conexiones, soporte: SimpleNamespace) -> None:
    acceso = insertar_acceso_soporte(
        conexiones.admin, soporte.empresa, autorizado_por=soporte.ana.id, solicitado_por=soporte.sa.id, vence_en=soporte.vence
    )
    assert conexiones.api.execute("SELECT * FROM app.resolver_acceso_soporte(%s, %s)", (acceso, soporte.sa.id)).fetchall() == [
        (soporte.empresa, "lectura", soporte.vence)
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA4")
@pytest.mark.parametrize("caso", ["vencido", "revocado", "otro_usuario", "directa_sin_super_admin", "administrador_desactivado"])
def test_resolver_acceso_soporte_rechaza(conexiones: Conexiones, soporte: SimpleNamespace, caso: str) -> None:
    datos = {"autorizado_por": soporte.ana.id, "solicitado_por": soporte.sa.id, "vence_en": soporte.vence}
    pide = soporte.sa.id
    if caso == "vencido":
        datos["vence_en"] = datetime.now(UTC) - timedelta(minutes=1)
    elif caso == "revocado":
        datos["estado"] = "revocado"
    elif caso == "otro_usuario":
        pide = soporte.ana.id
    elif caso == "directa_sin_super_admin":
        datos["solicitado_por"], pide = None, soporte.ana.id
    acceso = insertar_acceso_soporte(conexiones.admin, soporte.empresa, **datos)
    if caso == "administrador_desactivado":
        otra = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "otra@abasto.test"))
        agregar_membresia(conexiones.admin, soporte.empresa, otra.id, "administrador")
        desactivar_membresia(conexiones.admin, soporte.membresia_ana)
    assert conexiones.api.execute("SELECT * FROM app.resolver_acceso_soporte(%s, %s)", (acceso, pide)).fetchall() == []


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA4")
def test_resolver_acceso_soporte_directo_del_super_admin(conexiones: Conexiones, soporte: SimpleNamespace) -> None:
    acceso = insertar_acceso_soporte(
        conexiones.admin, soporte.empresa, autorizado_por=soporte.ana.id, solicitado_por=None, vence_en=soporte.vence
    )
    assert (
        len(conexiones.api.execute("SELECT * FROM app.resolver_acceso_soporte(%s, %s)", (acceso, soporte.sa.id)).fetchall()) == 1
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA1")
def test_preferencias_correo_solo_de_miembros_de_la_empresa_del_contexto(conexiones: Conexiones) -> None:
    ana, beto, carla = (
        usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, f"{n}@abasto.test"))
        for n in ("ana", "beto", "carla")
    )
    uno = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    agregar_membresia(conexiones.admin, uno, beto.id, "comprador")
    crear_empresa(conexiones.admin, "Distribuidora Prueba Dos SpA", carla.id)
    for usuario, por_correo in ((ana, False), (beto, True), (carla, True)):
        conexiones.admin.execute(
            "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'invitacion.aceptada', %s)",
            (usuario.id, por_correo),
        )
    with conexiones.trabajador.transaction():
        fijar_contexto(conexiones.trabajador, empresa_id=uno)
        filas = conexiones.trabajador.execute(
            "SELECT * FROM app.preferencias_correo('invitacion.aceptada', %s)", ([ana.id, beto.id, carla.id],)
        ).fetchall()
    assert set(filas) == {(ana.id, False), (beto.id, True)}


@pytest.mark.bd
@pytest.mark.criterio("RF-BD-007.CA1")
def test_preferencias_correo_en_plataforma_solo_de_super_admins(conexiones: Conexiones) -> None:
    sa_auth = insertar_usuario_ba(conexiones.auth, "fundador@abasto.test")
    marcar_super_admin(conexiones.migraciones, sa_auth)
    sa, ana = (
        usuario_por_auth(conexiones.admin, sa_auth),
        usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test")),
    )
    for usuario in (sa, ana):
        conexiones.admin.execute(
            "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'empresa.creada', true)",
            (usuario.id,),
        )
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=sa.id, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
        assert conexiones.api.execute(
            "SELECT * FROM app.preferencias_correo('empresa.creada', %s)", ([sa.id, ana.id],)
        ).fetchall() == [(sa.id, True)]


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
def test_cambiar_nombre_toca_solo_el_nombre(conexiones: Conexiones) -> None:
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    ana = usuario_por_auth(conexiones.admin, ana_auth)
    fila = """SELECT to_jsonb(u) - ARRAY['name', 'updatedAt'] FROM better_auth."user" u WHERE id = %s"""
    antes = conexiones.admin.execute(fila, (ana_auth,)).fetchone()
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=ana.id, rol="usuario", actor_tipo="usuario")
        conexiones.api.execute("SELECT app.cambiar_nombre_usuario(%s, %s)", (ana.id, "Ana María Compras"))
    assert conexiones.admin.execute(fila, (ana_auth,)).fetchone() == antes
    assert usuario_por_auth(conexiones.admin, ana_auth).nombre == "Ana María Compras"


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
@pytest.mark.parametrize("nombre", ["A", "x" * 81])
def test_cambiar_nombre_fuera_de_largo(conexiones: Conexiones, nombre: str) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    with pytest.raises(psycopg.errors.CheckViolation), conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=ana.id, rol="usuario", actor_tipo="usuario")
        conexiones.api.execute("SELECT app.cambiar_nombre_usuario(%s, %s)", (ana.id, nombre))


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
def test_revocar_sesiones_borra_solo_las_de_esa_persona(conexiones: Conexiones) -> None:
    ana_auth, beto_auth = (insertar_usuario_ba(conexiones.auth, c) for c in ("ana@abasto.test", "beto@abasto.test"))
    ana = usuario_por_auth(conexiones.admin, ana_auth)
    for auth_id in (ana_auth, ana_auth, beto_auth):
        insertar_sesion_ba(conexiones.auth, auth_id)
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=ana.id, rol="usuario", actor_tipo="usuario")
        assert conexiones.api.execute("SELECT app.revocar_sesiones_usuario(%s)", (ana.id,)).fetchone() == (2,)
    assert conexiones.admin.execute('SELECT "userId" FROM better_auth.session').fetchall() == [(beto_auth,)]


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
def test_borrar_cuenta_borra_better_auth_y_anonimiza(conexiones: Conexiones) -> None:
    ana = usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, "ana@abasto.test"))
    beto_auth = insertar_usuario_ba(conexiones.auth, "beto@abasto.test")
    beto = usuario_por_auth(conexiones.admin, beto_auth)
    empresa = crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", ana.id)
    membresia = agregar_membresia(conexiones.admin, empresa, beto.id, "comprador")
    insertar_sesion_ba(conexiones.auth, beto_auth)
    conexiones.auth.execute(
        'INSERT INTO better_auth.account (id, "accountId", "providerId", "userId", password, "createdAt", "updatedAt") '
        "VALUES (%s, %s, %s, %s, %s, now(), now())",
        (uuid4().hex, beto_auth, "credential", beto_auth, "hash-sintetico"),
    )
    ajena = insertar_usuario_ba(conexiones.auth, "ajena@abasto.test")
    filas_verificacion = [
        ("beto@abasto.test", "valor-sintetico"),
        ("reset-password:token-de-beto", beto_auth),
        ("enlace-verificacion:beto@abasto.test", "valor-sintetico"),
        ("reset-password:token-de-ajena", ajena),
        ("enlace-verificacion:ajena@abasto.test", "valor-sintetico"),
    ]
    for identificador, valor in filas_verificacion:
        conexiones.auth.execute(
            'INSERT INTO better_auth.verification (id, identifier, value, "expiresAt") '
            "VALUES (%s, %s, %s, now() + interval '1 day')",
            (uuid4().hex, identificador, valor),
        )
    conexiones.admin.execute(
        "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (%s, 'invitacion.aceptada', true)",
        (beto.id,),
    )
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=beto.id, rol="usuario", actor_tipo="usuario")
        assert conexiones.api.execute("SELECT app.borrar_cuenta_usuario(%s)", (beto.id,)).fetchone() == (True,)
    for consulta in (
        'SELECT count(*) FROM better_auth."user" WHERE id = %(a)s',
        'SELECT count(*) FROM better_auth.session WHERE "userId" = %(a)s',
        'SELECT count(*) FROM better_auth.account WHERE "userId" = %(a)s',
        "SELECT count(*) FROM better_auth.verification WHERE identifier LIKE '%%beto%%' OR value = %(a)s",
        'SELECT count(*) FROM better_auth.member WHERE "userId" = %(a)s',
        "SELECT count(*) FROM abasto.preferencia_aviso WHERE usuario_id = %(u)s",
    ):
        assert conexiones.admin.execute(consulta, {"a": beto_auth, "u": beto.id}).fetchone() == (0,)
    assert conexiones.admin.execute("SELECT identifier FROM better_auth.verification ORDER BY identifier").fetchall() == [
        ("enlace-verificacion:ajena@abasto.test",),
        ("reset-password:token-de-ajena",),
    ]
    eliminado = usuario_por_id(conexiones.admin, beto.id)
    assert (eliminado.nombre, eliminado.correo, eliminado.eliminado_en is not None) == (
        "Usuario eliminado",
        CORREO_ANONIMO.format(usuario_id=beto.id),
        True,
    )
    assert conexiones.admin.execute("SELECT estado FROM abasto.membresia WHERE id = %s", (membresia,)).fetchone() == (
        "desactivada",
    )
    with conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=beto.id, rol="usuario", actor_tipo="usuario")
        assert conexiones.api.execute("SELECT app.borrar_cuenta_usuario(%s)", (beto.id,)).fetchone() == (False,)


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-033.CA5")
@pytest.mark.parametrize(
    "sentencia",
    [
        "SELECT app.cambiar_nombre_usuario(%(otro)s, 'Nombre Ajeno')",
        "SELECT app.revocar_sesiones_usuario(%(otro)s)",
        "SELECT app.borrar_cuenta_usuario(%(otro)s)",
    ],
)
def test_funciones_de_cuenta_sobre_otra_persona_abortan(conexiones: Conexiones, sentencia: str) -> None:
    ana, beto = (
        usuario_por_auth(conexiones.admin, insertar_usuario_ba(conexiones.auth, c))
        for c in ("ana@abasto.test", "beto@abasto.test")
    )
    with pytest.raises(psycopg.errors.RaiseException, match="CONTEXTO_INVALIDO"), conexiones.api.transaction():
        fijar_contexto(conexiones.api, usuario_id=ana.id, rol="usuario", actor_tipo="usuario")
        conexiones.api.execute(sentencia, {"otro": beto.id})
    assert usuario_por_id(conexiones.admin, beto.id).nombre == "Ana Prueba"
