"""GET y PATCH /api/v1/empresa: datos, RUT, auditoría y permisos (01 RF-PLAT-011)."""

import pytest
from utiles_empresa import (
    NOMBRE_A,
    NOMBRE_B,
    actualizar_empresa,
    auditoria_de,
    campos_de,
    error_de,
    nueva_empresa,
    ver_empresa,
)

CLAVES_DE_EMPRESA = {
    "id", "nombre_fantasia", "razon_social", "rut", "rubro", "sistema_ventas", "sistema_ventas_detalle",
    "estado", "origen_alta", "moneda", "zona_horaria", "idioma", "creado_en", "revision",
}  # fmt: skip


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA1")
def test_administrador_lee_la_empresa(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = ver_empresa(cuentas, ana, a)
    assert (r.status_code, r.headers["ETag"]) == (200, '"1"')
    datos = r.json()
    assert set(datos) == CLAVES_DE_EMPRESA and datos["id"] == str(a)
    assert {k: datos[k] for k in CLAVES_DE_EMPRESA - {"id", "creado_en"}} == {
        "nombre_fantasia": NOMBRE_A,
        "razon_social": None,
        "rut": None,
        "rubro": None,
        "sistema_ventas": None,
        "sistema_ventas_detalle": None,
        "estado": "activa",
        "origen_alta": "autoservicio",
        "moneda": "CLP",
        "zona_horaria": "America/Santiago",
        "idioma": "es-CL",
        "revision": 1,
    }


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA1", "RF-PLAT-011.CA2", "RF-PLAT-011.CA4")
def test_actualizar_datos_normaliza_el_rut_y_audita_antes_y_despues(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(
        cuentas,
        ana,
        a,
        1,
        {
            "razon_social": "Ferretería Prueba Uno SpA",
            "rut": "76.123.451-k",
            "rubro": "ferreteria",
            "sistema_ventas": "otro",
            "sistema_ventas_detalle": "Sistema propio",
        },
    )
    assert (r.status_code, r.headers["ETag"]) == (200, '"2"')
    assert (r.json()["rut"], r.json()["rubro"], r.json()["sistema_ventas_detalle"], r.json()["revision"]) == (
        "76123451-K",
        "ferreteria",
        "Sistema propio",
        2,
    )
    assert cuentas.valor("SELECT rut FROM abasto.empresa WHERE id = %(e)s", e=a) == "76123451-K"
    (fila,) = auditoria_de(cuentas, a, "empresa.datos_actualizados")
    assert (fila.entidad, fila.entidad_id, fila.actor_tipo) == ("empresa", a, "usuario")
    assert fila.antes["rut"] is None and fila.despues["rut"] == "76123451-K"
    assert fila.despues["rubro"] == "ferreteria" and "nombre_fantasia" not in fila.despues


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA3")
@pytest.mark.parametrize("rut", ["76123456-K", "76.123.451-0", "abc"])
def test_rut_invalido(cuentas, rut: str) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(cuentas, ana, a, 1, {"rut": rut})
    e = error_de(r)
    assert (r.status_code, e["codigo"], e["detalle"], e["mensaje"]) == (
        422,
        "RUT_INVALIDO",
        {"campo": "rut"},
        "El RUT no es válido. Revisa el dígito verificador.",
    )
    assert cuentas.valor("SELECT revision FROM abasto.empresa WHERE id = %(e)s", e=a) == 1
    assert auditoria_de(cuentas, a, "empresa.datos_actualizados") == []


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA1")
@pytest.mark.parametrize(
    ("cuerpo", "campo"),
    [
        ({"rubro": "joyeria"}, "rubro"),
        ({"sistema_ventas": "excel"}, "sistema_ventas"),
        ({"nombre_fantasia": "A"}, "nombre_fantasia"),
        ({"razon_social": "R" * 121}, "razon_social"),
        ({"sistema_ventas": "otro", "sistema_ventas_detalle": "D" * 81}, "sistema_ventas_detalle"),
    ],
)
def test_enums_y_largos(cuentas, cuerpo: dict[str, object], campo: str) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(cuentas, ana, a, 1, cuerpo)
    assert (r.status_code, error_de(r)["codigo"]) == (422, "VALIDACION")
    assert [c for c, _ in campos_de(r)] == [campo]
    if campo in ("rubro", "sistema_ventas"):
        assert campos_de(r) == [(campo, "VALOR_NO_PERMITIDO")]
    assert cuentas.valor("SELECT revision FROM abasto.empresa WHERE id = %(e)s", e=a) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA1")
def test_el_detalle_del_sistema_de_ventas_solo_va_con_otro(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(cuentas, ana, a, 1, {"sistema_ventas": "bsale", "sistema_ventas_detalle": "Algo"})
    assert (r.status_code, campos_de(r)) == (422, [("sistema_ventas_detalle", "VALOR_NO_PERMITIDO")])
    r = actualizar_empresa(cuentas, ana, a, 1, {"sistema_ventas": "otro", "sistema_ventas_detalle": "Sistema propio"})
    assert (r.status_code, r.json()["revision"]) == (200, 2)
    r = actualizar_empresa(cuentas, ana, a, 2, {"sistema_ventas": "bsale"})
    assert (r.status_code, r.json()["sistema_ventas"], r.json()["sistema_ventas_detalle"], r.json()["revision"]) == (
        200,
        "bsale",
        None,
        3,
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA6")
def test_moneda_zona_horaria_e_idioma_son_fijos(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    datos = ver_empresa(cuentas, ana, a).json()
    assert (datos["moneda"], datos["zona_horaria"], datos["idioma"]) == ("CLP", "America/Santiago", "es-CL")
    for campo, valor in (("moneda", "USD"), ("zona_horaria", "UTC"), ("idioma", "en-US")):
        r = actualizar_empresa(cuentas, ana, a, 1, {campo: valor})
        assert (r.status_code, campos_de(r)) == (422, [(campo, "CAMPO_NO_PERMITIDO")])


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA5")
def test_el_comprador_lee_y_no_edita(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, carla, "comprador")
    assert ver_empresa(cuentas, carla, a).status_code == 200
    r = actualizar_empresa(cuentas, carla, a, 1, {"rubro": "ferreteria"})
    assert (r.status_code, error_de(r)["codigo"]) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT rubro FROM abasto.empresa WHERE id = %(e)s", e=a) is None


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA5")
def test_el_encargado_no_ve_ni_edita(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    assert ver_empresa(cuentas, ana, a).status_code == 200
    s2 = cuentas.sucursal(a, "s2", "Sucursal Dos")
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    cuentas.miembro(a, beto, "encargado_sucursal", [s2])
    for r in (ver_empresa(cuentas, beto, a), actualizar_empresa(cuentas, beto, a, 1, {"rubro": "ferreteria"})):
        assert (r.status_code, error_de(r)["codigo"]) == (403, "SIN_PERMISO")
    assert cuentas.valor("SELECT rubro FROM abasto.empresa WHERE id = %(e)s", e=a) is None


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-011.CA7")
def test_dos_empresas_pueden_tener_el_mismo_rut(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    b = cuentas.empresa(carla, NOMBRE_B)
    for persona, empresa_id in ((ana, a), (carla, b)):
        assert actualizar_empresa(cuentas, persona, empresa_id, 1, {"rut": "76123451-K"}).status_code == 200
    assert cuentas.valor("SELECT count(*) FROM abasto.empresa WHERE rut = '76123451-K'") == 2
    assert cuentas.valor("SELECT nombre_fantasia FROM abasto.empresa WHERE id = %(e)s", e=a) == NOMBRE_A


@pytest.mark.bd
def test_if_match_es_obligatorio_y_se_compara_con_la_revision(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = cuentas.cliente.patch("/api/v1/empresa", json={"rubro": "otro"}, headers=cuentas.cabeceras(ana, a, con_clave=False))
    assert (r.status_code, error_de(r)["codigo"]) == (428, "REVISION_REQUERIDA")
    assert actualizar_empresa(cuentas, ana, a, 1, {"rubro": "otro"}).status_code == 200
    r = actualizar_empresa(cuentas, ana, a, 1, {"rubro": "ferreteria"})
    assert (r.status_code, error_de(r)["codigo"], error_de(r)["detalle"]) == (
        412,
        "REVISION_DESACTUALIZADA",
        {"revision_actual": 2},
    )
    assert cuentas.valor("SELECT rubro FROM abasto.empresa WHERE id = %(e)s", e=a) == "otro"


@pytest.mark.bd
def test_guardar_sin_cambios_no_escribe_ni_audita(cuentas) -> None:
    ana, a = nueva_empresa(cuentas)
    r = actualizar_empresa(cuentas, ana, a, 1, {"nombre_fantasia": NOMBRE_A})
    assert (r.status_code, r.json()["revision"]) == (200, 1)
    assert auditoria_de(cuentas, a, "empresa.datos_actualizados") == []
