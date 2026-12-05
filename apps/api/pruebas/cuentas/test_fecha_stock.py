"""La fecha del stock (especificación del 26-11-2026, secciones 7.3 y 7.6, tarea T3).

A mano: si el archivo no trae Fecha, la vista previa ofrece elegirla, pero no la exige: sin elegir, el stock queda con la fecha
de hoy en Chile y el resumen lo dice (decisión del fundador del 04-12-2026). El POST directo y el receptor también guardan con
la fecha de hoy. Por carpeta o URL, un archivo sin Fecha idéntico
a uno ya tomado no vuelve a guardarse como la foto de hoy. Datos sintéticos.
"""

import io
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from openpyxl import Workbook, load_workbook

from abasto_api.compras import cargas_previas, servicio
from abasto_api.conectores import servicio as conectores_servicio
from abasto_api.conectores import webhook
from abasto_api.conectores.archivo import VARIABLE_CARPETA
from abasto_api.conectores.http import ClienteGrabado

PREGUNTA = "¿De qué fecha es este stock?"
FUTURA = "La fecha no puede ser posterior a hoy."
SIN_FECHA = ["Producto", "Existencia"]
CON_FECHA = ["Producto", "Existencia", "Fecha"]
HOY = servicio.hoy()
AYER = HOY - timedelta(days=1)
ANTES = HOY - timedelta(days=5)


def _xlsx(encabezados: list[str], filas: list[list[Any]]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _ok(r: Any, estado: int = 200) -> Any:
    assert r.status_code == estado, r.text
    return r.json() if r.content else None


def _empresa(cuentas: Any, correo: str, nombre: str) -> tuple[dict[str, str], UUID]:
    persona = cuentas.persona(correo)
    empresa = cuentas.empresa(persona, nombre, plan="pago")
    cab = cuentas.cabeceras(persona, empresa)
    productos = _xlsx(["SKU", "Glosa", "Costo"], [[c, f"Producto {c}", 100] for c in ("A", "B")])
    assert _ok(cuentas.cliente.post("/api/v1/cargas/productos", content=productos, headers=cab))["aceptada"]
    return cab, empresa


def _previa(cuentas: Any, cab: dict[str, str], contenido: bytes, **opciones: Any) -> tuple[str, Any]:
    nueva = {"tipo": "stock", "nombre_archivo": "stock.xlsx", "tamano_bytes": len(contenido)}
    creada = _ok(cuentas.cliente.post("/api/v1/cargas/previas", json=nueva, headers=cab), 201)
    ruta = f"/api/v1/cargas/previas/{creada['id']}"
    _ok(cuentas.cliente.post(f"{ruta}/partes/0", content=contenido, headers=cab))
    analisis = _ok(cuentas.cliente.post(f"{ruta}/analizar", json=opciones, headers=cab))
    return ruta, analisis.get("analisis")


def _confirmar(cuentas: Any, cab: dict[str, str], ruta: str, **opciones: Any) -> Any:
    return _ok(cuentas.cliente.post(f"{ruta}/confirmar", json=opciones, headers=cab))


def _fotos(cuentas: Any, empresa: UUID) -> list[tuple[str, date, int]]:
    filas = cuentas.filas(
        "SELECT p.codigo, f.fecha_datos, f.stock_fisico FROM abasto.foto_stock f "
        "JOIN abasto.producto p ON p.id = f.producto_id WHERE f.empresa_id = %(e)s ORDER BY 1, 2",
        e=empresa,
    )
    return [(f[0], f[1], int(f[2])) for f in filas]


# --- A mano, en dos pasos --------------------------------------------------------------------------------------------------


@pytest.mark.bd
def test_sin_columna_fecha_se_ofrece_elegirla_y_sin_elegir_queda_la_de_hoy(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "pregunta@abasto.test", "Pregunta")
    ruta, analisis = _previa(cuentas, cab, _xlsx(SIN_FECHA, [["A", 3], ["B", 4]]), elige_fecha_stock=True)
    fecha = analisis["fecha_stock"]
    assert (fecha["pregunta"], fecha["maxima"], fecha["por_omision"]) == (PREGUNTA, HOY.isoformat(), HOY.isoformat())
    assert fecha["opcional"] is True and f"{HOY:%d-%m-%Y}" in fecha["aviso"]
    assert analisis["lista_para_confirmar"]
    r = _confirmar(cuentas, cab, ruta, elige_fecha_stock=True)
    assert r["confirmada"] and r["resultado"]["filas_guardadas"] == 2, r
    assert f"2 filas sin Fecha: guardamos el stock con la de hoy, {HOY:%d-%m-%Y}." in r["resultado"]["resumen"]
    assert _fotos(cuentas, empresa) == [("A", HOY, 3), ("B", HOY, 4)]


@pytest.mark.bd
def test_sin_columna_fecha_la_elegida_manda(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "elegida@abasto.test", "Elegida")
    ruta, _ = _previa(cuentas, cab, _xlsx(SIN_FECHA, [["A", 3], ["B", 4]]), elige_fecha_stock=True)
    r = _confirmar(cuentas, cab, ruta, elige_fecha_stock=True, fecha_stock=ANTES.isoformat())
    assert r["confirmada"] and r["resultado"]["filas_guardadas"] == 2, r
    assert f"2 filas sin Fecha: guardamos el stock con la que elegiste, {ANTES:%d-%m-%Y}." in r["resultado"]["resumen"]
    assert _fotos(cuentas, empresa) == [("A", ANTES, 3), ("B", ANTES, 4)]


@pytest.mark.bd
@pytest.mark.parametrize("paso", ["analizar", "confirmar"])
def test_una_fecha_futura_se_rechaza(cuentas: Any, paso: str) -> None:
    cab, empresa = _empresa(cuentas, f"futura-{paso}@abasto.test", f"Futura {paso}")
    ruta, _ = _previa(cuentas, cab, _xlsx(SIN_FECHA, [["A", 3]]), elige_fecha_stock=True)
    manana = (HOY + timedelta(days=1)).isoformat()
    r = cuentas.cliente.post(f"{ruta}/{paso}", json={"elige_fecha_stock": True, "fecha_stock": manana}, headers=cab)
    assert (r.status_code, r.json()["error"]["mensaje"]) == (422, FUTURA), r.text
    assert _ok(cuentas.cliente.get(ruta, headers=cab))["estado"] == "lista"
    assert _fotos(cuentas, empresa) == []
    assert _confirmar(cuentas, cab, ruta, elige_fecha_stock=True, fecha_stock=HOY.isoformat())["confirmada"]
    assert _fotos(cuentas, empresa) == [("A", HOY, 3)]


@pytest.mark.bd
@pytest.mark.parametrize("paso", ["analizar", "confirmar"])
def test_una_fecha_de_hace_mas_de_10_anos_se_rechaza(cuentas: Any, paso: str) -> None:
    cab, empresa = _empresa(cuentas, f"antigua-{paso}@abasto.test", f"Antigua {paso}")
    minima = HOY.replace(year=HOY.year - 10, day=min(HOY.day, 28) if HOY.month == 2 else HOY.day)
    ruta, analisis = _previa(cuentas, cab, _xlsx(SIN_FECHA, [["A", 3]]), elige_fecha_stock=True)
    aviso = f"La fecha no puede ser anterior al {minima:%d-%m-%Y}: son más de 10 años."
    assert (analisis["fecha_stock"]["minima"], analisis["fecha_stock"]["aviso_minima"]) == (minima.isoformat(), aviso)
    # El año mal escrito, el entero 0 (que se leería como 01-01-1970) y el día anterior a la mínima.
    for mala in ("0026-11-20", 0, (minima - timedelta(days=1)).isoformat()):
        r = cuentas.cliente.post(f"{ruta}/{paso}", json={"elige_fecha_stock": True, "fecha_stock": mala}, headers=cab)
        assert (r.status_code, r.json()["error"]["mensaje"]) == (422, aviso), (mala, r.text)
    assert _ok(cuentas.cliente.get(ruta, headers=cab))["estado"] == "lista"
    assert _fotos(cuentas, empresa) == []
    assert _confirmar(cuentas, cab, ruta, elige_fecha_stock=True, fecha_stock=minima.isoformat())["confirmada"]
    assert _fotos(cuentas, empresa) == [("A", minima, 3)]


@pytest.mark.parametrize(("hoy", "minima"), [(date(2026, 11, 26), date(2016, 11, 26)), (date(2028, 2, 29), date(2018, 2, 28))])
def test_la_fecha_minima_de_stock_es_10_anos_atras(hoy: date, minima: date) -> None:
    assert cargas_previas.fecha_minima_de_stock(hoy) == minima


@pytest.mark.bd
def test_con_la_columna_completa_no_pregunta_y_manda_la_del_archivo(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "columna@abasto.test", "Columna")
    ruta, analisis = _previa(cuentas, cab, _xlsx(CON_FECHA, [["A", 3, AYER], ["B", 4, ANTES]]), elige_fecha_stock=True)
    assert analisis["fecha_stock"] is None
    otra = (HOY - timedelta(days=30)).isoformat()
    assert _confirmar(cuentas, cab, ruta, elige_fecha_stock=True, fecha_stock=otra)["confirmada"]
    assert _fotos(cuentas, empresa) == [("A", AYER, 3), ("B", ANTES, 4)]


@pytest.mark.bd
def test_las_celdas_de_fecha_vacias_toman_la_elegida(cuentas: Any) -> None:
    """La plantilla trae la columna Fecha: la fecha elegida vale solo para las celdas vacías."""
    cab, empresa = _empresa(cuentas, "vacias@abasto.test", "Vacías")
    ruta, analisis = _previa(cuentas, cab, _xlsx(CON_FECHA, [["A", 3, AYER], ["B", 4, None]]), elige_fecha_stock=True)
    assert analisis["fecha_stock"]["pregunta"] == PREGUNTA
    assert _confirmar(cuentas, cab, ruta, elige_fecha_stock=True, fecha_stock=ANTES.isoformat())["confirmada"]
    assert _fotos(cuentas, empresa) == [("A", AYER, 3), ("B", ANTES, 4)]


@pytest.mark.bd
@pytest.mark.parametrize("opciones", [{}, {"elige_reemplazo": True}], ids=["publicada", "con_reemplazo"])
def test_una_web_que_no_sabe_preguntar_sigue_subiendo_stock_con_la_fecha_de_hoy(cuentas: Any, opciones: Any) -> None:
    cab, empresa = _empresa(cuentas, f"anterior{len(opciones)}@abasto.test", f"Anterior {len(opciones)}")
    ruta, analisis = _previa(cuentas, cab, _xlsx(SIN_FECHA, [["A", 3]]), **opciones)
    assert analisis["lista_para_confirmar"]
    assert _confirmar(cuentas, cab, ruta, **opciones)["confirmada"]
    assert _fotos(cuentas, empresa) == [("A", HOY, 3)]


@pytest.mark.bd
def test_en_segundo_plano_una_falla_no_guarda_y_el_reintento_usa_la_fecha_elegida(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    cab, empresa = _empresa(cuentas, "grande@abasto.test", "Grande")
    monkeypatch.setattr(cargas_previas, "UMBRAL_SEGUNDO_PLANO_BYTES", 0)
    contenido = _xlsx(SIN_FECHA, [["A", 3]])
    nueva = {"tipo": "stock", "nombre_archivo": "stock.xlsx", "tamano_bytes": len(contenido)}
    creada = _ok(cuentas.cliente.post("/api/v1/cargas/previas", json=nueva, headers=cab), 201)
    ruta = f"/api/v1/cargas/previas/{creada['id']}"
    _ok(cuentas.cliente.post(f"{ruta}/partes/0", content=contenido, headers=cab))

    def paso(accion: str, **opciones: Any) -> Any:
        cuerpo = {"elige_fecha_stock": True, **opciones}
        _ok(cuentas.cliente.post(f"{ruta}/{accion}", json=cuerpo, headers=cab), 202)
        return _ok(cuentas.cliente.get(ruta, headers=cab))

    assert paso("analizar")["analisis"]["fecha_stock"]["por_omision"] == HOY.isoformat()

    async def fallar(*_: Any, **__: Any) -> int:
        raise RuntimeError("falla sintética")

    with monkeypatch.context() as parche:
        parche.setattr(cargas_previas, "_probar_guardado", fallar)
        estado = paso("confirmar", fecha_stock=AYER.isoformat())
    assert estado["mensaje_error"] == "No pudimos terminar de revisar el archivo. Inténtalo de nuevo."
    assert _fotos(cuentas, empresa) == []
    assert paso("confirmar", fecha_stock=AYER.isoformat())["estado"] == "confirmada"
    assert _fotos(cuentas, empresa) == [("A", AYER, 3)]


@pytest.mark.bd
def test_el_post_directo_y_el_receptor_siguen_usando_hoy(cuentas: Any) -> None:
    cab, empresa = _empresa(cuentas, "directo-stock@abasto.test", "Directo Stock")
    contenido = _xlsx(SIN_FECHA, [["A", 3]])
    assert _ok(cuentas.cliente.post("/api/v1/cargas/stock", content=contenido, headers=cab))["aceptada"]
    creado = _ok(cuentas.cliente.post("/api/v1/conectores", json={"tipo": "webhook"}, headers=cab), 201)
    destino = creado["conector"]["receptor"]["ruta"].replace("{tipo}", "stock")
    cuerpo = json.dumps({"filas": [{"codigo_producto": "B", "stock": 4}]}).encode()
    cabeceras = {"Content-Type": "application/json", webhook.CABECERA_FIRMA: webhook.firmar(creado["secreto_firma"], cuerpo)}
    assert _ok(cuentas.cliente.post(destino, content=cuerpo, headers=cabeceras))["resultado"] == "exitosa"
    assert _fotos(cuentas, empresa) == [("A", HOY, 3), ("B", HOY, 4)]


@pytest.mark.bd
def test_la_plantilla_dice_que_sin_fecha_vale_la_de_hoy(cuentas: Any) -> None:
    cab, _ = _empresa(cuentas, "plantilla@abasto.test", "Plantilla")
    r = cuentas.cliente.get("/api/v1/cargas/plantillas/stock", headers=cab)
    assert r.status_code == 200, r.text
    ayudas = {fila[0]: fila[2] for fila in load_workbook(io.BytesIO(r.content))["Instrucciones"].values}
    assert ayudas["Fecha"] == "El día en que contaste el stock. Si la dejas vacía, usamos la fecha de hoy."
    assert "Código producto *" in ayudas


# --- Carpeta o URL: la misma foto sin fecha no se vuelve a tomar ----------------------------------------------------------


D1, D2, D3, D4 = (HOY - timedelta(days=n) for n in (3, 2, 1, 0))


class _Fuente:
    """Un conector de archivo de stock, por URL o por carpeta, con el día de hoy que se le diga."""

    def __init__(self, cuentas: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, via: str = "url") -> None:
        self.cuentas, self.monkeypatch, self.via = cuentas, monkeypatch, via
        self.cab, self.empresa = _empresa(cuentas, f"fuente-{via}@abasto.test", f"Fuente {via}")
        self.http = ClienteGrabado.desde_archivos("archivo.json")
        cuentas.app.state.http_conectores = self.http
        if via == "url":
            fuente = {"tipo": "stock", "url": "https://exportaciones.cliente.test/exportaciones/stock.csv"}
        else:
            monkeypatch.setenv(VARIABLE_CARPETA, str(tmp_path))
            self.ruta = tmp_path / str(self.empresa) / "stock" / "stock.csv"
            self.ruta.parent.mkdir(parents=True)
            fuente = {"tipo": "stock", "carpeta": "stock"}
        cuerpo = {"tipo": "archivo", "configuracion": {"fuentes": [fuente]}}
        self.id = _ok(cuentas.cliente.post("/api/v1/conectores", json=cuerpo, headers=self.cab), 201)["conector"]["id"]

    def dejar(self, texto: str) -> None:
        if self.via == "url":
            next(g for g in self.http.grabadas if g.ruta == "/exportaciones/stock.csv").cuerpo = texto
        else:
            self.ruta.write_text(texto, encoding="utf-8")

    def sincronizar(self, dia: date) -> list[Any]:
        """Lo que tomó la sincronización de ese día."""
        with self.monkeypatch.context() as parche:
            parche.setattr(servicio, "hoy", lambda: dia)
            parche.setattr(conectores_servicio, "hoy_de_santiago", lambda: dia)
            r = _ok(self.cuentas.cliente.post(f"/api/v1/conectores/{self.id}/sincronizar", headers=self.cab))
        assert r["resultado"] != "fallida", r
        return list(r["detalle"]["tipos"])

    def fotos(self) -> list[tuple[str, date, int]]:
        return _fotos(self.cuentas, self.empresa)


@pytest.mark.bd
@pytest.mark.parametrize("via", ["url", "carpeta"])
def test_el_mismo_archivo_sin_fecha_no_crea_otra_foto_al_dia_siguiente(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, via: str
) -> None:
    fuente = _Fuente(cuentas, monkeypatch, tmp_path, via)
    fuente.dejar("Producto;Existencia\nA;3\n")
    assert [t["guardadas"] for t in fuente.sincronizar(D1)] == [1]
    for dia in (D1, D2, D3):
        assert fuente.sincronizar(dia) == []
    assert fuente.fotos() == [("A", D1, 3)]  # la fecha envejece
    fuente.dejar("Producto;Existencia\nA;8\n")  # cambió el contenido: es una foto nueva
    assert [t["guardadas"] for t in fuente.sincronizar(D4)] == [1]
    assert fuente.fotos() == [("A", D1, 3), ("A", D4, 8)]


@pytest.mark.bd
def test_una_columna_fecha_vacia_cuenta_como_archivo_sin_fecha(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fuente = _Fuente(cuentas, monkeypatch, tmp_path)
    fuente.dejar("Producto;Existencia;Fecha\nA;3;\n")
    fuente.sincronizar(D1)
    assert fuente.sincronizar(D2) == []
    assert fuente.fotos() == [("A", D1, 3)]


@pytest.mark.bd
def test_con_columna_fecha_se_sigue_tomando_cada_dia(cuentas: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fuente = _Fuente(cuentas, monkeypatch, tmp_path)
    fuente.dejar(f"Producto;Existencia;Fecha\nA;3;{D1:%d-%m-%Y}\n")
    assert [t["guardadas"] for t in fuente.sincronizar(D2)] == [1]
    assert fuente.sincronizar(D2) == []
    assert [t["guardadas"] for t in fuente.sincronizar(D3)] == [1]
    assert fuente.fotos() == [("A", D1, 3)]


@pytest.mark.bd
def test_un_archivo_sin_fecha_que_no_guardo_nada_se_reintenta_otro_dia(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fuente = _Fuente(cuentas, monkeypatch, tmp_path)
    fuente.dejar("Producto;Existencia\nNUEVO;3\n")
    assert [t["guardadas"] for t in fuente.sincronizar(D1)] == [0]
    assert fuente.sincronizar(D1) == []
    producto = _xlsx(["SKU", "Glosa", "Costo"], [["NUEVO", "Producto nuevo", 100]])
    _ok(cuentas.cliente.post("/api/v1/cargas/productos", content=producto, headers=fuente.cab))
    assert [t["guardadas"] for t in fuente.sincronizar(D2)] == [1]
    assert fuente.sincronizar(D3) == []
    assert fuente.fotos() == [("NUEVO", D2, 3)]


@pytest.mark.bd
def test_un_archivo_tomado_antes_de_este_cambio_tampoco_se_repite(
    cuentas: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Hasta ahora la huella del stock llevaba el día: la de un día anterior también vale como «ya tomado»."""
    fuente = _Fuente(cuentas, monkeypatch, tmp_path)
    fuente.dejar("Producto;Existencia\nA;3\n")
    fuente.sincronizar(D1)
    huella = cuentas.valor("SELECT avance->'archivos'->>0 FROM abasto.conector WHERE id = %(c)s", c=fuente.id).split(":")[0]
    cuentas.ejecutar(
        "UPDATE abasto.conector SET avance = jsonb_set(avance, '{archivos}', CAST(%(a)s AS jsonb)) WHERE id = %(c)s",
        a=json.dumps([f"{huella}:{D1.isoformat()}"]),
        c=fuente.id,
    )
    for dia in (D2, D3):
        assert fuente.sincronizar(dia) == []
    assert fuente.fotos() == [("A", D1, 3)]


@pytest.mark.bd
def test_la_huella_repetida_no_se_cae_de_la_lista(cuentas: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fuente = _Fuente(cuentas, monkeypatch, tmp_path)
    fuente.dejar("Producto;Existencia\nA;3\n")
    fuente.sincronizar(D1)
    cuentas.ejecutar(
        "UPDATE abasto.conector SET avance = jsonb_set(avance, '{archivos}', (avance->'archivos') || CAST(%(o)s AS jsonb)) "
        "WHERE id = %(c)s",
        o='"otra"',
        c=fuente.id,
    )
    fuente.sincronizar(D2)  # la repetida pasa al final: lo que se descarta primero son las otras
    ultima = cuentas.valor("SELECT avance->'archivos'->>-1 FROM abasto.conector WHERE id = %(c)s", c=fuente.id)
    assert ultima != "otra" and ":" not in ultima
