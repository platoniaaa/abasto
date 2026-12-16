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
from abasto_api.compras.servicio import hoy as hoy_de_santiago
from abasto_api.conectores import normalizar as normalizar_conectores
from abasto_api.conectores import webhook
from abasto_api.conectores.cifrado import ClaveCifrado
from abasto_api.conectores.http import ClienteGrabado, Grabada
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


def _bsale(cuentas: Any, cab: dict[str, str]) -> Any:
    creado = _ok(
        cuentas.cliente.post("/api/v1/conectores", json={"tipo": "bsale", "credenciales": {"access_token": TOKEN}}, headers=cab),
        201,
    )
    return creado["conector"]


def _mapear(cuentas: Any, cab: dict[str, str], conector: dict[str, Any], mapeo: dict[str, str]) -> Any:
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
    for cabeceras in malos:  # el mismo cuerpo firmado: cada caso falla solo por lo que dice
        r = cuentas.cliente.post(f"{ruta}/productos", content=productos, headers=cabeceras)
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
    visto = _ok(cuentas.cliente.get(f"/api/v1/conectores/{conector['id']}", headers=cab))
    for mala in ({"tipo": "stock", "carpeta": "../x"}, {"tipo": "stock", "url": "https://127.0.0.1/stock.csv"}):
        r = cuentas.cliente.patch(
            f"/api/v1/conectores/{conector['id']}",
            json={"configuracion": {"fuentes": [mala]}},
            headers={**cab, "If-Match": f'"{visto["revision"]}"'},
        )
        assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION"), r.text


@pytest.mark.bd
def test_cambiar_el_servidor_de_una_fuente_borra_la_credencial(cuentas: Any, http: ClienteGrabado) -> None:
    """Revisión 16-12-2026: la credencial guardada es del servidor anterior y no viaja a una dirección nueva."""
    cab, _empresa_id = _empresa(cuentas, "conector.destino@abasto.test", "Conector destino")
    antes = {"fuentes": [{"tipo": "stock", "url": "https://exportaciones.cliente.test/stock.csv"}]}
    conector = _ok(
        cuentas.cliente.post(
            "/api/v1/conectores",
            json={"tipo": "archivo", "configuracion": antes, "credenciales": {"autorizacion": "Bearer de-prueba"}},
            headers=cab,
        ),
        201,
    )["conector"]
    ruta = f"/api/v1/conectores/{conector['id']}"

    def guardada() -> bool:
        return bool(
            cuentas.valor("SELECT credenciales_cifradas IS NOT NULL FROM abasto.conector WHERE id = %(c)s", c=conector["id"])
        )

    def cambiar(url: str) -> None:
        revision = _ok(cuentas.cliente.get(ruta, headers=cab))["revision"]
        cuerpo = {"configuracion": {"fuentes": [{"tipo": "stock", "url": url}]}}
        _ok(cuentas.cliente.patch(ruta, json=cuerpo, headers={**cab, "If-Match": f'"{revision}"'}))

    assert guardada()
    cambiar("https://exportaciones.cliente.test/otra/stock.csv")
    assert guardada()  # mismo servidor: se conserva
    cambiar("https://otro.cliente.test/stock.csv")
    assert not guardada()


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
    ruta = f"/api/v1/conectores/{conector['id']}"
    revision = {"If-Match": f'"{conector["revision"]}"'}
    intentos = [
        cuentas.cliente.post(f"{ruta}/sincronizar", headers=cab_b),
        cuentas.cliente.post(f"{ruta}/probar", headers=cab_b),
        cuentas.cliente.post(f"{ruta}/credenciales", json={"credenciales": {"access_token": "otro"}}, headers=cab_b),
        cuentas.cliente.post(f"{ruta}/rotar_secreto", headers=cab_b),
        cuentas.cliente.patch(ruta, json={"nombre": "Ajeno"}, headers={**cab_b, **revision}),
        cuentas.cliente.delete(ruta, headers={**cab_b, **revision}),
    ]
    assert [r.status_code for r in intentos] == [404] * len(intentos), [r.text for r in intentos]
    assert _ok(cuentas.cliente.get("/api/v1/conectores", headers=cab_b))["datos"] == []
    fila = cuentas.fila("SELECT nombre, credenciales_pista FROM abasto.conector WHERE id = %(c)s", c=conector["id"])
    assert fila == ("Bsale", "…0001")  # nada de lo que intentó B cambió el conector de A


# --- Revisión del 20-11-2026: transacciones, fallas inesperadas, trabajador con archivos, ventas omitidas, plan y receptor


class _Vigilado:
    """Envuelve el cliente simulado: antes de cada pedido mira si la API o el trabajador tienen una transacción abierta, y
    puede fallar a propósito en una ruta."""

    def __init__(self, interno: ClienteGrabado, cuentas: Any, falla: dict[str, Exception] | None = None) -> None:
        self.interno = interno
        self.cuentas = cuentas
        self.falla = falla or {}
        self.abiertas: list[int] = []

    async def pedir(self, metodo: str, url: str, **opciones: Any) -> Any:
        self.abiertas.append(
            self.cuentas.valor(
                "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                "AND usename IN ('abasto_api', 'abasto_worker') AND left(state, 19) = 'idle in transaction'"
            )
        )
        for ruta, error in self.falla.items():
            if url.endswith(ruta):
                raise error
        return await self.interno.pedir(metodo, url, **opciones)


def _correr_trabajador(cuentas: Any, http: Any) -> dict[str, int]:
    clave = ClaveCifrado.desde_config(cuentas.config)

    async def correr() -> dict[str, int]:
        motores = crear_motores(cuentas.config, ClavesPlataforma.por_defecto())
        try:
            return await sincronizar_pendientes(motores.trabajador, "prueba", clave, http, _sin_espera)
        finally:
            await motores.api.dispose()
            await motores.trabajador.dispose()

    with asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
        return ejecutor.run(correr())


def _toca_ya(cuentas: Any, conector_id: str) -> None:
    cuentas.ejecutar(
        "UPDATE abasto.conector SET proxima_ejecucion_en = now() - interval '1 minute' WHERE id = %(c)s", c=conector_id
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA1")
def test_el_http_va_sin_transaccion_abierta(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "sintx@abasto.test", "Sin Transacción")
    principal = cuentas.valor("SELECT codigo FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    vigilado = _Vigilado(http, cuentas)
    cuentas.app.state.http_conectores = vigilado
    conector = _bsale(cuentas, cab)
    _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/probar", headers=cab))
    _mapear(cuentas, cab, conector, {"1": principal})
    manual = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert manual["resultado"] != "fallida", manual
    _toca_ya(cuentas, conector["id"])
    assert "fallida" not in _correr_trabajador(cuentas, vigilado)
    assert len(vigilado.abiertas) > 10 and set(vigilado.abiertas) == {0}, vigilado.abiertas


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA3", "RF-DAT-204.CA1")
@pytest.mark.parametrize(
    ("error", "mensaje"),
    [(RuntimeError("falla de Abasto"), "error interno"), (KeyError("id"), "formato que Abasto no esperaba")],
)
def test_una_falla_inesperada_queda_en_la_bitacora_y_el_turno_avanza(
    cuentas: Any, http: ClienteGrabado, error: Exception, mensaje: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    cab, empresa = _empresa(cuentas, "inesperada@abasto.test", "Falla Inesperada")
    conector = _bsale(cuentas, cab)
    _mapear(cuentas, cab, conector, {})
    _toca_ya(cuentas, conector["id"])
    vigilado = _Vigilado(http, cuentas, {"/v1/variants.json": error})
    assert _correr_trabajador(cuentas, vigilado) == {"fallida": 1}
    fila = cuentas.fila(
        "SELECT fallas_seguidas, proxima_ejecucion_en > now(), ultimo_error FROM abasto.conector WHERE id = %(c)s",
        c=conector["id"],
    )
    assert fila[0] == 1 and fila[1] and mensaje in fila[2]
    ejecucion = cuentas.fila(
        "SELECT resultado, mensaje_error FROM abasto.conector_ejecucion WHERE conector_id = %(c)s AND disparo = 'programada'",
        c=conector["id"],
    )
    assert ejecucion[0] == "fallida" and mensaje in ejecucion[1]
    assert _correr_trabajador(cuentas, vigilado) == {}  # no se le vuelve a pegar al sistema en la pasada siguiente

    # Una falla al guardar (no del HTTP) deshace lo guardado y también queda en la bitácora.
    async def rompe(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("falla al guardar")

    monkeypatch.setattr(normalizar_conectores, "cargar_registros", rompe)
    r = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert r["resultado"] == "fallida" and "error interno" in r["mensaje_error"]
    assert cuentas.valor("SELECT fallas_seguidas FROM abasto.conector WHERE id = %(c)s", c=conector["id"]) == 2
    assert cuentas.valor("SELECT count(*) FROM abasto.producto WHERE empresa_id = %(e)s", e=empresa) == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-201.CA1", "RF-DAT-022.CA5")
def test_el_trabajador_guarda_un_archivo_de_stock_con_region_comuna_y_comprometido(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "archtrab@abasto.test", "Archivo del Trabajador")
    principal = cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    http.grabadas.append(
        Grabada("GET", "/exportaciones/productos.csv", {}, 200, "Código producto;Descripción;Costo\nAT-1;Producto;10\n")
    )
    stock = next(g for g in http.grabadas if g.ruta == "/exportaciones/stock.csv")
    stock.cuerpo = f"Código producto;Sucursal;Stock;Comprometido;Región;Comuna\nAT-1;{principal};95;5;Valparaíso;Viña del Mar\n"
    fuentes = [
        {"tipo": "productos", "url": "https://exportaciones.cliente.test/exportaciones/productos.csv"},
        {"tipo": "stock", "url": "https://exportaciones.cliente.test/exportaciones/stock.csv"},
    ]
    conector = _ok(
        cuentas.cliente.post("/api/v1/conectores", json={"tipo": "archivo", "configuracion": {"fuentes": fuentes}}, headers=cab),
        201,
    )["conector"]
    _toca_ya(cuentas, conector["id"])
    assert _correr_trabajador(cuentas, http) == {"exitosa": 1}
    ubicacion = cuentas.fila("SELECT region_codigo, comuna FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    assert ubicacion == ("CL-VS", "Viña del Mar")
    assert float(cuentas.valor("SELECT cantidad FROM abasto.comprometido WHERE empresa_id = %(e)s", e=empresa)) == 5


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA1")
def test_las_ventas_omitidas_se_vuelven_a_pedir_cuando_esta_el_producto(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "omitidas@abasto.test", "Ventas Omitidas")
    principal = cuentas.valor("SELECT codigo FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    cuentas.sucursal(empresa, "norte", "Sucursal Norte")
    conector = _bsale(cuentas, cab)
    _mapear(cuentas, cab, conector, {"1": principal, "2": "norte"})
    cinta = (
        "SELECT coalesce(sum(v.cantidad), 0) FROM abasto.venta v JOIN abasto.producto p ON p.id = v.producto_id "
        "WHERE p.codigo = '7800000000013'"
    )
    hasta = "SELECT avance->>'ventas_hasta' FROM abasto.conector WHERE id = %(c)s"
    primera = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    ventas = next(t for t in primera["detalle"]["tipos"] if t["tipo"] == "ventas")
    assert ventas["omitidas"] == 1 and any("se vuelven a pedir" in a for a in ventas["avisos"]), ventas
    assert cuentas.valor(hasta, c=conector["id"]) < hoy_de_santiago().isoformat()  # no pasó la venta omitida
    assert float(cuentas.valor(cinta)) == 0
    # El sistema del cliente ya tiene el costo de la cinta: la siguiente sincronización la trae con sus ventas.
    next(g for g in http.grabadas if g.ruta == "/v1/variants/103/costs.json").cuerpo = {"averageCost": 500, "history": []}
    segunda = _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert segunda["resultado"] == "exitosa", segunda
    assert float(cuentas.valor(cinta)) == 3
    assert cuentas.valor(hasta, c=conector["id"]) == hoy_de_santiago().isoformat()


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA2")
def test_al_bajar_de_plan_el_trabajador_pausa_el_conector_sin_llamar_al_sistema(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "baja@abasto.test", "Baja de Plan")
    conector = _bsale(cuentas, cab)
    _mapear(cuentas, cab, conector, {})
    _toca_ya(cuentas, conector["id"])
    cuentas.cambiar_plan(empresa, "gratis")
    assert _correr_trabajador(cuentas, http) == {"pausada": 1}
    assert http.pedidos == []
    fila = cuentas.fila(
        "SELECT activo, proxima_ejecucion_en, ultimo_error FROM abasto.conector WHERE id = %(c)s", c=conector["id"]
    )
    assert fila[0] is False and fila[1] is None and "plan" in fila[2]
    assert _correr_trabajador(cuentas, http) == {}


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-204.CA2")
def test_la_alerta_se_vuelve_a_abrir_si_sigue_fallando_despues_de_atenderla(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "reabre@abasto.test", "Alerta Otra Vez")
    conector = _bsale(cuentas, cab)
    _mapear(cuentas, cab, conector, {})
    abiertas = "SELECT count(*) FROM abasto.alerta_plataforma WHERE empresa_id = %(e)s AND estado = 'abierta'"
    for _ in range(2):
        http.fallas["/v1/variants.json"] = [503, 503, 503]
        _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert cuentas.valor(abiertas, e=empresa) == 1
    cuentas.ejecutar(
        "UPDATE abasto.alerta_plataforma SET estado = 'atendida', atendida_en = now() WHERE empresa_id = %(e)s", e=empresa
    )
    http.fallas["/v1/variants.json"] = [503, 503, 503]
    _ok(cuentas.cliente.post(f"/api/v1/conectores/{conector['id']}/sincronizar", headers=cab))
    assert cuentas.valor(abiertas, e=empresa) == 1


def _receptor(cuentas: Any, cab: dict[str, str]) -> tuple[str, str, str]:
    creado = _ok(cuentas.cliente.post("/api/v1/conectores", json={"tipo": "webhook"}, headers=cab), 201)
    return creado["secreto_firma"], creado["conector"]["id"], creado["conector"]["receptor"]["ruta"].removesuffix("/{tipo}")


def _firmado(secreto: str, cuerpo: bytes, tipo: str = "application/json") -> dict[str, str]:
    return {"Content-Type": tipo, webhook.CABECERA_FIRMA: webhook.firmar(secreto, cuerpo)}


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-200.CA3")
def test_el_receptor_no_atiende_a_una_empresa_suspendida(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "suspendida@abasto.test", "Receptor Suspendido")
    secreto, conector_id, ruta = _receptor(cuentas, cab)
    cuerpo = json.dumps({"filas": [{"codigo_producto": "SU-1", "descripcion": "Suspendida", "costo": 10}]}).encode()
    cuentas.llevar_empresa_a(empresa, "suspendida")
    r = cuentas.cliente.post(f"{ruta}/productos", content=cuerpo, headers=_firmado(secreto, cuerpo))
    assert (r.status_code, r.json()["error"]["codigo"]) == (401, "NO_AUTENTICADO")
    assert cuentas.valor("SELECT count(*) FROM abasto.conector_ejecucion WHERE conector_id = %(c)s", c=conector_id) == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-200.CA3", "RF-DAT-204.CA1")
def test_el_receptor_deja_rastro_de_un_envio_malo_y_el_stock_vale_por_dia(cuentas: Any, http: ClienteGrabado) -> None:
    cab, empresa = _empresa(cuentas, "receptor2@abasto.test", "Receptor Bitácora")
    secreto, conector_id, ruta = _receptor(cuentas, cab)
    malo = b'{"filas": "no es una lista"}'
    for _ in range(2):  # el mismo envío malo se puede reenviar: su clave se liberó
        r = cuentas.cliente.post(f"{ruta}/productos", content=malo, headers=_firmado(secreto, malo))
        assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION")
    fallidas = cuentas.filas(
        "SELECT resultado, clave_idempotencia, mensaje_error FROM abasto.conector_ejecucion WHERE conector_id = %(c)s",
        c=conector_id,
    )
    assert len(fallidas) == 2 and all(f[0] == "fallida" and f[1] is None and "filas" in f[2] for f in fallidas)

    productos = json.dumps({"filas": [{"codigo_producto": "DI-1", "descripcion": "Diario", "costo": 10}]}).encode()
    _ok(cuentas.cliente.post(f"{ruta}/productos", content=productos, headers=_firmado(secreto, productos)))
    principal = cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE empresa_id = %(e)s", e=empresa)
    csv = f"Código producto;Sucursal;Stock\nDI-1;{principal};4\n".encode()
    r = _ok(cuentas.cliente.post(f"{ruta}/stock", content=csv, headers=_firmado(secreto, csv, "text/csv")))
    assert r["resultado"] == "exitosa" and not r["repetida"]
    clave = cuentas.valor(
        "SELECT clave_idempotencia FROM abasto.conector_ejecucion WHERE conector_id = %(c)s "
        "AND starts_with(clave_idempotencia, 'webhook:stock:')",
        c=conector_id,
    )
    assert clave.endswith(f":{hoy_de_santiago().isoformat()}")  # mañana el mismo archivo vale como la foto de mañana


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-003.CA2", "RF-DAT-201.CA1")
def test_en_premium_cada_rol_recibe_lo_que_dice_la_matriz_en_los_conectores(cuentas: Any, http: ClienteGrabado) -> None:
    """El barrido general corre con una empresa en la prueba, que no trae `conectores`; aquí la matriz se recorre en Premium."""
    from cuentas.test_barrido_rutas import _DENEGADO, _codigo, _ids_al_azar, _llamar, _rutas_con_permiso  # noqa: PLC0415

    from abasto_api.permisos import MATRIZ, Actor  # noqa: PLC0415

    admin = cuentas.persona("matriz.admin@abasto.test")
    empresa = cuentas.empresa(admin, "Matriz Premium", plan="pago")
    personas = {Actor.ADMINISTRADOR: admin}
    for actor, rol in ((Actor.COMPRADOR, "comprador"), (Actor.ENCARGADO, "encargado_sucursal")):
        personas[actor] = cuentas.persona(f"matriz.{rol}@abasto.test")
        sucursales = [cuentas.sucursal_principal(empresa)] if rol == "encargado_sucursal" else None
        cuentas.miembro(empresa, personas[actor], rol, sucursales or ())
    rutas = [r for r in _rutas_con_permiso(cuentas.app) if r.camino.startswith("/conectores")]
    assert len(rutas) >= 9
    ids, errores = _ids_al_azar(), []
    for actor, persona in personas.items():
        for ruta in rutas:
            r = _llamar(cuentas.cliente_sin_relanzar, ruta, ids, cuentas.cabeceras(persona, empresa))
            if actor in MATRIZ[ruta.accion]:
                if r.status_code in (401, 403) or r.status_code >= 500:
                    errores.append(f"{ruta.metodo} {ruta.camino}: {actor} debía pasar y recibió {r.status_code} {r.text[:160]}")
            elif r.status_code != 403 or _codigo(r) not in _DENEGADO:
                errores.append(f"{ruta.metodo} {ruta.camino}: {actor} debía recibir 403 y recibió {r.status_code} {r.text[:160]}")
    assert errores == []


@pytest.mark.bd
@pytest.mark.criterio("RF-DAT-202.CA2")
def test_el_receptor_solo_cuenta_contra_la_ip_los_envios_sin_firma(
    cuentas: Any, http: ClienteGrabado, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revisión de la unión: el tope sale de `tasa_webhooks_por_minuto` y de la IP real (`ip_del_cliente`); la basura sin
    firma llega al 429, pero los envíos firmados de las empresas que comparten esa IP siguen pasando."""
    from abasto_api.autenticacion.tasa import LimitadorTasa  # noqa: PLC0415
    from abasto_api.claves import ClavesSolicitud  # noqa: PLC0415

    base = ClavesSolicitud.por_defecto()
    claves = base.model_copy(update={"tasas": {**base.tasas, "tasa_webhooks_por_minuto": 3}})

    async def vigentes(_motor: object) -> ClavesSolicitud:
        return claves

    monkeypatch.setattr(cuentas.app.state.claves_solicitud, "vigentes", vigentes)
    monkeypatch.setattr(cuentas.app.state, "limitador", LimitadorTasa())
    cab, _ = _empresa(cuentas, "webhook.tasa@abasto.test", "Receptor Tasa")
    creado = _ok(cuentas.cliente.post("/api/v1/conectores", json={"tipo": "webhook"}, headers=cab), 201)
    ruta = creado["conector"]["receptor"]["ruta"].removesuffix("/{tipo}")
    cuerpo = json.dumps({"filas": [{"codigo_producto": "WH-T", "descripcion": "Producto", "costo": "990"}]}).encode()
    firmado = {"Content-Type": "application/json", webhook.CABECERA_FIRMA: webhook.firmar(creado["secreto_firma"], cuerpo)}
    for _ in range(5):  # los firmados no gastan el tope de la IP
        assert cuentas.cliente.post(f"{ruta}/productos", content=cuerpo, headers=firmado).status_code == 200
    basura = [
        cuentas.cliente.post(f"{ruta}/productos", content=cuerpo, headers={"Content-Type": "application/json"}).status_code
        for _ in range(4)
    ]
    assert basura == [401, 401, 401, 429]
    assert cuentas.cliente.post(f"{ruta}/productos", content=cuerpo, headers=firmado).status_code == 200
