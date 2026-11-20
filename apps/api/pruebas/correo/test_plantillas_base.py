"""Plantilla base, correos nuevos, token de baja y reglas de cuándo se envía cada correo (proto/correos). Sin base de datos."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import SecretStr

from abasto_api.correo import programacion as p
from abasto_api.correo.baja import (
    ErrorTokenBaja,
    clave_de_baja,
    enlace_de_baja,
    evento_de_preferencia,
    firmar_baja,
    leer_baja,
)
from abasto_api.correo.muestras import DATOS_DE_MUESTRA, escribir_muestras
from abasto_api.correo.plantillas import CATEGORIA_OPCIONAL, CATEGORIAS, LINEA_LEGAL, PLANTILLAS, renderizar

AHORA = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
CLAVE = clave_de_baja(SecretStr("clave-de-prueba-sintetica"))


@pytest.mark.parametrize("codigo", sorted(PLANTILLAS))
def test_toda_plantilla_usa_la_base(codigo: str) -> None:
    asunto, texto, html = renderizar(codigo, DATOS_DE_MUESTRA[codigo])
    assert asunto and len(asunto) <= 90 and "{" not in asunto
    assert "#0E5A74" in html and ">a</span>" in html and "Abasto</span>" in html  # encabezado y sello de la marca
    assert 'name="viewport"' in html and "max-width:560px" in html and 'role="presentation"' in html
    assert "display:none" in html  # vista previa
    assert LINEA_LEGAL in html and LINEA_LEGAL in texto
    assert "{" not in html and "{" not in texto
    assert "<script" not in html and "<img" not in html


@pytest.mark.parametrize("codigo", sorted(PLANTILLAS))
def test_opcionales_llevan_baja_y_esenciales_no(codigo: str) -> None:
    _asunto, texto, html = renderizar(codigo, DATOS_DE_MUESTRA[codigo])
    if codigo in CATEGORIA_OPCIONAL:
        assert "Dejar de recibirlo" in html and "/correo/baja?token=" in texto
        assert CATEGORIA_OPCIONAL[codigo] in CATEGORIAS
    else:
        assert "/correo/baja" not in html


def test_datos_se_escapan_en_la_base() -> None:
    datos = dict(DATOS_DE_MUESTRA["resumen_matutino"], empresa="<b>X</b> & Cía.\r\nBcc: x@y.test")
    asunto, _texto, html = renderizar("resumen_matutino", datos)
    assert "<b>X</b>" not in html and "&lt;b&gt;X&lt;/b&gt; &amp; Cía." in html
    assert "\n" not in asunto and "\r" not in asunto


def test_muestras_se_escriben(tmp_path) -> None:  # type: ignore[no-untyped-def]
    rutas = escribir_muestras(tmp_path)
    assert {r.stem for r in rutas} == set(PLANTILLAS) | {"index"}


# ------------------------------------------------------------------------------------------------------- token de baja


def test_token_de_baja_ida_y_vuelta() -> None:
    usuario = uuid4()
    token = firmar_baja(CLAVE, usuario, "resumen_matutino", AHORA)
    solicitud = leer_baja(CLAVE, token, AHORA + timedelta(days=30))
    assert solicitud.usuario_id == usuario and solicitud.categoria == "resumen_matutino"
    assert evento_de_preferencia("resumen_matutino") == "correo.resumen_matutino"
    assert enlace_de_baja("http://localhost:3040/", token).startswith("http://localhost:3040/correo/baja?token=")


def test_token_no_sirve_para_esenciales() -> None:
    with pytest.raises(ValueError):
        firmar_baja(CLAVE, uuid4(), "seguridad", AHORA)


def test_token_alterado_vencido_o_de_otra_clave() -> None:
    usuario = uuid4()
    token = firmar_baja(CLAVE, usuario, "renovacion", AHORA)
    carga, firma = token.split(".")
    otro = firmar_baja(CLAVE, uuid4(), "renovacion", AHORA).split(".")[0]
    for malo in (f"{otro}.{firma}", f"{carga}.{firma[:-2]}AA", "basura", "", f"{carga}"):
        with pytest.raises(ErrorTokenBaja):
            leer_baja(CLAVE, malo, AHORA)
    with pytest.raises(ErrorTokenBaja):
        leer_baja(CLAVE, token, AHORA + timedelta(days=366))
    with pytest.raises(ErrorTokenBaja):
        leer_baja(clave_de_baja(SecretStr("otra")), token, AHORA)


# ---------------------------------------------------------------------------------------------- cuándo sale cada correo


def test_fecha_local_es_santiago() -> None:
    # 02:30 UTC del 21 es 23:30 del 20 en Santiago (verano, UTC-3).
    assert p.fecha_local(datetime(2026, 11, 21, 2, 30, tzinfo=UTC)) == date(2026, 11, 20)


def test_idempotencia_mismo_dia_misma_clave() -> None:
    sujeto = uuid4()
    hoy = date(2026, 11, 20)
    assert p.clave_idempotencia("prueba_por_vencer", sujeto, hoy) == p.clave_idempotencia("prueba_por_vencer", sujeto, hoy)
    assert p.clave_idempotencia("prueba_por_vencer", sujeto, hoy) != p.clave_idempotencia(
        "prueba_por_vencer", sujeto, hoy + timedelta(days=1)
    )
    assert p.clave_idempotencia("x", sujeto, hoy) != p.clave_idempotencia("x", uuid4(), hoy)  # otra empresa, otra clave


def test_prueba_avisa_a_7_y_1_dia_y_al_vencer() -> None:
    vence = date(2026, 12, 20)
    resultados = {d: p.correo_de_prueba(vence, vence - timedelta(days=d)) for d in range(-3, 31)}
    assert resultados[7] == ("prueba_por_vencer", "7 días")
    assert resultados[1] == ("prueba_por_vencer", "1 día")
    assert resultados[-1] == ("prueba_vencida", None)
    assert sum(r is not None for r in resultados.values()) == 3


def test_recordatorio_de_pago_y_renovacion() -> None:
    enviados = date(2026, 11, 10)
    dias = [d for d in range(15) if p.toca_recordatorio_pago(enviados, enviados + timedelta(days=d), pagado=False)]
    assert dias == [3, 7]
    assert not p.toca_recordatorio_pago(enviados, enviados + timedelta(days=3), pagado=True)
    renov = date(2027, 1, 1)
    assert p.toca_renovacion(renov, renov - timedelta(days=30), anual=True)
    assert not p.toca_renovacion(renov, renov - timedelta(days=30), anual=False)
    assert not p.toca_renovacion(renov, renov - timedelta(days=29), anual=True)


def test_datos_sin_actualizar() -> None:
    ultima = date(2026, 11, 1)
    avisos = [d for d in range(30) if p.dias_sin_datos_a_avisar(ultima, ultima + timedelta(days=d))]
    assert avisos == [3, 10, 17, 24]
    assert p.dias_sin_datos_a_avisar(None, ultima) is None


def test_resumen_matutino_no_duplica_canal() -> None:
    siete_santiago = datetime(2026, 11, 20, 10, 0, tzinfo=UTC)  # 07:00 en Santiago
    assert p.resumen_por_correo(False, siete_santiago)
    assert not p.resumen_por_correo(True, siete_santiago)
    assert not p.resumen_por_correo(False, siete_santiago - timedelta(hours=1))


def test_dispositivo_nuevo_minimiza_datos() -> None:
    usuario = uuid4()
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36 Edg/130.0"
    assert p.navegador_legible(ua) == "Edge en Windows"
    h1 = p.huella_de_dispositivo(usuario, ua, "200.1.2.3")
    assert h1 == p.huella_de_dispositivo(usuario, ua, "200.1.2.99")  # misma red /24
    assert "200.1.2" not in h1 and len(h1) == 64
    assert h1 != p.huella_de_dispositivo(uuid4(), ua, "200.1.2.3")  # atada a la persona
    assert not p.es_dispositivo_nuevo(h1, set())  # primera entrada: no avisa
    assert not p.es_dispositivo_nuevo(h1, {h1})
    assert p.es_dispositivo_nuevo(p.huella_de_dispositivo(usuario, ua, "190.5.6.7"), {h1})
    assert p.destino_enmascarado("+56 9 1234 5678") == "+56 9 **** 5678"
