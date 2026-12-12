"""Panel del fundador (B2) y red multisucursal (B8) por HTTP sobre la base real.

Comprueba que el panel solo devuelve conteos y fechas (nunca códigos, nombres de productos o proveedores ni cantidades), que
una empresa no ve ni toca lo de otra, el ciclo de la solicitud de plan Pago, el modo soporte de solo lectura auditado y los
traslados sugeridos desde la bodega central con números a mano.
"""

import io
from datetime import date, timedelta
from typing import Any
from uuid import UUID

import pytest
from cuentas.caso_a1 import AYER, caso_a1, permitir_historia_corta_de
from openpyxl import Workbook

SECRETOS_COMERCIALES = ("A1", "Producto A", "PV1", "Proveedor Uno")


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


def _datos(cuentas: Any, cab: dict[str, str], stock_central: float | None = None) -> None:
    """Proveedor PV1 (plazo 9, MOQ 24, múltiplo 12), producto A1 y 10 días alternando 3 y 5 en la sucursal principal.

    Es el caso de test_flujo_compra.py con la fecha fija de caso_a1.py: DD 5, L 7 días hábiles, S = 5 × (5 + 7) = 60; con
    stock 30 le faltan 30 (→ 36 sin red).
    """
    _subir(
        cuentas,
        cab,
        "proveedores",
        _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], [["PV1", "Proveedor Uno", 9, 24, 12]]),
    )
    _subir(cuentas, cab, "productos", _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], [["A1", "Producto A", 1000, "PV1"]]))
    ventas = [["A1", "", AYER - timedelta(days=i), 3 if i % 2 == 0 else 5] for i in range(10)]
    _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))
    permitir_historia_corta_de(cuentas, cab)  # 10 días de ventas: ver caso_a1.HISTORIA_CORTA_PERMITIDA
    filas: list[list[Any]] = [["A1", "", 30, AYER]]
    if stock_central is not None:
        filas.append(["A1", "Bodega Central", stock_central, AYER])
    _subir(cuentas, cab, "stock", _xlsx(["Producto", "Local", "Existencia", "Fecha"], filas))


def _calcular(cuentas: Any, cab: dict[str, str]) -> None:
    r = cuentas.cliente.post("/api/v1/calculos", json={"dias_recientes": 10, "dias_cobertura": 7}, headers=cab)
    assert r.status_code == 200, r.text


def _con_revision(cab: dict[str, str], revision: int) -> dict[str, str]:
    return {**cab, "If-Match": f'"{revision}"'}


def _revision(cuentas: Any, tabla: str, fila_id: str) -> int:
    return int(cuentas.valor(f"SELECT revision FROM abasto.{tabla} WHERE id = %(i)s", i=fila_id))


def _pedir_pago(cuentas: Any, ana: Any, a: UUID) -> str:
    r = cuentas.cliente.post(
        "/api/v1/solicitudes_plan_pago",
        json={"contacto_nombre": "Ana Prueba", "contacto_correo": "ana@abasto.test", "sucursales_estimadas": 3},
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 201, r.text
    return str(r.json()["solicitud"]["id"])


def _avanzar(cuentas: Any, fundador: Any, solicitud_id: str, paso: str, cuerpo: dict[str, Any] | None = None) -> Any:
    cab = _con_revision(cuentas.cabeceras(fundador), _revision(cuentas, "solicitud_plan_pago", solicitud_id))
    return cuentas.cliente.post(f"/api/v1/plataforma/solicitudes_plan_pago/{solicitud_id}/{paso}", json=cuerpo, headers=cab)


def _cargar_transferencia(cuentas: Any) -> None:
    """Sin los datos de la cuenta del fundador no se activa con transferencia (RF-ADM-012)."""
    cuentas.ejecutar(
        "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) VALUES ('transferencia_datos', "
        "to_jsonb('Banco: Banco de Prueba; Cuenta: Corriente 000123'::text), now(), 'prueba')"
    )


def _llevar_a_pago(cuentas: Any, fundador: Any, ana: Any, a: UUID) -> str:
    solicitud_id = _pedir_pago(cuentas, ana, a)
    assert _avanzar(cuentas, fundador, solicitud_id, "agendar", {"fecha_llamada": str(date.today())}).status_code == 204
    assert _avanzar(cuentas, fundador, solicitud_id, "integrar").status_code == 204
    _cargar_transferencia(cuentas)
    r = _avanzar(cuentas, fundador, solicitud_id, "activar", {"precio_acordado_clp": "49000", "forma_cobro": "transferencia"})
    assert r.status_code == 200, r.text
    return solicitud_id


# Atada a la cabeza: los valores sembrados de Gratis cambiaron a propósito (Gratis para siempre, 25-11-2026).
@pytest.mark.cabeza_propia
@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-001.CA3", "RF-ADM-002.CA5", "RF-ADM-003.CA7")
def test_el_panel_es_solo_del_super_admin_y_no_devuelve_datos_comerciales(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno")
    _datos(cuentas, cuentas.cabeceras(ana, a))
    _calcular(cuentas, cuentas.cabeceras(ana, a))
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    b = cuentas.empresa(beto, "Ferretería Dos")
    fundador = cuentas.persona("fundador@abasto.test", "Fundador", super_admin=True)

    r = cuentas.cliente.get("/api/v1/plataforma/empresas", headers=cuentas.cabeceras(ana, a))
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SIN_PERMISO")

    r = cuentas.cliente.get("/api/v1/plataforma/empresas", headers=cuentas.cabeceras(fundador))
    assert r.status_code == 200, r.text
    por_id = {fila["id"]: fila for fila in r.json()["datos"]}
    uno = por_id[str(a)]
    assert (
        uno["plan_codigo"],
        uno["productos"],
        uno["limite_productos"],
        uno["sucursales_activas"],
        uno["limite_sucursales"],
    ) == (
        "gratis",
        1,
        5000,  # Gratis para siempre (25-11-2026)
        1,
        1,
    )
    assert uno["usuarios"] == 1 and uno["ultima_corrida_fecha_datos"] == str(AYER)
    assert por_id[str(b)]["productos"] == 0
    ficha = cuentas.cliente.get(f"/api/v1/plataforma/empresas/{a}", headers=cuentas.cabeceras(fundador))
    assert ficha.status_code == 200
    assert [x["correo"] for x in ficha.json()["administradores"]] == ["ana@abasto.test"]
    for texto in (r.text, ficha.text):
        assert not any(secreto in texto for secreto in SECRETOS_COMERCIALES)

    # Sin acceso de soporte el super-admin no entra a los datos de ninguna empresa.
    r = cuentas.cliente.get("/api/v1/sugerencias", headers=cuentas.cabeceras(fundador))
    assert r.status_code == 403


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-070.CA1", "RF-PLAT-070.CA4", "RF-ADM-011.CA4", "RF-ADM-012.CA2", "RF-PLAT-071.CA3")
def test_solicitud_de_plan_pago_de_punta_a_punta(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    b = cuentas.empresa(beto, "Ferretería Dos")
    fundador = cuentas.persona("fundador@abasto.test", "Fundador", super_admin=True)

    # En Gratis no hay bodega central.
    r = cuentas.cliente.post(
        "/api/v1/sucursales",
        json={"codigo": "CD", "nombre": "Bodega Central", "rol": "bodega_central"},
        headers=cuentas.cabeceras(ana, a),
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "FUNCION_NO_HABILITADA")

    solicitud_id = _pedir_pago(cuentas, ana, a)
    r = cuentas.cliente.post(
        "/api/v1/solicitudes_plan_pago",
        json={"contacto_nombre": "Ana Prueba", "contacto_correo": "ana@abasto.test"},
        headers=cuentas.cabeceras(ana, a),
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "SOLICITUD_ABIERTA")
    # Beto no ve ni puede retirar la solicitud de Ana.
    assert cuentas.cliente.get("/api/v1/solicitudes_plan_pago", headers=cuentas.cabeceras(beto, b)).json() == []
    r = cuentas.cliente.post(
        f"/api/v1/solicitudes_plan_pago/{solicitud_id}/retirar", headers=_con_revision(cuentas.cabeceras(beto, b), 1)
    )
    assert r.status_code == 404

    bandeja = cuentas.cliente.get("/api/v1/plataforma/solicitudes_plan_pago", headers=cuentas.cabeceras(fundador)).json()
    assert [(s["id"], s["estado"], s["origen"]) for s in bandeja] == [(solicitud_id, "solicitada", "desde_abasto")]
    assert _avanzar(cuentas, fundador, solicitud_id, "integrar").status_code == 409  # solicitada → integrando no existe
    assert _avanzar(cuentas, fundador, solicitud_id, "agendar", {"fecha_llamada": "2026-12-01"}).status_code == 204
    assert _avanzar(cuentas, fundador, solicitud_id, "integrar").status_code == 204

    # Integrando: C6 responde con Pago (RF-ADM-011.CA4) y la empresa ya no puede retirarla (RF-PLAT-071.CA3).
    plan = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, a)).json()
    assert (plan["plan_codigo"], plan["codigo_asignado"], plan["por_integracion"], plan["funciones"]["red_multisucursal"]) == (
        "pago",
        "gratis",
        True,
        True,
    )
    r = cuentas.cliente.post(
        f"/api/v1/solicitudes_plan_pago/{solicitud_id}/retirar",
        headers=_con_revision(cuentas.cabeceras(ana, a), _revision(cuentas, "solicitud_plan_pago", solicitud_id)),
    )
    assert (r.status_code, r.json()["error"]["codigo"]) == (409, "TRANSICION_NO_PERMITIDA")

    # La integración a mano del sistema de ventas, solo de la plataforma.
    r = cuentas.cliente.put(
        f"/api/v1/plataforma/empresas/{a}/integracion",
        json={"estado": "en_curso", "notas": "Exportan desde Bsale cada lunes"},
        headers=_con_revision(cuentas.cabeceras(fundador), 1),
    )
    assert (r.status_code, r.json()["estado"]) == (200, "en_curso"), r.text
    r = cuentas.cliente.put(
        f"/api/v1/plataforma/empresas/{a}/integracion",
        json={"estado": "lista"},
        headers=_con_revision(cuentas.cabeceras(ana, a), 2),
    )
    assert r.status_code == 403

    r = _avanzar(cuentas, fundador, solicitud_id, "activar", {"precio_acordado_clp": "0", "forma_cobro": "factura"})
    assert r.status_code == 422  # precio 0 exige motivo
    _cargar_transferencia(cuentas)
    r = _avanzar(
        cuentas,
        fundador,
        solicitud_id,
        "activar",
        {"precio_acordado_clp": "49000", "forma_cobro": "transferencia", "limite_sucursales": 4},
    )
    assert r.status_code == 200, r.text
    plan = cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(ana, a)).json()
    assert (plan["codigo_asignado"], plan["limites"]["limite_sucursales"], plan["solicitud_abierta"]) == ("pago", 4, None)
    ficha = cuentas.cliente.get(f"/api/v1/plataforma/empresas/{a}", headers=cuentas.cabeceras(fundador)).json()
    assert [p["plan_codigo"] for p in ficha["planes"]] == ["pago", "gratis"]
    assert {h["accion"] for h in ficha["historia"]} >= {"solicitud_plan.estado_cambiado", "plan_asignado.creado"}
    assert ficha["integracion"]["estado"] == "en_curso"
    # La otra empresa sigue en Gratis.
    assert cuentas.cliente.get("/api/v1/plan", headers=cuentas.cabeceras(beto, b)).json()["plan_codigo"] == "gratis"


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-040.CA1", "RF-PLAT-090.CA2", "RF-ADM-041.CA3", "RF-ADM-041.CA5", "RF-ADM-041.CA6")
def test_modo_soporte_de_solo_lectura_autorizado_y_auditado(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno")
    _datos(cuentas, cuentas.cabeceras(ana, a))
    _calcular(cuentas, cuentas.cabeceras(ana, a))
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    b = cuentas.empresa(beto, "Ferretería Dos")
    fundador = cuentas.persona("fundador@abasto.test", "Fundador", super_admin=True)

    r = cuentas.cliente.post(
        "/api/v1/plataforma/accesos_soporte",
        json={"empresa_id": str(a), "alcance": "lectura", "duracion_horas": 2, "motivo": "Revisar la carga de ventas"},
        headers=cuentas.cabeceras(fundador),
    )
    assert r.status_code == 201, r.text
    acceso = str(r.json()["id"])
    soporte = {**cuentas.cabeceras(fundador), "X-Abasto-Acceso-Soporte": acceso}
    r = cuentas.cliente.get("/api/v1/sugerencias", headers=soporte)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "ACCESO_SOPORTE_INVALIDO")  # falta que lo autoricen

    # Beto no puede autorizar el acceso a la empresa de Ana: ni lo ve.
    r = cuentas.cliente.post(
        f"/api/v1/accesos_soporte/{acceso}/autorizar", json={}, headers=_con_revision(cuentas.cabeceras(beto, b), 1)
    )
    assert r.status_code == 404
    r = cuentas.cliente.post(
        f"/api/v1/accesos_soporte/{acceso}/autorizar", json={}, headers=_con_revision(cuentas.cabeceras(ana, a), 1)
    )
    assert r.status_code == 204, r.text

    r = cuentas.cliente.get("/api/v1/sugerencias", headers=soporte)
    assert r.status_code == 200 and [s["codigo"] for s in r.json()["sugerencias"]] == ["A1"]
    estado = cuentas.cliente.get("/api/v1/soporte/sesion", headers=soporte).json()
    assert (estado["nombre_fantasia"], estado["alcance"]) == ("Ferretería Uno", "lectura")
    r = cuentas.cliente.post("/api/v1/calculos", json={}, headers=soporte)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "SOPORTE_SOLO_LECTURA")
    lecturas = cuentas.valor(
        "SELECT count(*) FROM abasto.auditoria WHERE accion = 'soporte.lectura' "
        "AND acceso_soporte_id = %(a)s AND empresa_id = %(e)s",
        a=acceso,
        e=a,
    )
    assert lecturas == 2
    # El acceso es de la empresa de Ana: con él no se ve nada de la de Beto.
    assert (
        cuentas.valor(
            "SELECT count(*) FROM abasto.auditoria WHERE acceso_soporte_id = %(a)s AND empresa_id = %(e)s", a=acceso, e=b
        )
        == 0
    )

    r = cuentas.cliente.post(
        f"/api/v1/accesos_soporte/{acceso}/revocar",
        headers=_con_revision(cuentas.cabeceras(ana, a), _revision(cuentas, "acceso_soporte", acceso)),
    )
    assert r.status_code == 204, r.text
    r = cuentas.cliente.get("/api/v1/sugerencias", headers=soporte)
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "ACCESO_SOPORTE_TERMINADO")


@pytest.mark.bd
@pytest.mark.criterio("RF-MOT-110.CA1", "RF-MOT-115.CA2", "RF-MOT-115.CA4")
def test_traslado_desde_la_bodega_central_con_numeros_a_mano(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno")
    fundador = cuentas.persona("fundador@abasto.test", "Fundador", super_admin=True)
    _llevar_a_pago(cuentas, fundador, ana, a)
    cab = cuentas.cabeceras(ana, a)
    r = cuentas.cliente.post(
        "/api/v1/sucursales",
        json={"codigo": "CD", "nombre": "Bodega Central", "rol": "bodega_central", "vende_al_publico": False},
        headers=cab,
    )
    assert (r.status_code, r.json()["rol"]) == (201, "bodega_central"), r.text
    r = cuentas.cliente.post(
        "/api/v1/sucursales",
        json={"codigo": "CD2", "nombre": "Otra Bodega", "rol": "bodega_central"},
        headers=cuentas.cabeceras(ana, a),
    )
    assert r.status_code == 409

    # La central tiene 25 y no vende: le sobran 25. A la principal le faltan S − 30 = 30 (caso_a1; → 36 sin red).
    # Traslado = piso(mín(25; 30)) = 25. Le faltan 30 − 25 = 5 → sube al MOQ 24, múltiplo 12: compra 24.
    assert caso_a1(cuentas).falta == 30
    _datos(cuentas, cuentas.cabeceras(ana, a), stock_central=25)
    _calcular(cuentas, cuentas.cabeceras(ana, a))
    sugerencias = cuentas.cliente.get("/api/v1/sugerencias", headers=cuentas.cabeceras(ana, a)).json()["sugerencias"]
    principal = next(s for s in sugerencias if s["sucursal"] != "Bodega Central")
    central = next(s for s in sugerencias if s["sucursal"] == "Bodega Central")
    assert (principal["sugerido"], central["sugerido"]) == (24, 0)
    assert any("trae 25 u desde Bodega Central" in paso for paso in principal["explicacion"])
    traslados = cuentas.cliente.get("/api/v1/traslados_sugeridos", headers=cuentas.cabeceras(ana, a)).json()["datos"]
    assert [(t["codigo"], t["origen"], t["cantidad"], t["motivo"]) for t in traslados] == [
        ("A1", "Bodega Central", 25, "TRASLADO_EXCESO_REACTIVO")
    ]
    # Las órdenes salen por sucursal: solo la principal compra, 24 u.
    cuentas.cliente.post("/api/v1/ordenes", headers=cuentas.cabeceras(ana, a))
    ordenes = cuentas.cliente.get("/api/v1/ordenes", headers=cuentas.cabeceras(ana, a)).json()
    assert [(o["sucursal"], o["lineas"], o["monto_total_clp"]) for o in ordenes] == [(principal["sucursal"], 1, 24000)]


@pytest.mark.bd
@pytest.mark.criterio("RF-MOT-110.CA2")
def test_en_gratis_no_hay_traslados(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno")
    _datos(cuentas, cuentas.cabeceras(ana, a))
    _calcular(cuentas, cuentas.cabeceras(ana, a))
    r = cuentas.cliente.get("/api/v1/traslados_sugeridos", headers=cuentas.cabeceras(ana, a))
    assert (r.status_code, r.json()["error"]["codigo"]) == (403, "FUNCION_NO_HABILITADA")
    assert cuentas.valor("SELECT count(*) FROM abasto.resultado_traslado") == 0


@pytest.mark.bd
def test_la_duracion_y_la_vigencia_del_soporte_salen_de_la_configuracion(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Uno")
    fundador = cuentas.persona("fundador@abasto.test", "Fundador", super_admin=True)
    cuentas.fijar_configuracion("soporte_duracion_max_dias_corridos", 1)
    cuentas.fijar_configuracion("soporte_solicitud_vigencia_horas", 5)

    def pedir(horas: int) -> Any:
        cuerpo = {"empresa_id": str(a), "alcance": "lectura", "duracion_horas": horas, "motivo": "Revisar la carga de ventas"}
        return cuentas.cliente.post("/api/v1/plataforma/accesos_soporte", json=cuerpo, headers=cuentas.cabeceras(fundador))

    r = pedir(25)
    assert (r.status_code, r.json()["error"]["codigo"]) == (422, "DURACION_FUERA_DE_RANGO")
    assert r.json()["error"]["mensaje"] == "La duración va de 1 hora a 1 día."
    r = pedir(24)
    assert r.status_code == 201, r.text
    vigencia = cuentas.valor(
        "SELECT solicitud_vence_en - creado_en FROM abasto.acceso_soporte WHERE id = %(i)s", i=r.json()["id"]
    )
    assert timedelta(hours=4, minutes=59) < vigencia <= timedelta(hours=5, minutes=1)


def _pedir_soporte(cuentas: Any, fundador: Any, empresa: UUID) -> Any:
    cuerpo = {"empresa_id": str(empresa), "alcance": "lectura", "duracion_horas": 2, "motivo": "Revisar la carga de ventas"}
    return cuentas.cliente.post("/api/v1/plataforma/accesos_soporte", json=cuerpo, headers=cuentas.cabeceras(fundador))


@pytest.mark.bd
@pytest.mark.parametrize("columna", ["solicitud_vence_en", "vence_en"])
def test_un_acceso_de_soporte_vencido_no_impide_pedir_otro(cuentas: Any, columna: str) -> None:
    """Revisión 12-12-2026 #2: el pedido sin respuesta o el acceso autorizado que ya terminó pasan a `vencido` al pedir otro (la
    RLS no deja a la plataforma vencerlos: se hace con el contexto `sistema` de la empresa)."""
    ana = cuentas.persona("ana.soporte@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Soporte")
    fundador = cuentas.persona("fundador.soporte@abasto.test", "Fundador", super_admin=True)
    r = _pedir_soporte(cuentas, fundador, a)
    assert r.status_code == 201, r.text
    viejo = r.json()["id"]
    if columna == "vence_en":
        r = cuentas.cliente.post(
            f"/api/v1/accesos_soporte/{viejo}/autorizar", json={}, headers=_con_revision(cuentas.cabeceras(ana, a), 1)
        )
        assert r.status_code == 204, r.text
    cuentas.ejecutar(
        f"UPDATE abasto.acceso_soporte SET {columna} = now() - interval '1 minute' WHERE id = %(i)s",  # noqa: S608
        i=viejo,
    )
    r = _pedir_soporte(cuentas, fundador, a)
    assert r.status_code == 201, r.text
    assert cuentas.valor("SELECT estado FROM abasto.acceso_soporte WHERE id = %(i)s", i=viejo) == "vencido"
    # Tercera vuelta (N11): el vencimiento queda en la auditoría, con el estado de antes.
    filas = cuentas.filas(
        "SELECT antes ->> 'estado', despues ->> 'estado', detalle ->> 'motivo' FROM abasto.auditoria "
        "WHERE accion = 'acceso_soporte.vencido' AND entidad_id = %(i)s",
        i=viejo,
    )
    antes = "autorizado" if columna == "vence_en" else "solicitado"
    assert [tuple(f) for f in filas] == [(antes, "vencido", "plazo_cumplido")]


@pytest.mark.bd
def test_el_vencimiento_de_soporte_queda_a_nombre_del_sistema_y_con_la_hora_del_plazo(cuentas: Any) -> None:
    """Cuarta vuelta (T47): al dar acceso directo, el vencimiento de uno anterior quedaba con el Administrador como actor y con
    la hora de ese momento, como si lo hubiera cortado a mano."""
    ana = cuentas.persona("ana.vence@abasto.test")
    a = cuentas.empresa(ana, "Ferretería Vence")
    fundador = cuentas.persona("fundador.vence@abasto.test", "Fundador", super_admin=True)
    r = _pedir_soporte(cuentas, fundador, a)
    assert r.status_code == 201, r.text
    viejo = r.json()["id"]
    cuentas.ejecutar("UPDATE abasto.acceso_soporte SET solicitud_vence_en = now() - interval '2 days' WHERE id = %(i)s", i=viejo)
    cuerpo = {"alcance": "lectura", "duracion_horas": 2, "motivo": "Revisar la carga"}
    cab = cuentas.cabeceras(ana, a, reautenticado_hace=timedelta(minutes=1))
    r = cuentas.cliente.post("/api/v1/accesos_soporte", json=cuerpo, headers=cab)
    assert r.status_code == 201, r.text
    fila = cuentas.fila(
        "SELECT actor_tipo, actor_usuario_id IS NULL FROM abasto.auditoria "
        "WHERE accion = 'acceso_soporte.vencido' AND entidad_id = %(i)s",
        i=viejo,
    )
    assert tuple(fila) == ("sistema", True)
    vencio = "SELECT terminado_en < now() - interval '1 day' FROM abasto.acceso_soporte WHERE id = %(i)s"
    assert cuentas.valor(vencio, i=viejo) is True
