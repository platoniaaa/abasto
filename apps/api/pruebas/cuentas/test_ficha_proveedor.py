"""La ficha del proveedor por HTTP (confianza T3): faltantes, cambios con revisión y auditoría, frecuencia óptima, productos que
provee, la planilla con el costo de pedir, la ayuda de Abasto que no escribe y el límite de proveedores de Gratis."""

import json
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from cuentas.caso_a1 import AYER, permitir_historia_corta_de
from cuentas.test_abastin import _falso
from cuentas.test_flujo_compra import _calcular, _subir, _xlsx


def _empresa(cuentas: Any, nombre: str, correo: str) -> tuple[UUID, dict[str, str]]:
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, nombre)
    cuentas.ver_historial_completo(empresa)
    cab = cuentas.cabeceras(persona, empresa)
    proveedores = _xlsx(["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo"], [["PV1", "Proveedor Uno", 9, 1, 1]])
    assert _subir(cuentas, cab, "proveedores", proveedores)["aceptada"]
    productos = _xlsx(["SKU", "Glosa", "Costo", "Proveedor"], [["A1", "Producto A", 1000, "PV1"], ["B1", "Producto B", 500, ""]])
    assert _subir(cuentas, cab, "productos", productos)["aceptada"]
    ventas = [["A1", "", AYER - timedelta(days=i), 3 if i % 2 == 0 else 5] for i in range(10)]
    assert _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))["aceptada"]
    permitir_historia_corta_de(cuentas, cab)
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], [["A1", 30, AYER]]))["aceptada"]
    return empresa, cab


def _id(cuentas: Any, empresa: UUID, codigo: str = "PV1") -> UUID:
    valor: UUID = cuentas.valor(
        "SELECT id FROM abasto.proveedor WHERE empresa_id = %(e)s AND codigo = %(c)s", e=empresa, c=codigo
    )
    return valor


def _producto(cuentas: Any, empresa: UUID, codigo: str) -> UUID:
    valor: UUID = cuentas.valor("SELECT id FROM abasto.producto WHERE empresa_id = %(e)s AND codigo = %(c)s", e=empresa, c=codigo)
    return valor


def _ficha(cuentas: Any, cab: dict[str, str], proveedor: UUID) -> dict[str, Any]:
    r = cuentas.cliente.get(f"/api/v1/proveedores/{proveedor}/ficha", headers=cab)
    assert r.status_code == 200, r.text
    assert r.headers["ETag"] == f'"{r.json()["revision"]}"'
    datos: dict[str, Any] = r.json()
    return datos


def _patch(cuentas: Any, cab: dict[str, str], proveedor: UUID, revision: int, cuerpo: dict[str, Any]) -> Any:
    return cuentas.cliente.patch(f"/api/v1/proveedores/{proveedor}", json=cuerpo, headers={**cab, "If-Match": f'"{revision}"'})


def _huella(cuentas: Any, empresa: UUID) -> str:
    valor: str = cuentas.valor(
        "SELECT md5(string_agg(t::text, '' ORDER BY t.id)) FROM abasto.proveedor t WHERE empresa_id = %(e)s", e=empresa
    )
    return valor


@pytest.mark.bd
def test_ficha_con_faltantes_y_frecuencia_sin_costo_de_pedir(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ficha Demo", "ficha@abasto.test")
    _calcular(cuentas, cab)
    ficha = _ficha(cuentas, cab, _id(cuentas, empresa))
    assert ficha["nombre"] == "Proveedor Uno" and ficha["plazo_declarado_dias_corridos"] == 9
    campos = {f["campo"]: f["importancia"] for f in ficha["faltantes"]}
    assert campos == {
        "dias_pedido": "necesario",
        "canal": "necesario",
        "monto_minimo": "util",  # 0 de partida: nadie lo ha dicho
        "costo_pedir": "util",
        "contacto": "util",
        "dias_despacho": "util",
        "forma_envio": "util",
    }
    # 11 puntos (3 necesarios × 2 + 5 útiles): faltan 2 necesarios y 5 útiles → 2 de 11.
    assert ficha["completo_pct"] == round(100 * 2 / 11)
    assert ficha["en_plan"] is True and ficha["aviso_plan"] is None
    assert ficha["frecuencia"]["estado"] == "falta_costo_pedir"
    assert ficha["frecuencia"]["revision_optima_dias_habiles"] is None and ficha["frecuencia"]["ahorro_anual_clp"] is None
    assert ficha["ayuda_costo_pedir"].startswith("Lo que te cuesta cada pedido")
    assert [(p["codigo"], p["es_principal"]) for p in ficha["productos"]] == [("A1", True)]
    lista = cuentas.cliente.get("/api/v1/proveedores", headers=cab).json()
    assert (lista[0]["n_faltantes"], lista[0]["completo_pct"], lista[0]["costo_pedir_clp"]) == (7, ficha["completo_pct"], None)


@pytest.mark.bd
def test_patch_valida_guarda_y_audita_con_origen_sin_datos_personales(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ficha Cambios", "fichacambios@abasto.test")
    _calcular(cuentas, cab)
    proveedor = _id(cuentas, empresa)
    ficha = _ficha(cuentas, cab, proveedor)
    for malo in (
        {"plazo_declarado_dias_corridos": 400},
        {"dias_pedido": [8]},
        {"dias_pedido": [1, 1]},
        {"contacto_telefono": "llamar"},
        {"forma_envio": "avion"},
        {"costo_pedir_clp": -1},
        {"monto_minimo_clp": None},
        {"canal_pedido": "whatsapp"},
        {"cada_dias_habiles": 2.5},  # el motor pide en días hábiles enteros
        {"cada_dias_habiles": 0},
    ):
        r = _patch(cuentas, cab, proveedor, ficha["revision"], malo)
        assert r.status_code == 422, (malo, r.text)
    assert _ficha(cuentas, cab, proveedor)["revision"] == ficha["revision"]
    cuerpo = {
        "contacto_nombre": "Ana Demo",
        "contacto_telefono": "+56 9 1234 5678",
        "correo_pedidos": "pedidos@proveedor-uno.test",
        "dias_pedido": [4, 1],
        "dias_despacho": [2],
        "forma_envio": "retiro",
        "costo_pedir_clp": 10000,
        "origen": "abastin_confirmado",
    }
    r = _patch(cuentas, cab, proveedor, ficha["revision"], cuerpo)
    assert r.status_code == 200, r.text
    nueva = r.json()
    assert nueva["revision"] == ficha["revision"] + 1 and r.headers["ETag"] == f'"{nueva["revision"]}"'
    assert (nueva["dias_pedido"], nueva["dias_despacho"], nueva["forma_envio"]) == ([1, 4], [2], "retiro")
    assert nueva["costo_pedir_clp"] == 10000
    # Editar otros datos no da por respondido el monto mínimo: el 0 de partida sigue pidiéndose.
    assert [f["campo"] for f in nueva["faltantes"]] == ["monto_minimo"]
    r = _patch(cuentas, cab, proveedor, nueva["revision"], {"monto_minimo_clp": 0})
    assert r.status_code == 200, r.text
    nueva = r.json()
    assert nueva["revision"] == ficha["revision"] + 2 and nueva["monto_minimo_clp"] == 0
    assert nueva["faltantes"] == [] and nueva["completo_pct"] == 100
    assert cuentas.valor("SELECT costo_flete_clp FROM abasto.proveedor WHERE id = %(p)s", p=proveedor) == 10000
    # Con costo de pedir el motor calcula la frecuencia; la fórmula con números sale del motor.
    fr = nueva["frecuencia"]
    assert fr["estado"] == "ok" and fr["revision_optima_dias_habiles"] > 0 and fr["ahorro_anual_clp"] >= 0
    assert "$10.000" in fr["formula_con_numeros"] and fr["revision_actual_dias_habiles"] is not None
    fila, _monto = [a for a in cuentas.auditoria(empresa) if a.accion == "proveedor.cambiado"]
    assert fila.detalle == {"origen": "abastin_confirmado"}
    assert fila.despues["tiene_contacto_nombre"] is True and fila.antes["tiene_contacto_nombre"] is False
    texto = json.dumps([fila.antes, fila.despues], ensure_ascii=False)
    assert "Ana Demo" not in texto and "1234" not in texto and "pedidos@" not in texto
    assert fila.despues["costo_flete_clp"] == 10000 and fila.despues["forma_envio"] == "retiro"
    # Sin cambios reales no sube la revisión.
    r = _patch(cuentas, cab, proveedor, nueva["revision"], {"forma_envio": "retiro"})
    assert r.status_code == 200 and r.json()["revision"] == nueva["revision"]


@pytest.mark.bd
def test_patch_con_revision_vieja_no_cambia_nada(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ficha Vieja", "fichavieja@abasto.test")
    proveedor = _id(cuentas, empresa)
    ficha = _ficha(cuentas, cab, proveedor)
    assert _patch(cuentas, cab, proveedor, ficha["revision"], {"forma_envio": "despacho"}).status_code == 200
    antes = _huella(cuentas, empresa)
    r = _patch(cuentas, cab, proveedor, ficha["revision"], {"forma_envio": "retiro"})
    assert r.status_code == 412
    assert r.json()["error"]["mensaje"] == "Alguien cambió este proveedor mientras tanto. Revisa los datos nuevos."
    assert _huella(cuentas, empresa) == antes
    sin = cuentas.cliente.patch(f"/api/v1/proveedores/{proveedor}", json={"forma_envio": "retiro"}, headers=cab)
    assert sin.status_code == 428


@pytest.mark.bd
def test_aceptar_frecuencia_cambia_cada_dias_habiles(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ficha Frecuencia", "fichafrec@abasto.test")
    _calcular(cuentas, cab)
    proveedor = _id(cuentas, empresa)
    ficha = _ficha(cuentas, cab, proveedor)
    url = f"/api/v1/proveedores/{proveedor}/frecuencia/aceptar"
    sin_k = cuentas.cliente.post(url, headers={**cab, "If-Match": f'"{ficha["revision"]}"'})
    assert sin_k.status_code == 422 and "costo de pedir" in sin_k.json()["error"]["mensaje"]
    ficha = _patch(cuentas, cab, proveedor, ficha["revision"], {"costo_pedir_clp": 50000}).json()
    optima = ficha["frecuencia"]["revision_optima_dias_habiles"]
    r = cuentas.cliente.post(url, headers={**cab, "If-Match": f'"{ficha["revision"]}"'})
    assert r.status_code == 200, r.text
    assert r.json()["cada_dias_habiles"] == max(1, int(optima + 0.5))
    assert r.json()["aviso"] == "Desde tu próximo cálculo, las sugerencias usarán esta frecuencia."
    (fila,) = [a for a in cuentas.auditoria(empresa) if a.accion == "proveedor.frecuencia_aceptada"]
    assert fila.despues["cada_dias_habiles"] == max(1, int(optima + 0.5))
    vieja = cuentas.cliente.post(url, headers={**cab, "If-Match": f'"{ficha["revision"]}"'})
    assert vieja.status_code == 412


@pytest.mark.bd
def test_productos_que_provee_principal_y_quitar(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ficha Productos", "fichaprod@abasto.test")
    segundo = _xlsx(["Código proveedor", "Razón social", "Lead time"], [["PV2", "Proveedor Dos", 5]])
    assert _subir(cuentas, cab, "proveedores", segundo)["aceptada"]
    uno, dos = _id(cuentas, empresa), _id(cuentas, empresa, "PV2")
    a1, b1 = _producto(cuentas, empresa, "A1"), _producto(cuentas, empresa, "B1")
    # B1 no tiene principal: al asociarlo queda como principal. A1 ya tiene (PV1): entra sin serlo.
    r = cuentas.cliente.post(f"/api/v1/proveedores/{dos}/productos", json={"producto_id": str(b1)}, headers=cab)
    assert r.status_code == 200, r.text
    r = cuentas.cliente.post(f"/api/v1/proveedores/{dos}/productos", json={"codigo": " a1 ", "moq": 6}, headers=cab)
    assert r.status_code == 200, r.text
    otro = cuentas.cliente.post(f"/api/v1/proveedores/{dos}/productos", json={"codigo": "NO-EXISTE"}, headers=cab)
    assert otro.status_code == 422 and "No encontré ese producto" in otro.json()["error"]["mensaje"]
    productos = {p["codigo"]: p for p in r.json()["productos"]}
    assert (productos["A1"]["es_principal"], productos["A1"]["moq"], productos["B1"]["es_principal"]) == (False, 6, True)
    repetido = cuentas.cliente.post(f"/api/v1/proveedores/{dos}/productos", json={"producto_id": str(a1)}, headers=cab)
    assert repetido.status_code == 409
    # Marcar a PV2 como principal de A1 desmarca a PV1 en la misma transacción.
    url = f"/api/v1/proveedores/{dos}/productos/{a1}"
    r = cuentas.cliente.patch(url, json={"es_principal": True}, headers={**cab, "If-Match": f'"{productos["A1"]["revision"]}"'})
    assert r.status_code == 200, r.text
    principales = cuentas.filas(
        "SELECT pv.codigo FROM abasto.producto_proveedor pp JOIN abasto.proveedor pv ON pv.id = pp.proveedor_id "
        "WHERE pp.producto_id = %(p)s AND pp.es_principal AND pp.eliminado_en IS NULL",
        p=a1,
    )
    assert principales == [("PV2",)]
    viejo = cuentas.cliente.patch(url, json={"moq": 2}, headers={**cab, "If-Match": f'"{productos["A1"]["revision"]}"'})
    assert viejo.status_code == 412
    # Quitar es lógico; si era el principal, avisa que el producto quedó sin principal.
    r = cuentas.cliente.post(f"/api/v1/proveedores/{dos}/productos/{a1}/quitar", headers=cab)
    assert r.status_code == 200 and "A1 quedó sin proveedor principal" in r.json()["aviso"]
    assert [p["codigo"] for p in r.json()["productos"]] == ["B1"]
    assert (
        cuentas.valor(
            "SELECT count(*) FROM abasto.producto_proveedor WHERE producto_id = %(p)s AND proveedor_id = %(v)s "
            "AND eliminado_en IS NOT NULL",
            p=a1,
            v=dos,
        )
        == 1
    )
    acciones = [a.accion for a in cuentas.auditoria(empresa) if a.accion.startswith("producto_proveedor.")]
    assert acciones == [
        "producto_proveedor.asociado",
        "producto_proveedor.asociado",
        "producto_proveedor.cambiado",
        "producto_proveedor.quitado",
    ]
    assert _ficha(cuentas, cab, uno)["productos"][0]["es_principal"] is False


@pytest.mark.bd
def test_planilla_con_costo_de_pedir_y_contacto(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ficha Planilla", "fichaplanilla@abasto.test")
    planilla = _xlsx(
        ["Código proveedor", "Nombre", "Plazo", "Costo de pedir", "Nombre de contacto", "Teléfono", "Días de despacho",
         "Forma de envío"],
        [["PV1", "Proveedor Uno", 9, 8000, "Beto Demo", "+56 2 2345 6789", "mar, jue", "retiro"]],
    )  # fmt: skip
    assert _subir(cuentas, cab, "proveedores", planilla)["aceptada"]
    assert cuentas.fila(
        "SELECT costo_flete_clp, contacto_nombre, contacto_telefono, dias_despacho, forma_envio FROM abasto.proveedor "
        "WHERE empresa_id = %(e)s",
        e=empresa,
    ) == (8000, "Beto Demo", "+56 2 2345 6789", [2, 4], "retiro")
    # Sin columna de monto mínimo, el 0 de partida sigue sin responder.
    assert "monto_minimo" in [f["campo"] for f in _ficha(cuentas, cab, _id(cuentas, empresa))["faltantes"]]
    # Una planilla sin esas columnas no borra lo que había.
    sin = _xlsx(["Código proveedor", "Nombre", "Plazo"], [["PV1", "Proveedor Uno", 9]])
    assert _subir(cuentas, cab, "proveedores", sin)["aceptada"]
    assert cuentas.valor("SELECT costo_flete_clp FROM abasto.proveedor WHERE empresa_id = %(e)s", e=empresa) == 8000


@pytest.mark.bd
def test_planilla_con_columna_contacto_y_monto_minimo_cero(cuentas: Any) -> None:
    """«Contacto» es el nombre de contacto (no el correo); un 0 en «Monto mínimo» responde «sin monto mínimo»."""
    empresa, cab = _empresa(cuentas, "Ficha Contacto", "fichacontacto@abasto.test")
    planilla = _xlsx(
        ["Código proveedor", "Nombre", "Plazo", "Contacto", "Correo", "Monto mínimo"],
        [["PV1", "Proveedor Uno", 9, "Beto Demo", "pedidos@proveedor-uno.test", 0]],
    )
    assert _subir(cuentas, cab, "proveedores", planilla)["aceptada"]
    assert cuentas.fila(
        "SELECT contacto_nombre, correo_pedidos, monto_minimo_respondido FROM abasto.proveedor WHERE empresa_id = %(e)s",
        e=empresa,
    ) == ("Beto Demo", "pedidos@proveedor-uno.test", True)
    assert "monto_minimo" not in [f["campo"] for f in _ficha(cuentas, cab, _id(cuentas, empresa))["faltantes"]]


@pytest.mark.bd
def test_planilla_sin_minimo_ni_multiplo_no_pisa_lo_guardado(cuentas: Any) -> None:
    """Sin la columna «Mínimo de compra» o «Múltiplo», o con la celda vacía, el proveedor que ya estaba queda con los suyos: 0 y 1
    son solo para el proveedor nuevo. Un valor escrito, aunque sea 0, sí se guarda."""
    persona = cuentas.persona("fichaminimo@abasto.test")
    empresa = cuentas.empresa(persona, "Ficha Minimo")
    cab = cuentas.cabeceras(persona, empresa)
    encabezados = ["Código proveedor", "Nombre", "Plazo", "Mínimo de compra", "Múltiplo"]
    assert _subir(cuentas, cab, "proveedores", _xlsx(encabezados, [["PV1", "Proveedor Uno", 9, 10, 12]]))["aceptada"]
    consulta = "SELECT codigo, moq_defecto, multiplo_defecto FROM abasto.proveedor WHERE empresa_id = %(e)s ORDER BY codigo"
    assert cuentas.filas(consulta, e=empresa) == [("PV1", 10, 12)]
    # Una planilla solo para poner los correos: PV1 sigue pidiendo en cajas de 12 y PV2, que es nuevo, parte en 0 y 1.
    correos = _xlsx(
        ["Código proveedor", "Nombre", "Plazo", "Correo de pedidos"],
        [["PV1", "Proveedor Uno", 9, "pedidos@proveedor-uno.test"], ["PV2", "Proveedor Dos", 5, "pedidos@proveedor-dos.test"]],
    )
    assert _subir(cuentas, cab, "proveedores", correos)["aceptada"]
    assert cuentas.filas(consulta, e=empresa) == [("PV1", 10, 12), ("PV2", 0, 1)]
    # Con las columnas y la celda vacía tampoco se pisa; lo escrito se guarda, también un 0.
    vacias = _xlsx(encabezados, [["PV1", "Proveedor Uno", 9, None, None], ["PV2", "Proveedor Dos", 5, 4, 6]])
    assert _subir(cuentas, cab, "proveedores", vacias)["aceptada"]
    assert cuentas.filas(consulta, e=empresa) == [("PV1", 10, 12), ("PV2", 4, 6)]
    cero = _xlsx(encabezados, [["PV1", "Proveedor Uno", 9, 0, None]])
    assert _subir(cuentas, cab, "proveedores", cero)["aceptada"]
    assert cuentas.filas(consulta, e=empresa) == [("PV1", 0, 12), ("PV2", 4, 6)]


@pytest.mark.bd
def test_abastin_propone_datos_del_proveedor_sin_escribir(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ficha Abastin", "fichaabastin@abasto.test")
    proveedor = _id(cuentas, empresa)
    antes = _huella(cuentas, empresa)
    respuestas = {"plazo_declarado_dias_corridos": 7, "costo_pedir_clp": 12000, "forma_envio": "despacho", "dias_pedido": [9]}
    _falso(cuentas, "proponer_datos_proveedor", {"proveedor_id": str(proveedor), "respuestas": respuestas})
    pregunta = {"texto": "Se demora como una semana", "proveedor_id": str(proveedor)}
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=pregunta, headers=cab)
    assert r.status_code == 200, r.text
    resultado = json.loads(r.json()["texto"])
    assert resultado["cambios"] == {} and any("dias_pedido" in e for e in resultado["errores"])
    respuestas["dias_pedido"] = [1, 4]
    _falso(cuentas, "proponer_datos_proveedor", {"proveedor_id": str(proveedor), "respuestas": respuestas})
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json=pregunta, headers=cab)
    (tarjeta,) = r.json()["propuestas_proveedor"]
    assert tarjeta["proveedor"] == "Proveedor Uno" and tarjeta["errores"] == []
    assert tarjeta["cambios"] == {
        "plazo_declarado_dias_corridos": 7,
        "costo_pedir_clp": 12000,
        "forma_envio": "despacho",
        "dias_pedido": [1, 4],
    }
    assert _huella(cuentas, empresa) == antes  # proponer no escribe nada
    # La conversación de la ayuda es de puesta en marcha: no gasta el cupo de mensajes de Gratis.
    tipo = cuentas.valor("SELECT tipo FROM abasto.conversacion WHERE id = %(c)s", c=r.json()["conversacion_id"])
    assert tipo == "onboarding"
    # «Guardar» de la tarjeta: la web llama el PATCH con la sesión de la persona.
    guardado = _patch(cuentas, cab, proveedor, tarjeta["revision"], {**tarjeta["cambios"], "origen": "abastin_confirmado"})
    assert guardado.status_code == 200 and guardado.json()["plazo_declarado_dias_corridos"] == 7
    _falso(cuentas, "ver_faltantes_proveedor", {"proveedor_id": str(proveedor)})
    faltan = json.loads(cuentas.cliente.post("/api/v1/abastin/mensajes", json=pregunta, headers=cab).json()["texto"])
    # Nadie dijo el monto mínimo: guardar otros datos no lo da por respondido.
    assert [f["campo"] for f in faltan["faltantes"]] == ["canal", "monto_minimo", "contacto", "dias_despacho"]


@pytest.mark.bd
def test_otra_empresa_no_ve_ni_cambia_la_ficha(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ficha A", "fichaa@abasto.test")
    proveedor = _id(cuentas, empresa)
    _, otra = _empresa(cuentas, "Ficha B", "fichab@abasto.test")
    antes = _huella(cuentas, empresa)
    assert cuentas.cliente.get(f"/api/v1/proveedores/{proveedor}/ficha", headers=otra).status_code == 404
    assert _patch(cuentas, otra, proveedor, 1, {"forma_envio": "retiro"}).status_code == 404
    url = f"/api/v1/proveedores/{proveedor}/frecuencia/aceptar"
    assert cuentas.cliente.post(url, headers={**otra, "If-Match": '"1"'}).status_code == 404
    quitar = f"/api/v1/proveedores/{proveedor}/productos/{_producto(cuentas, empresa, 'A1')}/quitar"
    assert cuentas.cliente.post(quitar, headers=otra).status_code == 404
    for herramienta, entrada in (
        ("ver_faltantes_proveedor", {"proveedor_id": str(proveedor)}),
        ("proponer_datos_proveedor", {"proveedor_id": str(proveedor), "respuestas": {"forma_envio": "retiro"}}),
    ):
        _falso(cuentas, herramienta, entrada)
        r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Hola"}, headers=otra)
        assert json.loads(r.json()["texto"]) == {"error": "No encontré ese proveedor."}
    pregunta = {"texto": "Hola", "proveedor_id": str(proveedor)}
    assert cuentas.cliente.post("/api/v1/abastin/mensajes", json=pregunta, headers=otra).status_code == 404
    assert _huella(cuentas, empresa) == antes


@pytest.mark.bd
def test_gratis_optimiza_solo_los_proveedores_del_limite(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Ficha Limite", "fichalimite@abasto.test")
    segundo = _xlsx(["Código proveedor", "Razón social", "Lead time"], [["PV2", "Proveedor Dos", 5]])
    assert _subir(cuentas, cab, "proveedores", segundo)["aceptada"]
    _calcular(cuentas, cab)
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET limites_propios = limites_propios || '{\"limite_proveedores\": 1}'::jsonb "
        "WHERE empresa_id = %(e)s AND hasta IS NULL",
        e=empresa,
    )
    uno, dos = _ficha(cuentas, cab, _id(cuentas, empresa)), _ficha(cuentas, cab, _id(cuentas, empresa, "PV2"))
    assert uno["en_plan"] is True and uno["frecuencia"] is not None  # PV1 es el de mayor compra
    assert dos["en_plan"] is False and dos["frecuencia"] is None
    assert dos["aviso_plan"] == "Tu plan gratis optimiza 1 proveedores. Los demás se guardan y siguen en tus sugerencias."
    # Se edita igual.
    assert _patch(cuentas, cab, UUID(dos["id"]), dos["revision"], {"forma_envio": "retiro"}).status_code == 200
    lista = {p["codigo"]: p["en_plan"] for p in cuentas.cliente.get("/api/v1/proveedores", headers=cab).json()}
    assert lista == {"PV1": True, "PV2": False}
    # La ayuda de Abasto para el que no entra va como conversación normal y la herramienta lo dice.
    _falso(cuentas, "ver_faltantes_proveedor", {"proveedor_id": dos["id"]})
    r = cuentas.cliente.post("/api/v1/abastin/mensajes", json={"texto": "Hola", "proveedor_id": dos["id"]}, headers=cab)
    assert json.loads(r.json()["texto"])["error"].startswith("Tu plan gratis optimiza 1 proveedores")
    assert cuentas.valor("SELECT tipo FROM abasto.conversacion WHERE id = %(c)s", c=r.json()["conversacion_id"]) == "asesor"
