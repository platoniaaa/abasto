"""La revisión de la baja también limpia lo que dejaron las cuentas cerradas y las membresías desactivadas antes de ella."""

import importlib.util
from typing import Any
from uuid import UUID

import psycopg
import pytest
from utiles_bd import revision_por_slug
from utiles_puerta import agregar_membresia, crear_empresa, desactivar_membresia, insertar_usuario_ba, usuario_por_auth

from abasto_api.ubicaciones import RUTA_MIGRACIONES
from infra.local.bd_local import aplicar_migraciones

REVISION = revision_por_slug("baja_borra_datos_personales")


def _anterior() -> str:
    """`down_revision` leída del archivo: sigue sirviendo si al unir ramas se vuelve a encadenar."""
    [archivo] = (RUTA_MIGRACIONES / "versions").glob(f"*_{REVISION}_*.py")
    especificacion = importlib.util.spec_from_file_location("revision_de_la_baja", archivo)
    assert especificacion is not None and especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return str(modulo.down_revision)


def _datos(con: psycopg.Connection[Any], empresa: UUID, usuario: UUID) -> None:
    con.execute(
        "INSERT INTO abasto.canal_persona (empresa_id, usuario_id, canal) VALUES (%s, %s, 'whatsapp')", (empresa, usuario)
    )
    con.execute(
        "INSERT INTO abasto.suscripcion_push (empresa_id, usuario_id, endpoint, clave_p256dh, clave_auth) "
        "VALUES (%s, %s, 'https://push.invalid/x', %s, %s)",
        (empresa, usuario, "B" + "x" * 86, "a" * 22),
    )
    fila = con.execute(
        "INSERT INTO abasto.conversacion (empresa_id, usuario_id, titulo, instrucciones_version, herramientas_version) "
        "VALUES (%s, %s, 'Título', '1', '1') RETURNING id",
        (empresa, usuario),
    ).fetchone()
    assert fila is not None
    con.execute(
        "INSERT INTO abasto.mensaje (empresa_id, conversacion_id, rol, contenido) VALUES (%s, %s, 'usuario', 'Pregunta')",
        (empresa, fila[0]),
    )


def _quedan(con: psycopg.Connection[Any], usuario: UUID) -> tuple[Any, ...]:
    fila = con.execute(
        "SELECT (SELECT count(*) FROM abasto.canal_persona WHERE usuario_id = %(u)s), "
        "(SELECT count(*) FROM abasto.suscripcion_push WHERE usuario_id = %(u)s), "
        "(SELECT titulo FROM abasto.conversacion WHERE usuario_id = %(u)s), "
        "(SELECT m.contenido FROM abasto.mensaje m JOIN abasto.conversacion c ON c.id = m.conversacion_id "
        " WHERE c.usuario_id = %(u)s)",
        {"u": usuario},
    ).fetchone()
    assert fila is not None
    return tuple(fila)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA1", "RF-ABA-101.CA6")
def test_limpia_lo_que_quedo_de_antes_y_nada_mas(base_vacia: Any) -> None:
    aplicar_migraciones(base_vacia.migraciones, _anterior())
    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        personas = {
            nombre: usuario_por_auth(con, insertar_usuario_ba(con, f"{nombre}@abasto.test")).id
            for nombre in ("ana", "activa", "dejo", "cerro")
        }
        empresa = crear_empresa(con, "Ferretería Prueba Uno SpA", personas["ana"])
        membresias = {n: agregar_membresia(con, empresa, personas[n], "comprador") for n in ("activa", "dejo", "cerro")}
        for nombre in membresias:
            _datos(con, empresa, personas[nombre])
        desactivar_membresia(con, membresias["dejo"])
        con.execute(
            'DELETE FROM better_auth."user" WHERE id = (SELECT auth_user_id FROM abasto.usuario WHERE id = %s)',
            (personas["cerro"],),
        )
        assert _quedan(con, personas["cerro"]) == (1, 1, "Título", "Pregunta")
        auditoria_antes = con.execute("SELECT count(*) FROM abasto.auditoria").fetchone()

    aplicar_migraciones(base_vacia.migraciones, REVISION)

    with psycopg.connect(base_vacia.admin, autocommit=True) as con:
        assert _quedan(con, personas["activa"]) == (1, 1, "Título", "Pregunta")
        assert _quedan(con, personas["dejo"]) == (0, 0, "Título", "Pregunta")  # RF-ABA-101.CA5
        assert _quedan(con, personas["cerro"]) == (0, 0, None, None)
        [fila] = con.execute(
            "SELECT detalle FROM abasto.auditoria WHERE accion = 'mantencion.migracion_datos' AND traza_id = %s", (REVISION,)
        ).fetchall()
        assert fila[0] == {"revision": REVISION, "filas": 6}
        despues = con.execute("SELECT count(*) FROM abasto.auditoria").fetchone()
        assert auditoria_antes is not None and despues == (auditoria_antes[0] + 1,)
