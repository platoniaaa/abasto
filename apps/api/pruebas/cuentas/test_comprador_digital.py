"""El comprador digital por HTTP (05 §3.15, decisión del fundador del 13-11-2026): revisión diaria, bandeja «Abasto te trae»,
aprobación con «Dale», correo al proveedor con el PDF y el Excel, seguimiento de la OC atrasada y herramientas de Abasto.

En cada caso: el motor manda en los números, solo el Administrador aprueba, nada sale sin aprobación y una empresa
no ve ni toca lo de otra. El trabajador se corre aquí mismo, con su propio motor (`abasto_worker`) y un buzón de la prueba.
"""

import asyncio
import email
from collections.abc import Iterator
from email import policy
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from cuentas.test_abastin import _falso
from cuentas.test_ciclo_orden import HOY, _empresa, _orden, _patch, _post
from cuentas.test_flujo_compra import _subir, _xlsx
from utiles_correo import REMITENTE, EncoladorFalso

from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import crear_motores
from abasto_api.claves import ClavesPlataforma
from abasto_api.compras.comprador import MOTIVO_SIN_COMPRA
from abasto_api.correo.buzon import BuzonArchivos
from abasto_api.correo.mensaje import ErrorEnvioPermanente
from abasto_api.correo.opciones import OpcionesCorreo
from abasto_api.trabajos import abastin as trabajo_abastin
from abasto_api.trabajos.correo import ArgumentosCorreo, ResultadoTrabajoCorreo, enviar_correo
from abasto_api.trabajos.encolado import configurar_encolador, encolador_configurado

CORREO_PV1 = "pedidos.pv1@abasto.test"
DALE = {"confirmacion": "dale"}


@pytest.fixture
def encolador(cuentas: Any) -> Iterator[EncoladorFalso]:
    """Captura lo que la API pide al trabajador; la cola real no se toca."""
    anterior = encolador_configurado()
    falso = EncoladorFalso()
    configurar_encolador(falso)
    yield falso
    configurar_encolador(anterior)


class _Trabajador:
    """Corre los trabajos del trabajador contra la base de la prueba, con `abasto_worker` y un buzón propio."""

    def __init__(self, cuentas: Any, carpeta: Path) -> None:
        self.cuentas = cuentas
        self.carpeta = carpeta
        self.buzon = BuzonArchivos(carpeta, REMITENTE, "local")
        self.opciones = OpcionesCorreo("local", carpeta, "http://localhost:3000", REMITENTE, None)

    def _correr(self, corrutina: Any) -> Any:
        async def con_motor() -> Any:
            motores = crear_motores(self.cuentas.config, ClavesPlataforma.por_defecto())
            try:
                return await corrutina(motores.trabajador)
            finally:
                await motores.api.dispose()
                await motores.trabajador.dispose()

        with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
            return ejecutor.run(con_motor())

    def correo(self, llamada: dict[str, Any]) -> ResultadoTrabajoCorreo:
        argumentos = ArgumentosCorreo(
            v=1,
            empresa_id=llamada["empresa_id"],
            tipo=llamada["tipo"],
            referencia_id=llamada["referencia_id"],
            disparado_por=llamada["disparado_por"],
            traza_id="prueba",
        )
        resultado: ResultadoTrabajoCorreo = self._correr(
            lambda motor: enviar_correo(
                motor, self.buzon, self.opciones, argumentos, trabajo_id=str(uuid4()), es_ultimo_intento=False
            )
        )
        return resultado

    def revision_diaria(self) -> dict[str, int]:
        resultado: dict[str, int] = self._correr(lambda motor: trabajo_abastin.revisar_empresas(motor, "prueba"))
        return resultado

    def mensajes(self) -> list[Any]:
        return [email.message_from_bytes(r.read_bytes(), policy=policy.default) for r in sorted(self.carpeta.glob("*.eml"))]


@pytest.fixture
def trabajador(cuentas: Any, tmp_path: Path) -> _Trabajador:
    return _Trabajador(cuentas, tmp_path / "buzon_trabajador")


def _premium(cuentas: Any, nombre: str, correo: str) -> tuple[UUID, dict[str, str]]:
    """La empresa de `_empresa` en Premium: desde Gratis para siempre (25-11-2026) solo en Premium Abasto envía el pedido."""
    empresa, cab = _empresa(cuentas, nombre, correo)
    cuentas.cambiar_plan(empresa, "pago")
    return empresa, cab


def _revisar(cuentas: Any, cab: dict[str, str]) -> Any:
    r = cuentas.cliente.post("/api/v1/abastin/revision", headers=cab)
    assert r.status_code == 200, r.text
    return r.json()


def _bandeja(cuentas: Any, cab: dict[str, str]) -> Any:
    r = cuentas.cliente.get("/api/v1/abastin/propuestas", headers=cab)
    assert r.status_code == 200, r.text
    return r.json()


def _por_proveedor(bandeja: Any) -> dict[str, Any]:
    return {p["proveedor"]: p for p in bandeja["propuestas"]}


@pytest.mark.bd
def test_la_revision_arma_propuestas_con_los_numeros_del_motor(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Comprador Uno", "comprador1@abasto.test")
    revision = _revisar(cuentas, cab)
    assert revision["ordenes"] == 2
    assert revision["mensaje"].startswith("2 órdenes listas: ")
    bandeja = _bandeja(cuentas, cab)
    propuestas = _por_proveedor(bandeja)
    assert set(propuestas) == {"Proveedor Uno", "Proveedor Dos"}
    # Cada cantidad es la del motor y cada monto, el de la base: nadie los calcula aparte.
    motor = dict(
        cuentas.filas(
            "SELECT p.codigo, r.sugerido FROM abasto.resultado_motor r JOIN abasto.producto p ON p.id = r.producto_id "
            "WHERE r.corrida_id = (SELECT id FROM abasto.corrida_motor WHERE empresa_id = %(e)s ORDER BY creado_en DESC LIMIT 1)",
            e=empresa,
        )
    )
    for propuesta in bandeja["propuestas"]:
        assert propuesta["estado"] == "borrador"
        assert sum(x["monto_linea_clp"] for x in propuesta["lineas"]) == propuesta["monto_total_clp"]
        for linea in propuesta["lineas"]:
            assert linea["cantidad"] == linea["cantidad_sugerida"] == motor[linea["codigo"]]
            assert linea["explicacion"], "cada línea trae los pasos del motor"
    total_uno = propuestas["Proveedor Uno"]["monto_total_clp"]
    assert f"Proveedor Uno ${round(total_uno):,}".replace(",", ".") in bandeja["resumen"]
    assert (
        cuentas.valor("SELECT count(*) FROM abasto.orden_compra WHERE origen = 'abastin' AND empresa_id = %(e)s", e=empresa) == 2
    )

    # Revisar de nuevo rehace los mismos borradores: no duplica.
    antes = {p["id"] for p in bandeja["propuestas"]}
    _revisar(cuentas, cab)
    assert {p["id"] for p in _bandeja(cuentas, cab)["propuestas"]} == antes
    assert cuentas.valor("SELECT count(*) FROM abasto.orden_compra WHERE empresa_id = %(e)s", e=empresa) == 2

    # Lo que ya está en una propuesta de Abasto no entra a otra OC al armar, ni eligiéndolo (04 RF-COM-001.CA3).
    sugerencias = {s["codigo"]: s for s in cuentas.cliente.get("/api/v1/sugerencias", headers=cab).json()["sugerencias"]}
    dos = propuestas["Proveedor Dos"]
    r = _post(cuentas, cab, "ordenes", {"sugerencia_ids": [sugerencias["B1"]["id"]]})
    assert r.status_code == 422 and f"OC N° {dos['numero']}" in r.text, r.text
    # Con todo lo sugerido no queda nada que armar, y la respuesta dice en qué OC estaba cada producto para avisarlo.
    r = _post(cuentas, cab, "ordenes")
    assert r.status_code == 200, r.text
    assert r.json()["ordenes"] == [] and r.json()["ya_en_otra_orden"] == sorted(p["numero"] for p in propuestas.values())

    # Lo que una persona ya puso en su propia OC no se vuelve a proponer: descarta la propuesta y arma la suya.
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{dos['id']}/rechazar", json={"motivo": "La armo yo"}, headers=cab)
    assert r.status_code == 204, r.text
    assert _post(cuentas, cab, "ordenes", {"sugerencia_ids": [sugerencias["B1"]["id"]]}).status_code == 200
    _revisar(cuentas, cab)
    assert set(_por_proveedor(_bandeja(cuentas, cab))) == {"Proveedor Uno"}
    de_abasto = (
        "SELECT o.estado, o.motivo_rechazo FROM abasto.orden_compra o JOIN abasto.proveedor p ON p.id = o.proveedor_id "
        "WHERE o.origen = 'abastin' AND p.codigo = %(p)s AND o.empresa_id = %(e)s"
    )
    assert cuentas.filas(de_abasto, p="PV2", e=empresa) == [("anulada", "La armo yo")]  # no propone otra

    # Si el cálculo de hoy ya no pide comprar, Abasto anula su borrador con el motivo.
    stock = [["A1", 1000, HOY], ["B1", 0, HOY]]
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], stock))["aceptada"]
    _revisar(cuentas, cab)
    assert _bandeja(cuentas, cab)["propuestas"] == []
    assert cuentas.filas(de_abasto, p="PV1", e=empresa) == [("anulada", MOTIVO_SIN_COMPRA)]
    assert any(f.accion == "abastin.revision_hecha" for f in cuentas.auditoria(empresa))


@pytest.mark.bd
def test_solo_el_administrador_aprueba_y_nada_sale_sin_aprobacion(
    cuentas: Any, encolador: EncoladorFalso, trabajador: _Trabajador
) -> None:
    empresa, cab = _premium(cuentas, "Comprador Dos", "comprador2@abasto.test")
    _revisar(cuentas, cab)
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    comprador = cuentas.persona("carla.comprador2@abasto.test", "Carla Compras")
    cuentas.miembro(empresa, comprador, "comprador")
    cab_c = cuentas.cabeceras(comprador, empresa)

    # Después de la revisión no hay ningún correo pedido ni escrito.
    assert encolador.llamadas == [] and trabajador.mensajes() == []
    # El Comprador puede revisar y ajustar, pero no aprobar; sin la marca «dale» tampoco se aprueba.
    assert cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab_c).status_code == 403
    assert cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json={}, headers=cab).status_code == 422
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json={"confirmacion": "si"}, headers=cab)
    assert r.status_code == 422
    assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "borrador"

    # El Comprador ajusta una línea; el motivo es opcional (04 RF-SUG-010.CA2, decisión del fundador del bloque 4) y
    # ajustar no aprueba: la OC sigue en borrador. El monto lo recalcula la base.
    linea = uno["lineas"][0]
    nueva = int(linea["cantidad_sugerida"]) + 12
    ruta = f"/api/v1/ordenes/{uno['id']}/lineas/{linea['id']}"
    assert _patch(cuentas, ruta, json={"cantidad": str(nueva + 12)}, headers=cab_c).status_code == 204
    sin_motivo = _orden(cuentas, cab, uno["id"])
    assert sin_motivo["orden"]["estado"] == "borrador" and sin_motivo["detalle"][0]["motivo_cambio"] is None
    assert _patch(cuentas, ruta, json={"cantidad": str(nueva), "motivo": "Viene la temporada"}, headers=cab_c).status_code == 204
    assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "borrador"
    ajustada = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    assert (ajustada["lineas"][0]["cantidad"], ajustada["lineas"][0]["cantidad_sugerida"]) == (nueva, linea["cantidad_sugerida"])
    assert ajustada["monto_total_clp"] == nueva * 1000

    # Sin correo de pedidos: queda aprobada, se avisa y no sale nada.
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "falta_correo" and "Complétalo" in r.json()["mensaje"]
    assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "aprobada"
    assert encolador.llamadas == []
    # El Comprador no cambia el correo del proveedor (proveedores.editar es del Administrador).
    ruta_correo = f"/api/v1/proveedores/{uno['proveedor_id']}/correo"
    assert cuentas.cliente.post(ruta_correo, json={"correo_pedidos": CORREO_PV1}, headers=cab_c).status_code == 403
    assert cuentas.cliente.post(ruta_correo, json={"correo_pedidos": "a@b.cl, c@d.cl"}, headers=cab).status_code == 422
    r = cuentas.cliente.post(ruta_correo, json={"correo_pedidos": CORREO_PV1.upper()}, headers=cab)
    assert r.status_code == 200 and r.json()["correo_pedidos"] == CORREO_PV1

    # Con el correo completo se envía; el trabajador manda el PDF y el Excel y recién ahí la OC queda enviada.
    r = cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/enviar_correo", headers=cab_c)
    assert r.status_code == 200 and r.json()["estado"] == "en_cola"
    assert [(x["tipo"], x["referencia_id"]) for x in encolador.llamadas] == [("oc_proveedor", UUID(uno["id"]))]
    assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "aprobada"
    assert trabajador.correo(encolador.llamadas[0]) is ResultadoTrabajoCorreo.ENVIADO
    (mensaje,) = trabajador.mensajes()
    assert mensaje["To"] == CORREO_PV1
    assert mensaje["Reply-To"] == "comprador2@abasto.test"
    assert mensaje["Subject"] == f"Orden de compra N° {uno['numero']} · Comprador Dos"
    adjuntos = sorted(p.get_filename() for p in mensaje.iter_attachments())
    assert adjuntos == [f"orden_compra_{uno['numero']}.pdf", f"orden_compra_{uno['numero']}.xlsx"]
    assert f"${nueva * 1000:,}".replace(",", ".") in mensaje.get_body(("plain",)).get_content()
    orden = _orden(cuentas, cab, uno["id"])
    assert (orden["orden"]["estado"], orden["orden"]["medio_envio"]) == ("enviada", "correo")
    assert all(x["fecha_esperada"] for x in orden["detalle"])
    # Un segundo trabajo del mismo envío no manda otro correo.
    assert trabajador.correo(encolador.llamadas[0]) is ResultadoTrabajoCorreo.OMITIDO_YA_ENVIADO
    assert len(trabajador.mensajes()) == 1

    # Descartar una propuesta la anula con su motivo; la actividad lo cuenta junto con lo enviado.
    dos = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Dos"]
    assert (
        cuentas.cliente.post(f"/api/v1/abastin/propuestas/{dos['id']}/rechazar", json={"motivo": "No"}, headers=cab).status_code
        == 422
    )
    r = cuentas.cliente.post(
        f"/api/v1/abastin/propuestas/{dos['id']}/rechazar", json={"motivo": "Ya pedí por teléfono"}, headers=cab_c
    )
    assert r.status_code == 204
    actividad = cuentas.cliente.get("/api/v1/abastin/actividad", headers=cab).json()
    assert {k: actividad["totales"][k] for k in ("propuestas", "aprobadas", "enviadas", "descartadas", "esperando")} == {
        "propuestas": 2,
        "aprobadas": 1,
        "enviadas": 1,
        "descartadas": 1,
        "esperando": 0,
    }
    assert actividad["totales"]["gasto_clp"] == nueva * 1000
    assert {o["motivo_rechazo"] for o in actividad["ordenes"]} == {None, "Ya pedí por teléfono"}


@pytest.mark.bd
def test_aprobar_con_correo_envia_y_otra_empresa_no_ve_nada(
    cuentas: Any, encolador: EncoladorFalso, trabajador: _Trabajador
) -> None:
    _, cab = _premium(cuentas, "Comprador Tres", "comprador3@abasto.test")
    proveedores = [["PV1", "Proveedor Uno", 9, 24, 12, CORREO_PV1], ["PV2", "Proveedor Dos", 5, 0, 1, None]]
    encabezados = ["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo", "Email"]
    assert _subir(cuentas, cab, "proveedores", _xlsx(encabezados, proveedores))["aceptada"]
    _revisar(cuentas, cab)
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    assert uno["correo_pedidos"] == CORREO_PV1

    _, cab_otra = _premium(
        cuentas, "Otra Empresa", "otra.comprador3@abasto.test"
    )  # con envío en su plan: el 404 prueba el aislamiento
    assert _bandeja(cuentas, cab_otra)["propuestas"] == []
    _revisar(cuentas, cab_otra)
    assert uno["id"] not in {p["id"] for p in _bandeja(cuentas, cab_otra)["propuestas"]}
    assert cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab_otra).status_code == 404
    assert cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/enviar_correo", headers=cab_otra).status_code == 404
    assert (
        cuentas.cliente.post(
            f"/api/v1/proveedores/{uno['proveedor_id']}/correo", json={"correo_pedidos": "x@abasto.test"}, headers=cab_otra
        ).status_code
        == 404
    )
    assert encolador.llamadas == []

    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "en_cola"
    assert trabajador.correo(encolador.llamadas[0]) is ResultadoTrabajoCorreo.ENVIADO
    assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "enviada"


@pytest.mark.bd
def test_oc_atrasada_avisa_y_deja_el_correo_de_seguimiento(
    cuentas: Any, encolador: EncoladorFalso, trabajador: _Trabajador
) -> None:
    empresa, cab = _premium(cuentas, "Comprador Cuatro", "comprador4@abasto.test")
    _revisar(cuentas, cab)
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    cuentas.cliente.post(f"/api/v1/proveedores/{uno['proveedor_id']}/correo", json={"correo_pedidos": CORREO_PV1}, headers=cab)
    cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    trabajador.correo(encolador.llamadas[0])
    assert all(x["tipo"] != "atrasada" for x in _bandeja(cuentas, cab)["seguimiento"])
    r = cuentas.cliente.post(f"/api/v1/abastin/seguimiento/{uno['id']}/enviar", json={}, headers=cab)
    assert r.status_code == 409  # todavía no está atrasada

    # Una OC enviada antes de que existiera la fecha esperada (nula) no rompe la revisión.
    cuentas.ejecutar("UPDATE abasto.orden_compra_linea SET fecha_esperada = NULL WHERE orden_compra_id = %(o)s", o=uno["id"])
    _revisar(cuentas, cab)
    assert cuentas.valor("SELECT es_atrasada FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"]) is False
    # Pasa la fecha esperada (la prueba mueve la fecha en vez del reloj) y la revisión marca el atraso y avisa una vez.
    cuentas.ejecutar(
        "UPDATE abasto.orden_compra_linea SET fecha_esperada = current_date - 15 WHERE orden_compra_id = %(o)s", o=uno["id"]
    )
    _revisar(cuentas, cab)
    _revisar(cuentas, cab)
    assert cuentas.valor("SELECT es_atrasada FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"]) is True
    avisos = cuentas.filas(
        "SELECT texto FROM abasto.notificacion WHERE evento = 'oc.atrasada' AND entidad_id = %(o)s", o=uno["id"]
    )
    assert len(avisos) == 1 and "registra la recepción" in avisos[0][0]
    (pendiente,) = [x for x in _bandeja(cuentas, cab)["seguimiento"] if x["id"] == uno["id"]]
    assert pendiente["tipo"] == "atrasada" and "A1" in pendiente["pendiente"]
    assert pendiente["asunto"].startswith(f"Seguimiento de la orden de compra N° {uno['numero']}")

    # La persona lo revisa y lo envía con una nota; el trabajador lo manda al correo de pedidos.
    nota = {"nota": "Lo necesitamos antes del viernes."}
    r = cuentas.cliente.post(f"/api/v1/abastin/seguimiento/{uno['id']}/enviar", json=nota, headers=cab)
    assert r.status_code == 202, r.text
    assert encolador.llamadas[-1]["tipo"] == "oc_seguimiento"
    assert trabajador.correo(encolador.llamadas[-1]) is ResultadoTrabajoCorreo.ENVIADO
    seguimiento = trabajador.mensajes()[-1]
    assert seguimiento["To"] == CORREO_PV1
    assert "Lo necesitamos antes del viernes." in seguimiento.get_body(("plain",)).get_content()
    assert list(seguimiento.iter_attachments()) == []
    _ = empresa


@pytest.mark.bd
def test_abastin_lista_explica_y_prepara_sin_aprobar(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    _, cab = _empresa(cuentas, "Comprador Cinco", "comprador5@abasto.test")
    _revisar(cuentas, cab)
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    try:
        _falso(cuentas, "ver_propuestas")
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué propones?"}, headers=cab).json()
        assert "2 órdenes listas" in r["texto"] and r["aprobaciones"] == []

        _falso(cuentas, "explicar_linea_propuesta", {"numero_oc": uno["numero"], "busqueda": "a1"})
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Por qué ese número?"}, headers=cab).json()
        assert f'"cantidad": {uno["lineas"][0]["cantidad"]}' in r["texto"] and "pasos_del_calculo" in r["texto"]

        _falso(cuentas, "preparar_aprobacion", {"numero_oc": uno["numero"]})
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Dale"}, headers=cab).json()
        assert [a["orden_id"] for a in r["aprobaciones"]] == [uno["id"]]
        assert r["aprobaciones"][0]["monto_total_clp_sin_iva"] == uno["monto_total_clp"]
        # Preparar no aprueba: la OC sigue en borrador hasta que la persona apriete el botón.
        assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "borrador"
    finally:
        cuentas.cliente.app.state.cliente_claude = None


@pytest.mark.bd
def test_el_cliente_simulado_usa_las_herramientas(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from abasto_api.adaptadores.claude.simulado import ClienteSimulado

    _, cab = _empresa(cuentas, "Comprador Seis", "comprador6@abasto.test")
    _revisar(cuentas, cab)
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    cuentas.cliente.app.state.cliente_claude = SimpleNamespace(messages=ClienteSimulado().messages)
    try:
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "¿Qué me propones?"}, headers=cab).json()
        assert r["herramientas"] == ["ver_propuestas"] and "2 órdenes listas" in r["texto"]
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": f"Dale a la {uno['numero']}"}, headers=cab).json()
        assert r["herramientas"] == ["preparar_aprobacion"] and r["aprobaciones"][0]["numero_oc"] == uno["numero"]
        assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "borrador"
    finally:
        cuentas.cliente.app.state.cliente_claude = None
    _ = monkeypatch


@pytest.mark.bd
def test_la_revision_diaria_corre_a_su_hora_una_vez_al_dia(cuentas: Any, trabajador: _Trabajador) -> None:
    empresa, cab = _empresa(cuentas, "Comprador Siete", "comprador7@abasto.test")
    sin_hora, cab_sin = _empresa(cuentas, "Sin Revisión", "sinrevision@abasto.test")
    r = cuentas.cliente.post("/api/v1/abastin/configuracion", json={"hora": None}, headers=cab_sin)
    assert r.status_code == 200 and r.json()["hora"] is None
    r = cuentas.cliente.post("/api/v1/abastin/configuracion", json={"hora": 0}, headers=cab)
    assert r.status_code == 200 and r.json()["hora"] == 0
    assert cuentas.cliente.post("/api/v1/abastin/configuracion", json={"hora": 24}, headers=cab).status_code == 422

    resultado = trabajador.revision_diaria()
    assert resultado["fallidas"] == 0 and resultado["revisadas"] >= 1
    assert len(_bandeja(cuentas, cab)["propuestas"]) == 2
    assert _bandeja(cuentas, cab_sin)["propuestas"] == []
    creador = cuentas.valor(
        "SELECT actor_tipo FROM abasto.auditoria WHERE empresa_id = %(e)s AND accion = 'abastin.revision_hecha'", e=empresa
    )
    assert creador == "sistema"
    # Cada propuesta nueva deja el aviso «orden lista para aprobar» al dueño (sale por push si lo activó), una sola vez.
    sql = (
        "SELECT count(*), count(DISTINCT entidad_id) FROM abasto.notificacion"
        " WHERE evento = 'oc.por_aprobar' AND empresa_id = %(e)s"
    )
    assert tuple(cuentas.filas(sql, e=empresa)[0]) == (2, 2)
    _revisar(cuentas, cab)  # rehacer los mismos borradores no vuelve a avisar
    assert tuple(cuentas.filas(sql, e=empresa)[0]) == (2, 2)
    # Ya revisada hoy: la pasada siguiente no la vuelve a revisar.
    antes = cuentas.valor("SELECT abastin_revision_ultima_en FROM abasto.empresa WHERE id = %(e)s", e=empresa)
    trabajador.revision_diaria()
    assert cuentas.valor("SELECT abastin_revision_ultima_en FROM abasto.empresa WHERE id = %(e)s", e=empresa) == antes
    _ = sin_hora


@pytest.mark.bd
def test_aprobar_una_propuesta_que_cambio_responde_412(cuentas: Any, encolador: EncoladorFalso) -> None:
    """Revisión 16-12-2026: el «dale» vale por el monto que se vio, en la bandeja y en la pregunta de Inicio."""
    _empresa_id, cab = _empresa(cuentas, "Propuesta vista", "propuesta.vista@abasto.test")
    assert cuentas.cliente.post("/api/v1/abastin/revision", headers=cab).status_code == 200
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    linea = uno["lineas"][0]["id"]
    assert (
        _patch(cuentas, f"/api/v1/ordenes/{uno['id']}/lineas/{linea}", json={"cantidad": "900"}, headers=cab).status_code == 204
    )

    vieja = {**cab, "If-Match": f'"{uno["revision"]}"'}
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=vieja)
    assert (r.status_code, r.json()["error"]["codigo"]) == (412, "REVISION_DESACTUALIZADA"), r.text
    r = cuentas.cliente.post(
        f"/api/v1/abastin/preguntas/{uno['id']}/responder",
        json={"respuesta": "dale", "confirmacion": "dale", "revision": uno["revision"]},
        headers={**cab, "Idempotency-Key": str(uuid4())},
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (412, "REVISION_DESACTUALIZADA"), r.text
    assert _orden(cuentas, cab, uno["id"])["orden"]["estado"] == "borrador"
    assert encolador.llamadas == []

    vista = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]["revision"]
    r = cuentas.cliente.post(
        f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers={**cab, "If-Match": f'"{vista}"'}
    )
    assert r.status_code == 200, r.text


@pytest.mark.bd
def test_reenviar_usa_el_correo_actual_del_proveedor(cuentas: Any, encolador: EncoladorFalso) -> None:
    """Revisión 16-12-2026: si el correo del proveedor se corrige con la OC en cola, no sale a la dirección de antes."""
    _empresa_id, cab = _premium(cuentas, "Correo corregido", "correo.corregido@abasto.test")
    assert cuentas.cliente.post("/api/v1/abastin/revision", headers=cab).status_code == 200
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    ruta = f"/api/v1/proveedores/{uno['proveedor_id']}/correo"
    assert cuentas.cliente.post(ruta, json={"correo_pedidos": "viejo@proveedor.test"}, headers=cab).status_code == 200
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.json()["estado"] == "en_cola", r.text
    assert cuentas.cliente.post(ruta, json={"correo_pedidos": CORREO_PV1}, headers=cab).status_code == 200
    r = cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/enviar_correo", headers=cab)
    assert r.status_code == 200 and r.json()["estado"] == "en_cola", r.text
    assert cuentas.valor("SELECT correo_para FROM abasto.orden_compra WHERE id = %(o)s", o=uno["id"]) == CORREO_PV1


@pytest.mark.bd
@pytest.mark.parametrize("falla", [False, True])
def test_corregir_el_correo_mientras_sale_no_pierde_el_reenvio(
    cuentas: Any, encolador: EncoladorFalso, trabajador: _Trabajador, monkeypatch: pytest.MonkeyPatch, falla: bool
) -> None:
    """El correo iba saliendo a la dirección vieja cuando se corrigió y se reenvió: la OC sale también a la nueva."""
    _empresa_id, cab = _premium(cuentas, f"Correo en vuelo {falla}", f"correo.vuelo{int(falla)}@abasto.test")
    assert cuentas.cliente.post("/api/v1/abastin/revision", headers=cab).status_code == 200
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    ruta = f"/api/v1/proveedores/{uno['proveedor_id']}/correo"
    assert cuentas.cliente.post(ruta, json={"correo_pedidos": "viejo@proveedor.test"}, headers=cab).status_code == 200
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.json()["estado"] == "en_cola", r.text
    enviar = trabajador.buzon.enviar

    async def enviar_y_corregir(mensaje: Any) -> Any:
        monkeypatch.setattr(trabajador.buzon, "enviar", enviar)
        cuentas.ejecutar("UPDATE abasto.orden_compra SET correo_para = %(c)s WHERE id = %(o)s", c=CORREO_PV1, o=uno["id"])
        if falla:
            raise ErrorEnvioPermanente("prueba")
        return await enviar(mensaje)

    monkeypatch.setattr(trabajador.buzon, "enviar", enviar_y_corregir)
    if falla:
        with pytest.raises(ErrorEnvioPermanente):
            trabajador.correo(encolador.llamadas[0])
    else:
        trabajador.correo(encolador.llamadas[0])
    estado = "SELECT estado || ' ' || correo_estado FROM abasto.orden_compra WHERE id = %(o)s"
    assert cuentas.valor(estado, o=uno["id"]) == "aprobada pendiente"
    assert trabajador.correo(encolador.llamadas[0]) is ResultadoTrabajoCorreo.ENVIADO
    assert trabajador.mensajes()[-1]["To"] == CORREO_PV1
    assert cuentas.valor(estado, o=uno["id"]) == "enviada enviado"


@pytest.mark.bd
def test_si_el_proveedor_queda_sin_correo_la_orden_en_cola_no_sale(
    cuentas: Any, encolador: EncoladorFalso, trabajador: _Trabajador
) -> None:
    _empresa_id, cab = _premium(cuentas, "Correo borrado", "correo.borrado@abasto.test")
    assert cuentas.cliente.post("/api/v1/abastin/revision", headers=cab).status_code == 200
    uno = _por_proveedor(_bandeja(cuentas, cab))["Proveedor Uno"]
    ruta = f"/api/v1/proveedores/{uno['proveedor_id']}/correo"
    assert cuentas.cliente.post(ruta, json={"correo_pedidos": "viejo@proveedor.test"}, headers=cab).status_code == 200
    r = cuentas.cliente.post(f"/api/v1/abastin/propuestas/{uno['id']}/aprobar", json=DALE, headers=cab)
    assert r.json()["estado"] == "en_cola", r.text
    assert cuentas.cliente.post(ruta, json={"correo_pedidos": ""}, headers=cab).status_code == 200
    r = cuentas.cliente.post(f"/api/v1/ordenes/{uno['id']}/enviar_correo", headers=cab)
    assert r.json().get("estado") == "falta_correo", r.text
    assert trabajador.correo(encolador.llamadas[0]) is ResultadoTrabajoCorreo.OMITIDO_YA_NO_VIGENTE
    assert trabajador.mensajes() == []
