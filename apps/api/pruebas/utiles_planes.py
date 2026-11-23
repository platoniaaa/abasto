"""Ayudantes de las pruebas de C6, de la idempotencia y de la revisión de filas (Tarea 9 de B1).

Todo corre con datos sintéticos (`@abasto.test`, "Ferretería Prueba Uno SpA"). La conexión de `postgres` (`base.admin`) solo
prepara datos o los lee para comprobar; lo que cada prueba verifica pasa por la API, que se conecta con `abasto_api`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb
from starlette.testclient import TestClient
from utiles_auth import EmisorDeTokens, UsuarioBA, bearer, crear_sesion_ba
from utiles_bd import UrlsBase
from utiles_puerta import (
    desactivar_membresia,
    fijar_contexto,
    insertar_invitacion,
    insertar_usuario_ba,
    marcar_super_admin,
)

from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, Motores, RolContexto

NOMBRE_EMPRESA = "Ferretería Prueba Uno SpA"
SOLICITUD_C6 = "sol-c6-prueba"
_DIAS_DE_INVITACION = 7

_CUENTAS: dict[UUID, tuple[str, str, UrlsBase]] = {}
"""`abasto.usuario.id` -> (id de Better Auth, correo, base) de los usuarios que creó `crear_usuario`: `cabeceras_de` los usa."""


@dataclass
class EntornoC6:
    """Una base desechable y los motores de la API y del trabajador hacia ella; `pids` anota los `pg_backend_pid` que se midan."""

    base: UrlsBase
    motores: Motores
    pids: list[int]


@dataclass(frozen=True)
class InvitacionPendiente:
    """Una invitación pendiente de la empresa (con `revision` = 1)."""

    id: UUID


class ClienteC6(TestClient):
    """El cliente de pruebas de la API con las rutas de `/api/v1/pruebas_c6` y el emisor de los tokens que acepta."""

    emisor: EmisorDeTokens


def _conectar(url: str) -> psycopg.Connection[Any]:
    return psycopg.connect(url, autocommit=True)


def ahora() -> datetime:
    """El instante actual en UTC (el reloj del PC, que es también el de la base local)."""
    return datetime.now(UTC)


def contar(base: UrlsBase, sql: str, *args: object) -> int:
    """El entero de la primera columna de la primera fila de `sql` (parámetros `%s`), con la conexión de administración."""
    with _conectar(base.admin) as con:
        fila = con.execute(sql, args).fetchone()
    assert fila is not None
    return int(fila[0])


def filas_de(base: UrlsBase, sql: str, *args: object) -> list[tuple[Any, ...]]:
    """Todas las filas de `sql` (parámetros `%s`), con la conexión de administración."""
    with _conectar(base.admin) as con:
        return [tuple(fila) for fila in con.execute(sql, args).fetchall()]


def crear_usuario(base: UrlsBase, correo: str, *, es_super_admin: bool = False) -> UUID:
    """Inserta la cuenta en `better_auth."user"` con `abasto_auth` (el camino real de la web), con el correo verificado.

    Devuelve el `abasto.usuario.id` que deja `app.espejo_usuario`.
    """
    with _conectar(base.auth) as auth, _conectar(base.admin) as admin:
        auth_user_id = insertar_usuario_ba(auth, correo)
        if es_super_admin:
            with _conectar(base.migraciones) as migraciones:
                marcar_super_admin(migraciones, auth_user_id)
        fila = admin.execute("SELECT id FROM abasto.usuario WHERE auth_user_id = %s", (auth_user_id,)).fetchone()
    assert fila is not None
    usuario_id = UUID(str(fila[0]))
    _CUENTAS[usuario_id] = (auth_user_id, correo, base)
    return usuario_id


@dataclass(frozen=True)
class EmpresaC6:
    """Una empresa de prueba para C6: sus Administradores, su sucursal principal, su plan asignado y su solicitud de plan."""

    id: UUID
    administradores: tuple[UUID, ...]
    sucursal_principal_id: UUID
    plan_asignado_id: UUID | None
    solicitud_id: UUID | None

    def contexto(
        self, usuario_id: UUID | None = None, rol: str = "administrador", sucursal_ids: tuple[UUID, ...] = ()
    ) -> ContextoC7:
        """El C7 de `usuario_id` (por defecto el primer Administrador) con `rol`; actor `usuario`."""
        es_encargado = rol == RolContexto.ENCARGADO_SUCURSAL
        return ContextoC7(
            empresa_id=self.id,
            usuario_id=usuario_id or self.administradores[0],
            rol=RolContexto(rol),
            sucursal_ids=sucursal_ids if (sucursal_ids or es_encargado) else TODAS,
            acceso_soporte_id=None,
            es_plataforma=False,
            actor_tipo=ActorTipo.USUARIO,
            solicitud_id=SOLICITUD_C6,
        )


def _correo_nuevo(prefijo: str) -> str:
    return f"{prefijo}-{uuid4().hex[:8]}@abasto.test"


def crear_empresa_c6(
    base: UrlsBase,
    *,
    limites_propios: Mapping[str, object] | None = None,
    administradores: int = 1,
    sin_plan_asignado: bool = False,
    solicitud: str | None = None,
) -> EmpresaC6:
    """ "Ferretería Prueba Uno SpA" (`activa`, `autoservicio`) con su sucursal principal, sus Administradores con membresía activa
    y, salvo `sin_plan_asignado`, el `plan_asignado` Gratis (con `limites_propios`).

    Con `solicitud = "integrando"` deja además una `solicitud_plan_pago` en `integrando` (por `llamada_agendada`, como manda
    `transicion_permitida`).
    """
    if solicitud not in (None, "integrando"):
        raise ValueError(f"crear_empresa_c6 no conoce la solicitud {solicitud!r}")
    ids_administradores = tuple(crear_usuario(base, _correo_nuevo("admin")) for _ in range(administradores))
    empresa_id, sucursal_id = uuid4(), uuid4()
    plan_asignado_id = None if sin_plan_asignado else uuid4()
    solicitud_id = None if solicitud is None else uuid4()
    with _conectar(base.admin) as con:
        with con.transaction():
            fijar_contexto(con, empresa_id=empresa_id)
            con.execute(
                "INSERT INTO abasto.empresa (id, nombre_fantasia, origen_alta) VALUES (%s, %s, 'autoservicio')",
                (empresa_id, NOMBRE_EMPRESA),
            )
            con.execute(
                "INSERT INTO abasto.sucursal (id, empresa_id, codigo, nombre) VALUES (%s, %s, 'principal', 'Casa Matriz')",
                (sucursal_id, empresa_id),
            )
            for administrador in ids_administradores:
                con.execute(
                    "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol) VALUES (%s, %s, 'administrador')",
                    (empresa_id, administrador),
                )
            if plan_asignado_id is not None:
                con.execute(
                    "INSERT INTO abasto.plan_asignado (id, empresa_id, plan_id, desde, limites_propios, motivo) "
                    "SELECT %s, %s, p.id, now(), %s, 'Alta por autoservicio' FROM app.plan_vigente('gratis') p",
                    (plan_asignado_id, empresa_id, Jsonb(dict(limites_propios or {}))),
                )
        if solicitud_id is not None:
            with con.transaction():
                fijar_contexto(con, empresa_id=empresa_id)
                con.execute(
                    "INSERT INTO abasto.solicitud_plan_pago (id, empresa_id, estado, origen, contacto_nombre, contacto_correo, "
                    "agendada_en) VALUES (%s, %s, 'llamada_agendada', 'desde_abasto', 'Ana Prueba', 'ana@abasto.test', now())",
                    (solicitud_id, empresa_id),
                )
            with con.transaction():
                fijar_contexto(con, empresa_id=empresa_id)
                con.execute(
                    "UPDATE abasto.solicitud_plan_pago SET estado = 'integrando', integrando_en = now() WHERE id = %s",
                    (solicitud_id,),
                )
    return EmpresaC6(
        id=empresa_id,
        administradores=ids_administradores,
        sucursal_principal_id=sucursal_id,
        plan_asignado_id=plan_asignado_id,
        solicitud_id=solicitud_id,
    )


def agregar_sucursal(
    base: UrlsBase, empresa: EmpresaC6, *, activa: bool = True, eliminada: bool = False, rol: str = "sucursal"
) -> UUID:
    """Una sucursal más de la empresa; `eliminada` la deja con borrado lógico."""
    sucursal_id = uuid4()
    codigo = f"s{sucursal_id.hex[:8]}"
    with _conectar(base.admin) as con, con.transaction():
        fijar_contexto(con, empresa_id=empresa.id)
        con.execute(
            "INSERT INTO abasto.sucursal (id, empresa_id, codigo, nombre, rol, activa, eliminado_en) "
            "VALUES (%s, %s, %s, %s, %s, %s, CASE WHEN %s THEN now() END)",
            (sucursal_id, empresa.id, codigo, f"Sucursal {codigo}", rol, activa, eliminada),
        )
    return sucursal_id


def agregar_membresia(base: UrlsBase, empresa: EmpresaC6, *, rol: str = "comprador", estado: str = "activa") -> UUID:
    """Un usuario nuevo con membresía en la empresa; devuelve el `abasto.usuario.id` de la persona."""
    usuario_id = crear_usuario(base, _correo_nuevo(rol))
    with _conectar(base.admin) as con:
        with con.transaction():
            fijar_contexto(con, empresa_id=empresa.id)
            fila = con.execute(
                "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol) VALUES (%s, %s, %s) RETURNING id",
                (empresa.id, usuario_id, rol),
            ).fetchone()
            assert fila is not None
            membresia_id = UUID(str(fila[0]))
            if rol == RolContexto.ENCARGADO_SUCURSAL:
                con.execute(
                    "INSERT INTO abasto.membresia_sucursal (empresa_id, membresia_id, sucursal_id) VALUES (%s, %s, %s)",
                    (empresa.id, membresia_id, empresa.sucursal_principal_id),
                )
        if estado == "desactivada":
            desactivar_membresia(con, membresia_id)
        elif estado != "activa":
            raise ValueError(f"agregar_membresia no conoce el estado {estado!r}")
    return usuario_id


def agregar_invitacion(
    base: UrlsBase, empresa: EmpresaC6, *, estado: str = "pendiente", vence_en: datetime | None = None
) -> UUID:
    """Una invitación `comprador` a un correo nuevo; vence en 7 días si no se pide otra cosa."""
    with _conectar(base.admin) as con:
        return insertar_invitacion(
            con,
            empresa.id,
            _correo_nuevo("invitada"),
            token_hash=uuid4().hex + uuid4().hex,
            estado=estado,
            vence_en=vence_en if vence_en is not None else ahora() + timedelta(days=_DIAS_DE_INVITACION),
        )


def agregar_acceso_soporte(base: UrlsBase, empresa: EmpresaC6) -> UUID:
    """Un acceso de soporte `solicitado` por el super-admin (que se crea si hace falta) para la empresa."""
    acceso_id = uuid4()
    with _conectar(base.admin) as con:
        fila = con.execute("SELECT id FROM abasto.usuario WHERE es_super_admin ORDER BY id LIMIT 1").fetchone()
        super_admin = (
            UUID(str(fila[0])) if fila is not None else crear_usuario(base, _correo_nuevo("soporte"), es_super_admin=True)
        )
        with con.transaction():
            fijar_contexto(con, usuario_id=super_admin, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
            con.execute(
                "INSERT INTO abasto.acceso_soporte (id, empresa_id, estado, alcance, motivo, duracion_horas, solicitado_por, "
                "solicitud_vence_en) VALUES (%s, %s, 'solicitado', 'lectura', 'Revisar la carga de ventas', 4, %s, "
                "now() + interval '48 hours')",
                (acceso_id, empresa.id, super_admin),
            )
    return acceso_id


_COLUMNAS_QUE_NO_SE_COPIAN = frozenset({"id", "vigente_desde", "creado_en", "creado_por"})


def nueva_version_de_plan(base: UrlsBase, codigo: str, *, vigente_desde: datetime, **valores: object) -> None:
    """Agrega una versión del plan `codigo`: copia la vigente de ahora y le pone `valores` encima."""
    with _conectar(base.admin) as con:
        cursor = con.execute("SELECT * FROM app.plan_vigente(%s)", (codigo,))
        fila = cursor.fetchone()
        assert fila is not None and cursor.description is not None
        copia = {c.name: v for c, v in zip(cursor.description, fila, strict=True) if c.name not in _COLUMNAS_QUE_NO_SE_COPIAN}
        copia.update(valores)
        copia["motivo"] = "Versión de prueba"
        columnas = ", ".join([*copia, "vigente_desde"])
        marcas = ", ".join(["%s"] * (len(copia) + 1))
        con.execute(f"INSERT INTO abasto.plan ({columnas}) VALUES ({marcas})", [*copia.values(), vigente_desde])  # noqa: S608


def cambiar_limites_propios(base: UrlsBase, empresa: EmpresaC6, limites: Mapping[str, object]) -> None:
    """Reemplaza `limites_propios` del `plan_asignado` vigente de la empresa (sin pasar por `planes.py`)."""
    with _conectar(base.admin) as con, con.transaction():
        fijar_contexto(con, empresa_id=empresa.id)
        con.execute(
            "UPDATE abasto.plan_asignado SET limites_propios = %s WHERE empresa_id = %s AND hasta IS NULL",
            (Jsonb(dict(limites)), empresa.id),
        )


def pasar_solicitud_a(base: UrlsBase, solicitud_id: UUID | None, estado: str) -> None:
    """Lleva la solicitud de plan de pago a `estado` por una transición permitida (`descartada` por retiro del cliente)."""
    assert solicitud_id is not None
    descarte = "motivo_descarte = 'retirada_por_cliente', descartada_en = now(), " if estado == "descartada" else ""
    with _conectar(base.admin) as con, con.transaction():
        fila = con.execute("SELECT empresa_id FROM abasto.solicitud_plan_pago WHERE id = %s", (solicitud_id,)).fetchone()
        assert fila is not None
        fijar_contexto(con, empresa_id=UUID(str(fila[0])))
        con.execute(
            f"UPDATE abasto.solicitud_plan_pago SET {descarte}estado = %s WHERE id = %s",  # noqa: S608
            (estado, solicitud_id),
        )


def insertar_clave(
    base: UrlsBase,
    empresa: EmpresaC6,
    usuario_id: UUID,
    clave: str,
    *,
    estado: str,
    ruta: str,
    hash_cuerpo: str,
    vence_en: datetime | None = None,
) -> None:
    """Una fila de `clave_idempotencia` `POST` de `usuario_id` en la empresa (con `vence_en` por defecto de la base)."""
    with _conectar(base.admin) as con, con.transaction():
        fijar_contexto(con, empresa_id=empresa.id, usuario_id=usuario_id, rol="administrador", actor_tipo="usuario")
        con.execute(
            "INSERT INTO abasto.clave_idempotencia (empresa_id, usuario_id, clave, metodo, ruta, hash_cuerpo, estado, vence_en) "
            "VALUES (%s, %s, %s, 'POST', %s, %s, %s, coalesce(%s, now() + interval '24 hours'))",
            (empresa.id, usuario_id, clave, ruta, hash_cuerpo, estado, vence_en),
        )


def insertar_plan_asignado_vigente(base: UrlsBase, empresa: EmpresaC6) -> None:
    """Inserta un segundo `plan_asignado` vigente (`hasta` nulo): la base lo rechaza con 23505."""
    with _conectar(base.admin) as con, con.transaction():
        fijar_contexto(con, empresa_id=empresa.id)
        con.execute(
            "INSERT INTO abasto.plan_asignado (empresa_id, plan_id, desde) "
            "SELECT %s, p.id, now() FROM app.plan_vigente('gratis') p",
            (empresa.id,),
        )


def cabeceras_de(emisor: EmisorDeTokens, usuario_id: UUID, empresa_id: UUID) -> dict[str, str]:
    """`Authorization: Bearer <token>` de `usuario_id` con una sesión de Better Auth nueva en `empresa_id`.

    El usuario debe venir de `crear_usuario` (que recuerda su cuenta y su base).
    """
    auth_user_id, correo, base = _CUENTAS[usuario_id]
    with _conectar(base.auth) as auth:
        sesion = crear_sesion_ba(auth, UsuarioBA(auth_user_id, usuario_id, correo), empresa_id)
    return bearer(emisor.emitir(sub=auth_user_id, sid=sesion.sid, emp=empresa_id))
