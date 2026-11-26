"""Traslados entre sucursales de punta a punta por HTTP sobre la base real (decisión del fundador del 18-11-2026).

A la sucursal Norte le sobra y a la principal le falta: el cálculo sugiere el traslado antes de comprar y lo descuenta de la
compra. El Administrador aprueba; la Encargada de Norte prepara y despacha con el documento en PDF; la de la principal recibe
en dos partes. Comprueba permisos por rol y por sucursal, el aislamiento entre empresas, el tránsito en el cálculo siguiente,
la auditoría y los dos indicadores, con números a mano.
"""

import io
import math
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from cuentas.caso_a1 import AYER, caso_a1
from openpyxl import Workbook


def _hoy() -> date:
    """La fecha de Chile, como la de la API: la UTC del runner ya es mañana entre las 21:00 y las 24:00."""
    return datetime.now(ZoneInfo("America/Santiago")).date()


def _xlsx(encabezados: list[str], filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _subir(cuentas: Any, cab: dict[str, str], tipo: str, contenido: bytes) -> None:
    r = cuentas.cliente.post(f"/api/v1/cargas/{tipo}", content=contenido, headers=cab)
    assert r.status_code == 200 and r.json()["aceptada"], r.text


def _datos(cuentas: Any, cab: dict[str, str], stock_norte: float) -> None:
    """PV1 (plazo 9, MOQ 24, múltiplo 12), A1 a $1.000 y 10 días alternando 3 y 5 en la principal y en Norte.

    Es el caso de test_flujo_compra.py en las dos, con la fecha fija de caso_a1.py: DD 5 y S = 60. La principal queda 39 bajo
    su S; Norte tiene `stock_norte`.
    """
    _subir(
        cuentas,
        cab,
        "proveedores",
        _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], [["PV1", "Proveedor Uno", 9, 24, 12]]),
    )
    _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], [["A1", "Producto A", 1000, "PV1"]]))
    ventas = [[local, AYER - timedelta(days=i), 3 if i % 2 == 0 else 5] for i in range(10) for local in ("", "N1")]
    _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], [["A1", *v] for v in ventas]))
    # La principal queda 39 bajo su S en días hábiles (caso_a1): el traslado de 39 la completa y no compra.
    stock = [["A1", "", round(caso_a1(cuentas).nivel - 39, 4), AYER], ["A1", "N1", stock_norte, AYER]]
    _subir(cuentas, cab, "stock", _xlsx(["Producto", "Local", "Existencia", "Fecha"], stock))


def _calcular(cuentas: Any, cab: dict[str, str]) -> None:
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text


def _rev(cuentas: Any, traslado_id: str) -> dict[str, str]:
    revision = cuentas.valor("SELECT revision FROM abasto.traslado WHERE id = %(i)s", i=traslado_id)
    return {"If-Match": f'"{revision}"'}


def _post(cuentas: Any, cab: dict[str, str], traslado_id: str, accion: str, cuerpo: Any = None) -> Any:
    return cuentas.cliente.post(
        f"/api/v1/traslados/{traslado_id}/{accion}", json=cuerpo, headers={**cab, **_rev(cuentas, traslado_id)}
    )


def _codigo(r: Any) -> tuple[int, str | None]:
    return r.status_code, r.json().get("error", {}).get("codigo") if r.content else None


@pytest.fixture
def red(cuentas: Any) -> dict[str, Any]:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno", plan="prueba")  # la prueba, con todo
    principal = cuentas.sucursal_principal(a)
    norte = cuentas.sucursal(a, "N1", "Sucursal Norte")
    sur = cuentas.sucursal(a, "S3", "Sucursal Sur")
    personas = {
        "carla": ("comprador", ()),
        "elsa": ("encargado_sucursal", (norte,)),
        "dora": ("encargado_sucursal", (principal,)),
        "fabi": ("encargado_sucursal", (sur,)),
    }
    gente = {"ana": ana}
    for nombre, (rol, sucursales) in personas.items():
        gente[nombre] = cuentas.persona(f"{nombre}@abasto.test", f"{nombre.title()} Prueba")
        cuentas.miembro(a, gente[nombre], rol, sucursales)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    b = cuentas.empresa(beto, "Distribuidora Dos", plan="prueba")  # la prueba, con todo

    def cab(quien: str) -> dict[str, str]:
        if quien == "beto":
            return cuentas.cabeceras(beto, b)  # type: ignore[no-any-return]
        return cuentas.cabeceras(gente[quien], a)  # type: ignore[no-any-return]

    return {"a": a, "principal": principal, "norte": norte, "cab": cab}


@pytest.mark.bd
@pytest.mark.criterio("RF-MOT-115.CA2", "RF-MOT-115.CA4", "RF-TRA-001", "RF-TRA-002.CA1")
def test_la_sucursal_que_le_sobra_traslada_antes_de_comprar_con_numeros_a_mano(cuentas: Any, red: dict[str, Any]) -> None:
    cab = red["cab"]
    # Norte: IP 120 y S de caso_a1: le sobra 120 − S. Principal: le faltan 39 → traslado = piso(mín(120 − S; 39)) = 39 y
    # no compra. Norte queda con 120 − 39 ≥ S: no baja de su nivel ni compra.
    _datos(cuentas, cab("ana"), stock_norte=120)
    _calcular(cuentas, cab("ana"))
    sugerencias = {s["sucursal"]: s for s in cuentas.cliente.get("/api/v1/sugerencias", headers=cab("ana")).json()["sugerencias"]}
    assert sugerencias["Sucursal Norte"]["sugerido"] == 0
    principal = next(s for nombre, s in sugerencias.items() if nombre != "Sucursal Norte")
    # 03 en días hábiles: S de cada sucursal es el de caso_a1; traslado = piso(mín(120 − S; S − 30)).
    esperado = caso_a1(cuentas, round(caso_a1(cuentas).nivel - 39, 4))
    traslado = math.floor(min(120 - esperado.nivel, esperado.falta) + 1e-9)
    resto = esperado.falta - traslado
    assert principal["sugerido"] == (0 if resto <= 1e-9 else 12 * math.ceil(max(resto, 24) / 12 - 1e-9))
    assert any(f"trae {traslado} u desde Sucursal Norte" in paso for paso in principal["explicacion"])
    sugeridos = cuentas.cliente.get("/api/v1/traslados_sugeridos", headers=cab("ana")).json()
    assert [(t["origen"], t["tipo"], t["cantidad"], t["valor_clp"], t["en_traslado"]) for t in sugeridos["datos"]] == [
        ("Sucursal Norte", "entre_sucursales", traslado, traslado * 1000, None)
    ]


@pytest.mark.bd
@pytest.mark.criterio("RF-TRA-002.CA1", "RF-TRA-003", "RF-TRA-004", "RF-TRA-007.CA3", "RF-API-013.CA4")
def test_traslado_de_punta_a_punta_con_permisos_por_rol_y_sucursal(cuentas: Any, red: dict[str, Any]) -> None:
    cab = red["cab"]
    _datos(cuentas, cab("ana"), stock_norte=120)
    _calcular(cuentas, cab("ana"))

    # Antes de que salga algo, los indicadores dicen que faltan datos y por qué.
    indicadores = cuentas.cliente.get("/api/v1/traslados/indicadores", headers=cab("dora")).json()["datos"]
    assert [(i["clave"], i["estado"], i["valor"]) for i in indicadores] == [
        ("venta_perdida_evitada", "faltan_datos", None),
        ("plata_liberada", "faltan_datos", None),
    ]
    assert all("Todavía no sale ningún traslado" in i["motivo"] for i in indicadores)

    # Arma el Comprador; la Encargada no puede.
    assert _codigo(cuentas.cliente.post("/api/v1/traslados/desde_sugeridos", headers=cab("elsa"))) == (403, "SIN_PERMISO")
    r = cuentas.cliente.post("/api/v1/traslados/desde_sugeridos", headers=cab("carla"))
    assert r.status_code == 201, r.text
    (traslado,) = r.json()["traslados"]
    sugeridos = cuentas.cliente.get("/api/v1/traslados_sugeridos", headers=cab("ana")).json()["datos"]
    assert [t["en_traslado"] for t in sugeridos] == [1]
    assert cuentas.cliente.post("/api/v1/traslados/desde_sugeridos", headers=cab("carla")).status_code == 422

    # Nada se mueve sin aprobación, y solo aprueba el Administrador.
    assert _codigo(_post(cuentas, cab("elsa"), traslado, "preparar")) == (409, "TRANSICION_NO_PERMITIDA")
    assert _codigo(_post(cuentas, cab("elsa"), traslado, "enviar", {"lineas": []})) == (409, "TRANSICION_NO_PERMITIDA")
    assert _codigo(_post(cuentas, cab("carla"), traslado, "aprobar")) == (403, "SIN_PERMISO")
    assert _codigo(_post(cuentas, cab("elsa"), traslado, "aprobar")) == (403, "SIN_PERMISO")
    assert _post(cuentas, cab("ana"), traslado, "aprobar").status_code == 204
    # Aprobado, el Comprador ya no lo anula.
    assert _codigo(_post(cuentas, cab("carla"), traslado, "anular", {"motivo": "Ya no"})) == (403, "SIN_PERMISO")

    # Prepara y despacha el origen (Norte): ni el destino ni otra sucursal.
    assert _codigo(_post(cuentas, cab("dora"), traslado, "preparar")) == (403, "SUCURSAL_NO_PERMITIDA")
    assert _codigo(_post(cuentas, cab("carla"), traslado, "preparar")) == (403, "SIN_PERMISO")
    assert _codigo(_post(cuentas, cab("fabi"), traslado, "preparar")) == (404, "NO_ENCONTRADO")
    assert _post(cuentas, cab("elsa"), traslado, "preparar").status_code == 204
    pdf = cuentas.cliente.get(f"/api/v1/traslados/{traslado}/pdf", headers=cab("elsa"))
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-1.4") and b"Traslado interno N\xb0 1" in pdf.content
    assert b"Sucursal Norte" in pdf.content and b"No es un documento tributario" in pdf.content

    # Aprobado y en preparación ya cuenta: la principal tiene S − 39 + 39 = S: no compra; a Norte le sobra y nadie lo necesita.
    _calcular(cuentas, cab("ana"))
    sugerencias = cuentas.cliente.get("/api/v1/sugerencias", headers=cab("ana")).json()["sugerencias"]
    assert {s["sucursal"]: (s["transito"], s["sugerido"]) for s in sugerencias} == {
        "Sucursal Norte": (0, 0),
        "Sucursal principal": (
            math.floor(min(120 - caso_a1(cuentas).nivel, caso_a1(cuentas, round(caso_a1(cuentas).nivel - 39, 4)).falta) + 1e-9),
            0,
        ),
    }
    assert cuentas.cliente.get("/api/v1/traslados_sugeridos", headers=cab("ana")).json()["datos"] == []

    traslado_a1 = math.floor(
        min(120 - caso_a1(cuentas).nivel, caso_a1(cuentas, round(caso_a1(cuentas).nivel - 39, 4)).falta) + 1e-9
    )
    detalle = cuentas.cliente.get(f"/api/v1/traslados/{traslado}", headers=cab("elsa")).json()
    (linea,) = detalle["lineas"]
    assert (linea["cantidad_sugerida"], linea["cantidad_enviada"]) == (traslado_a1, traslado_a1)
    demasiado = {"lineas": [{"traslado_linea_id": linea["id"], "cantidad": "40"}]}
    assert _codigo(_post(cuentas, cab("elsa"), traslado, "enviar", demasiado)) == (422, "VALIDACION")
    envio = {"fecha_envio": str(_hoy()), "lineas": [{"traslado_linea_id": linea["id"], "cantidad": "35"}]}
    r = _post(cuentas, cab("elsa"), traslado, "enviar", envio)
    assert (r.status_code, r.json()["estado"]) == (200, "enviado"), r.text

    # Recibe el destino (la principal), en dos partes.
    parte = {"lineas": [{"traslado_linea_id": linea["id"], "cantidad": "30"}]}
    assert _codigo(_post(cuentas, cab("elsa"), traslado, "recibir", parte)) == (403, "SUCURSAL_NO_PERMITIDA")
    assert _codigo(_post(cuentas, cab("carla"), traslado, "recibir", parte)) == (403, "SIN_PERMISO")
    r = _post(cuentas, cab("dora"), traslado, "recibir", parte)
    assert (r.status_code, r.json()["estado"]) == (200, "recibido_parcial"), r.text
    resto: dict[str, Any] = {"lineas": [{"traslado_linea_id": linea["id"], "cantidad": "6"}]}
    assert _codigo(_post(cuentas, cab("dora"), traslado, "recibir", resto)) == (422, "VALIDACION")  # 30 + 6 > 35
    terminado = {"lineas": [{"traslado_linea_id": linea["id"], "cantidad": "3"}], "terminar": True}
    r = _post(cuentas, cab("dora"), traslado, "recibir", terminado)
    assert (r.status_code, r.json()["estado"]) == (200, "recibido"), r.text
    assert _codigo(_post(cuentas, cab("ana"), traslado, "anular", {"motivo": "Tarde"})) == (409, "TRANSICION_NO_PERMITIDA")
    final = cuentas.cliente.get(f"/api/v1/traslados/{traslado}", headers=cab("dora")).json()
    assert (final["traslado"]["estado"], final["traslado"]["tiene_diferencia"]) == ("recibido", True)
    assert [(x["cantidad"]) for x in final["recepciones"]] == [30, 3]
    assert final["traslado"]["aprobado_por"] == "Ana Prueba" and final["traslado"]["enviado_por"] == "Elsa Prueba"

    # Auditoría de cada paso.
    acciones = cuentas.filas(
        "SELECT accion FROM abasto.auditoria WHERE entidad = 'traslado' AND entidad_id = %(t)s ORDER BY instante", t=traslado
    )
    assert [a for (a,) in acciones] == [
        "traslado.creado",
        "traslado.aprobado",
        "traslado.preparado",
        "traslado.enviado",
        "traslado.recibido",
        "traslado.recibido",
    ]

    # Indicadores con números a mano: llegaron 33 u a $1.000 → $33.000 liberados. Venta perdida, con los números del primer
    # cálculo (03, días hábiles): DD × L − IP, con IP = DD × (5 + L) − 39, da 39 − 5 × DD u que la principal no habría
    # vendido esperando la compra; mín(33; eso), a $1.000 cada una.
    perdida = min(33, max(0.0, 39 - 5 * caso_a1(cuentas).dd))
    respuesta = cuentas.cliente.get("/api/v1/traslados/indicadores", headers=cab("ana")).json()
    indicadores = {i["clave"]: i for i in respuesta["datos"]}
    assert (indicadores["plata_liberada"]["estado"], indicadores["plata_liberada"]["valor"]) == ("calculado", 33000)
    venta = indicadores["venta_perdida_evitada"]
    assert (venta["estado"], venta["valor"], venta["unidad"], venta["detalle"]["a_costo_clp"]) == pytest.approx(
        ("calculado", perdida, "u", perdida * 1000), abs=0.01
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-TRA-007.CA5", "RF-PRU-002.CA3", "RF-PLAT-040.CA2")
def test_otra_empresa_y_la_encargada_de_otra_sucursal_no_ven_ni_tocan_el_traslado(cuentas: Any, red: dict[str, Any]) -> None:
    cab = red["cab"]
    _datos(cuentas, cab("ana"), stock_norte=120)
    _calcular(cuentas, cab("ana"))
    (traslado,) = cuentas.cliente.post("/api/v1/traslados/desde_sugeridos", headers=cab("ana")).json()["traslados"]
    assert _post(cuentas, cab("ana"), traslado, "aprobar").status_code == 204
    for quien in ("beto", "fabi"):
        assert cuentas.cliente.get("/api/v1/traslados", headers=cab(quien)).json()["datos"] == []
        assert cuentas.cliente.get("/api/v1/traslados_sugeridos", headers=cab(quien)).json()["datos"] == []
        for camino in ("", "/pdf"):
            r = cuentas.cliente.get(f"/api/v1/traslados/{traslado}{camino}", headers=cab(quien))
            assert r.status_code == 404, (quien, camino, r.text)
    # Beto es Administrador de su empresa: la matriz lo deja pasar, pero el traslado de A no existe para él.
    for accion in ("aprobar", "preparar", "enviar", "recibir"):
        assert _codigo(_post(cuentas, cab("beto"), traslado, accion)) == (404, "NO_ENCONTRADO")
    for accion in ("preparar", "enviar", "recibir"):
        assert _codigo(_post(cuentas, cab("fabi"), traslado, accion)) == (404, "NO_ENCONTRADO")
    # Las dos encargadas de las sucursales del traslado lo ven.
    for quien in ("elsa", "dora"):
        lista = cuentas.cliente.get("/api/v1/traslados", headers=cab(quien)).json()["datos"]
        assert [t["numero"] for t in lista] == [1]
    assert cuentas.valor("SELECT estado FROM abasto.traslado WHERE id = %(t)s", t=traslado) == "aprobado"


@pytest.mark.bd
@pytest.mark.criterio("RF-TRA-005", "RF-TRA-008.CA1")
def test_anular_y_sin_red_no_hay_traslados(cuentas: Any, red: dict[str, Any]) -> None:
    cab = red["cab"]
    _datos(cuentas, cab("ana"), stock_norte=120)
    _calcular(cuentas, cab("ana"))
    (traslado,) = cuentas.cliente.post("/api/v1/traslados/desde_sugeridos", headers=cab("carla")).json()["traslados"]
    assert _post(cuentas, cab("carla"), traslado, "anular", {"motivo": "Lo compro directo"}).status_code == 204
    fila = cuentas.fila("SELECT estado, motivo_anulacion FROM abasto.traslado WHERE id = %(t)s", t=traslado)
    assert fila == ("anulado", "Lo compro directo")
    # Anulado, la sugerencia vuelve a poder armarse.
    assert cuentas.cliente.post("/api/v1/traslados/desde_sugeridos", headers=cab("carla")).status_code == 201

    cuentas.cambiar_plan(red["a"], "gratis")
    for camino in ("/api/v1/traslados", "/api/v1/traslados/indicadores", f"/api/v1/traslados/{traslado}"):
        assert _codigo(cuentas.cliente.get(camino, headers=cab("ana"))) == (403, "FUNCION_NO_HABILITADA")
