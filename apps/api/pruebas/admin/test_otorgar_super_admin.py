"""El comando `abasto-admin otorgar-super-admin` (07 RF-BD-026.CA6; 01 RF-ADM-001; Tarea 5 de B1). Los datos son sintéticos."""

import pytest
from utiles_bd import UrlsBase
from utiles_puerta import Conexiones, auditoria_de, crear_empresa, insertar_usuario_ba, usuario_por_auth

from abasto_api.admin.comando import principal

pytestmark = pytest.mark.bd


@pytest.mark.criterio("RF-BD-026.CA6", "RF-ADM-001.CA1", "RF-SEG-009.CA6")
def test_otorgar_super_admin_marca_la_cuenta_y_audita(
    conexiones: Conexiones, base_desechable: UrlsBase, capsys: pytest.CaptureFixture[str]
) -> None:
    auth_id = insertar_usuario_ba(conexiones.auth, "fundador@abasto.test", nombre="Fundador Prueba")
    u = usuario_por_auth(conexiones.admin, auth_id)
    assert principal(["otorgar-super-admin", "Fundador@Abasto.test"], {"BD_MIGRACIONES_URL": base_desechable.migraciones}) == 0
    assert capsys.readouterr().out.strip() == "Listo: fundador@abasto.test ahora es super-admin (1 de 2)."
    assert conexiones.admin.execute('SELECT role FROM better_auth."user" WHERE id = %s', (auth_id,)).fetchone() == ("admin",)
    assert usuario_por_auth(conexiones.admin, auth_id).es_super_admin is True
    [fila] = auditoria_de(conexiones.admin, "usuario.super_admin_otorgado")
    assert (fila.empresa_id, fila.actor_tipo, fila.actor_usuario_id, fila.entidad, fila.entidad_id, fila.canal) == (
        None,
        "sistema",
        None,
        "usuario",
        u.id,
        "script",
    )
    assert (fila.antes, fila.despues) == ({"id": str(u.id), "es_super_admin": False}, {"id": str(u.id), "es_super_admin": True})


@pytest.mark.criterio("RF-BD-026.CA6", "RF-ADM-001.CA1")
@pytest.mark.parametrize(
    ("caso", "mensaje"),
    [
        ("sin_cuenta", "No hay una cuenta con nadie@abasto.test."),
        ("no_verificada", "La cuenta nadie@abasto.test todavía no verifica su correo. Pídele que use el enlace que le llegó."),
        (
            "con_membresia",
            "La cuenta nadie@abasto.test pertenece a una empresa, y un super-admin no puede tener membresías. Usa otro correo.",
        ),
    ],
)
def test_otorgar_super_admin_rechaza(
    conexiones: Conexiones, base_desechable: UrlsBase, capsys: pytest.CaptureFixture[str], caso: str, mensaje: str
) -> None:
    if caso != "sin_cuenta":
        auth_id = insertar_usuario_ba(conexiones.auth, "nadie@abasto.test", verificado=caso != "no_verificada")
        if caso == "con_membresia":
            crear_empresa(conexiones.admin, "Ferretería Prueba Uno SpA", usuario_por_auth(conexiones.admin, auth_id).id)
    assert principal(["otorgar-super-admin", "nadie@abasto.test"], {"BD_MIGRACIONES_URL": base_desechable.migraciones}) == 1
    assert capsys.readouterr().err.strip() == mensaje
    assert conexiones.admin.execute("SELECT count(*) FROM abasto.usuario WHERE es_super_admin").fetchone() == (0,)
    assert auditoria_de(conexiones.admin, "usuario.super_admin_otorgado") == []


@pytest.mark.criterio("RF-SEG-009.CA6")
def test_otorgar_super_admin_respeta_super_admin_max(
    conexiones: Conexiones, base_desechable: UrlsBase, capsys: pytest.CaptureFixture[str]
) -> None:
    for correo in ("uno@abasto.test", "dos@abasto.test", "tres@abasto.test"):
        insertar_usuario_ba(conexiones.auth, correo)
    entorno = {"BD_MIGRACIONES_URL": base_desechable.migraciones}
    assert [
        principal(["otorgar-super-admin", c], entorno) for c in ("uno@abasto.test", "dos@abasto.test", "tres@abasto.test")
    ] == [0, 0, 1]
    assert capsys.readouterr().err.strip() == "Ya hay 2 cuentas de super-admin, el máximo que permite super_admin_max."
    assert conexiones.admin.execute("SELECT correo FROM abasto.usuario WHERE es_super_admin ORDER BY correo").fetchall() == [
        ("dos@abasto.test",),
        ("uno@abasto.test",),
    ]
    assert len(auditoria_de(conexiones.admin, "usuario.super_admin_otorgado")) == 2


@pytest.mark.criterio("RF-BD-026.CA6")
def test_otorgar_super_admin_dos_veces_no_duplica(
    conexiones: Conexiones, base_desechable: UrlsBase, capsys: pytest.CaptureFixture[str]
) -> None:
    insertar_usuario_ba(conexiones.auth, "fundador@abasto.test")
    entorno = {"BD_MIGRACIONES_URL": base_desechable.migraciones}
    assert (
        principal(["otorgar-super-admin", "fundador@abasto.test"], entorno),
        principal(["otorgar-super-admin", "fundador@abasto.test"], entorno),
    ) == (0, 0)
    assert (
        capsys.readouterr().out.strip().splitlines()[-1] == "La cuenta fundador@abasto.test ya era super-admin. No cambié nada."
    )
    assert len(auditoria_de(conexiones.admin, "usuario.super_admin_otorgado")) == 1


@pytest.mark.criterio("RF-BD-026.CA6", "RF-SEG-009.CA6")
@pytest.mark.parametrize(
    ("url", "mensaje"),
    [
        (None, "Falta BD_MIGRACIONES_URL. Corre: uv run --env-file .env abasto-admin otorgar-super-admin <correo>"),
        ("api", "Este comando corre solo con el rol abasto_migraciones (BD_MIGRACIONES_URL)."),
    ],
)
def test_otorgar_super_admin_exige_el_rol_de_migraciones(
    conexiones: Conexiones, base_desechable: UrlsBase, capsys: pytest.CaptureFixture[str], url: str | None, mensaje: str
) -> None:
    insertar_usuario_ba(conexiones.auth, "fundador@abasto.test")
    entorno = {} if url is None else {"BD_MIGRACIONES_URL": base_desechable.api}
    assert principal(["otorgar-super-admin", "fundador@abasto.test"], entorno) == 2
    assert capsys.readouterr().err.strip() == mensaje
    assert conexiones.admin.execute("SELECT count(*) FROM abasto.usuario WHERE es_super_admin").fetchone() == (0,)
