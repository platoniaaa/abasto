"""Ayudantes de las pruebas de invitaciones y membresías (Tarea 12 de B1).

Todos los datos son sintéticos (`@abasto.test`, "Ferretería Prueba Uno SpA"). Las preparaciones y las lecturas usan la conexión de
administración solo para preparar y leer; ninguna comprobación de permisos o aislamiento pasa por ella. Lo que la prueba pide pasa
por la API.
"""

import asyncio
import email
from collections import namedtuple
from dataclasses import dataclass
from email import policy
from typing import Any
from uuid import UUID

from httpx import Response

from abasto_api.bd.adaptador import crear_motores, fabrica_de_bucle
from abasto_api.claves import ClavesPlataforma
from abasto_api.correo.mensaje import ErrorEnvioPermanente, MensajeCorreo, ResultadoEnvio
from abasto_api.equipo.invitaciones import hash_de_token
from abasto_api.trabajador import crear_app_procrastinate, ejecutar_trabajador

Trabajo = namedtuple("Trabajo", "task_name args queueing_lock status")  # noqa: PYI024 -- lo leen las pruebas por atributo

_TABLAS_CON_REVISION = frozenset({"invitacion", "membresia"})


def admin_y_empresa(cuentas: Any) -> tuple[Any, UUID]:
    """Ana Prueba (`ana@abasto.test`), Administradora de "Ferretería Prueba Uno SpA" en el plan Gratis."""
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    return ana, cuentas.empresa(ana, "Ferretería Prueba Uno SpA")


@dataclass(frozen=True)
class Invitado:
    """Una invitación enviada: quién invitó, a qué empresa, la persona invitada, su id, su token y su vencimiento."""

    admin: Any
    empresa_id: UUID
    persona: Any
    id: UUID
    token: str
    vence_en: str


def _nombre_de(correo: str) -> str:
    return f"{correo.split('@', maxsplit=1)[0].capitalize()} Prueba"


# --- llamadas a la API
def invitar(
    cuentas: Any,
    admin: Any,
    empresa_id: UUID,
    correo: str = "beto@abasto.test",
    rol: str = "comprador",
    sucursal_ids: Any = (),
    **opciones: Any,
) -> Any:
    cuerpo = {"correo": correo, "rol": rol, "sucursal_ids": [str(s) for s in sucursal_ids]}
    return cuentas.cliente.post("/api/v1/invitaciones", json=cuerpo, headers=cuentas.cabeceras(admin, empresa_id, **opciones))


def obtener(cuentas: Any, admin: Any, empresa_id: UUID, invitacion_id: Any, **opciones: Any) -> Any:
    cabeceras = cuentas.cabeceras(admin, empresa_id, con_clave=False, **opciones)
    return cuentas.cliente.get(f"/api/v1/invitaciones/{invitacion_id}", headers=cabeceras)


def listar_invitaciones(cuentas: Any, admin: Any, empresa_id: UUID, **filtros: Any) -> Any:
    cabeceras = cuentas.cabeceras(admin, empresa_id, con_clave=False)
    return cuentas.cliente.get("/api/v1/invitaciones", params=filtros, headers=cabeceras)


def _con_revision(cuentas: Any, tabla: str, id_: Any, revision: int | None) -> int:
    return revision_de(cuentas, tabla, id_) if revision is None else revision


def reenviar(cuentas: Any, admin: Any, empresa_id: UUID, invitacion_id: Any, revision: int | None = None, **opciones: Any) -> Any:
    cabeceras = cuentas.cabeceras(admin, empresa_id, **opciones)
    cabeceras["If-Match"] = f'"{_con_revision(cuentas, "invitacion", invitacion_id, revision)}"'
    return cuentas.cliente.post(f"/api/v1/invitaciones/{invitacion_id}/reenviar", headers=cabeceras)


def revocar(cuentas: Any, admin: Any, empresa_id: UUID, invitacion_id: Any, revision: int | None = None, **opciones: Any) -> Any:
    cabeceras = cuentas.cabeceras(admin, empresa_id, **opciones)
    cabeceras["If-Match"] = f'"{_con_revision(cuentas, "invitacion", invitacion_id, revision)}"'
    return cuentas.cliente.post(f"/api/v1/invitaciones/{invitacion_id}/revocar", headers=cabeceras)


def consultar(cuentas: Any, token: str) -> Any:
    """`POST /api/v1/invitaciones/consultar`, sin `Authorization`."""
    return cuentas.cliente.post("/api/v1/invitaciones/consultar", json={"token": token})


def aceptar(cuentas: Any, persona: Any, token: str, *, cliente: Any = None, **opciones: Any) -> Any:
    """`POST /api/v1/invitaciones/aceptar` con la sesión de `persona`, sin empresa activa."""
    return (cliente or cuentas.cliente).post(
        "/api/v1/invitaciones/aceptar", json={"token": token}, headers=cuentas.cabeceras(persona, **opciones)
    )


def listar_membresias(cuentas: Any, admin: Any, empresa_id: UUID, **filtros: Any) -> Any:
    cabeceras = cuentas.cabeceras(admin, empresa_id, con_clave=False)
    return cuentas.cliente.get("/api/v1/membresias", params=filtros, headers=cabeceras)


def cambiar(
    cuentas: Any,
    admin: Any,
    empresa_id: UUID,
    membresia_id: Any,
    cuerpo: dict[str, Any],
    revision: int | None = None,
    **opciones: Any,
) -> Any:
    cabeceras = cuentas.cabeceras(admin, empresa_id, con_clave=False, **opciones)
    cabeceras["If-Match"] = f'"{_con_revision(cuentas, "membresia", membresia_id, revision)}"'
    return cuentas.cliente.patch(f"/api/v1/membresias/{membresia_id}", json=cuerpo, headers=cabeceras)


def _accion_de_membresia(
    cuentas: Any, admin: Any, empresa_id: UUID, membresia_id: Any, accion: str, revision: int | None, opciones: Any
) -> Any:
    cabeceras = cuentas.cabeceras(admin, empresa_id, **opciones)
    cabeceras["If-Match"] = f'"{_con_revision(cuentas, "membresia", membresia_id, revision)}"'
    return cuentas.cliente.post(f"/api/v1/membresias/{membresia_id}/{accion}", headers=cabeceras)


def desactivar(
    cuentas: Any, admin: Any, empresa_id: UUID, membresia_id: Any, revision: int | None = None, **opciones: Any
) -> Any:
    return _accion_de_membresia(cuentas, admin, empresa_id, membresia_id, "desactivar", revision, opciones)


def activar(cuentas: Any, admin: Any, empresa_id: UUID, membresia_id: Any, revision: int | None = None, **opciones: Any) -> Any:
    return _accion_de_membresia(cuentas, admin, empresa_id, membresia_id, "activar", revision, opciones)


def error(r: Response) -> tuple[int, str]:
    """El estado HTTP y el código de error de una respuesta de error."""
    return r.status_code, r.json()["error"]["codigo"]


# --- preparación de invitaciones
def invitado(
    cuentas: Any,
    admin_empresa: tuple[Any, UUID] | None = None,
    *,
    correo: str = "beto@abasto.test",
    rol: str = "comprador",
    sucursal_ids: Any = (),
) -> Invitado:
    """Invita, vacía la cola y lee el token del correo. `persona` es Beto Prueba, con el correo invitado."""
    admin, empresa_id = admin_empresa or admin_y_empresa(cuentas)
    r = invitar(cuentas, admin, empresa_id, correo=correo, rol=rol, sucursal_ids=sucursal_ids)
    assert r.status_code == 201, r.text
    vaciar_cola(cuentas)
    token = token_de(cuentas, correo)
    id_ = UUID(r.json()["id"])
    assert cuentas.valor("SELECT token_hash FROM abasto.invitacion WHERE id = %(i)s", i=id_) == hash_de_token(token)
    persona = cuentas.persona(correo, _nombre_de(correo))
    return Invitado(admin, empresa_id, persona, id_, token, r.json()["vence_en"])


# --- cola y buzón
def vaciar_cola(cuentas: Any) -> None:
    """Corre el trabajador de Procrastinate hasta vaciar lo que está listo (no espera reintentos programados)."""
    claves = ClavesPlataforma.por_defecto()

    async def correr() -> None:
        motores = crear_motores(cuentas.config, claves)
        try:
            app = crear_app_procrastinate(cuentas.config, claves, motores.trabajador)
            async with app.open_async():
                await ejecutar_trabajador(app, 1, esperar=False)
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=fabrica_de_bucle) as ejecutor:
        ejecutor.run(correr())


def trabajos_de_correo(cuentas: Any) -> list[Trabajo]:
    """Los trabajos `correo.enviar`, por id, con solo `tipo`, `referencia_id` y `empresa_id` en `args`."""
    filas = cuentas.filas(
        "SELECT task_name, jsonb_build_object('tipo', args->'tipo', 'referencia_id', args->'referencia_id', "
        "'empresa_id', args->'empresa_id'), queueing_lock, status::text "
        "FROM procrastinate.procrastinate_jobs WHERE task_name = 'correo.enviar' ORDER BY id"
    )
    return [Trabajo(*fila) for fila in filas]


def token_de(cuentas: Any, correo: str) -> str:
    """El token del último correo de invitación a `correo`: lo que sigue a `/invitacion/` en su primer enlace."""
    enviados = [c for c in cuentas.correos() if c["tipo"] == "invitacion" and c["destinatario"] == correo]
    assert enviados, f"no hay correo de invitación a {correo}"
    return str(enviados[-1]["enlaces"][0]).split("/invitacion/", maxsplit=1)[1]


def texto_del_correo(cuentas: Any, correo_json: dict[str, Any]) -> str:
    """La parte `text/plain` del `.eml` que acompaña a ese `.json` del buzón."""
    mensaje = email.message_from_bytes((cuentas.carpeta_buzon / correo_json["archivo"]).read_bytes(), policy=policy.default)
    parte = mensaje.get_body(("plain",))
    assert parte is not None
    return str(parte.get_content())


async def buzon_que_falla(self: Any, mensaje: MensajeCorreo) -> ResultadoEnvio:
    """Con la firma de `BuzonArchivos.enviar`: el buzón no escribe y la falla es permanente, así que no hay reintento."""
    raise ErrorEnvioPermanente


# --- lectura y preparación con la conexión de administración
def membresia_de(cuentas: Any, empresa_id: UUID, persona: Any) -> UUID:
    id_: UUID = cuentas.valor(
        "SELECT id FROM abasto.membresia WHERE empresa_id = %(e)s AND usuario_id = %(u)s", e=empresa_id, u=persona.usuario_id
    )
    return id_


def revision_de(cuentas: Any, tabla: str, id_: Any) -> int:
    assert tabla in _TABLAS_CON_REVISION, tabla
    return int(cuentas.valor(f"SELECT revision FROM abasto.{tabla} WHERE id = %(i)s", i=id_))  # noqa: S608 -- tabla de una lista


def con_limite_usuarios(cuentas: Any, empresa_id: UUID, n: int) -> None:
    """Fija `limite_usuarios` en los límites propios del plan vigente de la empresa (C6)."""
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET limites_propios = limites_propios || jsonb_build_object('limite_usuarios', %(n)s::int) "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        n=n,
        e=empresa_id,
    )


def vencer(cuentas: Any, invitacion_id: Any, *, en_la_base: bool = False) -> None:
    """Vence la invitación hace un segundo; con `en_la_base`, además `estado = 'vencida'` (lo hará la tarea diaria, B3)."""
    cuentas.ejecutar(
        "UPDATE abasto.invitacion SET vence_en = now() - interval '1 second'"
        + (", estado = 'vencida'" if en_la_base else "")
        + " WHERE id = %(i)s",
        i=invitacion_id,
    )


def poner_en_estado(cuentas: Any, empresa_id: UUID, estado: str) -> None:
    """Lleva la empresa a `suspendida` o `por_eliminar`."""
    cuentas.llevar_empresa_a(empresa_id, estado)


def uso_de_usuarios(cuentas: Any, persona: Any, empresa_id: UUID) -> int:
    """Lo que `GET /api/v1/sesion` dice que usa la empresa del límite de usuarios."""
    r = cuentas.cliente.get("/api/v1/sesion", headers=cuentas.cabeceras(persona, empresa_id, con_clave=False))
    return int(r.json()["empresa_activa"]["uso"]["limite_usuarios"])


def fijar_tasa(cuentas: Any, clave: str, valor: int) -> None:
    """Inserta la fila vigente de la clave de tasa y fuerza la recarga de las claves de la API."""
    cuentas.fijar_configuracion(clave, valor)
