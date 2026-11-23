"""Siembra mínima de una empresa para las pruebas de auditoría, avisos y envíos (Tarea 4 de B1).

Todo es sintético: correos `@abasto.test`, empresas con nombre de prueba. Se escribe con una conexión que salta la RLS
(la de `postgres` de `conexion_desechable`), igual que `sembrar_raices`: aquí se prepara el terreno.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import psycopg


@dataclass(frozen=True)
class EmpresaMinima:
    """Los ids de una empresa sembrada por `sembrar_empresa_minima`."""

    empresa_id: UUID
    administrador_id: UUID
    comprador_id: UUID
    sucursal_id: UUID


_INSERTAR_USUARIO = "INSERT INTO abasto.usuario (id, auth_user_id, correo, nombre, es_super_admin) VALUES (%s, %s, %s, %s, %s)"


def _sembrar_usuario(con: psycopg.Connection[Any], correo: str, nombre: str, es_super_admin: bool) -> UUID:
    usuario = uuid4()
    con.execute(_INSERTAR_USUARIO, (usuario, f"ba-{usuario.hex[:12]}", correo, nombre, es_super_admin))
    return usuario


def sembrar_empresa_minima(
    con: psycopg.Connection[Any], nombre: str, correo_administrador: str, correo_comprador: str
) -> EmpresaMinima:
    """En una transacción: dos usuarios, la empresa `activa`, la sucursal "Casa matriz" (`CM`), las membresías `administrador` y
    `comprador` activas y el plan Gratis asignado, con las columnas obligatorias de 07 §3.4.1."""
    with con.transaction():
        administrador = _sembrar_usuario(con, correo_administrador, "Administrador de prueba", False)
        comprador = _sembrar_usuario(con, correo_comprador, "Comprador de prueba", False)
        empresa, sucursal = uuid4(), uuid4()
        con.execute("INSERT INTO abasto.empresa (id, nombre_fantasia, estado) VALUES (%s, %s, 'activa')", (empresa, nombre))
        con.execute(
            "INSERT INTO abasto.sucursal (id, empresa_id, codigo, nombre) VALUES (%s, %s, 'CM', 'Casa matriz')",
            (sucursal, empresa),
        )
        for usuario, rol in ((administrador, "administrador"), (comprador, "comprador")):
            con.execute(
                "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol, estado) VALUES (%s, %s, %s, 'activa')",
                (empresa, usuario, rol),
            )
        con.execute(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde) SELECT %s, id, now() FROM app.plan_vigente('gratis')",
            (empresa,),
        )
    return EmpresaMinima(empresa_id=empresa, administrador_id=administrador, comprador_id=comprador, sucursal_id=sucursal)


def sembrar_super_admin(con: psycopg.Connection[Any], correo: str) -> UUID:
    """Un usuario con `es_super_admin` verdadero; devuelve su id."""
    with con.transaction():
        return _sembrar_usuario(con, correo, "Fundador de prueba", True)
