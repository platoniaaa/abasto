"""Barrido de permisos y de aislamiento por ruta (Tarea 13 de B1, adaptada al prototipo).

Las rutas salen de la aplicación, no de una lista: cada ruta de `/api/v1` con control de permiso se llama con cada rol y con una
persona de otra empresa. Una ruta nueva sin `exigir_permiso` que no esté en `_SIN_PERMISO_DE_MATRIZ` hace fallar
`test_cada_ruta_exige_un_permiso_de_la_matriz`, y una ruta con un parámetro de ruta sin valor en `_IDS_DE_A` hace fallar el
barrido de otra empresa.

"Permitido" es una respuesta que no es 401, 403 ni 5xx (el cuerpo vacío puede dar 404, 409 o 422: 07 RF-API-007.CA1 pone el
permiso antes que la existencia y la validación). "Denegado" es 403 `SIN_PERMISO` o `SOPORTE_SOLO_LECTURA`, sin datos.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import pytest
from cuentas.utiles_equipo import invitar
from datos.dos_empresas import FABRICAS, EmpresaDelConjunto
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from abasto_api.autenticacion.tasa import LimitadorTasa
from abasto_api.permisos import MATRIZ, Accion, Actor
from abasto_api.planes import PLAN_DE_INTEGRACION

_PREFIJO = "/api/v1"
_SIN_PERMISO_DE_MATRIZ = {
    ("GET", "/salud"),
    ("GET", "/precios"),
    ("GET", "/salud/lista"),
    ("GET", "/sesion"),
    ("POST", "/sesion/empresa_activa"),
    ("POST", "/usuarios/yo/aceptar_terminos"),
    ("PATCH", "/usuarios/yo"),
    ("POST", "/usuarios/yo/eliminar"),
    ("POST", "/registro"),
    ("POST", "/invitaciones/consultar"),
    ("POST", "/invitaciones/aceptar"),
    # Enlace firmado del proveedor (decisión del fundador del 18-11-2026): Público (token), sin cuenta.
    ("POST", "/proveedor/pedido/consultar"),
    ("POST", "/proveedor/pedido/confirmar"),
    ("POST", "/proveedor/pedido/despachar"),
    # Receptor de conectores (02 RF-DAT-200): Público (firma HMAC del conector), sin cuenta.
    ("POST", "/integraciones/entrada/{receptor}/{tipo}"),
    # Webhooks de WhatsApp Cloud y Teams (B10): Público, con firma de Meta o JWT de Bot Framework.
    ("GET", "/canales/whatsapp/webhook"),
    ("POST", "/canales/whatsapp/webhook"),
    ("POST", "/canales/teams/mensajes"),
    # Webhook de rebotes del proveedor de correo (spec 2026-11-27-cobro): Público, con firma Svix.
    ("POST", "/correo/webhook"),
    # Correos de la persona (proto/correos): cuenta propia y la baja con token, Público (token).
    ("GET", "/usuarios/yo/correos_opcionales"),
    ("POST", "/usuarios/yo/correos_opcionales"),
    ("POST", "/sesion/dispositivo"),
    # Preferencias de aviso de la persona (07 RF-API-008): ruta "U", sin empresa.
    ("GET", "/preferencias_aviso"),
    ("PUT", "/preferencias_aviso"),
    ("POST", "/correo/baja/consultar"),
    ("POST", "/correo/baja"),
}
"""Rutas de sesión, de cuenta propia (contexto `usuario`) y públicas: no son de la matriz de 01 §3.5."""

_DENEGADO = {"SIN_PERMISO", "SOPORTE_SOLO_LECTURA"}
_SOLO_PREMIUM = (
    "/conectores",
    "/abastin/mis_canales/whatsapp",
    "/abastin/mis_canales/teams",
    "/abastin/equipo/canales/invitar",
    "/reunion_puesta_en_marcha",
)
"""Rutas de funciones de Premium y Corporativo que la prueba de 30 días no trae (conectores, canales y agenda): A está en la
prueba, así que un rol con permiso recibe 403 `FUNCION_NO_HABILITADA` después del permiso. La matriz por rol en Premium la
recorren `test_conectores`, `test_canales_b10` y las pruebas de la agenda."""
_SOLO_MODO_SOPORTE = "/soporte/"
"""Rutas del modo soporte: piden `empresa.ver` y además un acceso de soporte; un rol de empresa recibe 403 `SIN_PERMISO`."""


@dataclass(frozen=True)
class Ruta:
    metodo: str
    camino: str
    accion: Accion


def _acciones(dependiente: Any) -> set[Accion]:
    encontradas: set[Accion] = set()
    for dependencia in dependiente.dependencies:
        for celda in getattr(dependencia.call, "__closure__", None) or ():
            contenido = celda.cell_contents
            if isinstance(contenido, Accion):
                encontradas.add(contenido)
        encontradas |= _acciones(dependencia)
    return encontradas


def _efectivas(rutas: Any) -> Iterator[Any]:
    """Las rutas efectivas: FastAPI 0.13x guarda los enrutadores incluidos como `_IncludedRouter`."""
    for ruta in rutas:
        if hasattr(ruta, "effective_candidates"):
            yield from _efectivas(ruta.effective_candidates())
        else:
            yield ruta


def _rutas(app: Any) -> Iterator[tuple[str, str, set[Accion]]]:
    for ruta in _efectivas(app.routes):
        if isinstance(getattr(ruta, "original_route", ruta), APIRoute) and ruta.path.startswith(_PREFIJO):
            for metodo in sorted(ruta.methods):
                yield metodo, ruta.path.removeprefix(_PREFIJO), _acciones(ruta.dependant)


def _rutas_con_permiso(app: Any) -> list[Ruta]:
    return [Ruta(m, c, next(iter(a))) for m, c, a in _rutas(app) if len(a) == 1]


def _llamar(cliente: TestClient, ruta: Ruta, ids: dict[str, str], cabeceras: dict[str, str]) -> Any:
    def valor(coincidencia: re.Match[str]) -> str:
        nombre = coincidencia.group(1)
        assert nombre in ids, f"{ruta.metodo} {ruta.camino}: el parámetro {nombre} no tiene valor en el barrido"
        return ids[nombre]

    cliente.app.state.limitador = LimitadorTasa()  # type: ignore[attr-defined]  # el barrido no mide la tasa
    url = _PREFIJO + re.sub(r"\{(\w+)\}", valor, ruta.camino)
    cuerpo: dict[str, Any] | None = {} if ruta.metodo in ("POST", "PATCH", "PUT") else None
    return cliente.request(ruta.metodo, url, json=cuerpo, headers={**cabeceras, "If-Match": '"1"'})


def _codigo(respuesta: Any) -> str | None:
    try:
        return respuesta.json().get("error", {}).get("codigo")  # type: ignore[no-any-return]
    except ValueError:
        return None


def _ids_al_azar() -> dict[str, str]:
    nombres = (
        "invitacion_id membresia_id id_sucursal sugerencia_id orden_id linea_id conversacion_id empresa_id"
        " solicitud_id acceso_id proveedor_id traslado_id carga_id politica_id equivalencia_id conector_id"
        " reunion_id notificacion_id producto_id cobro_id calzada_id pedido_id"
    )
    return {
        "tipo": "productos",
        "token": uuid4().hex,
        "numero": "0",
        "nombre": "abastin_aprobacion_oc",
        **{n: str(uuid4()) for n in nombres.split()},
    }


@pytest.mark.criterio("RNF-PLAT-003.CA2")
def test_cada_ruta_exige_un_permiso_de_la_matriz(cuentas: Any) -> None:
    sin_permiso = {(m, c) for m, c, a in _rutas(cuentas.app) if not a}
    con_varios = [(m, c) for m, c, a in _rutas(cuentas.app) if len(a) > 1]
    assert len(_rutas_con_permiso(cuentas.app)) > 60
    assert sin_permiso == _SIN_PERMISO_DE_MATRIZ
    assert con_varios == []


@pytest.fixture
def mundo(cuentas: Any) -> dict[str, Any]:
    """A (Ana, con un Comprador y una Encargada), B (Beto) y un super-admin; A en la prueba de 30 días (todas las funciones)."""
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    empresa_a = cuentas.empresa(ana, "Ferretería Prueba Uno SpA", plan="prueba")  # la prueba, con todo
    sucursal_a = cuentas.sucursal_principal(empresa_a)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    elsa = cuentas.persona("elsa@abasto.test", "Elsa Prueba")
    membresia_carla = cuentas.miembro(empresa_a, carla, "comprador")
    cuentas.miembro(empresa_a, elsa, "encargado_sucursal", [sucursal_a])
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    empresa_b = cuentas.empresa(beto, "Distribuidora Prueba Dos SpA", plan="prueba")  # la prueba, con todo
    sa = cuentas.persona("sara@abasto.test", "Sara Prueba", super_admin=True)
    # A contrató Premium (01 RF-PLAT-074): sin una contratación abierta la agenda de la reunión responde FUNCION_NO_HABILITADA.
    solicitud_a = cuentas.valor(
        "INSERT INTO abasto.solicitud_plan_pago (empresa_id, estado, origen, plan_codigo, contacto_nombre, contacto_correo) "
        "VALUES (%(e)s, 'solicitada', 'desde_abasto', %(p)s, 'Ana Prueba', 'ana@abasto.test') RETURNING id",
        e=empresa_a,
        p=PLAN_DE_INTEGRACION,
    )
    return {
        "ana": ana,
        "carla": carla,
        "elsa": elsa,
        "beto": beto,
        "sa": sa,
        "a": empresa_a,
        "b": empresa_b,
        "sucursal_a": sucursal_a,
        "membresia_carla": membresia_carla,
        "solicitud_a": solicitud_a,
    }


_ACTORES = {"ana": Actor.ADMINISTRADOR, "carla": Actor.COMPRADOR, "elsa": Actor.ENCARGADO}


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-003.CA2", "RF-PLAT-040.CA2")
@pytest.mark.parametrize("persona", sorted(_ACTORES))
def test_cada_rol_de_empresa_recibe_lo_que_dice_la_matriz(cuentas: Any, mundo: dict[str, Any], persona: str) -> None:
    actor, ids, errores = _ACTORES[persona], _ids_al_azar(), []
    for ruta in _rutas_con_permiso(cuentas.app):
        r = _llamar(cuentas.cliente_sin_relanzar, ruta, ids, cuentas.cabeceras(mundo[persona], mundo["a"]))
        if actor in MATRIZ[ruta.accion] and not ruta.camino.startswith(_SOLO_MODO_SOPORTE):
            fuera_del_plan = ruta.camino.startswith(_SOLO_PREMIUM) and _codigo(r) == "FUNCION_NO_HABILITADA"
            if (r.status_code in (401, 403) and not fuera_del_plan) or r.status_code >= 500:
                errores.append(f"{ruta.metodo} {ruta.camino}: {actor} debía pasar y recibió {r.status_code} {r.text[:200]}")
        elif r.status_code != 403 or _codigo(r) not in _DENEGADO or "datos" in r.json():
            errores.append(f"{ruta.metodo} {ruta.camino}: {actor} debía recibir 403 y recibió {r.status_code} {r.text[:200]}")
    assert errores == []


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-003.CA2")
def test_el_super_admin_solo_pasa_en_las_rutas_de_plataforma(cuentas: Any, mundo: dict[str, Any]) -> None:
    ids, errores = _ids_al_azar(), []
    for ruta in _rutas_con_permiso(cuentas.app):
        r = _llamar(cuentas.cliente_sin_relanzar, ruta, ids, cuentas.cabeceras(mundo["sa"]))
        permitido = Actor.SUPER_ADMIN in MATRIZ[ruta.accion] and ruta.camino.startswith("/plataforma")
        if permitido and (r.status_code in (401, 403) or r.status_code >= 500):
            errores.append(f"{ruta.metodo} {ruta.camino}: el super-admin debía pasar y recibió {r.status_code}")
        if not permitido and r.status_code not in (401, 403):
            errores.append(f"{ruta.metodo} {ruta.camino}: el super-admin sin acceso recibió {r.status_code} {r.text[:200]}")
    assert errores == []


def _ids_de_a(cuentas: Any, mundo: dict[str, Any]) -> dict[str, str]:
    """Ids reales de filas de A para cada parámetro de ruta."""
    a: UUID = mundo["a"]
    empresa = EmpresaDelConjunto(a, mundo["ana"].usuario_id, (mundo["sucursal_a"],))
    hechas: set[Any] = set()
    for tabla in (
        "producto",
        "resultado_motor",
        "orden_compra",
        "conversacion",
        "traslado",
        "politica_asignada",
        "compra_calzada",
        "pregunta_compra",
        "reunion",
        "cobro",
    ):
        if FABRICAS[tabla] not in hechas:
            FABRICAS[tabla](cuentas._admin, empresa, 7)
            hechas.add(FABRICAS[tabla])
    invitacion = invitar(cuentas, mundo["ana"], a, correo="dora@abasto.test")
    assert invitacion.status_code == 201, invitacion.text
    solicitud = mundo["solicitud_a"]

    def de(tabla: str) -> str:
        return str(cuentas.valor(f"SELECT id FROM abasto.{tabla} WHERE empresa_id = %(e)s LIMIT 1", e=a))  # noqa: S608

    # El enlace de aprobación de una pregunta de A (05 §3.15.2): Beto no debe encontrarlo.
    token = "barrido-" + uuid4().hex
    cuentas.ejecutar(
        "UPDATE abasto.pregunta_compra SET referencia_hash = encode(sha256(convert_to(%(t)s, 'UTF8')), 'hex'), "
        "vence_en = now() + interval '1 day' WHERE empresa_id = %(e)s",
        t=token,
        e=a,
    )
    # Una carga en dos pasos de A, a medio subir (02 RF-DAT-040): Beto no debe verla, analizarla ni subirle partes.
    carga = cuentas.valor(
        "INSERT INTO abasto.carga_previa (empresa_id, tipo, nombre_archivo, tamano_bytes, partes_esperadas) "
        "VALUES (%(e)s, 'productos', 'productos.xlsx', 10, 1) RETURNING id",
        e=a,
    )
    # Un conector de A (02 RF-DAT-202): Beto no debe verlo, probarlo ni sincronizarlo.
    conector = cuentas.valor(
        "INSERT INTO abasto.conector (empresa_id, tipo, nombre) VALUES (%(e)s, 'archivo', 'Archivo de A') RETURNING id", e=a
    )
    # Un aviso de Ana en A (01 RF-PLAT-110): Beto no debe verlo ni marcarlo leído.
    aviso = cuentas.valor(
        "INSERT INTO abasto.notificacion (empresa_id, usuario_id, evento, texto, requiere_correo) "
        "VALUES (%(e)s, %(u)s, 'oc.atrasada', 'Aviso de A', false) RETURNING id",
        e=a,
        u=mundo["ana"].usuario_id,
    )
    return {
        "notificacion_id": str(aviso),
        "tipo": "productos",
        "numero": "0",
        "nombre": "abastin_aprobacion_oc",
        "carga_id": str(carga),
        "conector_id": str(conector),
        "token": token,
        "invitacion_id": invitacion.json()["id"],
        "membresia_id": str(mundo["membresia_carla"]),
        "id_sucursal": str(mundo["sucursal_a"]),
        "sugerencia_id": de("resultado_motor"),
        "orden_id": de("orden_compra"),
        "proveedor_id": de("proveedor"),
        "producto_id": de("producto"),
        "linea_id": de("orden_compra_linea"),
        "conversacion_id": de("conversacion"),
        "traslado_id": de("traslado"),
        "politica_id": de("politica_asignada"),
        "equivalencia_id": de("producto_equivalencia"),
        "reunion_id": de("reunion"),
        "cobro_id": de("cobro"),
        "calzada_id": de("compra_calzada"),
        "pedido_id": de("solicitud_sucursal"),
        "empresa_id": str(a),
        "solicitud_id": str(solicitud),
        "acceso_id": str(cuentas._acceso_de_soporte(mundo["sa"], a, "lectura")),
    }


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-003.CA2", "RF-PLAT-040.CA2")
def test_una_persona_de_otra_empresa_no_ve_ni_toca_a(cuentas: Any, mundo: dict[str, Any]) -> None:
    ids = _ids_de_a(cuentas, mundo)
    huellas = {*ids.values(), "Ferretería Prueba Uno", "ana@abasto.test", "carla@abasto.test", "dora@abasto.test"} - {
        "productos",
        "0",
    }
    antes = cuentas.valor("SELECT md5(string_agg(t::text, '' ORDER BY t::text)) FROM abasto.membresia t")
    errores = []
    for ruta in _rutas_con_permiso(cuentas.app):
        con_id = "{" in ruta.camino and ruta.camino != "/cargas/plantillas/{tipo}"
        for empresa in ("b", "a"):
            r = _llamar(cuentas.cliente_sin_relanzar, ruta, ids, cuentas.cabeceras(mundo["beto"], mundo[empresa]))
            filtradas = [h for h in huellas if h in r.text]
            if filtradas:
                errores.append(f"{ruta.metodo} {ruta.camino} (Beto en {empresa.upper()}): la respuesta trae {filtradas}")
            if empresa == "a" and r.status_code not in (401, 403):
                errores.append(f"{ruta.metodo} {ruta.camino}: Beto con la empresa activa A recibió {r.status_code}")
            if empresa == "b" and con_id and r.status_code not in (403, 404, 422):
                errores.append(f"{ruta.metodo} {ruta.camino}: Beto con un id de A recibió {r.status_code} {r.text[:200]}")
            if r.status_code >= 500:
                errores.append(f"{ruta.metodo} {ruta.camino}: Beto provocó {r.status_code}")
    assert errores == []
    assert cuentas.valor("SELECT md5(string_agg(t::text, '' ORDER BY t::text)) FROM abasto.membresia t") == antes
