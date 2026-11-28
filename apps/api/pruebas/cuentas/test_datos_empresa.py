"""Descargar los datos de la empresa y pedir o cancelar su borrado, por las rutas (06 RF-SEG-032; 01 RF-PLAT-081 y 082)."""

import csv
import io
import zipfile
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

import psycopg
import pytest

from abasto_api.trabajos.correos_ciclo import ArgumentosEvento, envios_del_evento

_RUTA = "/api/v1/empresa"
_NOMBRE_A = "Ferretería Prueba Uno SpA"


@pytest.fixture
def dos(cuentas: Any) -> dict[str, Any]:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, _NOMBRE_A)
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba")
    b = cuentas.empresa(beto, "Distribuidora Prueba Dos SpA")
    carla = cuentas.persona("carla@abasto.test", "Carla Prueba")
    cuentas.miembro(a, carla, "comprador")
    sara = cuentas.persona("sara@abasto.test", "Sara Prueba", super_admin=True)
    return {"ana": ana, "a": a, "beto": beto, "b": b, "carla": carla, "sara": sara}


def _pedir(cuentas: Any, ruta: str, cabeceras: dict[str, str], cuerpo: object = None, revision: int | None = None) -> Any:
    extra = {} if revision is None else {"If-Match": f'"{revision}"'}
    return cuentas.cliente.post(ruta, json=cuerpo, headers=cabeceras | extra)


def _revision(cuentas: Any, empresa_id: UUID) -> int:
    return int(cuentas.valor("SELECT revision FROM abasto.empresa WHERE id = %(e)s", e=empresa_id))


def _vencer(cuentas: Any, empresa_id: UUID, horas: int = 0) -> None:
    """Pasa el plazo. Sin disparadores: en la base nadie puede adelantar la fecha."""
    with psycopg.connect(cuentas.base.admin, autocommit=True) as con, con.transaction():
        con.execute("SET LOCAL session_replication_role = replica")
        con.execute(
            "UPDATE abasto.empresa SET eliminacion_programada_en = now() - make_interval(secs => %s) WHERE id = %s",
            (1 + horas * 3600, empresa_id),
        )


def _solicitar(cuentas: Any, dos: dict[str, Any], nombre: str = _NOMBRE_A) -> Any:
    return _pedir(
        cuentas,
        f"{_RUTA}/solicitar_eliminacion",
        cuentas.cabeceras(dos["ana"], dos["a"]),
        {"confirmacion_nombre": nombre},
        _revision(cuentas, dos["a"]),
    )


def _codigo(r: Any) -> str:
    return str(r.json()["error"]["codigo"])


def _csvs(contenido: bytes) -> dict[str, list[dict[str, str]]]:
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        assert z.testzip() is None
        salida = {}
        for nombre in z.namelist():
            crudo = z.read(nombre)
            assert crudo.startswith(b"\xef\xbb\xbf"), nombre
            if nombre.endswith(".csv"):
                salida[nombre] = list(csv.DictReader(io.StringIO(crudo.decode("utf-8-sig")), delimiter=";"))
        return salida


# ------------------------------------------------------------------------------------------------------------- exportación


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-032.CA1", "RF-SEG-032.CA4", "RF-SEG-016.CA1")
def test_la_exportacion_trae_lo_de_a_sin_secretos_ni_nada_de_b(cuentas: Any, dos: dict[str, Any]) -> None:
    for empresa, marca in ((dos["a"], "DEA"), (dos["b"], "DEB")):
        cuentas.ejecutar(
            "INSERT INTO abasto.producto (empresa_id, codigo, descripcion, unidad_base) VALUES (%(e)s, %(c)s, %(d)s, 'unidad')",
            e=empresa,
            c=f"P-{marca}",
            d='=HYPERLINK("http://x","y")',
        )
        cuentas.ejecutar(
            "INSERT INTO abasto.invitacion (empresa_id, correo, rol, estado, vence_en, token_hash, invitada_por) "
            "VALUES (%(e)s, %(m)s, 'comprador', 'pendiente', now() + interval '7 days', %(t)s, %(u)s)",
            e=empresa,
            m=f"invitada-{marca.lower()}@abasto.test",
            t=f"HUELLA-{marca}",
            u=dos["ana"].usuario_id if marca == "DEA" else dos["beto"].usuario_id,
        )
    r = _pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(dos["ana"], dos["a"]))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip" and r.headers["cache-control"] == "no-store"
    assert "attachment" in r.headers["content-disposition"] and int(r.headers["content-length"]) == len(r.content)
    datos = _csvs(r.content)
    assert [f["codigo"] for f in datos["producto.csv"]] == ["P-DEA"]
    assert datos["producto.csv"][0]["descripcion"] == '\'=HYPERLINK("http://x","y")'
    assert {f["correo"] for f in datos["equipo.csv"]} == {"ana@abasto.test", "carla@abasto.test"}
    assert [f["correo"] for f in datos["invitacion.csv"]] == ["invitada-dea@abasto.test"]
    assert "token_hash" not in datos["invitacion.csv"][0]
    assert [f["nombre_fantasia"] for f in datos["empresa.csv"]] == [_NOMBRE_A]
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        todo = "\n".join(z.read(n).decode("utf-8-sig") for n in z.namelist())
    for ajeno in (
        str(dos["b"]),
        str(dos["beto"].usuario_id),
        "beto@abasto.test",
        "DEB",
        "Prueba Dos",
        "HUELLA-",
        "valor-de-prueba",
    ):
        assert ajeno not in todo, ajeno
    (fila,) = [f for f in cuentas.auditoria(dos["a"]) if f.accion == "exportacion.generada"]
    assert fila.actor_usuario_id == dos["ana"].usuario_id
    assert fila.detalle["tipo"] == "empresa_completa" and fila.detalle["filas"]["producto.csv"] == 1
    assert "reautenticado_en" in fila.detalle and "ip_origen" in fila.detalle
    assert [f for f in cuentas.auditoria(dos["b"]) if f.accion == "exportacion.generada"] == []


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-032.CA1", "RF-SEG-012.CA1")
def test_exportar_es_solo_del_administrador_reautenticado_y_de_su_empresa(cuentas: Any, dos: dict[str, Any]) -> None:
    ruta = f"{_RUTA}/exportar"
    assert _codigo(_pedir(cuentas, ruta, cuentas.cabeceras(dos["carla"], dos["a"]))) == "SIN_PERMISO"
    assert _codigo(_pedir(cuentas, ruta, cuentas.cabeceras(dos["ana"], dos["b"]))) == "SIN_EMPRESA_ACTIVA"
    assert _codigo(_pedir(cuentas, ruta, cuentas.cabeceras(dos["sara"], dos["a"]))) == "SIN_PERMISO"
    r = _pedir(cuentas, ruta, cuentas.cabeceras(dos["ana"], dos["a"], reautenticado_hace=timedelta(minutes=11)))
    assert (r.status_code, _codigo(r)) == (403, "REAUTENTICACION_REQUERIDA")
    assert [f for f in cuentas.auditoria(dos["a"]) if f.accion == "exportacion.generada"] == []
    # La empresa nunca sale del cuerpo ni de la ruta: pedir la de B se rechaza.
    r = cuentas.cliente.post(f"{ruta}?empresa_id={dos['b']}", headers=cuentas.cabeceras(dos["ana"], dos["a"]))
    assert r.status_code == 422


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-032.CA2", "RF-PLAT-081.CA6")
def test_se_exporta_tambien_por_eliminar_y_con_la_prueba_vencida(cuentas: Any, dos: dict[str, Any]) -> None:
    cuentas.cambiar_plan(dos["a"], "prueba", vence_en=(datetime.now(UTC) - timedelta(days=1)).isoformat())
    assert _pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(dos["ana"], dos["a"])).status_code == 200
    assert _solicitar(cuentas, dos).status_code == 200
    r = _pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(dos["ana"], dos["a"]))
    assert r.status_code == 200 and "empresa.csv" in _csvs(r.content)
    assert _codigo(_pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(dos["carla"], dos["a"]))) == "EMPRESA_POR_ELIMINAR"


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-017.CA2")
def test_exportar_tiene_limite_de_tasa(cuentas: Any, dos: dict[str, Any]) -> None:
    cuentas.fijar_configuracion("tasa_exportaciones_por_hora", 1)
    assert _pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(dos["ana"], dos["a"])).status_code == 200
    assert _pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(dos["ana"], dos["a"])).status_code == 429


# ------------------------------------------------------------------------------------------------------- pedir el borrado


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-081.CA1", "RF-PLAT-081.CA2", "RF-PLAT-080.CA8")
def test_pedir_el_borrado(cuentas: Any, dos: dict[str, Any]) -> None:
    r = cuentas.cliente.get(f"{_RUTA}/eliminacion", headers=cuentas.cabeceras(dos["ana"], dos["a"]))
    assert r.status_code == 200 and r.json()["gracia_dias"] == 14 and r.json()["respaldo_dias"] == 30
    assert r.json()["puede_cancelar"] is False
    r = _solicitar(cuentas, dos)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "por_eliminar" and r.json()["puede_cancelar"] is True
    estado, antes, tipo, por, dias = cuentas.fila(
        "SELECT estado, estado_antes_de_eliminar, eliminacion_pedida_por_tipo, eliminacion_pedida_por, "
        "eliminacion_programada_en - eliminacion_pedida_en FROM abasto.empresa WHERE id = %(e)s",
        e=dos["a"],
    )
    assert (estado, antes, tipo, por, dias) == (
        "por_eliminar",
        "activa",
        "administrador",
        dos["ana"].usuario_id,
        timedelta(days=14),
    )
    assert cuentas.valor("SELECT estado FROM abasto.empresa WHERE id = %(e)s", e=dos["b"]) == "activa"
    (fila,) = [f for f in cuentas.auditoria(dos["a"]) if f.accion == "empresa.borrado_programado"]
    assert "reautenticado_en" in fila.detalle
    assert cuentas.filas("SELECT tipo, estado FROM abasto.alerta_plataforma WHERE empresa_id = %(e)s", e=dos["a"]) == [
        ("borrado_solicitado", "abierta")
    ]
    # Nadie de la empresa entra; el Administrador solo ve la pantalla de cancelación.
    for persona in (dos["ana"], dos["carla"]):
        assert _codigo(cuentas.cliente.get(_RUTA, headers=cuentas.cabeceras(persona, dos["a"]))) == "EMPRESA_POR_ELIMINAR"
    assert _codigo(_solicitar(cuentas, dos)) == "EMPRESA_POR_ELIMINAR"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-081.CA3", "RF-PLAT-081.CA5", "RF-SEG-012.CA2")
def test_rechazos_al_pedir_el_borrado(cuentas: Any, dos: dict[str, Any]) -> None:
    ruta = f"{_RUTA}/solicitar_eliminacion"
    cuerpo = {"confirmacion_nombre": _NOMBRE_A}
    rev = _revision(cuentas, dos["a"])
    for nombre in (_NOMBRE_A.lower(), f"{_NOMBRE_A} ", "Distribuidora Prueba Dos SpA"):
        r = _solicitar(cuentas, dos, nombre)
        assert (r.status_code, _codigo(r)) == (422, "NOMBRE_NO_COINCIDE")
    assert _codigo(_pedir(cuentas, ruta, cuentas.cabeceras(dos["carla"], dos["a"]), cuerpo, rev)) == "SIN_PERMISO"
    assert _codigo(_pedir(cuentas, ruta, cuentas.cabeceras(dos["beto"], dos["a"]), cuerpo, rev)) == "SIN_EMPRESA_ACTIVA"
    viejo = cuentas.cabeceras(dos["ana"], dos["a"], reautenticado_hace=timedelta(minutes=11))
    assert _codigo(_pedir(cuentas, ruta, viejo, cuerpo, rev)) == "REAUTENTICACION_REQUERIDA"
    assert _pedir(cuentas, ruta, cuentas.cabeceras(dos["ana"], dos["a"]), cuerpo, rev + 7).status_code == 412
    assert _pedir(cuentas, ruta, cuentas.cabeceras(dos["ana"], dos["a"]), cuerpo).status_code == 428
    assert cuentas.valor("SELECT count(*) FROM abasto.empresa WHERE estado <> 'activa'") == 0


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-080.CA5")
def test_pedir_el_borrado_corta_el_soporte(cuentas: Any, dos: dict[str, Any]) -> None:
    acceso = cuentas._acceso_de_soporte(dos["sara"], dos["a"], "lectura")
    assert _solicitar(cuentas, dos).status_code == 200
    assert cuentas.valor("SELECT estado FROM abasto.acceso_soporte WHERE id = %(a)s", a=acceso) == "revocado"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-081.CA4")
async def test_el_correo_del_borrado_va_a_los_administradores(cuentas: Any, dos: dict[str, Any]) -> None:
    from abasto_api.bd.adaptador import sesion_de_empresa
    from abasto_api.trabajos.contexto import contexto_de_trabajo

    cuentas.llevar_empresa_a(dos["a"], "por_eliminar")

    async def envios(evento: Literal["borrado_programado", "borrado_cancelado"]) -> list[Any]:
        argumentos = ArgumentosEvento(
            v=1, evento=evento, empresa_id=dos["a"], referencia_id=dos["a"], ocurrido_en=datetime.now(UTC), traza_id="t"
        )
        async with sesion_de_empresa(cuentas.motor_api, contexto_de_trabajo(dos["a"], "t", None)) as sesion:
            return await envios_del_evento(sesion, argumentos, "https://abasto.test")

    (envio,) = await envios("borrado_programado")
    assert envio.destinatario == "ana@abasto.test" and envio.datos["enlace"] == "https://abasto.test/empresa-por-eliminar"
    assert await envios("borrado_cancelado") == []  # ya no es cierto: sigue por eliminar


# --------------------------------------------------------------------------------------------------------------- cancelar


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-082.CA1", "RF-PLAT-082.CA2")
def test_cancelar_dentro_del_plazo(cuentas: Any, dos: dict[str, Any]) -> None:
    assert _solicitar(cuentas, dos).status_code == 200
    ruta = f"{_RUTA}/cancelar_eliminacion"
    rev = _revision(cuentas, dos["a"])
    assert _codigo(_pedir(cuentas, ruta, cuentas.cabeceras(dos["carla"], dos["a"]), None, rev)) == "EMPRESA_POR_ELIMINAR"
    assert _codigo(_pedir(cuentas, ruta, cuentas.cabeceras(dos["beto"], dos["a"]), None, rev)) == "SIN_EMPRESA_ACTIVA"
    r = _pedir(cuentas, ruta, cuentas.cabeceras(dos["ana"], dos["a"]), None, rev)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "activa" and r.json()["eliminacion_programada_en"] is None
    assert cuentas.fila(
        "SELECT estado_antes_de_eliminar, eliminacion_pedida_por, eliminacion_pedida_por_tipo, eliminacion_pedida_en "
        "FROM abasto.empresa WHERE id = %(e)s",
        e=dos["a"],
    ) == (None, None, None, None)
    assert "empresa.borrado_cancelado" in [f.accion for f in cuentas.auditoria(dos["a"])]
    assert cuentas.filas("SELECT estado FROM abasto.alerta_plataforma WHERE empresa_id = %(e)s", e=dos["a"]) == [("atendida",)]
    assert cuentas.cliente.get(_RUTA, headers=cuentas.cabeceras(dos["ana"], dos["a"])).status_code == 200


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA5", "RF-PLAT-082.CA2", "RF-SEG-032.CA4")
def test_con_una_version_nueva_sin_aceptar_se_exporta_y_se_cancela_pero_no_se_pide(cuentas: Any, dos: dict[str, Any]) -> None:
    assert _solicitar(cuentas, dos).status_code == 200
    cuentas.ejecutar("UPDATE abasto.usuario SET terminos_version = '0'")
    cab = cuentas.cabeceras(dos["ana"], dos["a"])
    assert _pedir(cuentas, f"{_RUTA}/exportar", cab).status_code == 200
    vista = cuentas.cliente.get(f"{_RUTA}/eliminacion", headers=cab)
    assert vista.status_code == 200 and vista.json()["puede_cancelar"] is True
    ruta = f"{_RUTA}/cancelar_eliminacion"
    # Los demás controles siguen: ni otra empresa, ni otro rol.
    ajeno = cuentas.cabeceras(dos["beto"], dos["a"])
    assert _codigo(_pedir(cuentas, ruta, ajeno, None, vista.json()["revision"])) == "SIN_EMPRESA_ACTIVA"
    assert _codigo(_pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(dos["carla"], dos["a"]))) == "EMPRESA_POR_ELIMINAR"
    r = _pedir(cuentas, ruta, cuentas.cabeceras(dos["ana"], dos["a"]), None, vista.json()["revision"])
    assert r.status_code == 200 and r.json()["estado"] == "activa"
    assert _pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(dos["ana"], dos["a"])).status_code == 200
    assert _codigo(_pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(dos["carla"], dos["a"]))) == "SIN_PERMISO"
    assert _codigo(_solicitar(cuentas, dos)) == "TERMINOS_PENDIENTES"
    assert _codigo(cuentas.cliente.get(_RUTA, headers=cuentas.cabeceras(dos["ana"], dos["a"]))) == "TERMINOS_PENDIENTES"


@pytest.mark.bd
@pytest.mark.criterio("RF-API-002.CA5", "RF-PLAT-012", "RF-PLAT-082.CA2", "RF-SEG-032.CA4")
def test_con_terminos_pendientes_se_exporta_y_se_cancela_en_cada_empresa_que_administra(
    cuentas: Any, dos: dict[str, Any]
) -> None:
    """Spec 2026-11-27-terminos: quien administra varias empresas no queda limitado a la activa o la sugerida."""
    ana, beto = dos["ana"], dos["beto"]
    cuentas.miembro(dos["b"], ana, "administrador")
    c = cuentas.empresa(cuentas.persona("dora@abasto.test", "Dora Prueba"), "Comercial Prueba Tres SpA")
    cuentas.miembro(c, ana, "comprador")
    pedido = _pedir(
        cuentas,
        f"{_RUTA}/solicitar_eliminacion",
        cuentas.cabeceras(beto, dos["b"]),
        {"confirmacion_nombre": "Distribuidora Prueba Dos SpA"},
        _revision(cuentas, dos["b"]),
    )
    assert pedido.status_code == 200
    cuentas.ejecutar("UPDATE abasto.usuario SET terminos_version = '0'")

    # La empresa activa (A) y la otra que administra (B, por eliminar), cada una con el token de esa empresa.
    assert _pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(ana, dos["a"])).status_code == 200
    en_b = cuentas.cabeceras(ana, dos["b"])
    assert _pedir(cuentas, f"{_RUTA}/exportar", en_b).status_code == 200
    vista = cuentas.cliente.get(f"{_RUTA}/eliminacion", headers=en_b)
    assert vista.status_code == 200 and vista.json()["puede_cancelar"] is True
    r = _pedir(cuentas, f"{_RUTA}/cancelar_eliminacion", en_b, None, vista.json()["revision"])
    assert r.status_code == 200 and r.json()["estado"] == "activa"
    assert "empresa.borrado_cancelado" in [f.accion for f in cuentas.auditoria(dos["b"])]
    assert "exportacion.generada" in [f.accion for f in cuentas.auditoria(dos["b"])]

    # Donde es Compradora no exporta, y en una empresa ajena no entra; lo demás sigue pidiendo los términos.
    assert _codigo(_pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(ana, c))) == "SIN_PERMISO"
    assert _codigo(_pedir(cuentas, f"{_RUTA}/exportar", cuentas.cabeceras(beto, c))) == "SIN_EMPRESA_ACTIVA"
    assert _codigo(cuentas.cliente.get(_RUTA, headers=en_b)) == "TERMINOS_PENDIENTES"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-082.CA4")
def test_no_se_cancela_vencido_el_plazo(cuentas: Any, dos: dict[str, Any]) -> None:
    assert _solicitar(cuentas, dos).status_code == 200
    _vencer(cuentas, dos["a"])
    rev = _revision(cuentas, dos["a"])
    for persona, ruta, empresa in (
        (dos["ana"], f"{_RUTA}/cancelar_eliminacion", dos["a"]),
        (dos["sara"], f"/api/v1/plataforma/empresas/{dos['a']}/cancelar_eliminacion", None),
    ):
        r = _pedir(cuentas, ruta, cuentas.cabeceras(persona, empresa), None, rev)
        assert (r.status_code, _codigo(r)) == (409, "TRANSICION_NO_PERMITIDA")
        assert r.json()["error"]["mensaje"] == "El plazo para cancelar terminó."


# ------------------------------------------------------------------------------------------------------------------ panel


@pytest.mark.bd
@pytest.mark.criterio("RF-ADM-021.CA1", "RF-ADM-021.CA2", "RF-ADM-021.CA3", "RF-PLAT-082.CA3")
def test_el_panel_programa_y_cancela(cuentas: Any, dos: dict[str, Any]) -> None:
    cuentas.llevar_empresa_a(dos["a"], "suspendida")
    base = f"/api/v1/plataforma/empresas/{dos['a']}"
    cuerpo = {
        "confirmacion_nombre": _NOMBRE_A,
        "motivo": "La Administradora perdió su acceso",
        "referencia_pedido_escrito": "PED-20261120-01",
    }

    def pedir(accion: str, datos: object = None, persona: Any = None, **k: Any) -> Any:
        return _pedir(
            cuentas,
            f"{base}/{accion}",
            cuentas.cabeceras(persona or dos["sara"], None if persona is None else dos["a"], **k),
            datos,
            _revision(cuentas, dos["a"]),
        )

    assert _codigo(pedir("solicitar_eliminacion", cuerpo, dos["ana"])) == "SIN_PERMISO"
    assert _codigo(pedir("solicitar_eliminacion", cuerpo | {"confirmacion_nombre": "Otra"})) == "NOMBRE_NO_COINCIDE"
    assert pedir("solicitar_eliminacion", cuerpo | {"referencia_pedido_escrito": "correo de Ana"}).status_code == 422
    r = pedir("solicitar_eliminacion", cuerpo, reautenticado_hace=timedelta(minutes=11))
    assert _codigo(r) == "REAUTENTICACION_REQUERIDA"
    r = pedir("solicitar_eliminacion", cuerpo)
    assert r.status_code == 200 and r.json()["estado"] == "por_eliminar", r.text
    ficha = cuentas.cliente.get(base, headers=cuentas.cabeceras(dos["sara"])).json()
    assert ficha["empresa"]["estado"] == "por_eliminar" and ficha["empresa"]["eliminacion_programada_en"]
    assert "empresa.borrado_programado" in [h["accion"] for h in ficha["historia"]]
    (detalle,) = cuentas.fila(
        "SELECT detalle FROM abasto.auditoria WHERE accion = 'empresa.borrado_programado' AND empresa_id IS NULL"
    )
    assert detalle["referencia_pedido_escrito"] == cuerpo["referencia_pedido_escrito"]

    # La empresa estaba suspendida: su Administrador no puede saltarse la suspensión.
    r = _pedir(
        cuentas, f"{_RUTA}/cancelar_eliminacion", cuentas.cabeceras(dos["ana"], dos["a"]), None, _revision(cuentas, dos["a"])
    )
    assert (r.status_code, _codigo(r)) == (409, "TRANSICION_NO_PERMITIDA")
    r = pedir("cancelar_eliminacion")
    assert r.status_code == 200 and r.json()["estado"] == "suspendida", r.text
    assert cuentas.fila("SELECT estado, motivo_suspension FROM abasto.empresa WHERE id = %(e)s", e=dos["a"]) == (
        "suspendida",
        "otro",
    )
    assert cuentas.valor("SELECT estado FROM abasto.empresa WHERE id = %(e)s", e=dos["b"]) == "activa"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-081.CA2")
def test_repetir_la_misma_solicitud_no_reprograma(cuentas: Any, dos: dict[str, Any]) -> None:
    cabeceras = cuentas.cabeceras(dos["ana"], dos["a"]) | {"If-Match": f'"{_revision(cuentas, dos["a"])}"'}
    cuerpo = {"confirmacion_nombre": _NOMBRE_A}
    primera = cuentas.cliente.post(f"{_RUTA}/solicitar_eliminacion", json=cuerpo, headers=cabeceras)
    assert primera.status_code == 200
    segunda = cuentas.cliente.post(f"{_RUTA}/cancelar_eliminacion", headers=cabeceras)  # otra ruta con la misma clave
    assert segunda.status_code in (409, 422)
    assert cuentas.valor("SELECT count(*) FROM abasto.auditoria WHERE accion = 'empresa.borrado_programado'") == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-028.CA1", "RF-SEG-028.CA6")
def test_abrir_el_panel_avisa_de_un_borrado_atrasado_sin_el_trabajador(cuentas: Any, dos: dict[str, Any]) -> None:
    assert _solicitar(cuentas, dos).status_code == 200
    _vencer(cuentas, dos["a"], horas=25)
    r = cuentas.cliente.get("/api/v1/plataforma/empresas", headers=cuentas.cabeceras(dos["sara"]))
    assert r.status_code == 200
    tipos = cuentas.filas("SELECT tipo FROM abasto.alerta_plataforma WHERE empresa_id = %(e)s ORDER BY tipo", e=dos["a"])
    assert tipos == [("borrado_fallido",), ("borrado_solicitado",)]


@pytest.mark.bd
def test_la_sesion_que_apuntaba_a_la_empresa_eliminada_no_abre_nada_suyo(cuentas: Any, dos: dict[str, Any]) -> None:
    """Aunque la sesión o el token todavía nombren la empresa, la API responde sin empresa activa y ofrece la otra."""
    cuentas.miembro(dos["b"], dos["carla"], "comprador")
    cabeceras = cuentas.cabeceras(dos["carla"], dos["a"])
    from utiles_auth import llevar_empresa_a_estado  # noqa: PLC0415

    llevar_empresa_a_estado(cuentas._admin, dos["a"], "eliminada")
    r = cuentas.cliente.get("/api/v1/sesion", headers=cabeceras)
    assert r.status_code == 200 and r.json()["empresa_activa"] is None
    assert r.json()["empresa_sugerida_id"] == str(dos["b"])
    assert [e["empresa_id"] for e in r.json()["empresas"]] == [str(dos["b"])]
    assert _codigo(cuentas.cliente.get("/api/v1/sucursales", headers=cabeceras)) == "SIN_EMPRESA_ACTIVA"


@pytest.mark.bd
def test_la_fecha_que_se_muestra_respeta_el_piso(cuentas: Any, dos: dict[str, Any]) -> None:
    cuentas.fijar_configuracion("eliminacion_gracia_dias_corridos", 2)
    ver = cuentas.cliente.get(f"{_RUTA}/eliminacion", headers=cuentas.cabeceras(dos["ana"], dos["a"])).json()
    hecha = _solicitar(cuentas, dos).json()
    assert ver["gracia_dias"] == 7
    diferencia = datetime.fromisoformat(hecha["eliminacion_programada_en"]) - datetime.fromisoformat(
        ver["fecha_si_se_pide_ahora"]
    )
    assert abs(diferencia) < timedelta(minutes=5)
