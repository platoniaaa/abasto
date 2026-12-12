"""Las cargas sin confirmar no llenan la base: tope por empresa y limpieza de las abandonadas (revisión 12-12-2026 #1 y #5).

Los datos son sintéticos.
"""

import threading
import time
from typing import Any
from uuid import UUID

import pytest

from abasto_api.compras import cargas_previas

_MB = 1024 * 1024


def _crear(cuentas: Any, cab: dict[str, str], tamano: int, nombre: str = "p.xlsx") -> Any:
    return cuentas.cliente.post(
        "/api/v1/cargas/previas",
        json={"tipo": "productos", "nombre_archivo": nombre, "tamano_bytes": tamano},
        headers=cab,
    )


@pytest.mark.bd
def test_una_empresa_no_pasa_el_tope_de_lo_subido_sin_confirmar(cuentas: Any) -> None:
    persona = cuentas.persona("ana.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Espacio")
    cab = cuentas.cabeceras(persona, empresa)
    primera = _crear(cuentas, cab, 60 * _MB)
    assert primera.status_code == 201, primera.text
    r = _crear(cuentas, cab, 60 * _MB)
    assert r.status_code == 413, r.text
    assert r.json()["error"]["codigo"] == "ARCHIVO_DEMASIADO_GRANDE"
    # Descartar la primera libera el espacio.
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{primera.json()['id']}/descartar", headers=cab).status_code == 204
    assert _crear(cuentas, cab, 60 * _MB).status_code == 201


@pytest.mark.bd
def test_las_cargas_abandonadas_se_descartan_y_pierden_sus_partes(cuentas: Any) -> None:
    persona = cuentas.persona("beto.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Abandono")
    cab = cuentas.cabeceras(persona, empresa)
    vieja = _crear(cuentas, cab, 10).json()["id"]
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{vieja}/partes/0", content=b"0123456789", headers=cab).status_code == 200
    horas = cargas_previas.HORAS_CARGA_ABANDONADA + 1
    # Sin disparadores: `app.marcar_actualizacion` volvería a poner `actualizado_en` en `now()`.
    cuentas.ejecutar("SET session_replication_role = replica")
    try:
        cuentas.ejecutar(
            f"UPDATE abasto.carga_previa SET actualizado_en = now() - interval '{horas} hours' WHERE id = %(c)s",  # noqa: S608
            c=vieja,
        )
    finally:
        cuentas.ejecutar("SET session_replication_role = origin")
    assert _crear(cuentas, cab, 10).status_code == 201  # crear otra limpia las abandonadas de la empresa
    assert cuentas.valor("SELECT estado FROM abasto.carga_previa WHERE id = %(c)s", c=vieja) == "descartada"
    assert cuentas.valor("SELECT count(*) FROM abasto.carga_parte WHERE carga_previa_id = %(c)s", c=vieja) == 0


@pytest.mark.bd
def test_cada_parte_pesa_lo_que_le_toca_del_tamano_declarado(cuentas: Any) -> None:
    """Revisión #12: el tope suma lo declarado, así que una carga de 10 bytes no puede guardar partes de 1 MB."""
    persona = cuentas.persona("caro.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Partes")
    cab = cuentas.cabeceras(persona, empresa)
    carga = _crear(cuentas, cab, 10).json()["id"]
    ruta = f"/api/v1/cargas/previas/{carga}/partes/0"
    for contenido in (b"x" * 1_000_000, b"x" * 11, b"x" * 9):
        r = cuentas.cliente.post(ruta, content=contenido, headers=cab)
        assert (r.status_code, r.json()["error"]["codigo"]) == (422, "VALIDACION"), r.text
    assert cuentas.cliente.post(ruta, content=b"x" * 10, headers=cab).status_code == 200
    grande = _crear(cuentas, cab, cargas_previas.PARTE_MAX_BYTES + 5).json()["id"]
    ruta = f"/api/v1/cargas/previas/{grande}/partes"
    assert cuentas.cliente.post(f"{ruta}/0", content=b"x" * 5, headers=cab).status_code == 422
    assert cuentas.cliente.post(f"{ruta}/1", content=b"x" * cargas_previas.PARTE_MAX_BYTES, headers=cab).status_code == 422
    assert cuentas.cliente.post(f"{ruta}/1", content=b"x" * 5, headers=cab).status_code == 200


@pytest.mark.bd
def test_un_archivo_que_no_se_puede_leer_no_sigue_ocupando_espacio(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisión #13: un archivo rechazado (grande, roto) dejaba sus partes contando en el tope y el reintento daba 413."""
    monkeypatch.setattr(cargas_previas, "PENDIENTE_MAX_MB", 1)
    persona = cuentas.persona("dani.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Rechazo")
    cab = cuentas.cabeceras(persona, empresa)
    contenido = b"no soy un excel" * 40_000  # 600 KB: dos no caben en 1 MB
    r = cuentas.cliente.post(
        "/api/v1/cargas/previas", json={"tipo": "ventas", "nombre_archivo": "v.xlsx", "tamano_bytes": len(contenido)}, headers=cab
    )
    carga = r.json()["id"]
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/partes/0", content=contenido, headers=cab).status_code == 200
    rechazada = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/analizar", json={}, headers=cab).json()
    assert rechazada["estado"] == "rechazada"
    assert cuentas.valor("SELECT count(*) FROM abasto.carga_parte WHERE carga_previa_id = %(c)s", c=carga) == 0
    assert _crear(cuentas, cab, len(contenido)).status_code == 201
    # Una subida a medias sí ocupa espacio: el 413 manda a la lista de Datos, donde se descarta.
    r = _crear(cuentas, cab, len(contenido))
    assert r.status_code == 413
    assert "Archivos sin terminar" in r.json()["error"]["mensaje"]


def _envejecer(cuentas: Any, carga: str, horas: float) -> None:
    """Deja `actualizado_en` de la carga en el pasado (sin disparadores, que lo volverían a poner en `now()`)."""
    cuentas.ejecutar("SET session_replication_role = replica")
    try:
        cuentas.ejecutar(
            "UPDATE abasto.carga_previa SET actualizado_en = now() - make_interval(secs => %(s)s) WHERE id = %(c)s",
            s=horas * 3600,
            c=carga,
        )
    finally:
        cuentas.ejecutar("SET session_replication_role = origin")


def _estado(cuentas: Any, carga: str) -> str:
    return str(cuentas.valor("SELECT estado FROM abasto.carga_previa WHERE id = %(c)s", c=carga))


@pytest.mark.bd
def test_una_subida_cortada_se_libera_a_las_2_horas_y_una_rechazada_a_las_24(cuentas: Any) -> None:
    """Tercera vuelta: la prueba anterior envejecía 25 horas y no distinguía la regla de 2 horas de la de 24."""
    persona = cuentas.persona("eli.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Plazos")
    cab = cuentas.cabeceras(persona, empresa)
    cortada, reciente, rechazada = (_crear(cuentas, cab, 10).json()["id"] for _ in range(3))
    assert (
        cuentas.cliente.post(f"/api/v1/cargas/previas/{rechazada}/partes/0", content=b"0123456789", headers=cab).status_code
        == 200
    )
    cuentas.ejecutar("UPDATE abasto.carga_previa SET estado = 'analizando' WHERE id = %(c)s", c=rechazada)
    cuentas.ejecutar("UPDATE abasto.carga_previa SET estado = 'rechazada' WHERE id = %(c)s", c=rechazada)
    _envejecer(cuentas, cortada, cargas_previas.HORAS_SUBIDA_ABANDONADA + 0.5)
    _envejecer(cuentas, reciente, cargas_previas.HORAS_SUBIDA_ABANDONADA - 0.5)
    _envejecer(cuentas, rechazada, cargas_previas.HORAS_SUBIDA_ABANDONADA + 0.5)  # rechazada con su archivo: 24 h
    assert _crear(cuentas, cab, 10).status_code == 201
    assert (_estado(cuentas, cortada), _estado(cuentas, reciente), _estado(cuentas, rechazada)) == (
        "descartada",
        "subiendo",
        "rechazada",
    )
    _envejecer(cuentas, rechazada, cargas_previas.HORAS_CARGA_ABANDONADA + 0.5)
    assert _crear(cuentas, cab, 10).status_code == 201
    assert _estado(cuentas, rechazada) == "descartada"
    assert cuentas.valor("SELECT count(*) FROM abasto.carga_parte WHERE carga_previa_id = %(c)s", c=rechazada) == 0


@pytest.mark.bd
def test_cada_parte_renueva_el_plazo_de_una_subida_lenta(cuentas: Any) -> None:
    """Tercera vuelta: las 2 horas se contaban desde que se creó la carga y una subida lenta pero viva se descartaba."""
    persona = cuentas.persona("fran.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Lenta")
    cab = cuentas.cabeceras(persona, empresa)
    lenta = _crear(cuentas, cab, cargas_previas.PARTE_MAX_BYTES + 5).json()["id"]
    _envejecer(cuentas, lenta, cargas_previas.HORAS_SUBIDA_ABANDONADA + 1)
    parte = b"x" * cargas_previas.PARTE_MAX_BYTES
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{lenta}/partes/0", content=parte, headers=cab).status_code == 200
    assert _crear(cuentas, cab, 10).status_code == 201  # otra carga de la empresa corre la limpieza
    assert _estado(cuentas, lenta) == "subiendo"
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{lenta}/partes/1", content=b"x" * 5, headers=cab).status_code == 200


@pytest.mark.bd
def test_las_cargas_sin_terminar_se_listan_y_se_descartan(cuentas: Any) -> None:
    """Revisión #13 y tercera vuelta: una carga `lista` dejada a medias ocupaba el espacio 40 días sin forma de descartarla."""
    persona = cuentas.persona("gabi.espacio@abasto.test")
    empresa = cuentas.empresa(persona, "Ferretería Lista")
    cab = cuentas.cabeceras(persona, empresa)
    contenido = "Código;Descripción\nP-1;Martillo\n".encode()
    r = cuentas.cliente.post(
        "/api/v1/cargas/previas",
        json={"tipo": "productos", "nombre_archivo": "productos.csv", "tamano_bytes": len(contenido)},
        headers=cab,
    )
    lista = r.json()["id"]
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{lista}/partes/0", content=contenido, headers=cab).status_code == 200
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{lista}/analizar", json={}, headers=cab).json()["estado"] == "lista"
    otra_persona = cuentas.persona("hugo.espacio@abasto.test")
    otra = cuentas.empresa(otra_persona, "Ferretería Ajena")
    ajena = _crear(cuentas, cuentas.cabeceras(otra_persona, otra), 10).json()["id"]
    abiertas = cuentas.cliente.get("/api/v1/cargas/previas", headers=cab)
    assert abiertas.status_code == 200, abiertas.text
    assert [(c["id"], c["estado"], c["nombre_archivo"]) for c in abiertas.json()] == [(lista, "lista", "productos.csv")]
    assert ajena not in {c["id"] for c in abiertas.json()}  # la RLS: solo las de la empresa
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{lista}/descartar", headers=cab).status_code == 204
    assert cuentas.cliente.get("/api/v1/cargas/previas", headers=cab).json() == []


@pytest.mark.bd
def test_crear_cargas_a_la_vez_espera_el_candado_de_la_empresa(cuentas: Any) -> None:
    """Tercera vuelta: sin candado, varias creaciones a la vez leían el mismo espacio libre y pasaban juntas el tope."""
    persona = cuentas.persona("ines.espacio@abasto.test")
    empresa: UUID = cuentas.empresa(persona, "Ferretería Carrera")
    cab = cuentas.cabeceras(persona, empresa)
    cuentas.ejecutar("SELECT pg_advisory_lock(hashtext('carga_previa:' || %(e)s))", e=str(empresa))
    respuesta: list[Any] = []
    hilo = threading.Thread(target=lambda: respuesta.append(_crear(cuentas, cab, 60 * _MB)))
    try:
        hilo.start()
        time.sleep(1.5)
        assert respuesta == []  # espera el candado de la empresa
    finally:
        cuentas.ejecutar("SELECT pg_advisory_unlock(hashtext('carga_previa:' || %(e)s))", e=str(empresa))
    hilo.join(timeout=30)
    assert respuesta and respuesta[0].status_code == 201, respuesta


@pytest.mark.bd
def test_un_csv_mas_grande_que_lo_que_se_lee_se_rechaza_al_crear(cuentas: Any) -> None:
    """Cuarta vuelta: el lector rechaza un CSV de más de 15 MB, pero recién después de subir y juntar todas sus partes."""
    persona = cuentas.persona("olga.espacio@abasto.test")
    cab = cuentas.cabeceras(persona, cuentas.empresa(persona, "Ferretería CSV"))
    r = _crear(cuentas, cab, 16 * _MB, nombre="ventas.csv")
    assert r.status_code == 413, r.text
    assert r.json()["error"]["codigo"] == "ARCHIVO_DEMASIADO_GRANDE"
    assert _crear(cuentas, cab, 16 * _MB, nombre="ventas.xlsx").status_code == 201


@pytest.mark.bd
def test_un_archivo_de_varias_partes_se_arma_en_disco_en_orden(cuentas: Any) -> None:
    """Cuarta vuelta: las partes se escriben de a una a un temporal que lee el hijo, sin juntarlas en la API."""
    persona = cuentas.persona("pia.espacio@abasto.test")
    cab = cuentas.cabeceras(persona, cuentas.empresa(persona, "Ferretería Partes"))
    filas = [f"A{i};Tornillo sintetico {i} {'x' * 200};un;{100 + i}" for i in range(7_000)]
    contenido = ("Codigo;Descripcion;Unidad;Costo\n" + "\n".join(filas) + "\n").encode()
    assert cargas_previas.PARTE_MAX_BYTES < len(contenido) < 2 * cargas_previas.PARTE_MAX_BYTES
    carga = _crear(cuentas, cab, len(contenido), nombre="p.csv").json()["id"]
    for numero in (1, 0):  # llegan desordenadas: se arman por número
        trozo = contenido[numero * cargas_previas.PARTE_MAX_BYTES : (numero + 1) * cargas_previas.PARTE_MAX_BYTES]
        assert (
            cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/partes/{numero}", content=trozo, headers=cab).status_code == 200
        )
    mapeo = {"0": "codigo_producto", "1": "descripcion", "2": "unidad", "3": "costo"}
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{carga}/analizar", json={"mapeo": mapeo}, headers=cab)
    assert r.status_code == 200, r.text
    analisis = r.json()["analisis"]
    assert (analisis["filas_leidas"], analisis["total_errores"]) == (7_000, 0)


@pytest.mark.bd
def test_el_comprador_no_ve_ni_descarta_las_cargas_de_proveedores(cuentas: Any) -> None:
    """Cuarta vuelta (T51 y T53): la lista no filtraba por tipo y descartar no pedía editar proveedores. Primero las que pesan."""
    jefa = cuentas.persona("julia.espacio@abasto.test")
    empresa = cuentas.empresa(jefa, "Ferretería Roles")
    cab = cuentas.cabeceras(jefa, empresa)
    comprador = cuentas.persona("kevin.espacio@abasto.test")
    cuentas.miembro(empresa, comprador, "comprador")
    cab_comprador = cuentas.cabeceras(comprador, empresa)
    proveedores = cuentas.cliente.post(
        "/api/v1/cargas/previas",
        json={"tipo": "proveedores", "nombre_archivo": "proveedores.xlsx", "tamano_bytes": 2 * _MB},
        headers=cab,
    ).json()["id"]
    chica = _crear(cuentas, cab, 10).json()["id"]
    grande = _crear(cuentas, cab, 5 * _MB).json()["id"]
    assert [c["id"] for c in cuentas.cliente.get("/api/v1/cargas/previas", headers=cab).json()] == [grande, proveedores, chica]
    vistas = cuentas.cliente.get("/api/v1/cargas/previas", headers=cab_comprador)
    assert [c["id"] for c in vistas.json()] == [grande, chica]
    r = cuentas.cliente.post(f"/api/v1/cargas/previas/{proveedores}/descartar", headers=cab_comprador)
    assert r.status_code == 403, r.text
    assert _estado(cuentas, proveedores) == "subiendo"
    assert cuentas.cliente.post(f"/api/v1/cargas/previas/{chica}/descartar", headers=cab_comprador).status_code == 204
