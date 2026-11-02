"""El despliegue a pruebas: comprobación de la versión nueva, piezas a revertir y publicación fijada al commit (Tarea 22)."""

import argparse
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import httpx
import pytest

from infra.ci.desplegar_pruebas import (
    PLAZO_COMPROBACION_SEGUNDOS,
    ErrorDespliegue,
    ResultadoComprobacion,
    correr_npx,
    ejecutar,
    esperar_version,
    esperar_web,
    estado_de_la_base,
    intervalo_de_comprobacion,
    leer_argumentos,
    main,
    piezas_a_revertir,
    publicar_api,
    publicar_web,
)
from infra.ci.pruebas.api_falsa import ApiFalsa

GANCHO = "https://api.render.com/deploy/srv-x?key=clave-falsa"
NUEVA = "a" * 40
ANTERIOR = "b" * 40
ENTORNO = {
    "RENDER_GANCHO_PRUEBAS": GANCHO,
    "API_PRUEBAS_URL": "https://api",
    "WEB_PRUEBAS_URL": "https://web",
    "VERCEL_TOKEN": "token-falso-de-vercel",
    "VERCEL_ORG_ID": "org_falsa",
    "VERCEL_PROJECT_ID": "prj_falso",
}


@pytest.mark.criterio("RF-ARQ-012.CA5")
async def test_arranque_en_frio_no_dispara_vuelta_atras() -> None:
    api = ApiFalsa(responde_502_hasta=90.0, version="nueva", lista=200)
    resultado = await esperar_version(
        api.cliente, "https://api", "nueva", plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=api.dormir
    )
    assert resultado.exito and resultado.intentos == 4  # intentos en t = 0, 30, 60 (502) y 90 (ok)


@pytest.mark.criterio("RF-ARQ-012.CA5")
async def test_version_vieja_hasta_el_plazo() -> None:
    api = ApiFalsa(responde_502_hasta=0.0, version="vieja", lista=200)
    assert await esperar_version(
        api.cliente, "https://api", "nueva", plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=api.dormir
    ) == ResultadoComprobacion(False, 11, "La API no respondió la versión nueva antes de 300 s")


@pytest.mark.criterio("RF-ARQ-012.CA5")
async def test_lista_en_503_hasta_el_plazo() -> None:
    api = ApiFalsa(responde_502_hasta=0.0, version="nueva", lista=503, tiempos_agotados=True)
    assert (
        await esperar_version(
            api.cliente, "https://api", "nueva", plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=api.dormir
        )
    ).motivo == "/api/v1/salud/lista no respondió 200 antes de 300 s"


@pytest.mark.criterio("RF-ARQ-012.CA5", "RF-ARQ-012.CA6")
def test_piezas_a_revertir() -> None:
    assert (piezas_a_revertir("migraciones"), piezas_a_revertir("api"), piezas_a_revertir("web")) == ([], ["api"], ["api", "web"])
    assert piezas_a_revertir("preparacion") == [] and piezas_a_revertir("esquema") == []


@pytest.mark.criterio("RF-ARQ-012.CA5", "RF-ARQ-012.CA6")
def test_el_aviso_no_miente_sobre_la_base() -> None:
    assert "no se tocó" in estado_de_la_base("preparacion")
    assert "última revisión que migró bien" in estado_de_la_base("migraciones")
    esquema = estado_de_la_base("esquema")
    assert "revisión nueva" in esquema and "revisión anterior" not in esquema and "ya corrieron" in esquema
    assert "revisión anterior" not in estado_de_la_base("api") and "revisión nueva" in estado_de_la_base("web")


@pytest.mark.criterio("RF-ARQ-012.CA7")
async def test_revertir_publica_el_sha_anterior() -> None:
    api = ApiFalsa(responde_502_hasta=0.0, version="b" * 40, lista=200)
    await publicar_api(api.cliente, "https://api.render.com/deploy/srv-x?key=k", "b" * 40)
    assert api.pedidas == ["https://api.render.com/deploy/srv-x?key=k&ref=" + "b" * 40]


@pytest.mark.criterio("RF-ARQ-012.CA5")
def test_el_plazo_es_de_cinco_minutos_y_el_intervalo_sale_de_la_semilla() -> None:
    assert PLAZO_COMPROBACION_SEGUNDOS == 300
    assert intervalo_de_comprobacion() == 30


@pytest.mark.criterio("RF-ARQ-012.CA5")
async def test_lista_en_503_y_luego_200_cuenta_como_exito() -> None:
    api = ApiFalsa(responde_502_hasta=0.0, version="nueva", lista=503)
    pasos: list[float] = []

    async def dormir(segundos: float) -> None:
        pasos.append(segundos)
        await api.dormir(segundos)
        if len(pasos) == 2:
            api.lista = 200

    resultado = await esperar_version(
        api.cliente, "https://api", "nueva", plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=dormir
    )
    assert resultado == ResultadoComprobacion(True, 3, None)


@pytest.mark.criterio("RF-ARQ-012.CA5")
async def test_errores_de_red_cuentan_como_todavia_no() -> None:
    llamadas: list[str] = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        llamadas.append(pedido.url.path)
        if len(llamadas) == 1:
            raise httpx.ConnectError("sin ruta", request=pedido)
        if len(llamadas) == 2:
            raise httpx.ReadTimeout("lenta", request=pedido)
        if len(llamadas) == 3:
            return httpx.Response(200, content=b"<html>no es JSON</html>")
        return httpx.Response(200, json={"estado": "ok", "version": "nueva", "esquema": "x"})

    api = ApiFalsa(0.0, "nueva", 200)
    cliente = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    resultado = await esperar_version(
        cliente, "https://api", "nueva", plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=api.dormir
    )
    # Los tres primeros intentos no llegan a /salud/lista; el cuarto sí (la ruta de lista responde con el mismo JSON y 200).
    assert resultado.exito and resultado.intentos == 4


@pytest.mark.criterio("RF-ARQ-012.CA2", "RF-ARQ-012.CA5")
async def test_esperar_web_busca_la_version_corta_en_la_portada() -> None:
    api = ApiFalsa(responde_502_hasta=60.0, version="x", lista=200, pagina="<footer>Versión aaaaaaa</footer>")
    resultado = await esperar_web(
        api.cliente, "https://web", NUEVA, plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=api.dormir
    )
    assert resultado == ResultadoComprobacion(True, 3, None)
    assert api.pedidas[-1] == "https://web/"


@pytest.mark.criterio("RF-ARQ-012.CA5")
async def test_esperar_web_con_otra_version_agota_el_plazo() -> None:
    api = ApiFalsa(responde_502_hasta=0.0, version="x", lista=200, pagina="<footer>Versión bbbbbbb</footer>")
    resultado = await esperar_web(
        api.cliente, "https://web", NUEVA, plazo_segundos=300, intervalo_segundos=30, reloj=api.reloj, dormir=api.dormir
    )
    assert resultado == ResultadoComprobacion(False, 11, "La web no mostró la versión nueva antes de 300 s")


@pytest.mark.criterio("RF-ARQ-012.CA7")
async def test_publicar_api_no_filtra_la_clave_del_gancho() -> None:
    cliente = httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(401)))
    with pytest.raises(ErrorDespliegue) as error:
        await publicar_api(cliente, GANCHO, NUEVA)
    assert "401" in str(error.value) and "clave-falsa" not in str(error.value)


class Registro:
    """Doble de `npx`: guarda cada orden y devuelve la salida que toque."""

    def __init__(self, salidas: Mapping[str, str] | None = None, falla_en: str | None = None) -> None:
        self.ordenes: list[tuple[str, ...]] = []
        self.salidas = {"deploy": "https://web-abc.vercel.app", **(salidas or {})}
        self.falla_en = falla_en

    def __call__(self, args: Sequence[str]) -> str:
        self.ordenes.append(tuple(args))
        if self.falla_en and self.falla_en in args:
            raise ErrorDespliegue(f"{self.falla_en} falló")
        return self.salidas.get(args[3], "")


@pytest.mark.criterio("RF-ARQ-012.CA2", "RF-PRU-006.CA3")
def test_publicar_web_usa_la_cli_fijada_sobre_el_checkout(tmp_path: Path) -> None:
    registro = Registro({"deploy": "Inspect: https://vercel.com/x\nhttps://web-abc.vercel.app\n"})
    url = publicar_web(tmp_path, registro, "c" * 40)
    assert url == "https://web-abc.vercel.app"
    assert registro.ordenes == [
        ("npx", "--no-install", "vercel", "pull", "--yes", "--environment=production"),
        ("npx", "--no-install", "vercel", "build", "--prod"),
        ("npx", "--no-install", "vercel", "deploy", "--prebuilt", "--prod", "--env", f"ABASTO_VERSION={'c' * 40}"),
    ]
    assert not any("token" in " ".join(o).lower() for o in registro.ordenes)


@pytest.mark.criterio("RF-ARQ-012.CA2")
def test_publicar_web_se_detiene_en_el_primer_fallo(tmp_path: Path) -> None:
    registro = Registro(falla_en="build")
    with pytest.raises(ErrorDespliegue):
        publicar_web(tmp_path, registro)
    assert [o[3] for o in registro.ordenes] == ["pull", "build"]


@pytest.mark.criterio("RF-ARQ-012.CA2")
def test_correr_npx_falla_sin_filtrar_el_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def falso(orden: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(orden, 1, "", "error con token-falso-de-vercel dentro")

    monkeypatch.setattr(subprocess, "run", falso)
    with pytest.raises(ErrorDespliegue) as error:
        correr_npx(["npx", "--no-install", "vercel", "pull"], tmp_path, {"VERCEL_TOKEN": "token-falso-de-vercel"})
    assert "token-falso" not in str(error.value) and "vercel pull" in str(error.value)


def _argumentos(*lista: str) -> argparse.Namespace:
    return leer_argumentos(list(lista))


@pytest.mark.criterio("RF-ARQ-012.CA7")
def test_la_cli_exige_lo_que_cada_modo_necesita() -> None:
    with pytest.raises(SystemExit):
        _argumentos("--version", NUEVA)  # falta --anterior
    with pytest.raises(SystemExit):
        _argumentos("--revertir", "--anterior", ANTERIOR)  # falta --piezas
    with pytest.raises(SystemExit):
        _argumentos("--revertir", "--anterior", ANTERIOR, "--piezas", "trabajador")  # pieza que no existe
    assert _argumentos("--revertir", "--anterior", ANTERIOR, "--piezas", "api,web").piezas == ["api", "web"]


@pytest.mark.criterio("RF-ARQ-012.CA7")
async def test_revertir_solo_la_api_no_toca_la_web() -> None:
    api = ApiFalsa(0.0, ANTERIOR, 200)
    registro = Registro()
    codigo = await ejecutar(_argumentos("--revertir", "--anterior", ANTERIOR, "--piezas", "api"), api.cliente, ENTORNO, registro)
    assert codigo == 0 and api.pedidas == [f"{GANCHO}&ref={ANTERIOR}"] and registro.ordenes == []


@pytest.mark.criterio("RF-ARQ-012.CA7")
async def test_revertir_api_y_web_publica_el_checkout_anterior(tmp_path: Path) -> None:
    api = ApiFalsa(0.0, ANTERIOR, 200)
    registro = Registro()
    argumentos = _argumentos("--revertir", "--anterior", ANTERIOR, "--piezas", "api,web", "--directorio", str(tmp_path))
    assert await ejecutar(argumentos, api.cliente, ENTORNO, registro) == 0
    assert api.pedidas == [f"{GANCHO}&ref={ANTERIOR}"] and [o[3] for o in registro.ordenes] == ["pull", "build", "deploy"]
    assert not any("migr" in " ".join(o) for o in registro.ordenes)
    assert registro.ordenes[-1][-2:] == ("--env", f"ABASTO_VERSION={ANTERIOR}")


@pytest.mark.criterio("RF-ARQ-012.CA5", "RF-ARQ-012.CA6")
async def test_publicar_y_comprobar_de_una_vez(tmp_path: Path) -> None:
    api = ApiFalsa(0.0, NUEVA, 200, pagina="Versión aaaaaaa")
    registro = Registro()
    argumentos = _argumentos("--version", NUEVA, "--anterior", ANTERIOR, "--directorio", str(tmp_path))
    assert await ejecutar(argumentos, api.cliente, ENTORNO, registro, reloj=api.reloj, dormir=api.dormir) == 0
    assert api.pedidas[0] == f"{GANCHO}&ref={NUEVA}" and api.pedidas[-1] == "https://web/"
    assert registro.ordenes[-1][-2:] == ("--env", f"ABASTO_VERSION={NUEVA}")


@pytest.mark.criterio("RF-ARQ-012.CA5", "RF-ARQ-012.CA6")
async def test_si_la_api_no_responde_no_se_publica_la_web(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    api = ApiFalsa(0.0, "vieja", 200)
    registro = Registro()
    argumentos = _argumentos("--version", NUEVA, "--anterior", ANTERIOR, "--directorio", str(tmp_path))
    assert await ejecutar(argumentos, api.cliente, ENTORNO, registro, reloj=api.reloj, dormir=api.dormir) == 1
    assert registro.ordenes == []
    salida = capsys.readouterr().err
    assert "La API no respondió la versión nueva antes de 300 s" in salida and "clave-falsa" not in salida


@pytest.mark.criterio("RF-ARQ-012.CA2")
async def test_cada_etapa_se_puede_correr_por_separado(tmp_path: Path) -> None:
    api = ApiFalsa(0.0, NUEVA, 200, pagina="Versión aaaaaaa")
    registro = Registro()
    for etapa in ("publicar_api", "esperar_version", "publicar_web", "esperar_web"):
        argumentos = _argumentos("--version", NUEVA, "--etapa", etapa, "--directorio", str(tmp_path))
        assert await ejecutar(argumentos, api.cliente, ENTORNO, registro, reloj=api.reloj, dormir=api.dormir) == 0
    assert api.pedidas[0] == f"{GANCHO}&ref={NUEVA}" and [o[3] for o in registro.ordenes] == ["pull", "build", "deploy"]


@pytest.mark.criterio("RF-ARQ-012.CA7")
async def test_falta_una_variable_de_entorno() -> None:
    api = ApiFalsa(0.0, ANTERIOR, 200)
    sin_gancho = {k: v for k, v in ENTORNO.items() if k != "RENDER_GANCHO_PRUEBAS"}
    with pytest.raises(ErrorDespliegue, match="RENDER_GANCHO_PRUEBAS"):
        await ejecutar(_argumentos("--revertir", "--anterior", ANTERIOR, "--piezas", "api"), api.cliente, sin_gancho, Registro())


@pytest.mark.criterio("RF-ARQ-012.CA5", "RF-ARQ-012.CA6")
def test_piezas_de_un_fallo_por_la_cli(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--piezas-de-fallo", "web"]) == 0
    assert capsys.readouterr().out.strip() == "api,web"
    assert main(["--piezas-de-fallo", "migraciones"]) == 0
    assert capsys.readouterr().out.strip() == ""
    assert main(["--estado-de-la-base", "esquema"]) == 0
    assert "revisión nueva" in capsys.readouterr().out
