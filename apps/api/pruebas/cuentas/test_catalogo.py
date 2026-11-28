"""Crear y editar productos y proveedores desde la app, sin planilla (especificación del 27-11-2026).

Las mismas validaciones y campos que la planilla, la revisión de la fila (`If-Match`), la auditoría, los límites suaves del plan,
el permiso y que el cálculo use lo creado igual que lo cargado por planilla.
"""

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from cuentas.caso_a1 import AYER, permitir_historia_corta_de
from cuentas.test_ficha_proveedor import _empresa, _ficha, _id, _producto
from cuentas.test_flujo_compra import _calcular, _subir, _xlsx


def _crear(cuentas: Any, cab: dict[str, str], recurso: str, cuerpo: dict[str, Any], clave: str | None = None) -> Any:
    return cuentas.cliente.post(f"/api/v1/{recurso}", json=cuerpo, headers={**cab, "Idempotency-Key": clave or str(uuid4())})


def _ver(cuentas: Any, cab: dict[str, str], producto: UUID | str) -> dict[str, Any]:
    r = cuentas.cliente.get(f"/api/v1/productos/{producto}", headers=cab)
    assert r.status_code == 200, r.text
    assert r.headers["ETag"] == f'"{r.json()["revision"]}"'
    datos: dict[str, Any] = r.json()
    return datos


def _patch(cuentas: Any, cab: dict[str, str], producto: UUID | str, revision: int, cuerpo: dict[str, Any]) -> Any:
    return cuentas.cliente.patch(f"/api/v1/productos/{producto}", json=cuerpo, headers={**cab, "If-Match": f'"{revision}"'})


def _cuantos(cuentas: Any, empresa: UUID, tabla: str = "producto") -> int:
    valor: int = cuentas.valor(f"SELECT count(*) FROM abasto.{tabla} WHERE empresa_id = %(e)s", e=empresa)  # noqa: S608
    return valor


def _acciones(cuentas: Any, empresa: UUID, accion: str) -> list[Any]:
    return [a for a in cuentas.auditoria(empresa) if a.accion == accion]


def _sin_id(valores: dict[str, Any] | None) -> dict[str, Any] | None:
    """La auditoría agrega el `id` de la entidad a cada lado (07 RF-BD-021.CA3)."""
    return None if valores is None else {k: v for k, v in valores.items() if k != "id"}


_NUEVO: dict[str, Any] = {
    "codigo": " c1 ",
    "descripcion": "Producto C",
    "costo_unitario_clp": 1200,
    "unidad_base": "unidad",
    "es_critico": True,
    "estado_ciclo_vida": "activo",
    "vida_util_dias_corridos": 30,
    "es_fraccionable": False,
    "es_estacional_declarado": True,
    "moq": 6,
    "multiplo": 3,
    "factor": 12,
    "unidad_compra": "caja",
}


@pytest.mark.bd
def test_crear_ver_y_listar_un_producto(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Catalogo Demo", "catalogo@abasto.test")
    proveedor = _id(cuentas, empresa)
    sin = {k: v for k, v in cab.items() if k != "Idempotency-Key"}
    sin_clave = cuentas.cliente.post("/api/v1/productos", json={**_NUEVO, "proveedor_id": str(proveedor)}, headers=sin)
    assert sin_clave.status_code == 428, sin_clave.text
    r = _crear(cuentas, cab, "productos", {**_NUEVO, "proveedor_id": str(proveedor)})
    assert r.status_code == 201, r.text
    nuevo = r.json()
    assert r.headers["Location"] == f"/api/v1/productos/{nuevo['id']}"
    assert r.headers["ETag"] == f'"{nuevo["revision"]}"'
    assert nuevo["codigo"] == "C1" and nuevo["descripcion"] == "Producto C" and nuevo["costo_unitario_clp"] == 1200
    assert (nuevo["es_critico"], nuevo["vida_util_dias_corridos"], nuevo["es_estacional_declarado"]) == (True, 30, True)
    assert (nuevo["proveedor_id"], nuevo["proveedor_codigo"], nuevo["proveedor_nombre"]) == (
        str(proveedor),
        "PV1",
        "Proveedor Uno",
    )
    assert (nuevo["moq"], nuevo["multiplo"], nuevo["factor"], nuevo["unidad_compra"]) == (6, 3, 12, "caja")
    assert nuevo["aviso_plan"] is None
    assert _ver(cuentas, cab, nuevo["id"]) == {**nuevo, "aviso_plan": None}
    fila = cuentas.fila(
        "SELECT pp.es_principal, pp.moq, pp.multiplo, pp.factor, pp.unidad_compra FROM abasto.producto_proveedor pp "
        "WHERE pp.producto_id = %(p)s AND pp.eliminado_en IS NULL",
        p=nuevo["id"],
    )
    assert fila == (True, 6, 3, 12, "caja")
    # La lista: busca por código o descripción, filtra por proveedor, crítico y estado, y ordena por código.
    lista = cuentas.cliente.get("/api/v1/productos", headers=cab)
    assert lista.status_code == 200, lista.text
    assert [p["codigo"] for p in lista.json()["datos"]] == ["A1", "B1", "C1"]
    assert lista.json()["pagina"]["total"] == 3
    fila_c1 = lista.json()["datos"][2]
    assert (fila_c1["proveedor_nombre"], fila_c1["es_critico"], fila_c1["estado_ciclo_vida"]) == ("Proveedor Uno", True, "activo")
    por = {
        "q=producto%20c": ["C1"],
        f"proveedor_id={proveedor}": ["A1", "C1"],
        "es_critico=true": ["C1"],
        "estado_ciclo_vida=descontinuado": [],
    }
    for consulta, esperado in por.items():
        r = cuentas.cliente.get(f"/api/v1/productos?{consulta}", headers=cab)
        assert r.status_code == 200, (consulta, r.text)
        assert [p["codigo"] for p in r.json()["datos"]] == esperado, consulta
    pagina = cuentas.cliente.get("/api/v1/productos?limite=2", headers=cab).json()
    siguiente = cuentas.cliente.get(f"/api/v1/productos?limite=2&cursor={pagina['pagina']['siguiente_cursor']}", headers=cab)
    assert [p["codigo"] for p in siguiente.json()["datos"]] == ["C1"]
    # El mismo código otra vez, aunque se escriba distinto, es un conflicto y no crea nada.
    repetido = _crear(cuentas, cab, "productos", {**_NUEVO, "codigo": "C1 "})
    assert repetido.status_code == 409 and "C1" in repetido.json()["error"]["mensaje"], repetido.text
    assert _cuantos(cuentas, empresa) == 3
    # Sin proveedor queda sin proveedor principal; los valores de partida son los de la planilla.
    simple = _crear(cuentas, cab, "productos", {"codigo": "D1", "descripcion": "Producto D", "costo_unitario_clp": 0})
    assert simple.status_code == 201, simple.text
    d1 = simple.json()
    assert (d1["unidad_base"], d1["estado_ciclo_vida"], d1["es_critico"], d1["proveedor_id"], d1["moq"]) == (
        "unidad",
        "activo",
        False,
        None,
        None,
    )
    creados = _acciones(cuentas, empresa, "producto.creado")
    assert [c.despues["codigo"] for c in creados] == ["C1", "D1"]
    assert creados[0].despues["proveedor_id"] == str(proveedor) and creados[0].antes is None


@pytest.mark.bd
def test_crear_producto_con_las_validaciones_de_la_planilla(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Catalogo Malo", "catalogomalo@abasto.test")
    proveedor = str(_id(cuentas, empresa))
    base = {"codigo": "Z1", "descripcion": "Producto Z", "costo_unitario_clp": 100}
    for malo in (
        {"costo_unitario_clp": -1},
        {"descripcion": "  "},
        {"codigo": "  "},
        {"codigo": "x" * 121},
        {"unidad_base": ""},
        {"vida_util_dias_corridos": 0},
        {"vida_util_dias_corridos": 1.5},
        {"estado_ciclo_vida": "reemplazado"},
        {"estado_ciclo_vida": "agotado"},
        {"proveedor_id": proveedor, "multiplo": 0},
        {"proveedor_id": proveedor, "factor": 0},
        {"proveedor_id": proveedor, "moq": -1},
        {"moq": 5},  # el mínimo es del proveedor principal: sin proveedor no hay dónde guardarlo
        {"proveedor_id": str(uuid4())},
        {"empresa_id": str(uuid4())},
    ):
        r = _crear(cuentas, cab, "productos", {**base, **malo})
        assert r.status_code == 422, (malo, r.text)
    sin_costo = {k: v for k, v in base.items() if k != "costo_unitario_clp"}
    assert _crear(cuentas, cab, "productos", sin_costo).status_code == 422
    assert _cuantos(cuentas, empresa) == 2
    assert not _acciones(cuentas, empresa, "producto.creado")


@pytest.mark.bd
def test_cambiar_producto_con_revision_y_auditoria(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Catalogo Cambios", "catalogocambios@abasto.test")
    producto = _producto(cuentas, empresa, "A1")
    antes = _ver(cuentas, cab, producto)
    assert (antes["descripcion"], antes["costo_unitario_clp"], antes["proveedor_codigo"]) == ("Producto A", 1000, "PV1")
    sin = cuentas.cliente.patch(f"/api/v1/productos/{producto}", json={"descripcion": "Otra"}, headers=cab)
    assert sin.status_code == 428
    for malo in ({"descripcion": ""}, {"descripcion": None}, {"costo_unitario_clp": -5}, {"codigo": "A9"}, {"multiplo": 0}):
        assert _patch(cuentas, cab, producto, antes["revision"], malo).status_code == 422, malo
    cambio = {
        "descripcion": "Producto A grande",
        "costo_unitario_clp": 1100,
        "es_critico": True,
        "moq": 5,
        "unidad_compra": "caja",
    }
    r = _patch(cuentas, cab, producto, antes["revision"], cambio)
    assert r.status_code == 200, r.text
    nuevo = r.json()
    assert nuevo["revision"] == antes["revision"] + 1 and r.headers["ETag"] == f'"{nuevo["revision"]}"'
    assert (nuevo["descripcion"], nuevo["costo_unitario_clp"], nuevo["es_critico"], nuevo["moq"]) == (
        "Producto A grande",
        1100,
        True,
        5,
    )
    # Con la revisión vieja no se escribe nada.
    viejo = _patch(cuentas, cab, producto, antes["revision"], {"descripcion": "Pisado"})
    assert viejo.status_code == 412 and viejo.json()["error"]["mensaje"].startswith("Alguien cambió este producto"), viejo.text
    assert _ver(cuentas, cab, producto)["descripcion"] == "Producto A grande"
    # Lo mismo de nuevo no toca la fila ni audita.
    igual = _patch(cuentas, cab, producto, nuevo["revision"], cambio)
    assert igual.status_code == 200 and igual.json()["revision"] == nuevo["revision"]
    # Cambiar solo el mínimo del proveedor principal también sube la revisión del producto.
    solo_moq = _patch(cuentas, cab, producto, nuevo["revision"], {"moq": None})
    assert solo_moq.status_code == 200 and solo_moq.json()["revision"] == nuevo["revision"] + 1
    assert solo_moq.json()["moq"] is None
    filas = _acciones(cuentas, empresa, "producto.cambiado")
    assert len(filas) == 2
    assert _sin_id(filas[0].antes) == {
        "descripcion": "Producto A",
        "costo_unitario_clp": 1000.0,
        "es_critico": False,
        "moq": None,
        "unidad_compra": None,
    }
    assert _sin_id(filas[0].despues) == {
        "descripcion": "Producto A grande",
        "costo_unitario_clp": 1100.0,
        "es_critico": True,
        "moq": 5.0,
        "unidad_compra": "caja",
    }
    # La marca de temporada sola sigue con su acción.
    ultimo = solo_moq.json()
    assert _patch(cuentas, cab, producto, ultimo["revision"], {"es_estacional_declarado": True}).status_code == 200
    assert len(_acciones(cuentas, empresa, "producto.temporada_cambiada")) == 1
    assert len(_acciones(cuentas, empresa, "producto.cambiado")) == 2


@pytest.mark.bd
def test_cambiar_el_proveedor_principal_deja_al_anterior_como_secundario(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Catalogo Principal", "catalogoprincipal@abasto.test")
    r = _crear(cuentas, cab, "proveedores", {"codigo": "PV2", "nombre": "Proveedor Dos", "plazo_declarado_dias_corridos": 4})
    assert r.status_code == 201, r.text
    dos = r.json()["id"]
    producto = _producto(cuentas, empresa, "A1")
    antes = _ver(cuentas, cab, producto)
    r = _patch(cuentas, cab, producto, antes["revision"], {"proveedor_id": dos, "multiplo": 4})
    assert r.status_code == 200, r.text
    assert (r.json()["proveedor_codigo"], r.json()["multiplo"]) == ("PV2", 4)
    filas = cuentas.filas(
        "SELECT pv.codigo, pp.es_principal FROM abasto.producto_proveedor pp JOIN abasto.proveedor pv ON pv.id = pp.proveedor_id "
        "WHERE pp.producto_id = %(p)s AND pp.eliminado_en IS NULL ORDER BY pv.codigo",
        p=producto,
    )
    assert filas == [("PV1", False), ("PV2", True)]
    # Volver al primero usa la asociación que ya tenía.
    r = _patch(cuentas, cab, producto, r.json()["revision"], {"proveedor_id": str(_id(cuentas, empresa))})
    assert r.status_code == 200, r.text
    assert cuentas.filas(
        "SELECT pv.codigo, pp.es_principal FROM abasto.producto_proveedor pp JOIN abasto.proveedor pv ON pv.id = pp.proveedor_id "
        "WHERE pp.producto_id = %(p)s AND pp.eliminado_en IS NULL ORDER BY pv.codigo",
        p=producto,
    ) == [("PV1", True), ("PV2", False)]
    assert _patch(cuentas, cab, producto, r.json()["revision"], {"proveedor_id": None}).status_code == 422


@pytest.mark.bd
def test_crear_proveedor_con_la_ficha_y_cambiar_su_nombre(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Catalogo Proveedor", "catalogoproveedor@abasto.test")
    cuerpo = {
        "codigo": " pv2 ",
        "nombre": "Proveedor Dos",
        "plazo_declarado_dias_corridos": 4,
        "costo_pedir_clp": 12000,
        "dias_pedido": [4, 1],
        "canal_pedido": "whatsapp",
        "whatsapp_pedidos": "+56 9 1234 5678",
        "contacto_nombre": "Ana Demo",
        "monto_minimo_clp": 50000,
        "moq_defecto": 2,
        "multiplo_defecto": 6,
    }
    for malo in (
        {"plazo_declarado_dias_corridos": None},
        {"plazo_declarado_dias_corridos": 400},
        {"nombre": " "},
        {"codigo": ""},
        {"whatsapp_pedidos": None},  # el canal elegido pide su dato
        {"canal_pedido": "portal", "portal_url": "https://b2b.proveedor.test"},  # Gratis no tiene portal
        {"costo_pedir_clp": -1},
        {"dias_pedido": [9]},
        {"origen": "abastin_confirmado"},
    ):
        r = _crear(cuentas, cab, "proveedores", {**cuerpo, **malo})
        assert r.status_code == 422, (malo, r.text)
    assert _cuantos(cuentas, empresa, "proveedor") == 1
    r = _crear(cuentas, cab, "proveedores", cuerpo)
    assert r.status_code == 201, r.text
    ficha = r.json()
    assert r.headers["Location"] == f"/api/v1/proveedores/{ficha['id']}/ficha"
    assert r.headers["ETag"] == f'"{ficha["revision"]}"'
    assert (ficha["codigo"], ficha["nombre"], ficha["plazo_declarado_dias_corridos"]) == ("PV2", "Proveedor Dos", 4)
    assert (ficha["costo_pedir_clp"], ficha["dias_pedido"], ficha["canal_pedido"]) == (12000, [1, 4], "whatsapp")
    assert (ficha["monto_minimo_clp"], ficha["moq_defecto"], ficha["multiplo_defecto"]) == (50000, 2, 6)
    assert {f["campo"] for f in ficha["faltantes"]} == {"contacto", "dias_despacho", "forma_envio"}
    assert _ficha(cuentas, cab, UUID(ficha["id"]))["revision"] == ficha["revision"]
    assert _crear(cuentas, cab, "proveedores", {**cuerpo, "codigo": "PV2"}).status_code == 409
    # La auditoría no guarda el contacto ni el WhatsApp: solo que hay uno.
    (creado,) = _acciones(cuentas, empresa, "proveedor.creado")
    assert creado.despues["codigo"] == "PV2" and creado.despues["costo_flete_clp"] == 12000
    assert creado.despues["tiene_whatsapp_pedidos"] is True and "whatsapp_pedidos" not in creado.despues
    assert "Ana Demo" not in str(creado.despues) and "1234" not in str(creado.despues)
    # El nombre se cambia en la ficha; el código no.
    patch = {**cab, "If-Match": f'"{ficha["revision"]}"'}
    assert cuentas.cliente.patch(f"/api/v1/proveedores/{ficha['id']}", json={"nombre": ""}, headers=patch).status_code == 422
    assert cuentas.cliente.patch(f"/api/v1/proveedores/{ficha['id']}", json={"codigo": "PV9"}, headers=patch).status_code == 422
    r = cuentas.cliente.patch(f"/api/v1/proveedores/{ficha['id']}", json={"nombre": " Proveedor Dos SpA "}, headers=patch)
    assert r.status_code == 200, r.text
    assert r.json()["nombre"] == "Proveedor Dos SpA" and r.json()["revision"] == ficha["revision"] + 1
    (cambio,) = _acciones(cuentas, empresa, "proveedor.cambiado")
    assert (_sin_id(cambio.antes), _sin_id(cambio.despues)) == ({"nombre": "Proveedor Dos"}, {"nombre": "Proveedor Dos SpA"})


@pytest.mark.bd
def test_los_limites_del_plan_avisan_y_no_bloquean(cuentas: Any) -> None:
    empresa, cab = _empresa(cuentas, "Catalogo Limite", "catalogolimite@abasto.test")
    socia = cuentas.persona("catalogosocia@abasto.test")  # el aviso del límite le llega a la otra Administradora
    cuentas.miembro(empresa, socia, "administrador")
    _calcular(cuentas, cab)
    cuentas.ejecutar(
        "UPDATE abasto.plan_asignado SET limites_propios = limites_propios || "
        '\'{"limite_productos": 3, "limite_proveedores": 1}\'::jsonb WHERE empresa_id = %(e)s AND hasta IS NULL',
        e=empresa,
    )
    tercero = _crear(cuentas, cab, "productos", {"codigo": "C1", "descripcion": "Producto C", "costo_unitario_clp": 10})
    assert tercero.status_code == 201 and tercero.json()["aviso_plan"] is None, tercero.text
    cuarto = _crear(cuentas, cab, "productos", {"codigo": "D1", "descripcion": "Producto D", "costo_unitario_clp": 10})
    assert cuarto.status_code == 201, cuarto.text
    assert cuarto.json()["aviso_plan"] == (
        "Tu plan gratis calcula 3 productos (los críticos y los que más vendes). Los demás se guardan; con Premium entran todos."
    )
    assert _cuantos(cuentas, empresa) == 4
    r = _crear(cuentas, cab, "proveedores", {"codigo": "PV2", "nombre": "Proveedor Dos", "plazo_declarado_dias_corridos": 3})
    assert r.status_code == 201, r.text
    assert r.json()["en_plan"] is False
    assert r.json()["aviso_plan"] == "Tu plan gratis optimiza 1 proveedores. Los demás se guardan y siguen en tus sugerencias."
    avisos = cuentas.filas(
        "SELECT agrupacion_clave FROM abasto.notificacion WHERE empresa_id = %(e)s AND evento = 'empresa.limite_alcanzado'",
        e=empresa,
    )
    claves = {a[0].split(":")[1] for a in avisos}
    assert claves == {"limite_productos", "limite_proveedores"}


@pytest.mark.bd
def test_crear_y_editar_piden_su_permiso(cuentas: Any) -> None:
    empresa, _cab = _empresa(cuentas, "Catalogo Permiso", "catalogopermiso@abasto.test")
    sucursal: UUID = cuentas.valor("SELECT id FROM abasto.sucursal WHERE empresa_id = %(e)s LIMIT 1", e=empresa)
    encargada = cuentas.persona("catalogoencargada@abasto.test")
    cuentas.miembro(empresa, encargada, "encargado_sucursal", [sucursal])
    enc = cuentas.cabeceras(encargada, empresa)
    nuevo = {"codigo": "C1", "descripcion": "Producto C", "costo_unitario_clp": 10}
    assert _crear(cuentas, enc, "productos", nuevo).status_code == 403
    assert _patch(cuentas, enc, _producto(cuentas, empresa, "A1"), 1, {"descripcion": "x"}).status_code == 403
    assert cuentas.cliente.get("/api/v1/productos", headers=enc).status_code == 200  # ver sí puede
    proveedor = {"codigo": "PV2", "nombre": "Proveedor Dos", "plazo_declarado_dias_corridos": 3}
    assert _crear(cuentas, enc, "proveedores", proveedor).status_code == 403
    # El Comprador edita productos pero no proveedores (permisos.py).
    compradora = cuentas.persona("catalogocompradora@abasto.test")
    cuentas.miembro(empresa, compradora, "comprador")
    com = cuentas.cabeceras(compradora, empresa)
    assert _crear(cuentas, com, "productos", nuevo).status_code == 201
    assert _crear(cuentas, com, "proveedores", proveedor).status_code == 403
    assert _cuantos(cuentas, empresa, "proveedor") == 1


def _resultado(cuentas: Any, empresa: UUID) -> list[tuple[Any, ...]]:
    filas: list[tuple[Any, ...]] = cuentas.filas(
        """
        SELECT p.codigo, pv.codigo, r.dd, r.sigma, r.plazo_dias_corridos, r.posicion_inventario, r.stock_seguridad,
               r.nivel_objetivo, r.sugerido, r.moq, r.multiplo, r.costo_unitario_clp, r.motivo, r.explicacion,
               r.revision_dias_habiles, r.proximo_dia_pedido
          FROM abasto.resultado_motor r
          JOIN abasto.producto p ON p.id = r.producto_id
          LEFT JOIN abasto.proveedor pv ON pv.id = r.proveedor_id
         WHERE r.empresa_id = %(e)s
           AND r.corrida_id = (SELECT id FROM abasto.corrida_motor WHERE empresa_id = %(e)s ORDER BY creado_en DESC LIMIT 1)
         ORDER BY p.codigo
        """,
        e=empresa,
    )
    return filas


def _hechos(cuentas: Any, cab: dict[str, str]) -> None:
    ventas = [[c, "", AYER - timedelta(days=i), (3 if i % 2 == 0 else 5) + (c == "B1")] for c in ("A1", "B1") for i in range(10)]
    assert _subir(cuentas, cab, "ventas", _xlsx(["Producto", "Local", "Fecha", "Unidades"], ventas))["aceptada"]
    permitir_historia_corta_de(cuentas, cab)
    stock = [["A1", 30, AYER], ["B1", 4, AYER]]
    assert _subir(cuentas, cab, "stock", _xlsx(["Producto", "Existencia", "Fecha"], stock))["aceptada"]


@pytest.mark.bd
def test_el_calculo_usa_lo_creado_en_la_app_igual_que_la_planilla(cuentas: Any) -> None:
    """Dos empresas con los mismos datos: una los sube por planilla y la otra los escribe en los formularios."""
    persona = cuentas.persona("catalogoplanilla@abasto.test")
    por_planilla = cuentas.empresa(persona, "Catalogo Planilla")
    cuentas.ver_historial_completo(por_planilla)
    cab_a = cuentas.cabeceras(persona, por_planilla)
    encabezados = ["Código proveedor", "Razón social", "Lead time", "MOQ", "Múltiplo", "Días de pedido", "Monto mínimo de pedido"]
    encabezados += ["Costo de pedir"]
    assert _subir(
        cuentas, cab_a, "proveedores", _xlsx(encabezados, [["PV1", "Proveedor Uno", 6, 2, 3, "lun, jue", 20000, 8000]])
    )["aceptada"]
    productos = [
        ["A1", "Producto A", 1000, "PV1", 4, 2, "caja", 6, "Sí", "Activo", 20, "No"],
        ["B1", "Producto B", 500, "", "", "", "", "", "No", "Activo", "", "Sí"],
    ]
    columnas = ["SKU", "Glosa", "Costo", "Proveedor", "MOQ", "Múltiplo", "Unidad de compra", "Factor", "Crítico", "Estado"]
    columnas += ["Vida útil (días)", "Se vende fraccionado"]
    assert _subir(cuentas, cab_a, "productos", _xlsx(columnas, productos))["aceptada"]
    _hechos(cuentas, cab_a)

    otra = cuentas.persona("catalogoformulario@abasto.test")
    por_app = cuentas.empresa(otra, "Catalogo Formulario")
    cuentas.ver_historial_completo(por_app)
    cab_b = cuentas.cabeceras(otra, por_app)
    proveedor = {
        "codigo": "PV1",
        "nombre": "Proveedor Uno",
        "plazo_declarado_dias_corridos": 6,
        "moq_defecto": 2,
        "multiplo_defecto": 3,
        "dias_pedido": [1, 4],
        "monto_minimo_clp": 20000,
        "costo_pedir_clp": 8000,
    }
    r = _crear(cuentas, cab_b, "proveedores", proveedor)
    assert r.status_code == 201, r.text
    a1 = {
        "codigo": "A1",
        "descripcion": "Producto A",
        "costo_unitario_clp": 1000,
        "proveedor_id": r.json()["id"],
        "moq": 4,
        "multiplo": 2,
        "unidad_compra": "caja",
        "factor": 6,
        "es_critico": True,
        "vida_util_dias_corridos": 20,
    }
    assert _crear(cuentas, cab_b, "productos", a1).status_code == 201
    b1 = {"codigo": "B1", "descripcion": "Producto B", "costo_unitario_clp": 500, "es_fraccionable": True}
    assert _crear(cuentas, cab_b, "productos", b1).status_code == 201
    _hechos(cuentas, cab_b)

    columnas_producto = (
        "codigo, descripcion, unidad_base, costo_unitario_clp, es_critico, estado_ciclo_vida, vida_util_dias_corridos, "
        "es_fraccionable, es_estacional_declarado"
    )
    consulta = f"SELECT {columnas_producto} FROM abasto.producto WHERE empresa_id = %(e)s ORDER BY codigo"  # noqa: S608
    assert cuentas.filas(consulta, e=por_planilla) == cuentas.filas(consulta, e=por_app)
    consulta = (
        "SELECT codigo, nombre, plazo_declarado_dias_corridos, moq_defecto, multiplo_defecto, dias_pedido, cada_dias_habiles, "
        "monto_minimo_clp, monto_minimo_respondido, costo_flete_clp, canal_pedido FROM abasto.proveedor WHERE empresa_id = %(e)s"
    )
    assert cuentas.filas(consulta, e=por_planilla) == cuentas.filas(consulta, e=por_app)
    _calcular(cuentas, cab_a)
    _calcular(cuentas, cab_b)
    planilla, app = _resultado(cuentas, por_planilla), _resultado(cuentas, por_app)
    assert [f[0] for f in planilla] == ["A1", "B1"]
    assert planilla == app


def _filas_de_la_ficha(cuentas: Any, cab: dict[str, str], proveedor: UUID | str) -> dict[str, Any]:
    return {p["codigo"]: p for p in _ficha(cuentas, cab, UUID(str(proveedor)))["productos"]}


@pytest.mark.bd
@pytest.mark.criterio("RF-API-006.CA3")
def test_lo_cambiado_desde_la_ficha_del_proveedor_no_se_pisa_desde_el_producto(cuentas: Any) -> None:
    """La pantalla del producto muestra los datos de su proveedor principal: si otra persona los cambia por la ficha del
    proveedor o por la planilla, guardar el producto con la revisión vieja da 412 y no los devuelve atrás sin aviso."""
    empresa, cab = _empresa(cuentas, "Catalogo Concurrente", "catalogoconcurrente@abasto.test")
    uno = _id(cuentas, empresa)
    producto = _producto(cuentas, empresa, "A1")
    abierto = _ver(cuentas, cab, producto)  # lo que la persona tiene en la pantalla
    formulario = {c: abierto[c] for c in ("descripcion", "costo_unitario_clp", "proveedor_id", "moq", "multiplo", "factor")}
    assert abierto["moq"] is None
    # Otra persona cambia el mínimo desde la ficha de PV1.
    fila = _filas_de_la_ficha(cuentas, cab, uno)["A1"]
    url = f"/api/v1/proveedores/{uno}/productos/{producto}"
    r = cuentas.cliente.patch(url, json={"moq": 50}, headers={**cab, "If-Match": f'"{fila["revision"]}"'})
    assert r.status_code == 200, r.text
    pisado = _patch(cuentas, cab, producto, abierto["revision"], formulario)
    assert pisado.status_code == 412, pisado.text
    assert pisado.json()["error"]["mensaje"].startswith("Alguien cambió este producto")
    ahora = _ver(cuentas, cab, producto)
    assert ahora["moq"] == 50 and pisado.json()["error"]["detalle"]["revision_actual"] == ahora["revision"]
    # Con la revisión nueva sí se guarda.
    assert _patch(cuentas, cab, producto, ahora["revision"], {"descripcion": "Producto A2"}).status_code == 200

    # Agregarlo a otro proveedor como principal (por la ficha) también: el proveedor_id viejo no lo devuelve a PV1.
    r = _crear(cuentas, cab, "proveedores", {"codigo": "PV2", "nombre": "Proveedor Dos", "plazo_declarado_dias_corridos": 4})
    dos = r.json()["id"]
    abierto = _ver(cuentas, cab, producto)
    r = cuentas.cliente.post(f"/api/v1/proveedores/{dos}/productos", json={"codigo": "A1", "es_principal": True}, headers=cab)
    assert r.status_code == 200, r.text
    viejo = _patch(cuentas, cab, producto, abierto["revision"], {"proveedor_id": str(uno), "moq": 50})
    assert viejo.status_code == 412, viejo.text
    assert _ver(cuentas, cab, producto)["proveedor_codigo"] == "PV2"

    # Quitarlo de un proveedor desde la ficha.
    abierto = _ver(cuentas, cab, producto)
    assert cuentas.cliente.post(f"/api/v1/proveedores/{dos}/productos/{producto}/quitar", headers=cab).status_code == 200
    assert _patch(cuentas, cab, producto, abierto["revision"], {"proveedor_id": dos}).status_code == 412
    assert _ver(cuentas, cab, producto)["proveedor_id"] is None

    # La planilla de productos (que cambia mínimo y principal en producto_proveedor) también sube la revisión.
    abierto = _ver(cuentas, cab, producto)
    planilla = _xlsx(["SKU", "Glosa", "Costo", "Proveedor", "MOQ"], [["A1", "Producto A2", 1000, "PV1", 7]])
    assert _subir(cuentas, cab, "productos", planilla)["aceptada"]
    assert _patch(cuentas, cab, producto, abierto["revision"], {"moq": None}).status_code == 412
    assert _ver(cuentas, cab, producto)["moq"] == 7


def _campo_fuera_de_rango(r: Any, campo: str) -> None:
    assert r.status_code == 422, r.text
    error = r.json()["error"]
    assert error["codigo"] == "VALIDACION" and error["campos"][0]["campo"] == campo, error
    assert error["campos"][0]["codigo"] == "FUERA_DE_RANGO"


@pytest.mark.bd
@pytest.mark.criterio("RF-API-003.CA4")
def test_un_numero_demasiado_grande_es_422_con_su_campo(cuentas: Any) -> None:
    """Los montos caben en numeric(16,4), las cantidades en numeric(14,4) y la vida útil en un integer: lo que no cabe es
    422 con el campo, no 500 con alerta."""
    empresa, cab = _empresa(cuentas, "Catalogo Grande", "catalogogrande@abasto.test")
    uno = str(_id(cuentas, empresa))
    base = {"codigo": "G1", "descripcion": "Producto G", "costo_unitario_clp": 100, "proveedor_id": uno}
    for campo, valor in (
        ("costo_unitario_clp", 1e20),
        ("costo_unitario_clp", 1_000_000_000_000),
        ("moq", 1e15),
        ("multiplo", 10_000_000_000),
        ("factor", 1e15),
        ("vida_util_dias_corridos", 10**12),
    ):
        _campo_fuera_de_rango(_crear(cuentas, cab, "productos", {**base, campo: valor}), campo)
    assert _cuantos(cuentas, empresa) == 2
    # Lo mayor que cabe se guarda.
    tope = {"costo_unitario_clp": 999_999_999_999.9999, "moq": 9_999_999_999.9999, "vida_util_dias_corridos": 2_147_483_647}
    r = _crear(cuentas, cab, "productos", {**base, **tope})
    assert r.status_code == 201, r.text
    producto = r.json()
    _campo_fuera_de_rango(_patch(cuentas, cab, producto["id"], producto["revision"], {"moq": 1e15}), "moq")
    _campo_fuera_de_rango(
        _patch(cuentas, cab, producto["id"], producto["revision"], {"costo_unitario_clp": 1e20}), "costo_unitario_clp"
    )

    proveedor = {"codigo": "PV2", "nombre": "Proveedor Dos", "plazo_declarado_dias_corridos": 4}
    for campo, valor in (
        ("costo_pedir_clp", 1e20),
        ("monto_minimo_clp", 1e20),
        ("moq_defecto", 1e15),
        ("multiplo_defecto", 1e15),
    ):
        _campo_fuera_de_rango(_crear(cuentas, cab, "proveedores", {**proveedor, campo: valor}), campo)
    assert _cuantos(cuentas, empresa, "proveedor") == 1
    fila = _filas_de_la_ficha(cuentas, cab, uno)["A1"]
    url = f"/api/v1/proveedores/{uno}/productos/{_producto(cuentas, empresa, 'A1')}"
    r = cuentas.cliente.patch(url, json={"moq": 1e15}, headers={**cab, "If-Match": f'"{fila["revision"]}"'})
    _campo_fuera_de_rango(r, "moq")
    assert not [a for a in cuentas.auditoria(empresa) if a.accion in ("proveedor.creado", "producto_proveedor.cambiado")]
