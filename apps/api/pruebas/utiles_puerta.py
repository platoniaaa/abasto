"""Ayudantes de las pruebas de los espejos de Better Auth, las funciones de puerta y el comando de super-admin (Tarea 5 de B1).

La Tarea 8 los reusa en `utiles_auth.py`. Todos los datos son sintéticos (`@abasto.test`).
`admin` (`postgres`) solo prepara datos:
lo que la prueba comprueba lo hace el rol que corresponde (`auth`, `api`, `trabajador` o `migraciones`).
"""

import secrets
from collections.abc import Iterator
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import psycopg
import pytest
from utiles_bd import UrlsBase

from abasto_api.semilla import valores_configuracion_semilla

TERMINOS_VIGENTES = str(valores_configuracion_semilla()["terminos_version_vigente"])
"""La versión que las personas de prueba tienen aceptada."""
INSTANTE_TERMINOS = datetime(2026, 11, 2, 10, 0, tzinfo=ZoneInfo("America/Santiago"))
INSTANTE_REAUTENTICACION = datetime(2026, 11, 2, 10, 5, tzinfo=ZoneInfo("America/Santiago"))
CORREO_ANONIMO = "eliminado-{usuario_id}@anonimo.abasto.invalid"
"""El correo con que `app.borrar_cuenta_usuario` anonimiza a la persona (decisión 5.7)."""

_DIAS_DE_SESION = 7
_DIAS_DE_INVITACION = 7
_HORAS_DE_ACCESO = 4


@dataclass(frozen=True)
class Conexiones:
    """Una conexión por rol a `base_desechable`, todas en autocommit."""

    admin: psycopg.Connection[Any]
    migraciones: psycopg.Connection[Any]
    api: psycopg.Connection[Any]
    trabajador: psycopg.Connection[Any]
    auth: psycopg.Connection[Any]


@pytest.fixture
def conexiones(base_desechable: UrlsBase) -> Iterator[Conexiones]:
    """Las cinco conexiones a `base_desechable`; se cierran al terminar la prueba."""
    with ExitStack() as pila:
        abiertas = [
            pila.enter_context(psycopg.connect(url, autocommit=True))
            for url in (
                base_desechable.admin,
                base_desechable.migraciones,
                base_desechable.api,
                base_desechable.trabajador,
                base_desechable.auth,
            )
        ]
        yield Conexiones(*abiertas)


def _fila(con: psycopg.Connection[Any], consulta: str, parametros: tuple[object, ...]) -> SimpleNamespace:
    cursor = con.execute(consulta, parametros)
    fila = cursor.fetchone()
    assert fila is not None, "la consulta no devolvió ninguna fila"
    assert cursor.description is not None
    return SimpleNamespace(**{columna.name: valor for columna, valor in zip(cursor.description, fila, strict=True)})


def insertar_usuario_ba(
    auth: psycopg.Connection[Any],
    correo: str,
    *,
    nombre: str = "Ana Prueba",
    verificado: bool = True,
    terminos_version: str | None = TERMINOS_VIGENTES,
    terminos_aceptados_en: datetime | None = INSTANTE_TERMINOS,
) -> str:
    """Inserta una fila de `better_auth."user"` como `abasto_auth`, igual que Better Auth (`id = uuid4().hex`).

    Devuelve su `id`.
    """
    id_ = uuid4().hex
    auth.execute(
        'INSERT INTO better_auth."user" (id, name, email, "emailVerified", "createdAt", "updatedAt", terminos_version, '
        "terminos_aceptados_en) VALUES (%s, %s, %s, %s, now(), now(), %s, %s)",
        (id_, nombre, correo, verificado, terminos_version, terminos_aceptados_en),
    )
    return id_


def usuario_por_auth(con: psycopg.Connection[Any], auth_user_id: str) -> SimpleNamespace:
    """Todas las columnas de `abasto.usuario` de esa cuenta de Better Auth."""
    return _fila(con, "SELECT * FROM abasto.usuario WHERE auth_user_id = %s", (auth_user_id,))


def usuario_por_id(con: psycopg.Connection[Any], usuario_id: UUID) -> SimpleNamespace:
    """Todas las columnas de `abasto.usuario` con ese id."""
    return _fila(con, "SELECT * FROM abasto.usuario WHERE id = %s", (usuario_id,))


def marcar_super_admin(migraciones: psycopg.Connection[Any], auth_user_id: str) -> None:
    """`UPDATE better_auth."user" SET role = 'admin'` con la conexión de `abasto_migraciones`.

    Es la única que la decisión 5.2 deja pasar.
    """
    migraciones.execute('UPDATE better_auth."user" SET role = \'admin\', "updatedAt" = now() WHERE id = %s', (auth_user_id,))


def fijar_contexto(
    con: psycopg.Connection[Any],
    *,
    empresa_id: UUID | None = None,
    usuario_id: UUID | None = None,
    rol: str = "sistema",
    es_plataforma: bool = False,
    actor_tipo: str = "sistema",
    acceso_soporte_id: UUID | None = None,
    sucursal_ids: str = "todas",
) -> None:
    """`SELECT app.fijar_contexto(...)` con parámetros enlazados y `p_solicitud_id = uuid4()`.

    Va dentro de `con.transaction()`.
    """
    con.execute(
        "SELECT app.fijar_contexto(%s::uuid, %s::uuid, %s::text, %s::text, %s::uuid, %s::boolean, %s::text, %s::text)",
        (empresa_id, usuario_id, rol, sucursal_ids, acceso_soporte_id, es_plataforma, actor_tipo, str(uuid4())),
    )


def crear_empresa(admin: psycopg.Connection[Any], nombre: str, administrador_id: UUID, *, estado: str = "activa") -> UUID:
    """Una empresa `activa` con la membresía `administrador` de `administrador_id`, y la pasa a `estado` si es otro.

    `suspendida` usa `motivo_suspension = 'pedido_del_cliente'`; `eliminada` pasa por `por_eliminar` con
    `estado_antes_de_eliminar = 'activa'`.
    """
    empresa_id = uuid4()
    with admin.transaction():
        fijar_contexto(admin, empresa_id=empresa_id)
        admin.execute("INSERT INTO abasto.empresa (id, nombre_fantasia) VALUES (%s, %s)", (empresa_id, nombre))
        admin.execute(
            "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol) VALUES (%s, %s, 'administrador')",
            (empresa_id, administrador_id),
        )
    if estado == "suspendida":
        with admin.transaction():
            fijar_contexto(admin, empresa_id=empresa_id)
            admin.execute(
                "UPDATE abasto.empresa SET estado = 'suspendida', motivo_suspension = 'pedido_del_cliente', "
                "suspendida_en = now() "
                "WHERE id = %s",
                (empresa_id,),
            )
    elif estado == "eliminada":
        with admin.transaction():
            fijar_contexto(admin, empresa_id=empresa_id)
            admin.execute(
                "UPDATE abasto.empresa SET estado = 'por_eliminar', estado_antes_de_eliminar = 'activa', "
                "eliminacion_programada_en = now() WHERE id = %s",
                (empresa_id,),
            )
            admin.execute(
                "UPDATE abasto.empresa SET estado = 'eliminada', eliminacion_programada_en = NULL, "
                "eliminada_en = now() WHERE id = %s",
                (empresa_id,),
            )
    elif estado != "activa":
        raise ValueError(f"crear_empresa no conoce el estado {estado!r}")
    return empresa_id


def agregar_membresia(admin: psycopg.Connection[Any], empresa_id: UUID, usuario_id: UUID, rol: str) -> UUID:
    """Una membresía `activa` de `usuario_id` en la empresa; devuelve su id."""
    with admin.transaction():
        fijar_contexto(admin, empresa_id=empresa_id)
        fila = admin.execute(
            "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol) VALUES (%s, %s, %s) RETURNING id",
            (empresa_id, usuario_id, rol),
        ).fetchone()
    assert fila is not None
    return UUID(str(fila[0]))


def desactivar_membresia(admin: psycopg.Connection[Any], membresia_id: UUID) -> None:
    """Pasa la membresía a `desactivada` con `desactivada_en = now()`."""
    fila = admin.execute("SELECT empresa_id FROM abasto.membresia WHERE id = %s", (membresia_id,)).fetchone()
    assert fila is not None
    with admin.transaction():
        fijar_contexto(admin, empresa_id=UUID(str(fila[0])))
        admin.execute("UPDATE abasto.membresia SET estado = 'desactivada', desactivada_en = now() WHERE id = %s", (membresia_id,))


def insertar_sesion_ba(
    auth: psycopg.Connection[Any],
    auth_user_id: str,
    *,
    organizacion: UUID | None = None,
    expira_en: datetime | None = None,
    reautenticado_en: datetime | None = None,
) -> str:
    """Inserta una fila de `better_auth.session` como `abasto_auth`; devuelve su `id`. Vence en 7 días si no se pide otra cosa."""
    id_ = uuid4().hex
    vence = expira_en if expira_en is not None else datetime.now(UTC) + timedelta(days=_DIAS_DE_SESION)
    auth.execute(
        'INSERT INTO better_auth.session (id, "expiresAt", token, "createdAt", "updatedAt", "userId", "activeOrganizationId", '
        "reautenticado_en) VALUES (%s, %s, %s, now(), now(), %s, %s, %s)",
        (
            id_,
            vence,
            secrets.token_urlsafe(32),
            auth_user_id,
            None if organizacion is None else str(organizacion),
            reautenticado_en,
        ),
    )
    return id_


def insertar_invitacion(
    admin: psycopg.Connection[Any],
    empresa_id: UUID,
    correo: str,
    *,
    token_hash: str,
    rol: str = "comprador",
    estado: str = "pendiente",
    vence_en: datetime | None = None,
) -> UUID:
    """Inserta la invitación `pendiente` y, si `estado` es otro, la pasa a ese estado (por `transicion_permitida`)."""
    vence = vence_en if vence_en is not None else datetime.now(UTC) + timedelta(days=_DIAS_DE_INVITACION)
    with admin.transaction():
        fijar_contexto(admin, empresa_id=empresa_id)
        fila = admin.execute(
            "INSERT INTO abasto.invitacion (empresa_id, correo, rol, vence_en, token_hash) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (empresa_id, correo, rol, vence, token_hash),
        ).fetchone()
        assert fila is not None
        invitacion_id = UUID(str(fila[0]))
        if estado == "revocada":
            admin.execute("UPDATE abasto.invitacion SET estado = 'revocada', revocada_en = now() WHERE id = %s", (invitacion_id,))
        elif estado == "vencida":
            admin.execute("UPDATE abasto.invitacion SET estado = 'vencida' WHERE id = %s", (invitacion_id,))
        elif estado != "pendiente":
            raise ValueError(f"insertar_invitacion no conoce el estado {estado!r}")
    return invitacion_id


def insertar_acceso_soporte(
    admin: psycopg.Connection[Any],
    empresa_id: UUID,
    *,
    autorizado_por: UUID,
    solicitado_por: UUID | None,
    estado: str = "autorizado",
    vence_en: datetime | None = None,
    alcance: str = "lectura",
) -> UUID:
    """Un acceso de soporte autorizado por `autorizado_por` (Administrador) y, con `solicitado_por`, pedido por el super-admin.

    Con `solicitado_por` inserta `solicitado` con contexto de plataforma y lo autoriza con el contexto de Administrador que exige
    `app.validar_autorizacion_soporte`; sin él, la autorización es directa. Después fija `vence_en` si se pidió y pasa a `estado`
    si no es `autorizado`.
    """
    acceso_id = uuid4()
    vence_inicial = datetime.now(UTC) + timedelta(hours=_HORAS_DE_ACCESO)
    columnas = (
        "(id, empresa_id, estado, alcance, motivo, duracion_horas, {extra}) "
        "VALUES (%s, %s, %s, %s, 'Revisar la carga de ventas', {horas}, {valores})"
    )
    if solicitado_por is not None:
        with admin.transaction():
            fijar_contexto(admin, usuario_id=solicitado_por, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
            admin.execute(
                "INSERT INTO abasto.acceso_soporte "
                + columnas.format(
                    extra="solicitado_por, solicitud_vence_en", horas=_HORAS_DE_ACCESO, valores="%s, now() + interval '48 hours'"
                ),
                (acceso_id, empresa_id, "solicitado", alcance, solicitado_por),
            )
        with admin.transaction():
            fijar_contexto(admin, empresa_id=empresa_id, usuario_id=autorizado_por, rol="administrador", actor_tipo="usuario")
            admin.execute(
                "UPDATE abasto.acceso_soporte SET estado = 'autorizado', autorizado_por = %s, autorizado_en = now(), "
                "vence_en = %s "
                "WHERE id = %s",
                (autorizado_por, vence_inicial, acceso_id),
            )
    else:
        with admin.transaction():
            fijar_contexto(admin, empresa_id=empresa_id, usuario_id=autorizado_por, rol="administrador", actor_tipo="usuario")
            admin.execute(
                "INSERT INTO abasto.acceso_soporte "
                + columnas.format(
                    extra="autorizado_por, autorizado_en, vence_en", horas=_HORAS_DE_ACCESO, valores="%s, now(), %s"
                ),
                (acceso_id, empresa_id, "autorizado", alcance, autorizado_por, vence_inicial),
            )
    with admin.transaction():
        fijar_contexto(admin, empresa_id=empresa_id)
        if vence_en is not None:
            admin.execute("UPDATE abasto.acceso_soporte SET vence_en = %s WHERE id = %s", (vence_en, acceso_id))
        if estado == "revocado":
            admin.execute(
                "UPDATE abasto.acceso_soporte SET estado = 'revocado', terminado_en = now() WHERE id = %s", (acceso_id,)
            )
        elif estado == "vencido":
            admin.execute("UPDATE abasto.acceso_soporte SET estado = 'vencido', terminado_en = now() WHERE id = %s", (acceso_id,))
        elif estado != "autorizado":
            raise ValueError(f"insertar_acceso_soporte no conoce el estado {estado!r}")
    return acceso_id


def auditoria_de(con: psycopg.Connection[Any], accion: str) -> list[SimpleNamespace]:
    """Las filas de `abasto.auditoria` con esa acción, por `instante`."""
    cursor = con.execute("SELECT * FROM abasto.auditoria WHERE accion = %s ORDER BY instante, id", (accion,))
    assert cursor.description is not None
    nombres = [columna.name for columna in cursor.description]
    return [SimpleNamespace(**dict(zip(nombres, fila, strict=True))) for fila in cursor.fetchall()]


NOMBRE_UNO = "Ferretería Prueba Uno SpA"
NOMBRE_DOS = "Distribuidora Prueba Dos SpA"


@pytest.fixture
def soporte(conexiones: Conexiones) -> SimpleNamespace:
    """La empresa "Ferretería Prueba Uno SpA" con su Administradora `ana`, el super-admin `sa` y un `vence` a dos horas."""
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    sa_auth = insertar_usuario_ba(conexiones.auth, "fundador@abasto.test")
    marcar_super_admin(conexiones.migraciones, sa_auth)
    ana, sa = usuario_por_auth(conexiones.admin, ana_auth), usuario_por_auth(conexiones.admin, sa_auth)
    empresa = crear_empresa(conexiones.admin, NOMBRE_UNO, ana.id)
    membresia_ana = conexiones.admin.execute("SELECT id FROM abasto.membresia WHERE usuario_id = %s", (ana.id,)).fetchone()
    assert membresia_ana is not None
    return SimpleNamespace(
        empresa=empresa, ana=ana, sa=sa, membresia_ana=membresia_ana[0], vence=datetime.now(UTC) + timedelta(hours=2)
    )


@pytest.fixture
def ingreso(conexiones: Conexiones) -> SimpleNamespace:
    """`ana` Administradora de las dos empresas, `beto` Comprador de la primera y el super-admin `sa`.

    Las dos empresas parten con `ultima_actividad_en = actividad_inicial`.
    """
    ana_auth = insertar_usuario_ba(conexiones.auth, "ana@abasto.test")
    beto_auth = insertar_usuario_ba(conexiones.auth, "beto@abasto.test")
    sa_auth = insertar_usuario_ba(conexiones.auth, "fundador@abasto.test")
    marcar_super_admin(conexiones.migraciones, sa_auth)
    ana, beto, sa = (usuario_por_auth(conexiones.admin, a) for a in (ana_auth, beto_auth, sa_auth))
    uno = crear_empresa(conexiones.admin, NOMBRE_UNO, ana.id)
    dos = crear_empresa(conexiones.admin, NOMBRE_DOS, ana.id)
    agregar_membresia(conexiones.admin, uno, beto.id, "comprador")
    inicial = datetime.fromisoformat("2026-10-01T09:00:00-03:00")
    conexiones.admin.execute("UPDATE abasto.empresa SET ultima_actividad_en = %s", (inicial,))
    return SimpleNamespace(
        ana=ana, ana_auth=ana_auth, beto_auth=beto_auth, sa=sa, sa_auth=sa_auth, uno=uno, dos=dos, actividad_inicial=inicial
    )
