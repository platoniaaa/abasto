"""GET, POST y PATCH /api/v1/sucursales: lista, alta, validación, unicidad, límite y alcance (01 RF-PLAT-020)."""

import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from utiles_empresa import (
    NOMBRE_B,
    auditoria_de,
    cambiar,
    campos_de,
    crear,
    eliminar,
    empresa_con_limite_de_tres,
    error_de,
    listar,
    nueva_sucursal,
    revision_de,
)


def contar(cuentas, empresa_id, donde: str = "TRUE") -> int:
    cantidad: int = cuentas.valor(
        f"SELECT count(*) FROM abasto.sucursal WHERE empresa_id = %(e)s AND eliminado_en IS NULL AND {donde}", e=empresa_id
    )
    return cantidad


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA1", "RF-PLAT-020.CA5")
def test_la_lista_trae_las_sucursales_con_uso_y_limite(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    r = listar(cuentas, ana, a)
    assert r.status_code == 200
    (fila,) = r.json()["datos"]
    assert set(fila) == {"id", "codigo", "nombre", "rol", "vende_al_publico", "activa", "region_codigo", "creado_en", "revision"}
    assert {k: v for k, v in fila.items() if k != "creado_en"} == {
        "id": str(principal),
        "codigo": "principal",
        "nombre": "Sucursal principal",
        "rol": "sucursal",
        "vende_al_publico": True,
        "activa": True,
        "region_codigo": None,
        "revision": 1,
    }
    assert (r.json()["uso_sucursales"], r.json()["limite_sucursales"]) == (1, 3)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    b = cuentas.empresa(carla, NOMBRE_B)
    en_gratis = listar(cuentas, carla, b).json()
    assert (en_gratis["uso_sucursales"], en_gratis["limite_sucursales"]) == (1, 1)  # el botón "Agregar sucursal" va deshabilitado


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_crear_sucursal(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    r = crear(cuentas, ana, a, codigo="S2", nombre="Sucursal Dos", region_codigo="CL-RM", vende_al_publico=False)
    assert r.status_code == 201 and r.headers["ETag"] == '"1"'
    nueva = r.json()
    assert r.headers["Location"] == f"/api/v1/sucursales/{nueva['id']}"
    assert {k: nueva[k] for k in ("codigo", "nombre", "rol", "vende_al_publico", "activa", "region_codigo", "revision")} == {
        "codigo": "S2",
        "nombre": "Sucursal Dos",
        "rol": "sucursal",
        "vende_al_publico": False,
        "activa": True,
        "region_codigo": "CL-RM",
        "revision": 1,
    }
    assert cuentas.fila("SELECT codigo, rol, activa, empresa_id FROM abasto.sucursal WHERE id = %(s)s", s=nueva["id"]) == (
        "S2",
        "sucursal",
        True,
        a,
    )
    (fila,) = auditoria_de(cuentas, a, "sucursal.creada")
    assert (fila.entidad, str(fila.entidad_id), fila.antes, fila.actor_tipo) == ("sucursal", nueva["id"], None, "usuario")
    assert fila.despues["codigo"] == "S2" and fila.despues["region_codigo"] == "CL-RM"
    assert listar(cuentas, ana, a).json()["uso_sucursales"] == 2


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_crear_con_los_valores_por_defecto(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    r = crear(cuentas, ana, a, codigo="s-3_x", nombre="Sucursal Tres")
    assert (r.status_code, r.json()["vende_al_publico"], r.json()["region_codigo"], r.json()["activa"], r.json()["rol"]) == (
        201,
        True,
        None,
        True,
        "sucursal",
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
@pytest.mark.parametrize(
    ("cuerpo", "campo", "codigo"),
    [
        ({"codigo": "", "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"codigo": "A" * 21, "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"codigo": "con espacio", "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"codigo": "ñandú", "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"codigo": "a/b", "nombre": "Sucursal Dos"}, "codigo", "FORMATO_INVALIDO"),
        ({"nombre": "Sucursal Dos"}, "codigo", "REQUERIDO"),
        ({"codigo": "S2", "nombre": "A"}, "nombre", "FORMATO_INVALIDO"),
        ({"codigo": "S2", "nombre": "Sucursal Dos", "region_codigo": "CL-XX"}, "region_codigo", "VALOR_NO_PERMITIDO"),
        ({"codigo": "S2", "nombre": "Sucursal Dos", "region_codigo": "RM"}, "region_codigo", "VALOR_NO_PERMITIDO"),
    ],
)
def test_crear_valida_codigo_nombre_y_region(cuentas, cuerpo: dict[str, object], campo: str, codigo: str) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    r = crear(cuentas, ana, a, **cuerpo)
    assert (r.status_code, error_de(r)["codigo"], campos_de(r)) == (422, "VALIDACION", [(campo, codigo)])
    assert contar(cuentas, a) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA3")
def test_codigo_y_nombre_repetidos_sin_distinguir_mayusculas(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    n1 = nueva_sucursal(cuentas, ana, a, "N1", "Sucursal Norte")
    r = crear(cuentas, ana, a, codigo="n1", nombre="Otra Sucursal")
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"], e["mensaje"]) == (
        409,
        "CONFLICTO_UNICIDAD",
        {"restriccion": "sucursal_codigo"},
        "Ya hay una sucursal con ese código.",
    )
    r = crear(cuentas, ana, a, codigo="N2", nombre="SUCURSAL norte")
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"], e["mensaje"]) == (
        409,
        "CONFLICTO_UNICIDAD",
        {"restriccion": "sucursal_nombre"},
        "Ya hay una sucursal con ese nombre.",
    )
    nueva_sucursal(cuentas, ana, a, "N3", "Ñandú Centro")  # con ella la empresa llega a 3 de 3
    r = crear(cuentas, ana, a, codigo="N4", nombre="ñANDÚ centro")
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (
        409,
        "CONFLICTO_UNICIDAD",
        {"restriccion": "sucursal_nombre"},
    )  # antes que el límite
    assert cambiar(cuentas, ana, a, n1, {"activa": False}).status_code == 200
    r = crear(cuentas, ana, a, codigo="n1", nombre="Sucursal Nueva")  # una inactiva sigue ocupando su código
    assert (r.status_code, error_de(r)["detalle"]) == (409, {"restriccion": "sucursal_codigo"})
    assert contar(cuentas, a) == 3


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_gratis_no_permite_otra_sucursal(cuentas) -> None:
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    b = cuentas.empresa(carla, NOMBRE_B)
    r = crear(cuentas, carla, b, codigo="S2", nombre="Sucursal Dos")
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (
        409,
        "LIMITE_PLAN_EXCEDIDO",
        {"clave": "limite_sucursales", "limite": 1, "uso": 1},
    )
    assert contar(cuentas, b) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA2")
def test_con_limite_de_tres_la_cuarta_choca(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    for codigo in ("S2", "S3"):
        nueva_sucursal(cuentas, ana, a, codigo, f"Sucursal {codigo}")
    r = crear(cuentas, ana, a, codigo="S4", nombre="Sucursal S4")
    assert (r.status_code, error_de(r)["detalle"]) == (409, {"clave": "limite_sucursales", "limite": 3, "uso": 3})
    assert contar(cuentas, a) == 3


@pytest.mark.bd
def test_crear_exige_idempotency_key_y_la_repetida_no_duplica(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    cuerpo = {"codigo": "S2", "nombre": "Sucursal Dos"}
    sin_clave = cuentas.cliente.post("/api/v1/sucursales", json=cuerpo, headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert (sin_clave.status_code, error_de(sin_clave)["codigo"]) == (428, "IDEMPOTENCIA_REQUERIDA")
    cabeceras = cuentas.cabeceras(ana, a)
    primera = cuentas.cliente.post("/api/v1/sucursales", json=cuerpo, headers=cabeceras)
    segunda = cuentas.cliente.post("/api/v1/sucursales", json=cuerpo, headers=cabeceras)
    assert (primera.status_code, segunda.status_code, segunda.headers["Idempotency-Replayed"]) == (201, 201, "true")
    assert segunda.json() == primera.json() and contar(cuentas, a) == 2


@pytest.mark.bd
def test_el_encargado_ve_solo_sus_sucursales(cuentas) -> None:
    """Alcance por sucursal del Encargado (01 §3.5); RF-PLAT-042.CA3 lo cierra la Tarea 8."""
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    s3 = cuentas.sucursal(a, "s3", "Sucursal Tres")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    r = listar(cuentas, beto, a)
    assert [f["id"] for f in r.json()["datos"]] == [str(s2)]
    assert (r.json()["uso_sucursales"], r.json()["limite_sucursales"]) == (None, None)
    propia = cuentas.cliente.get(f"/api/v1/sucursales/{s2}", headers=cuentas.cabeceras(beto, a, con_clave=False))
    # la fixture `cuentas.sucursal` cambia el nombre después de insertar, así que su revisión no es 1
    assert (propia.status_code, propia.headers["ETag"]) == (200, f'"{revision_de(cuentas, s2)}"')
    for ajena in (principal, s3):
        r = cuentas.cliente.get(f"/api/v1/sucursales/{ajena}", headers=cuentas.cabeceras(beto, a, con_clave=False))
        assert (r.status_code, error_de(r)["codigo"]) == (404, "NO_ENCONTRADO")
    r = crear(cuentas, beto, a, codigo="S9", nombre="Sucursal Nueve")
    assert (r.status_code, error_de(r)["codigo"]) == (403, "SIN_PERMISO")


@pytest.mark.bd
def test_el_comprador_ve_y_no_administra(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, carla, "comprador")
    r = listar(cuentas, carla, a)
    assert (r.status_code, len(r.json()["datos"]), r.json()["uso_sucursales"], r.json()["limite_sucursales"]) == (200, 1, 1, 3)
    respuestas = (
        crear(cuentas, carla, a, codigo="S2", nombre="Sucursal Dos"),
        cambiar(cuentas, carla, a, principal, {"nombre": "Otro Nombre"}),
        eliminar(cuentas, carla, a, principal),
    )
    for r in respuestas:
        assert (r.status_code, error_de(r)["codigo"]) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE id = %(s)s", s=principal) == "Sucursal principal"
    assert contar(cuentas, a) == 1


@pytest.mark.bd
def test_una_sucursal_ajena_o_inexistente_da_404_sin_cambios(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    b = cuentas.empresa(carla, NOMBRE_B)
    de_b = cuentas.sucursal_principal(b)
    propia = cuentas.cliente.get(
        f"/api/v1/sucursales/{cuentas.sucursal_principal(a)}", headers=cuentas.cabeceras(ana, a, con_clave=False)
    )
    assert propia.status_code == 200
    for ajena in (de_b, uuid4()):
        r = cuentas.cliente.get(f"/api/v1/sucursales/{ajena}", headers=cuentas.cabeceras(ana, a, con_clave=False))
        assert (r.status_code, error_de(r)["codigo"]) == (404, "NO_ENCONTRADO")
        assert cambiar(cuentas, ana, a, ajena, {"nombre": "Cambiada"}, revision=1).status_code == 404
        assert eliminar(cuentas, ana, a, ajena, revision=1).status_code == 404
    assert cuentas.fila("SELECT nombre, eliminado_en FROM abasto.sucursal WHERE id = %(s)s", s=de_b) == (
        "Sucursal principal",
        None,
    )


@pytest.mark.bd
def test_filtro_activa_orden_y_busqueda(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    principal = cuentas.sucursal_principal(a)
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    cuentas.ejecutar("UPDATE abasto.sucursal SET activa = false WHERE id = %(s)s", s=s2)
    assert [f["id"] for f in listar(cuentas, ana, a, activa="true").json()["datos"]] == [str(principal)]
    assert [f["id"] for f in listar(cuentas, ana, a, activa="false").json()["datos"]] == [str(s2)]
    assert [f["codigo"] for f in listar(cuentas, ana, a, q="DOS").json()["datos"]] == ["s2"]
    assert [f["codigo"] for f in listar(cuentas, ana, a).json()["datos"]] == ["principal", "s2"]
    assert [f["codigo"] for f in listar(cuentas, ana, a, orden="-codigo").json()["datos"]] == ["s2", "principal"]
    r = listar(cuentas, ana, a, rol="sucursal")
    assert (r.status_code, campos_de(r)) == (
        422,
        [("rol", "CAMPO_NO_PERMITIDO")],
    )  # el filtro por rol llega con RF-PLAT-021 (T11-2)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA6")
def test_actualizar_nombre_region_y_venta_audita_antes_y_despues(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos", region_codigo="CL-RM", vende_al_publico=False)
    r = cambiar(cuentas, ana, a, s2, {"nombre": "Sucursal Dos Norte", "region_codigo": "CL-VS", "vende_al_publico": True})
    assert (r.status_code, r.headers["ETag"]) == (200, '"2"')
    assert (r.json()["nombre"], r.json()["region_codigo"], r.json()["vende_al_publico"], r.json()["revision"]) == (
        "Sucursal Dos Norte",
        "CL-VS",
        True,
        2,
    )
    (fila,) = auditoria_de(cuentas, a, "sucursal.actualizada")
    assert (fila.antes["nombre"], fila.despues["nombre"]) == ("Sucursal Dos", "Sucursal Dos Norte")
    assert (fila.antes["region_codigo"], fila.despues["region_codigo"]) == ("CL-RM", "CL-VS")
    assert (fila.antes["vende_al_publico"], fila.despues["vende_al_publico"]) == (False, True)
    assert "codigo" not in fila.despues
    r = cambiar(cuentas, ana, a, s2, {"region_codigo": None})
    assert (r.status_code, r.json()["region_codigo"], r.json()["revision"]) == (200, None, 3)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-020.CA4")
def test_cambiar_el_codigo_pide_confirmacion(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    r = cambiar(cuentas, ana, a, s2, {"codigo": "S9"})
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"], e["mensaje"]) == (
        409,
        "CONFIRMACION_REQUERIDA",
        {"confirmacion": "cambio_codigo", "codigo_actual": "S2", "codigo_nuevo": "S9"},
        "Desde ahora tus archivos tienen que usar el código nuevo para esta sucursal. Lo que ya cargaste se mantiene.",
    )
    assert cuentas.valor("SELECT codigo FROM abasto.sucursal WHERE id = %(s)s", s=s2) == "S2"
    r = cambiar(cuentas, ana, a, s2, {"codigo": "S9", "confirmar_cambio_codigo": True})
    assert (r.status_code, r.json()["codigo"], r.json()["revision"]) == (200, "S9", 2)
    (fila,) = auditoria_de(cuentas, a, "sucursal.actualizada")
    assert (fila.antes["codigo"], fila.despues["codigo"]) == ("S2", "S9") and "confirmar_cambio_codigo" not in fila.despues


@pytest.mark.bd
@pytest.mark.parametrize("extra", [{"prioridad_reparto": 1}, {"direccion": "Calle 1"}])  # `rol` llegó con B8 (test_red)
def test_los_campos_de_otros_bloques_no_se_aceptan_todavia(cuentas, extra: dict[str, object]) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    campo = next(iter(extra))
    r = crear(cuentas, ana, a, codigo="S3", nombre="Sucursal Tres", **extra)
    assert (r.status_code, campos_de(r)) == (422, [(campo, "CAMPO_NO_PERMITIDO")])
    r = cambiar(cuentas, ana, a, s2, extra)
    assert (r.status_code, campos_de(r)) == (422, [(campo, "CAMPO_NO_PERMITIDO")])
    assert contar(cuentas, a) == 2


@pytest.mark.bd
def test_dos_altas_a_la_vez_en_el_limite(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")  # 2 de 3: cabe una
    barrera = threading.Barrier(2)
    cabeceras = {codigo: cuentas.cabeceras(ana, a) for codigo in ("S3", "S4")}

    def alta(codigo: str) -> tuple[int, str | None]:
        barrera.wait()
        r = cuentas.cliente.post(
            "/api/v1/sucursales", json={"codigo": codigo, "nombre": f"Sucursal {codigo}"}, headers=cabeceras[codigo]
        )
        return r.status_code, r.json().get("error", {}).get("codigo")

    with ThreadPoolExecutor(2) as pool:
        resultados = sorted(pool.map(alta, ["S3", "S4"]), key=str)
    assert resultados == [(201, None), (409, "LIMITE_PLAN_EXCEDIDO")]
    assert contar(cuentas, a, "activa") == 3


@pytest.mark.bd
def test_dos_altas_con_el_mismo_nombre_a_la_vez(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    barrera = threading.Barrier(2)
    pedidos = {
        "S2": ("S2", "Sucursal Norte", cuentas.cabeceras(ana, a)),
        "S3": ("S3", "SUCURSAL NORTE", cuentas.cabeceras(ana, a)),
    }

    def alta(clave: str) -> tuple[int, str | None]:
        codigo, nombre, cabeceras = pedidos[clave]
        barrera.wait()
        r = cuentas.cliente.post("/api/v1/sucursales", json={"codigo": codigo, "nombre": nombre}, headers=cabeceras)
        return r.status_code, r.json().get("error", {}).get("codigo")

    with ThreadPoolExecutor(2) as pool:
        resultados = sorted(pool.map(alta, ["S2", "S3"]), key=str)
    assert resultados == [(201, None), (409, "CONFLICTO_UNICIDAD")]
    assert contar(cuentas, a, "lower(nombre) = 'sucursal norte'") == 1


@pytest.mark.bd
def test_if_match_obligatorio_y_revision_desactualizada(cuentas) -> None:
    ana, a = empresa_con_limite_de_tres(cuentas)
    s2 = nueva_sucursal(cuentas, ana, a, "S2", "Sucursal Dos")
    sin = cuentas.cliente.patch(
        f"/api/v1/sucursales/{s2}", json={"nombre": "Otro Nombre"}, headers=cuentas.cabeceras(ana, a, con_clave=False)
    )
    assert (sin.status_code, error_de(sin)["codigo"]) == (428, "REVISION_REQUERIDA")
    assert cambiar(cuentas, ana, a, s2, {"nombre": "Otro Nombre"}).status_code == 200
    r = cambiar(cuentas, ana, a, s2, {"nombre": "Tercero"}, revision=1)
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (
        412,
        "REVISION_DESACTUALIZADA",
        {"revision_actual": 2},
    )
    assert cuentas.valor("SELECT nombre FROM abasto.sucursal WHERE id = %(s)s", s=s2) == "Otro Nombre"
