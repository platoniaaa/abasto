"""Abasto como compañero (05 RF-ABA-150 a 153, decisión del fundador del 05-12-2026), con base de datos.

Abasto le pregunta al encargado de compras por cada orden lista («¿Envío la orden a X por $Y?») y cada respuesta mueve el
trabajo: «Dale, envíala» (aprueba o, si quien responde no aprueba, pide el visto bueno), «Quiero ajustarla» o «Ahora no» con
motivo. Una pregunta por orden, persona y día; una re-pregunta al día siguiente (también al reemplazo); la línea de espera a
los dos días hábiles. Nada sale al proveedor sin el «dale» de una persona que aprueba.
"""

import asyncio
import threading
import time
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from cuentas.test_aprobacion_canal import _con_correo_pv1, _config, _empresa
from cuentas.test_canales_b10 import _admin, _boton, _texto, _verificar_whatsapp, _webhook, whatsapp  # noqa: F401
from cuentas.test_comprador_digital import _bandeja, _por_proveedor, _revisar, encolador  # noqa: F401
from utiles_correo import EncoladorFalso

from abasto_api.abastin import matutino
from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import crear_motores, sesion_de_empresa
from abasto_api.canales.mensajeria import WhatsAppSimulado
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras import servicio
from abasto_api.trabajos.contexto import contexto_de_trabajo

ENCARGADO = "/api/v1/abastin/encargado"
MI_CANAL = "/api/v1/abastin/mi_canal"
MATUTINO = "/api/v1/abastin/matutino"


def _guardar_encargado(cuentas: Any, cab: dict[str, str], principal: UUID, reemplazo: UUID | None = None) -> Any:
    revision = cuentas.cliente.get(ENCARGADO, headers=cab).json()["revision"]
    cuerpo = {"principal_id": str(principal), "reemplazo_id": None if reemplazo is None else str(reemplazo)}
    return cuentas.cliente.put(ENCARGADO, json=cuerpo, headers={**cab, "If-Match": f'"{revision}"'})


def _responder(cuentas: Any, cab: dict[str, str], orden_id: str, respuesta: str, **extra: Any) -> Any:
    cuerpo = {"respuesta": respuesta} | extra
    if respuesta == "dale":
        cuerpo.setdefault("confirmacion", "dale")
    return cuentas.cliente.post(
        f"/api/v1/abastin/preguntas/{orden_id}/responder", json=cuerpo, headers={**cab, "Idempotency-Key": str(uuid4())}
    )


def _en_empresa(cuentas: Any, empresa: UUID, hacer: Callable[[Any], Awaitable[Any]]) -> Any:
    """Corre `hacer(sesion)` en una transacción con el contexto de sistema de la empresa, como el trabajador."""

    async def correr() -> Any:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            async with sesion_de_empresa(motores.trabajador, contexto_de_trabajo(empresa, "prueba", None)) as sesion:
                return await hacer(sesion)
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        return ejecutor.run(correr())


def _preguntas(cuentas: Any, empresa: UUID) -> list[tuple[Any, ...]]:
    filas: list[tuple[Any, ...]] = cuentas.filas(
        "SELECT orden_compra_id, usuario_id, dia, intento, respuesta FROM abasto.pregunta_compra WHERE empresa_id = %(e)s "
        "ORDER BY dia, intento, usuario_id",
        e=empresa,
    )
    return filas


@pytest.mark.bd
def test_encargado_por_defecto_con_reemplazo_y_respaldo(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Compañero Uno", "companero1@abasto.test")
    admin = _admin(cuentas, empresa)
    inicial = cuentas.cliente.get(ENCARGADO, headers=cab).json()
    # Sin elección: quien creó la empresa.
    assert (inicial["principal"]["id"], inicial["reemplazo"], inicial["por_defecto"]) == (str(admin.usuario_id), None, True)

    carla = cuentas.persona("carla.companero1@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    encargada = cuentas.persona("eli.companero1@abasto.test", "Eli Sucursal")
    cuentas.miembro(empresa, encargada, "encargado_sucursal")
    cab_c = cuentas.cabeceras(carla, empresa)

    # Solo el Administrador elige (empresa.editar); solo Administrador o Comprador activos; el reemplazo es otra persona.
    assert _guardar_encargado(cuentas, cab_c, carla.usuario_id).status_code == 403
    assert _guardar_encargado(cuentas, cab, encargada.usuario_id).status_code == 422
    assert _guardar_encargado(cuentas, cab, carla.usuario_id, carla.usuario_id).status_code == 422
    r = _guardar_encargado(cuentas, cab, carla.usuario_id, admin.usuario_id)
    assert r.status_code == 200, r.text
    assert (r.json()["principal"]["id"], r.json()["reemplazo"]["id"], r.json()["por_defecto"]) == (
        str(carla.usuario_id),
        str(admin.usuario_id),
        False,
    )
    assert {c["id"] for c in r.json()["candidatos"]} == {str(carla.usuario_id), str(admin.usuario_id)}
    (fila,) = [f for f in cuentas.auditoria(empresa) if f.accion == "empresa.encargado_compras_cambiado"]
    assert "Carla" not in str(fila.despues)  # solo ids
    # If-Match viejo: 412.
    viejo = {**cab, "If-Match": f'"{inicial["revision"]}"'}
    cuerpo = {"principal_id": str(admin.usuario_id), "reemplazo_id": None}
    assert cuentas.cliente.put(ENCARGADO, json=cuerpo, headers=viejo).status_code == 412

    # Si la encargada deja la empresa, Abasto vuelve a quien la creó (se filtra al leer, sin limpiar la columna).
    cuentas.ejecutar(
        "UPDATE abasto.membresia SET estado = 'desactivada' WHERE empresa_id = %(e)s AND usuario_id = %(u)s",
        e=empresa,
        u=carla.usuario_id,
    )
    despues = cuentas.cliente.get(ENCARGADO, headers=cab).json()
    assert (despues["principal"]["id"], despues["por_defecto"]) == (str(admin.usuario_id), True)
    # El reemplazo (el mismo Administrador) se ignora: no puede ser el encargado.
    assert despues["reemplazo"] is None

    # Otra empresa no ve a estas personas.
    _, cab_otra = _empresa(cuentas, "Compañero Uno Otra", "otra.companero1@abasto.test")
    otra = cuentas.cliente.get(ENCARGADO, headers=cab_otra).json()
    assert str(carla.usuario_id) not in {c["id"] for c in otra["candidatos"]}


@pytest.mark.bd
def test_revisar_dos_veces_el_mismo_dia_pregunta_una_vez(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Compañero Dos", "companero2@abasto.test")
    admin = _admin(cuentas, empresa)
    _revisar(cuentas, cab)
    _revisar(cuentas, cab)
    filas = _preguntas(cuentas, empresa)
    assert len(filas) == 2 and {f[1] for f in filas} == {admin.usuario_id} and {f[3] for f in filas} == {1}
    tarjeta = cuentas.cliente.get(MATUTINO, headers=cab).json()
    assert len(tarjeta["preguntas"]) == 2
    assert all(p["texto"].startswith("¿Envío la orden a ") and p["texto"].endswith(")?") for p in tarjeta["preguntas"])
    # Quien no es encargado ni reemplazo no tiene preguntas.
    carla = cuentas.persona("carla.companero2@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    assert cuentas.cliente.get(MATUTINO, headers=cuentas.cabeceras(carla, empresa)).json()["preguntas"] == []


@pytest.mark.bd
def test_repregunta_al_dia_siguiente_al_reemplazo_y_luego_solo_la_espera(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Compañero Tres", "companero3@abasto.test")
    admin = _admin(cuentas, empresa)
    carla = cuentas.persona("carla.companero3@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    assert _guardar_encargado(cuentas, cab, admin.usuario_id, carla.usuario_id).status_code == 200
    hoy = servicio.hoy()
    _revisar(cuentas, cab)
    assert {(f[1], f[3]) for f in _preguntas(cuentas, empresa)} == {(admin.usuario_id, 1)}

    # Día siguiente sin respuesta: una re-pregunta a la encargada y al reemplazo.
    cuentas.ejecutar(
        "UPDATE abasto.pregunta_compra SET dia = %(d)s WHERE empresa_id = %(e)s", d=hoy - timedelta(days=7), e=empresa
    )
    _revisar(cuentas, cab)
    hoy_filas = [f for f in _preguntas(cuentas, empresa) if f[2] == hoy]
    assert {(f[1], f[3]) for f in hoy_filas} == {(admin.usuario_id, 2), (carla.usuario_id, 2)} and len(hoy_filas) == 4
    tarjeta_c = cuentas.cliente.get(MATUTINO, headers=cuentas.cabeceras(carla, empresa)).json()
    assert len(tarjeta_c["preguntas"]) == 2 and not any(p["puede_aprobar"] for p in tarjeta_c["preguntas"])

    # Tercer día: ya no pregunta (a lo más dos veces) y dice que la orden espera (más de dos días hábiles).
    cuentas.ejecutar(
        "UPDATE abasto.pregunta_compra SET dia = %(d)s WHERE empresa_id = %(e)s AND intento = 2",
        d=hoy - timedelta(days=6),
        e=empresa,
    )
    antes = len(_preguntas(cuentas, empresa))
    _revisar(cuentas, cab)
    assert len(_preguntas(cuentas, empresa)) == antes
    tarjeta = cuentas.cliente.get(MATUTINO, headers=cab).json()
    assert len(tarjeta["esperas"]) == 2
    assert all(e.startswith("La orden a ") and "espera tu respuesta hace" in e for e in tarjeta["esperas"])


@pytest.mark.bd
def test_ahora_no_por_enlace_de_un_solo_uso_no_anula_y_no_vuelve_a_preguntar_hoy(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
) -> None:
    empresa, cab = _empresa(cuentas, "Compañero Cuatro", "companero4@abasto.test")
    assert _config(cuentas, cab, canal="correo").status_code == 200
    _revisar(cuentas, cab)
    avisos = [c for c in cuentas.correos() if c["tipo"] == "abastin_aprobacion"]
    assert len(avisos) == 2
    tokens = [e.rsplit("/", 1)[-1] for c in avisos for e in c["enlaces"] if "/ahora-no/" in e]
    assert len(tokens) == 2
    primero, segundo = tokens

    # Otra empresa no encuentra el enlace (la RLS lo deja fuera).
    _, cab_otra = _empresa(cuentas, "Compañero Cuatro Otra", "otra.companero4@abasto.test")
    assert cuentas.cliente.post("/api/v1/abastin/ahora_no/enlace", json={"token": primero}, headers=cab_otra).status_code == 404

    enlace = cuentas.cliente.post("/api/v1/abastin/ahora_no/enlace", json={"token": primero}, headers=cab)
    assert enlace.status_code == 200 and enlace.json()["texto"].startswith("¿Envío la orden a ")
    orden = enlace.json()["orden_id"]
    cuerpo = {"token": primero, "motivo": "sin_plata", "texto": "Escríbeme a ana@correo.test"}
    r = cuentas.cliente.post("/api/v1/abastin/ahora_no/responder", json=cuerpo, headers=cab)
    assert r.status_code == 200, r.text
    assert (r.json()["respuesta"], r.json()["mensaje"]) == ("ahora_no", "Entendido. Hoy no te vuelvo a preguntar por esta orden.")
    # De un solo uso.
    assert cuentas.cliente.post("/api/v1/abastin/ahora_no/responder", json=cuerpo, headers=cab).status_code == 404
    # La orden no cambia; el motivo queda guardado (sin el correo) y auditado sin el texto libre.
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=orden) == "borrador"
    motivo, texto = cuentas.fila("SELECT motivo, motivo_texto FROM abasto.pregunta_compra WHERE orden_compra_id = %(o)s", o=orden)
    assert motivo == "sin_plata" and "ana@correo.test" not in (texto or "")
    (pospuesta,) = [f for f in cuentas.auditoria(empresa) if f.accion == "orden_compra.pospuesta"]
    assert "ana@correo.test" not in str(pospuesta.detalle)
    assert encolador.llamadas == []
    # Hoy no vuelve a preguntar por esa orden ni la muestra en la tarjeta.
    _revisar(cuentas, cab)
    assert cuentas.valor("SELECT count(*) FROM abasto.pregunta_compra WHERE orden_compra_id = %(o)s", o=orden) == 1
    assert orden not in {p["orden_id"] for p in cuentas.cliente.get(MATUTINO, headers=cab).json()["preguntas"]}

    # Un enlace vencido no sirve.
    cuentas.ejecutar(
        "UPDATE abasto.pregunta_compra SET vence_en = now() - interval '1 minute' "
        "WHERE empresa_id = %(e)s AND respondida_en IS NULL",
        e=empresa,
    )
    r = cuentas.cliente.post("/api/v1/abastin/ahora_no/responder", json={"token": segundo}, headers=cab)
    assert r.status_code == 404 and "ya se usó o venció" in r.text


@pytest.mark.bd
def test_dale_del_comprador_pide_aprobacion_y_el_del_administrador_envia(
    cuentas: Any,
    encolador: EncoladorFalso,  # noqa: F811
) -> None:
    empresa, cab = _empresa(cuentas, "Compañero Cinco", "companero5@abasto.test")
    _con_correo_pv1(cuentas, cab)
    carla = cuentas.persona("carla.companero5@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    cab_c = cuentas.cabeceras(carla, empresa)
    assert _guardar_encargado(cuentas, cab, carla.usuario_id).status_code == 200
    _revisar(cuentas, cab)
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]

    # Sin la marca «dale» no hace nada.
    assert _responder(cuentas, cab_c, uno["id"], "dale", confirmacion=None).status_code == 422
    r = _responder(cuentas, cab_c, uno["id"], "dale")
    assert r.status_code == 200, r.text
    assert (r.json()["respuesta"], r.json()["mensaje"]) == ("pidio_aprobacion", "Listo. Le pedí el «dale» a un Administrador.")
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"]) == "por_aprobar"
    # Nada sale al proveedor (sí el aviso «orden por aprobar» a los Administradores).
    assert [x for x in encolador.llamadas if x["tipo"] == "oc_proveedor"] == []

    # El Administrador responde «dale»: aprueba y sigue al proveedor con el flujo de siempre.
    r = _responder(cuentas, cab, uno["id"], "dale")
    assert r.status_code == 200, r.text
    assert (r.json()["respuesta"], r.json()["estado_envio"]) == ("dale", "en_cola")
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"]) == "aprobada"
    assert [(x["tipo"], x["referencia_id"]) for x in encolador.llamadas if x["tipo"] == "oc_proveedor"] == [
        ("oc_proveedor", UUID(uno["id"]))
    ]
    assert any(f.accion == "abastin.pregunta_respondida" for f in cuentas.auditoria(empresa))

    # «Quiero ajustarla» lleva al borrador; un Encargado de sucursal no responde.
    dos = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Dos"]
    r = _responder(cuentas, cab_c, dos["id"], "ajustar")
    assert r.status_code == 200 and r.json()["url"].endswith(f"/ordenes/{dos['id']}")
    eli = cuentas.persona("eli.companero5@abasto.test", "Eli Sucursal")
    cuentas.miembro(empresa, eli, "encargado_sucursal")
    assert _responder(cuentas, cuentas.cabeceras(eli, empresa), dos["id"], "ahora_no").status_code == 403
    # Otra empresa no encuentra la orden.
    _, cab_otra = _empresa(cuentas, "Compañero Cinco Otra", "otra.companero5@abasto.test")
    assert _responder(cuentas, cab_otra, dos["id"], "ahora_no").status_code == 404


@pytest.mark.bd
def test_boton_no_de_whatsapp_pospone_y_el_canal_es_de_cada_persona(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:  # noqa: F811
    empresa, cab = _empresa(cuentas, "Compañero Seis", "companero6@abasto.test")
    admin = _admin(cuentas, empresa)
    _verificar_whatsapp(cuentas, whatsapp, empresa, admin, cab)
    # La empresa elige correo; la persona prefiere WhatsApp.
    assert _config(cuentas, cab, canal="correo").status_code == 200
    mi = cuentas.cliente.get(MI_CANAL, headers=cab).json()
    assert (mi["canal"], mi["elegido"], mi["revision"]) == ("correo", None, 0)
    r = cuentas.cliente.put(MI_CANAL, json={"canal": "whatsapp"}, headers={**cab, "If-Match": '"0"'})
    assert r.status_code == 200, r.text
    assert (r.json()["canal"], r.json()["elegido"]) == ("whatsapp", "whatsapp")
    assert any(f.accion == "abastin.canal_preferido_cambiado" for f in cuentas.auditoria(empresa))

    _revisar(cuentas, cab)
    avisos = [m for m in whatsapp.leer(empresa) if "Si respondes «dale»" in m["texto"]]
    assert len(avisos) == 2 and all(m["referencia"] for m in avisos)
    assert [c for c in cuentas.correos() if c["tipo"] == "abastin_aprobacion"] == []
    (aviso, *_) = avisos
    assert _webhook(cuentas, [_boton(aviso["referencia"], "no")]).json()["aplicados"] == 1
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=aviso["orden_id"]) == "borrador"
    assert (
        cuentas.valor("SELECT respuesta FROM abasto.pregunta_compra WHERE orden_compra_id = %(o)s", o=aviso["orden_id"])
        == "ahora_no"
    )

    # En Gratis no se puede elegir WhatsApp; volver a la app no pide nada.
    gratis, cab_g = _empresa(cuentas, "Compañero Seis Gratis", "gratis.companero6@abasto.test")
    cuentas.cambiar_plan(gratis, "gratis")
    opciones = {o["canal"]: o for o in cuentas.cliente.get(MI_CANAL, headers=cab_g).json()["opciones"]}
    assert opciones["app"]["disponible"] and not opciones["whatsapp"]["disponible"]
    assert opciones["whatsapp"]["motivo"] == "Disponible en Premium y Corporativo."
    assert cuentas.cliente.put(MI_CANAL, json={"canal": "whatsapp"}, headers={**cab_g, "If-Match": '"0"'}).status_code == 403
    assert cuentas.cliente.put(MI_CANAL, json={"canal": "app"}, headers={**cab_g, "If-Match": '"0"'}).status_code == 200


@pytest.mark.bd
def test_un_mensaje_de_la_manana_por_persona_y_dia(cuentas: Any, whatsapp: WhatsAppSimulado, tmp_path: Any) -> None:  # noqa: F811
    from cuentas.test_canales_plan_y_matutino import _revision_diaria  # noqa: PLC0415

    empresa, cab = _empresa(cuentas, "Compañero Siete", "companero7@abasto.test")
    assert _config(cuentas, cab, canal="whatsapp", hora=0).status_code == 200
    assert _revision_diaria(cuentas, tmp_path / "buzon")["fallidas"] == 0
    assert _revision_diaria(cuentas, tmp_path / "buzon")["fallidas"] == 0
    matutinos = [m for m in whatsapp.leer(empresa) if "Buenos días" in m["texto"]]
    preguntas = [m for m in whatsapp.leer(empresa) if "Si respondes «dale»" in m["texto"]]
    # Un solo mensaje: las preguntas van dentro, con cómo responderlas por escrito; no salen además sueltas con botones.
    assert len(matutinos) == 1 and preguntas == []
    assert matutinos[0]["texto"].count("Responde «dale ") == 2
    assert cuentas.valor("SELECT count(*) FROM abasto.matutino_persona WHERE empresa_id = %(e)s", e=empresa) == 1
    # La revisión de arriba no vuelve a pasar el mismo día, así que el tope lo prueba `avisos` directo: la segunda vez, nada.
    assert len(_en_empresa(cuentas, empresa, lambda s: matutino.avisos(s))) == 0
    cuentas.ejecutar("DELETE FROM abasto.matutino_persona WHERE empresa_id = %(e)s", e=empresa)
    assert len(_en_empresa(cuentas, empresa, lambda s: matutino.avisos(s))) == 1
    assert len(_en_empresa(cuentas, empresa, lambda s: matutino.avisos(s))) == 0


@pytest.mark.bd
def test_dale_escrito_no_queda_ambiguo_con_la_repregunta(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:  # noqa: F811
    empresa, cab = _empresa(cuentas, "Compañero Ocho", "companero8@abasto.test")
    admin = _admin(cuentas, empresa)
    _verificar_whatsapp(cuentas, whatsapp, empresa, admin, cab)
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    orden_id, numero = cuentas.fila(
        "SELECT o.id, o.numero FROM abasto.orden_compra o WHERE o.empresa_id = %(e)s "
        "AND EXISTS (SELECT 1 FROM abasto.aviso_canal a WHERE a.orden_compra_id = o.id) ORDER BY o.numero LIMIT 1",
        e=empresa,
    )
    # La re-pregunta del día siguiente deja otro aviso vigente de la misma orden y la misma persona.
    cuentas.ejecutar(
        "INSERT INTO abasto.aviso_canal "
        "(empresa_id, usuario_id, orden_compra_id, canal, destino_hash, referencia_hash, vence_en) "
        "SELECT empresa_id, usuario_id, orden_compra_id, canal, destino_hash, md5(random()::text), vence_en "
        "FROM abasto.aviso_canal WHERE orden_compra_id = %(o)s",
        o=orden_id,
    )
    assert _webhook(cuentas, [_texto(f"dale {numero}")]).json()["aplicados"] == 1
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=orden_id) != "borrador"


@pytest.mark.bd
def test_el_enlace_de_la_orden_es_de_un_solo_uso_con_cualquier_respuesta(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Compañero Nueve", "companero9@abasto.test")
    assert _config(cuentas, cab, canal="correo").status_code == 200
    carla = cuentas.persona("carla.companero9@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    cab_c = cuentas.cabeceras(carla, empresa)
    assert _guardar_encargado(cuentas, cab, carla.usuario_id).status_code == 200
    _revisar(cuentas, cab)
    tokens = [
        e.rsplit("/", 1)[-1]
        for c in cuentas.correos()
        if c["tipo"] == "abastin_aprobacion"
        for e in c["enlaces"]
        if "/aprobar/" in e
    ]
    assert len(tokens) == 2
    primero, segundo = tokens

    def responder(cabeceras: dict[str, str], token: str, respuesta: str) -> Any:
        cuerpo = {"token": token, "respuesta": respuesta, "canal": "correo"}
        if respuesta == "dale":
            cuerpo["confirmacion"] = "dale"
        return cuentas.cliente.post("/api/v1/abastin/aprobacion/responder", json=cuerpo, headers=cabeceras)

    # «Ahora no» por el enlace: después el mismo enlace no aprueba (ni reenviado a un Administrador).
    assert responder(cab_c, primero, "no").status_code == 200
    assert responder(cab, primero, "dale").status_code == 404
    # El «dale» de la Compradora pide la aprobación una vez; el mismo enlace no sirve para repetirlo ni para aprobar.
    r = responder(cab_c, segundo, "dale")
    assert r.status_code == 200 and r.json()["resultado"] == "aprobacion_pedida"
    assert responder(cab_c, segundo, "dale").status_code == 404
    assert responder(cab, segundo, "dale").status_code == 404
    assert (
        cuentas.valor(
            "SELECT count(*) FROM abasto.orden_compra WHERE empresa_id = %(e)s AND estado IN ('aprobada', 'enviada')", e=empresa
        )
        == 0
    )


@pytest.mark.bd
def test_quien_no_es_encargado_no_calla_la_pregunta(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Compañero Diez", "companero10@abasto.test")
    carla = cuentas.persona("carla.companero10@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    _revisar(cuentas, cab)
    orden = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]["id"]
    cab_c = cuentas.cabeceras(carla, empresa)
    # Carla no es encargada ni reemplazo y Abasto no le preguntó: no puede responder «Ahora no» ni «Quiero ajustarla».
    assert _responder(cuentas, cab_c, orden, "ahora_no").status_code == 403
    assert _responder(cuentas, cab_c, orden, "ajustar").status_code == 403
    assert orden in {p["orden_id"] for p in cuentas.cliente.get(MATUTINO, headers=cab).json()["preguntas"]}
    # La encargada sí.
    assert _responder(cuentas, cab, orden, "ahora_no").status_code == 200


@pytest.mark.bd
def test_aprobacion_pedida_se_le_pregunta_a_quien_aprueba_al_dia_siguiente(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Compañero Once", "companero11@abasto.test")
    admin = _admin(cuentas, empresa)
    carla = cuentas.persona("carla.companero11@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    cab_c = cuentas.cabeceras(carla, empresa)
    assert _guardar_encargado(cuentas, cab, carla.usuario_id).status_code == 200
    _revisar(cuentas, cab)
    orden = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]["id"]
    r = _responder(cuentas, cab_c, orden, "dale")
    assert r.status_code == 200 and r.json()["respuesta"] == "pidio_aprobacion"
    # Repetir el «dale» no vuelve a pedir la aprobación.
    assert _responder(cuentas, cab_c, orden, "dale").status_code == 409
    # Al día siguiente Abasto le pregunta al Administrador que aprueba (la encargada no aprueba).
    cuentas.ejecutar("UPDATE abasto.pregunta_compra SET dia = dia - 1 WHERE empresa_id = %(e)s", e=empresa)
    _revisar(cuentas, cab)
    nuevas = [f for f in _preguntas(cuentas, empresa) if str(f[0]) == orden and f[2] == servicio.hoy()]
    assert [(f[1], f[3]) for f in nuevas] == [(admin.usuario_id, 1)]
    tarjeta = cuentas.cliente.get(MATUTINO, headers=cab).json()
    assert orden in {p["orden_id"] for p in tarjeta["preguntas"]}
    assert orden not in {p["orden_id"] for p in cuentas.cliente.get(MATUTINO, headers=cab_c).json()["preguntas"]}


@pytest.mark.bd
def test_quiero_ajustarla_por_el_enlace_del_correo_queda_anotada(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Compañero Doce", "companero12@abasto.test")
    assert _config(cuentas, cab, canal="correo").status_code == 200
    _revisar(cuentas, cab)
    enlaces = [e for c in cuentas.correos() if c["tipo"] == "abastin_aprobacion" for e in c["enlaces"]]
    ajustar = [e.rsplit("/", 1)[-1] for e in enlaces if "/ajustar/" in e]
    assert len(ajustar) == 2
    r = cuentas.cliente.post("/api/v1/abastin/ajustar/responder", json={"token": ajustar[0]}, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["respuesta"] == "ajustar" and "/ordenes/" in r.json()["url"]
    orden = r.json()["orden_id"]
    assert cuentas.valor("SELECT respuesta FROM abasto.pregunta_compra WHERE orden_compra_id = %(o)s", o=orden) == "ajustar"
    # Un solo uso: el mismo enlace ya no sirve, tampoco para «Ahora no».
    assert cuentas.cliente.post("/api/v1/abastin/ajustar/responder", json={"token": ajustar[0]}, headers=cab).status_code == 404
    assert cuentas.cliente.post("/api/v1/abastin/ahora_no/responder", json={"token": ajustar[0]}, headers=cab).status_code == 404


@pytest.mark.bd
def test_el_resumen_por_correo_no_duplica_el_mensaje_de_abasto(cuentas: Any) -> None:
    from datetime import UTC, datetime  # noqa: PLC0415

    from abasto_api.correo.plantillas import ZONA_SANTIAGO  # noqa: PLC0415
    from abasto_api.trabajos.correos_ciclo import envios_del_dia  # noqa: PLC0415

    empresa, cab = _empresa(cuentas, "Compañero Trece", "companero13@abasto.test")
    admin = _admin(cuentas, empresa)
    # La empresa elige correo y Abasto revisa a las 23: el ciclo de correos de las 8 pasa antes que la revisión.
    assert _config(cuentas, cab, canal="correo", hora=23, dias=[1, 2, 3, 4, 5, 6, 7]).status_code == 200
    _revisar(cuentas, cab)
    ocho = datetime.now(ZONA_SANTIAGO).replace(hour=8, minute=0, second=0, microsecond=0).astimezone(UTC)
    envios = _en_empresa(cuentas, empresa, lambda s: envios_del_dia(s, empresa, "http://localhost:3000", ocho))
    resumenes = [e for e in envios if e.plantilla == "resumen_matutino"]
    # La encargada recibe solo el mensaje de Abasto, a la hora de la revisión.
    assert admin.usuario_id not in {e.usuario_id for e in resumenes}


def _tokens_de_aprobar(cuentas: Any) -> dict[str, list[str]]:
    """Los enlaces «Dale» de los correos de Abasto, por destinatario y en el orden en que salieron."""
    salida: dict[str, list[str]] = {}
    for c in cuentas.correos():
        if c["tipo"] == "abastin_aprobacion":
            for e in c["enlaces"]:
                if "/aprobar/" in e:
                    salida.setdefault(c["destinatario"], []).append(e.rsplit("/", 1)[-1])
    return salida


def _responder_enlace(cuentas: Any, cab: dict[str, str], token: str, respuesta: str) -> Any:
    cuerpo = {"token": token, "respuesta": respuesta, "canal": "correo"}
    if respuesta == "dale":
        cuerpo["confirmacion"] = "dale"
    return cuentas.cliente.post("/api/v1/abastin/aprobacion/responder", json=cuerpo, headers=cab)


@pytest.mark.bd
def test_lo_que_responde_una_persona_no_quema_el_enlace_de_la_otra(cuentas: Any) -> None:
    """Hallazgo 13: el enlace es de cada persona; la respuesta del encargado no le quita el suyo al reemplazo."""
    empresa, cab = _empresa(cuentas, "Compañero Trece", "companero13@abasto.test")
    assert _config(cuentas, cab, canal="correo").status_code == 200
    admin = _admin(cuentas, empresa)
    carla = cuentas.persona("carla.companero13@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    cab_c = cuentas.cabeceras(carla, empresa)
    assert _guardar_encargado(cuentas, cab, carla.usuario_id, admin.usuario_id).status_code == 200
    _revisar(cuentas, cab)
    # Al día siguiente sin respuesta, la re-pregunta les llega a los dos con enlaces propios.
    cuentas.ejecutar("UPDATE abasto.pregunta_compra SET dia = dia - 1 WHERE empresa_id = %(e)s", e=empresa)
    _revisar(cuentas, cab)
    tokens = _tokens_de_aprobar(cuentas)
    de_carla, del_admin = tokens[carla.correo][-2:], tokens[admin.correo]
    assert len(del_admin) == 2 and not set(de_carla) & set(del_admin)
    # El Administrador lee el suyo para saber de qué orden es.
    numero = cuentas.cliente.post("/api/v1/abastin/aprobacion/enlace", json={"token": del_admin[0]}, headers=cab).json()["numero"]
    carla_misma = next(
        t
        for t in de_carla
        if cuentas.cliente.post("/api/v1/abastin/aprobacion/enlace", json={"token": t}, headers=cab_c).json()["numero"] == numero
    )
    # Carla dice «Ahora no» y su «dale» posterior no sirve, pero el enlace del Administrador sigue vivo y aprueba.
    assert _responder_enlace(cuentas, cab_c, carla_misma, "no").status_code == 200
    assert _responder_enlace(cuentas, cab_c, carla_misma, "dale").status_code == 404
    r = _responder_enlace(cuentas, cab, del_admin[0], "dale")
    assert r.status_code == 200 and r.json()["resultado"] == "aprobada", r.text


@pytest.mark.bd
def test_el_enlace_no_aprueba_una_orden_que_cambio_de_monto(cuentas: Any) -> None:
    """Hallazgo 16: rehacer o ajustar la orden no deja viva la aprobación de lo que la persona ya no está viendo."""
    empresa, cab = _empresa(cuentas, "Compañero Dieciséis", "companero16@abasto.test")
    assert _config(cuentas, cab, canal="correo").status_code == 200
    _revisar(cuentas, cab)
    (token, *_) = _tokens_de_aprobar(cuentas)[next(iter(_tokens_de_aprobar(cuentas)))]
    orden = cuentas.cliente.post("/api/v1/abastin/aprobacion/enlace", json={"token": token}, headers=cab).json()
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET monto_total_clp = monto_total_clp + 1000 WHERE empresa_id = %(e)s AND numero = %(n)s",
        e=empresa,
        n=orden["numero"],
    )
    r = _responder_enlace(cuentas, cab, token, "dale")
    assert r.status_code == 409 and "cambió desde que te preguntamos" in r.json()["error"]["mensaje"], r.text
    assert cuentas.cliente.post("/api/v1/abastin/aprobacion/enlace", json={"token": token}, headers=cab).status_code == 409
    assert (
        cuentas.valor(
            "SELECT estado FROM abasto.orden_compra WHERE empresa_id = %(e)s AND numero = %(n)s", e=empresa, n=orden["numero"]
        )
        == "borrador"
    )


@pytest.mark.bd
def test_el_boton_de_whatsapp_no_aprueba_una_orden_que_cambio_de_monto(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:  # noqa: F811
    empresa, cab = _empresa(cuentas, "Compañero Dieciséis WA", "companero16wa@abasto.test")
    admin = _admin(cuentas, empresa)
    _verificar_whatsapp(cuentas, whatsapp, empresa, admin, cab)
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    (aviso, *_) = [m for m in whatsapp.leer(empresa) if "Si respondes «dale»" in m["texto"]]
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra SET monto_total_clp = monto_total_clp + 1000 WHERE id = %(o)s", o=aviso["orden_id"]
    )
    _webhook(cuentas, [_boton(aviso["referencia"], "dale")])
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=aviso["orden_id"]) == "borrador"


@pytest.mark.bd
def test_el_boton_de_ayer_no_aprueba_el_total_que_se_pregunto_hoy(cuentas: Any, whatsapp: WhatsAppSimulado) -> None:  # noqa: F811
    """Dos mensajes por la misma orden, con totales distintos: el «Dale» de cada uno vale solo para el suyo."""
    empresa, cab = _empresa(cuentas, "Compañero Botón Viejo", "companeroboton@abasto.test")
    admin = _admin(cuentas, empresa)
    _verificar_whatsapp(cuentas, whatsapp, empresa, admin, cab)
    assert _config(cuentas, cab, canal="whatsapp").status_code == 200
    _revisar(cuentas, cab)
    de_ayer = next(m for m in whatsapp.leer(empresa) if "Si respondes «dale»" in m["texto"])
    orden = de_ayer["orden_id"]
    cuentas.ejecutar(
        "UPDATE abasto.pregunta_compra SET dia = dia - 1, creado_en = creado_en - interval '1 day' WHERE empresa_id = %(e)s",
        e=empresa,
    )
    cuentas.ejecutar("UPDATE abasto.aviso_canal SET creado_en = creado_en - interval '1 day' WHERE empresa_id = %(e)s", e=empresa)
    cuentas.ejecutar("UPDATE abasto.orden_compra SET monto_total_clp = monto_total_clp + 1000 WHERE id = %(o)s", o=orden)
    # La pregunta de hoy, ya con el total nuevo.
    cuentas.ejecutar(
        "INSERT INTO abasto.pregunta_compra (empresa_id, orden_compra_id, usuario_id, dia, intento, monto_clp, productos, canal, "
        "referencia_hash, vence_en) SELECT q.empresa_id, q.orden_compra_id, q.usuario_id, q.dia + 1, 2, o.monto_total_clp, "
        "q.productos, q.canal, NULL, NULL FROM abasto.pregunta_compra q JOIN abasto.orden_compra o ON o.id = q.orden_compra_id "
        "WHERE q.orden_compra_id = %(o)s",
        o=orden,
    )
    assert _webhook(cuentas, [_boton(de_ayer["referencia"], "dale")]).json()["aplicados"] == 0
    assert cuentas.valor("SELECT estado FROM abasto.orden_compra WHERE id = %(o)s", o=orden) == "borrador"


@pytest.mark.bd
def test_si_el_encargado_no_aprueba_y_su_reemplazo_si_a_el_le_llega_la_orden_por_aprobar(cuentas: Any) -> None:
    """Hallazgo 15: antes no se le preguntaba a nadie y la orden quedaba parada sin aviso."""
    empresa, cab = _empresa(cuentas, "Compañero Quince", "companero15@abasto.test")
    admin = _admin(cuentas, empresa)
    carla = cuentas.persona("carla.companero15@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    cab_c = cuentas.cabeceras(carla, empresa)
    assert _guardar_encargado(cuentas, cab, carla.usuario_id, admin.usuario_id).status_code == 200
    _revisar(cuentas, cab)
    orden = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]["id"]
    assert _responder(cuentas, cab_c, orden, "dale").json()["respuesta"] == "pidio_aprobacion"
    cuentas.ejecutar("UPDATE abasto.pregunta_compra SET dia = dia - 1 WHERE empresa_id = %(e)s", e=empresa)
    _revisar(cuentas, cab)
    nuevas = [f for f in _preguntas(cuentas, empresa) if str(f[0]) == orden and f[2] == servicio.hoy()]
    assert [(f[1], f[3]) for f in nuevas] == [(admin.usuario_id, 1)]
    assert orden in {p["orden_id"] for p in cuentas.cliente.get(MATUTINO, headers=cab).json()["preguntas"]}


@pytest.mark.bd
def test_dos_guardados_a_la_vez_con_la_misma_revision_no_pisan_al_primero(cuentas: Any) -> None:
    """Hallazgo 14: la revisión se compara con la fila bloqueada; el que llega segundo recibe 412 y no pisa al primero."""
    empresa, cab = _empresa(cuentas, "Compañero Catorce", "companero14@abasto.test")
    admin = _admin(cuentas, empresa)
    carla = cuentas.persona("carla.companero14@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, carla, "comprador")
    vista = cuentas.cliente.get(ENCARGADO, headers=cab).json()["revision"]
    aprobacion = cuentas.cliente.get("/api/v1/abastin/aprobacion", headers=cab).json()
    cuerpo_aprobacion = {k: aprobacion[k] for k in ("canal", "aprobadores", "monto_maximo_clp", "dias", "hora")}
    respuestas: dict[str, Any] = {}
    with psycopg.connect(cuentas.base.admin) as otra:  # el primer guardado: toma la fila, sube la revisión y confirma después
        otra.execute("SELECT 1 FROM abasto.empresa WHERE id = %s FOR UPDATE", (empresa,))
        otra.execute(
            "UPDATE abasto.empresa SET abastin_aprobacion_revision = abastin_aprobacion_revision + 1, "
            "encargado_compras_id = %s WHERE id = %s",
            (admin.usuario_id, empresa),
        )
        hilos = [
            threading.Thread(
                target=lambda: respuestas.__setitem__(
                    "encargado",
                    cuentas.cliente.put(
                        ENCARGADO,
                        json={"principal_id": str(carla.usuario_id), "reemplazo_id": None},
                        headers={**cab, "If-Match": f'"{vista}"'},
                    ),
                )
            ),
            threading.Thread(
                target=lambda: respuestas.__setitem__(
                    "aprobacion",
                    cuentas.cliente.put(
                        "/api/v1/abastin/aprobacion", json=cuerpo_aprobacion, headers={**cab, "If-Match": f'"{vista}"'}
                    ),
                )
            ),
        ]
        for hilo in hilos:
            hilo.start()
        time.sleep(2)
        otra.commit()
        for hilo in hilos:
            hilo.join(30)
    assert respuestas["encargado"].status_code == 412, respuestas["encargado"].text
    assert respuestas["aprobacion"].status_code == 412, respuestas["aprobacion"].text
    assert cuentas.valor("SELECT encargado_compras_id FROM abasto.empresa WHERE id = %(e)s", e=empresa) == admin.usuario_id
