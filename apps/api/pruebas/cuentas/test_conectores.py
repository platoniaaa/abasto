"""Conectores por HTTP sobre la base real: plan, credenciales cifradas, prueba, mapeo, sincronización, idempotencia, receptor
firmado, fallas seguidas con alerta, trabajador y aislamiento.

El cliente HTTP es el simulado con las respuestas sintéticas de `conectores/simulaciones/`; ningún dato es de un cliente.
"""

import asyncio
import json
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import crear_motores
from abasto_api.claves import ClavesPlataforma
from abasto_api.conectores import webhook
from abasto_api.conectores.cifrado import ClaveCifrado
from abasto_api.conectores.http import ClienteGrabado
from abasto_api.trabajos.conectores import sincronizar_pendientes

TOKEN = "token-sintetico-bsale-0001"


async def _sin_espera(_segundos: float) -> None:
    return None


@pytest.fixture
def http(cuentas: Any) -> ClienteGrabado:
    cliente = ClienteGrabado.desde_archivos("bsale.json", "defontana.json", "archivo.json")
    cuentas.app.state.http_conectores = cliente
    cuentas.app.state.dormir_conectores = _sin_espera
    return cliente


def _empresa(cuentas: Any, correo: str, nombre: str, plan: str = "pago") -> tuple[dict[str, str], UUID]:
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, nombre, plan=plan)
    return cuentas.cabeceras(persona, empresa), empresa


def _ok(r: Any, estado: int = 200) -> Any:
    assert r.status_code == estado, r.text
    return r.json() if r.content else None


def _bsale(cuentas: Any, cab: dict[str, str]) -> dict[str, Any]:
    creado = _ok(
        cuentas.cliente.post("/api/v1/conectores", json={"tipo": "bsale", "credenciales": {"access_token": TOKEN}}, headers=cab),
        201,
    )
    return creado["conector"]


def _mapear(cuentas: Any, cab: dict[str, str], conector: dict[str, Any], mapeo: dict[str, str]) -> dict[str, Any]:
    actual = _ok(cuentas.cliente.get(f"/api/v1/conectores/{conector['id']}", headers=cab))
    return _ok(
        cuentas.cliente.patch(
            f"/api/v1/conectores/{conector['id']}",
            json={"mapeo_sucursales": mapeo, "activo": True},
            headers={**cab, "If-Match": f'"{actual["revision"]}"'},
        )
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA1", "RF-DAT-202.CA2", "RF-DAT-204.CA1")
def test_bsale_de_punta_a_punta(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "bsale@abasto.test", "Ferretería Conectada")
    principal = cuentas.valor("SELECT codigo FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    cuentas.sucursal(empresa, "norte", "Sucursal Norte")

    catalogo = _ok(cuentas.cliente.get("/api/v1/conectores/catalogo", headers=cab))
    assert {f["tipo"] for f in catalogo} == {"bsale", "defontana", "archivo", "webhook"}
    conector = _bsale(cuentas, cab)
    assert TOKEN not in json.dumps(conector) and conector["credenciales_pista"] == "…0001"
    cifradas = bytes(cuentas.valor("SELECT credenciales_cifradas FROM abasto.conector WHERE id = %(c)s", c=conector["id"]))
    assert TOKEN.encode() not in cifradas
    assert TOKEN not in json.dumps(cuentas.filas("SELECT detalle::text FROM abasto.auditoria"))

    prueba = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/probar", headers=cab))
    assert prueba["ok"] and prueba["mensaje"] == "Conectado a Bsale: 2 sucursales."
    assert [s["id"] for s in prueba["sucursales_externas"]] == ["1", "2"]
    assert prueba["mapeo_propuesto"]["2"] == "norte"
    _mapear(cuentas, cab, conector, {"1": principal, "2": "norte"})

    ejecucion = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert ejecucion["resultado"] == "parcial", ejecucion  # la cinta no trae costo en Bsale: se omite y se avisa
    tipos = {t["tipo"]: t for t in ejecucion["detalle"]["tipos"]}
    assert tipos["productos"]["guardadas"] == 2 and tipos["productos"]["omitidas"] == 1
    assert any("sin costo" in a for a in tipos["productos"]["avisos"])
    costo = cuentas.valor(
        "SELECT costo_unitario_clp FROM abasto.producto WHERE codigo = 'TOR-001' AND empresa_id = %(e)s", e=empresa
    )
    assert float(costo) == 85.5
    stock = cuentas.valor(
        "SELECT f.stock_fisico FROM abasto.foto_stock f JOIN abasto.producto p ON p.id = f.producto_id "
        "JOIN abasto.sucursal s ON s.id = f.sucursal_id WHERE p.codigo = 'TOR-001' AND s.codigo = 'norte'"
    )
    assert float(stock) == 40
    ventas = (
        "SELECT sum(v.cantidad) FROM abasto.venta v JOIN abasto.producto p ON p.id = v.producto_id WHERE p.codigo = 'TOR-001'"
    )
    assert float(cuentas.valor(ventas)) == 10  # 12 vendidos menos 2 de la nota de crédito

    # Repetir no duplica: las ventas del rango se reemplazan.
    _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert float(cuentas.valor(ventas)) == 10
    visto = _ok(cuentas.cliente.get(f"/api/v1/conectores/{conector['id']}", headers=cab))
    assert [e["disparo"] for e in visto["ejecuciones"]] == ["manual", "manual", "prueba"]
    assert visto["ultima_exitosa_en"] and visto["fallas_seguidas"] == 0 and visto["proxima_ejecucion_en"]
    assert visto["avance"]["ventas_hasta"]
    assert all(TOKEN not in json.dumps(e) for e in visto["ejecuciones"])

    # El fundador ve el estado técnico, sin credenciales.
    fundador = cuentas.persona("fundador@abasto.test", super_admin=True)
    panel = _ok(cuentas.cliente.get(f"/api/v1/plataforma/empresas/{empresa}/conectores", headers=cuentas.cabeceras(fundador)))
    assert panel["datos"][0]["tipo"] == "bsale" and panel["datos"][0]["sucursales_mapeadas"] == 2
    assert "credenciales_pista" not in panel["datos"][0]


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA2")
def test_solo_con_la_funcion_del_plan_y_solo_el_administrador_edita(cuentas: Any, http: ClienteGrabado) -> None:
    cab, _ = _empresa(cuentas, "gratis@abasto.test", "Sin Conectores", plan="gratis")
    r = cuentas.cliente.get("/api/v1/conectores", headers=cab)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "FUNCION_NO_HABILITADA")
    cab, empresa = _empresa(cuentas, "premium@abasto.test", "Premium Uno")
    comprador = cuentas.persona("comprador@abasto.test")
    cuentas.miembro(empresa, comprador, "comprador")
    cab_c = cuentas.cabeceras(comprador, empresa)
    r = cuentas.cliente.post("/api/v1/conectores", json={"tipo": "bsale", "credenciales": {"access_token": TOKEN}}, headers=cab_c)
    assert r.status_code == 403
    _bsale(cuentas, cab)
    r = cuentas.cliente.post("/api/v1/conectores", json={"tipo": "bsale", "credenciales": {"access_token": TOKEN}}, headers=cab)
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "CONFLICTO_UNICIDAD")
    r = cuentas.cliente.post("/api/v1/conectores", json={"tipo": "defontana", "credenciales": {"cliente": "C"}}, headers=cab)
    assert r.status_code == 422 and "Falta" in r.json()["error"]["mensaje"]


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA3", "RF-DAT-204.CA2")
def test_fallas_seguidas_abren_la_alerta_y_se_reintenta_antes(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "falla@abasto.test", "Con Fallas")
    conector = _bsale(cuentas, cab)
    _mapear(cuentas, cab, conector, {})
    for vez in (1, 2):
        http.fallas["/v1/variants.json"] = [503, 503, 503]
        ejecucion = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
        assert ejecucion["resultado"] == "fallida" and "503" in ejecucion["mensaje_error"]
        fila = cuentas.fila(
            "SELECT fallas_seguidas, ultimo_error, proxima_ejecucion_en - now() < interval '31 minutes' "
            "FROM abasto.conector WHERE id = %(c)s",
            c=conector["id"],
        )
        assert fila[0] == vez and fila[1] and fila[2]
    alerta = cuentas.fila("SELECT tipo, detalle FROM abasto.alerta_plataforma WHERE empresa_id = %(e)s", e=empresa)
    assert alerta[0] == "conector_fallando" and alerta[1]["fallas_seguidas"] == 2
    assert TOKEN not in json.dumps(alerta[1])
    ejecucion = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert ejecucion["resultado"] in ("exitosa", "parcial")
    assert cuentas.valor("SELECT fallas_seguidas FROM abasto.conector WHERE id = %(c)s", c=conector["id"]) == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-200.CA3")
def test_receptor_firmado_idempotente_y_sin_firma_401(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "webhook@abasto.test", "Con Receptor")
    creado = _ok(cuentas.cliente.post("/api/v1/conectores", json={"tipo": "webhook"}, headers=cab), 201)
    secreto, conector = creado["secreto_firma"], creado["conector"]
    assert secreto.startswith("whsec_") and secreto not in json.dumps(conector)
    assert secreto not in json.dumps(_ok(cuentas.cliente.get(f"/api/v1/conectores/{conector['id']}", headers=cab)))
    ruta = conector["receptor"]["ruta"].removesuffix("/{tipo}")
    assert str(empresa) not in ruta
    productos = json.dumps(
        {"filas": [{"codigo_producto": "WH-1", "descripcion": "Producto por receptor", "costo": "1.990"}]}
    ).encode()
    firmado = {"Content-Type": "application/json", webhook.CABECERA_FIRMA: webhook.firmar(secreto, productos)}
    r = _ok(cuentas.cliente.post(f"{ruta}/productos", content=productos, headers=firmado))
    assert r["resultado"] == "exitosa" and not r["repetida"]
    assert cuentas.valor("SELECT costo_unitario_clp FROM abasto.producto WHERE codigo = 'WH-1'") == 1990
    assert _ok(cuentas.cliente.post(f"{ruta}/productos", content=productos, headers=firmado))["repetida"]

    csv = "Código producto;Stock\nWH-1;7\n".encode()
    r = _ok(
        cuentas.cliente.post(
            f"{ruta}/stock", content=csv,
            headers={"Content-Type": "text/csv", webhook.CABECERA_FIRMA: webhook.firmar(secreto, csv)},
        )
    )  # fmt: skip
    assert r["resultado"] == "exitosa", r

    antes = cuentas.valor("SELECT count(*) FROM abasto.conector_ejecucion WHERE conector_id = %(c)s", c=conector["id"])
    malos = [
        {"Content-Type": "application/json"},
        {"Content-Type": "application/json", webhook.CABECERA_FIRMA: webhook.firmar("whsec_otro", productos)},
        {"Content-Type": "application/json", webhook.CABECERA_FIRMA: webhook.firmar(secreto, productos, 1_000_000_000)},
    ]
    for cabeceras in malos:
        r = cuentas.cliente.post(f"{ruta}/productos", content=productos + b" ", headers=cabeceras)
        assert (r.status_code, r.json()["error"]["codigo"]) == (401, "NO_AUTENTICADO")
    otra = cuentas.empresa(cuentas.persona("otra@abasto.test"), "Otra", plan="pago")
    r = cuentas.cliente.post(
        f"/api/v1/integraciones/entrada/{webhook.receptor(otra, UUID(conector['id']))}/productos",
        content=productos,
        headers=firmado,
    )
    assert r.status_code == 401  # el conector de A no existe en el contexto de B
    assert cuentas.valor("SELECT count(*) FROM abasto.conector_ejecucion WHERE conector_id = %(c)s", c=conector["id"]) == antes


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-201.CA1", "RF-DAT-201.CA2")
def test_archivo_por_url_con_mapeo_recordado_una_sola_vez(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "archivo@abasto.test", "Con Archivo")
    principal = cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    http.grabadas[-1].cuerpo = f"Código producto;Sucursal;Stock\nAR-1;{principal};95\n"
    productos = json.dumps({"filas": [{"codigo_producto": "AR-1", "descripcion": "Archivo", "costo": 10}]}).encode()
    receptor = _ok(cuentas.cliente.post("/api/v1/conectores", json={"tipo": "webhook"}, headers=cab), 201)
    firma = webhook.firmar(receptor["secreto_firma"], productos)
    ruta = receptor["conector"]["receptor"]["ruta"].replace("{tipo}", "productos")
    _ok(
        cuentas.cliente.post(ruta, content=productos, headers={"Content-Type": "application/json", webhook.CABECERA_FIRMA: firma})
    )
    fuentes = [{"tipo": "stock", "url": "https://exportaciones.cliente.test/exportaciones/stock.csv"}]
    conector = _ok(
        cuentas.cliente.post("/api/v1/conectores", json={"tipo": "archivo", "configuracion": {"fuentes": fuentes}}, headers=cab),
        201,
    )["conector"]
    primera = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert primera["resultado"] == "exitosa", primera
    segunda = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert segunda["detalle"]["tipos"] == []  # el mismo archivo no se toma dos veces
    r = cuentas.cliente.post(
        "/api/v1/conectores",
        json={"tipo": "archivo", "configuracion": {"fuentes": [{"tipo": "stock", "carpeta": "../x"}]}},
        headers=cab,
    )
    assert r.status_code in (409, 422)


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA1")
def test_el_trabajador_sincroniza_lo_que_toca_una_vez_por_turno(cuentas: Any, http: ClienteGrabado, tmp_path: Path) -> None:
    cab, empresa = _empresa(cuentas, "trabajador@abasto.test", "Con Trabajador")
    conector = _bsale(cuentas, cab)
    principal = cuentas.valor("SELECT codigo FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    _mapear(cuentas, cab, conector, {"1": principal})
    cuentas.ejecutar(
        "UPDATE abasto.conector SET proxima_ejecucion_en = now() - interval '1 minute' WHERE id = %(c)s", c=conector["id"]
    )
    clave = ClaveCifrado.desde_config(cuentas.config)

    async def correr() -> dict[str, int]:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            return await sincronizar_pendientes(motores.trabajador, "prueba", clave, http, _sin_espera)
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        resultado = ejecutor.run(correr())
        assert sum(resultado.values()) == 1 and "error" not in resultado, resultado
        assert ejecutor.run(correr()) == {}  # el turno siguiente es en una hora
    fila = cuentas.fila(
        "SELECT disparo, clave_idempotencia, creado_por FROM abasto.conector_ejecucion WHERE conector_id = %(c)s",
        c=conector["id"],
    )
    assert fila[0] == "programada" and fila[1].startswith("programada:") and fila[2] is None


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA2")
def test_otra_empresa_no_ve_ni_toca_el_conector(cuentas: Any, http: ClienteGrabado) -> None:
    cab_a, _ = _empresa(cuentas, "a@abasto.test", "Empresa A")
    cab_b, _ = _empresa(cuentas, "b@abasto.test", "Empresa B")
    conector = _bsale(cuentas, cab_a)
    assert cuentas.cliente.get(f"/api/v1/conectores/{conector['id']}", headers=cab_b).status_code == 404
    assert cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab_b).status_code == 404
    assert _ok(cuentas.cliente.get("/api/v1/conectores", headers=cab_b))["datos"] == []
