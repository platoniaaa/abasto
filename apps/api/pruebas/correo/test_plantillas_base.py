"""Plantilla base, correos nuevos, token de baja y reglas de cuándo se envía cada correo (proto/correos). Sin base de datos."""

import base64
import hashlib
import hmac
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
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
from abasto_api.correo.mensaje import MensajeCorreo
from abasto_api.correo.muestras import DATOS_DE_MUESTRA, escribir_muestras
from abasto_api.correo.plantillas import (
    CATEGORIA_OPCIONAL,
    CATEGORIAS,
    LINEA_LEGAL,
    PLANTILLAS,
    ErrorPlantilla,
    renderizar,
)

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


@pytest.mark.parametrize("codigo", sorted(PLANTILLAS))
def test_enlace_baja_si_y_solo_si_es_opcional(codigo: str) -> None:
    assert ("enlace_baja" in PLANTILLAS[codigo].campos) == (codigo in CATEGORIA_OPCIONAL)


def test_baja_en_mensaje_esencial_se_rechaza() -> None:
    def mensaje(plantilla: str) -> MensajeCorreo:
        return MensajeCorreo(plantilla, "ana@abasto.test", "a", "t", "h", baja="http://localhost:3040/correo/baja?token=x")

    assert mensaje("resumen_matutino").baja is not None
    with pytest.raises(ValueError):
        mensaje("verificacion")


@pytest.mark.parametrize("malo", ["javascript:alert(1)", "JavaScript:x", "data:text/html,x", "http://evil.test/x", "//x.test"])
def test_enlaces_exigen_https(malo: str) -> None:
    with pytest.raises(ErrorPlantilla):
        renderizar("resumen_matutino", dict(DATOS_DE_MUESTRA["resumen_matutino"], enlace=malo))


def test_datos_se_escapan_en_la_base() -> None:
    datos = dict(DATOS_DE_MUESTRA["resumen_matutino"], empresa="<b>X</b> & Cía.\r\nBcc: x@y.test")
    asunto, _texto, html = renderizar("resumen_matutino", datos)
    assert "<b>X</b>" not in html and "&lt;b&gt;X&lt;/b&gt; &amp; Cía." in html
    assert "\n" not in asunto and "\r" not in asunto


def test_muestras_se_escriben(tmp_path: Path) -> None:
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
        firmar_baja(CLAVE, uuid4(), "nuevo_dispositivo", AHORA)


def test_token_alterado_vencido_o_de_otra_clave() -> None:
    usuario = uuid4()
    token = firmar_baja(CLAVE, usuario, "renovacion_proxima", AHORA)
    carga, firma = token.split(".")
    otro = firmar_baja(CLAVE, uuid4(), "renovacion_proxima", AHORA).split(".")[0]
    for malo in (f"{otro}.{firma}", f"{carga}.{firma[:-2]}AA", "basura", "", f"{carga}"):
        with pytest.raises(ErrorTokenBaja):
            leer_baja(CLAVE, malo, AHORA)
    with pytest.raises(ErrorTokenBaja):
        leer_baja(CLAVE, token, AHORA + timedelta(days=366))
    with pytest.raises(ErrorTokenBaja):
        leer_baja(clave_de_baja(SecretStr("otra")), token, AHORA)


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def test_token_bien_firmado_de_categoria_no_opcional() -> None:
    carga = f"{uuid4()}|seguridad|{int(AHORA.timestamp())}".encode("ascii")
    firma = hmac.new(CLAVE, carga, hashlib.sha256).digest()
    with pytest.raises(ErrorTokenBaja):
        leer_baja(CLAVE, f"{_b64(carga)}.{_b64(firma)}", AHORA)


# ---------------------------------------------------------------------------------------------- cuándo sale cada correo

CLAVE_DISP = p.clave_de_dispositivo(SecretStr("clave-de-prueba-sintetica"))


def test_fecha_local_es_santiago() -> None:
    # 02:30 UTC del 21 es 23:30 del 20 en Santiago (verano, UTC-3).
    assert p.fecha_local(datetime(2026, 11, 21, 2, 30, tzinfo=UTC)) == date(2026, 11, 20)
    # Invierno (UTC-4): 03:30 UTC del 2 de julio es 23:30 del 1.
    assert p.fecha_local(datetime(2026, 7, 2, 3, 30, tzinfo=UTC)) == date(2026, 7, 1)


def test_siete_en_santiago_en_los_cambios_de_hora() -> None:
    # 2026-04-05 Chile vuelve a UTC-4; 2026-09-06 pasa a UTC-3. Las 7:00 locales caen a otra hora UTC.
    assert p.resumen_por_correo(False, datetime(2026, 4, 5, 11, 0, tzinfo=UTC))
    assert not p.resumen_por_correo(False, datetime(2026, 4, 5, 10, 59, tzinfo=UTC))
    assert p.resumen_por_correo(False, datetime(2026, 9, 6, 10, 0, tzinfo=UTC))
    assert not p.resumen_por_correo(False, datetime(2026, 9, 6, 9, 59, tzinfo=UTC))


def test_idempotencia_por_empresa_y_etapa() -> None:
    persona, e1, e2 = uuid4(), uuid4(), uuid4()
    for tipo in ("resumen_matutino", "datos_sin_actualizar"):
        assert p.clave_idempotencia(tipo, e1, persona, "2026-11-20") == p.clave_idempotencia(tipo, e1, persona, "2026-11-20")
        assert p.clave_idempotencia(tipo, e1, persona, "2026-11-20") != p.clave_idempotencia(tipo, e2, persona, "2026-11-20")
    assert p.clave_idempotencia("prueba_por_vencer", e1, e1, "7") != p.clave_idempotencia("prueba_por_vencer", e1, e1, "1")


def _etapas(regla: Callable[[int], str | None], dias: Iterable[int]) -> dict[str, int]:
    """Simula el trabajador con la idempotencia: cada etapa sale una vez, el primer día de su ventana en que corre."""
    enviadas: dict[str, int] = {}
    for d in dias:
        etapa = regla(d)
        if etapa is not None and etapa not in enviadas:
            enviadas[etapa] = d
    return enviadas


def test_prueba_avisa_a_7_y_1_dia_y_al_vencer() -> None:
    vence = date(2026, 12, 20)
    assert p.correo_de_prueba(vence, vence - timedelta(days=7)) == ("prueba_por_vencer", "7", "7 días")
    assert p.correo_de_prueba(vence, vence - timedelta(days=1)) == ("prueba_por_vencer", "1", "1 día")
    assert p.correo_de_prueba(vence, vence + timedelta(days=1)) == ("prueba_vencida", "vencida", None)
    assert p.correo_de_prueba(vence, vence - timedelta(days=8)) is None
    assert p.correo_de_prueba(vence, vence + timedelta(days=8)) is None

    def regla(d: int) -> str | None:
        r = p.correo_de_prueba(vence, vence - timedelta(days=d))
        return None if r is None else r[1]

    assert _etapas(regla, range(30, -10, -1)) == {"7": 7, "1": 1, "vencida": -1}
    # El trabajador no corre el día 7, el 1 ni el -1: igual sale cada etapa, al día siguiente.
    assert _etapas(regla, [d for d in range(30, -10, -1) if d not in (7, 1, -1)]) == {"7": 6, "1": 0, "vencida": -2}


def test_recordatorio_de_pago_y_renovacion() -> None:
    enviados = date(2026, 11, 10)

    def pago(d: int) -> str | None:
        return p.etapa_recordatorio_pago(enviados, enviados + timedelta(days=d), pagado=False)

    assert _etapas(pago, range(15)) == {"3": 3, "7": 7}
    assert _etapas(pago, [d for d in range(15) if d not in (3, 7)]) == {"3": 4, "7": 8}
    assert p.etapa_recordatorio_pago(enviados, enviados + timedelta(days=3), pagado=True) is None
    renov = date(2027, 1, 1)
    assert p.etapa_renovacion(renov, renov - timedelta(days=30), anual=True) == "30"
    assert p.etapa_renovacion(renov, renov - timedelta(days=29), anual=True) == "30"  # el día 30 no corrió: sale igual
    assert p.etapa_renovacion(renov, renov - timedelta(days=31), anual=True) is None
    assert p.etapa_renovacion(renov, renov - timedelta(days=30), anual=False) is None


def test_datos_sin_actualizar() -> None:
    ultima = date(2026, 11, 1)
    alta = date(2026, 10, 1)

    def regla(d: int) -> str | None:
        r = p.aviso_sin_datos(ultima, alta, ultima + timedelta(days=d))
        return None if r is None else r[0]

    assert sorted(_etapas(regla, range(30)).values()) == [3, 10, 17, 24]
    assert sorted(_etapas(regla, [d for d in range(30) if d not in (3, 10)]).values()) == [4, 11, 17, 24]
    # Sin ninguna carga se cuenta desde el alta: la empresa en prueba que nunca subió datos sí recibe el aviso.
    assert p.aviso_sin_datos(None, alta, alta + timedelta(days=3)) == (f"{alta.isoformat()}/aviso-0", 3)
    assert p.aviso_sin_datos(None, alta, alta + timedelta(days=2)) is None


def test_resumen_matutino_no_duplica_canal() -> None:
    siete_santiago = datetime(2026, 11, 20, 10, 0, tzinfo=UTC)  # 07:00 en Santiago
    assert p.resumen_por_correo(False, siete_santiago)
    assert not p.resumen_por_correo(True, siete_santiago)
    assert not p.resumen_por_correo(False, siete_santiago - timedelta(hours=1))


def test_dispositivo_nuevo_minimiza_datos() -> None:
    usuario = uuid4()
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36 Edg/130.0"
    assert p.navegador_legible(ua) == "Edge en Windows"
    h1 = p.huella_de_dispositivo(CLAVE_DISP, usuario, ua, "200.1.2.3")
    assert h1 == p.huella_de_dispositivo(CLAVE_DISP, usuario, ua, "200.1.77.99")  # misma red /16: el celular cambia de IP
    assert "200.1" not in h1 and len(h1) == 64
    assert h1 != p.huella_de_dispositivo(CLAVE_DISP, uuid4(), ua, "200.1.2.3")  # atada a la persona
    # Sin la clave no se reproduce: el SHA-256 sin clave de la misma base no coincide.
    assert h1 != hashlib.sha256(f"{usuario}|Edge en Windows|200.1.0.0/16".encode()).hexdigest()
    assert h1 != p.huella_de_dispositivo(p.clave_de_dispositivo(SecretStr("otra")), usuario, ua, "200.1.2.3")
    assert not p.es_dispositivo_nuevo(h1, set(), cuenta_con_historial=False)  # primera entrada: no avisa
    assert not p.es_dispositivo_nuevo(h1, {h1}, cuenta_con_historial=True)
    assert p.es_dispositivo_nuevo(p.huella_de_dispositivo(CLAVE_DISP, usuario, ua, "190.5.6.7"), {h1}, cuenta_con_historial=True)
    assert p.es_dispositivo_nuevo(h1, set(), cuenta_con_historial=True)  # cuenta dormida (todo vencido): sí avisa


def test_destino_enmascarado() -> None:
    assert p.destino_enmascarado("+56 9 1234 5678") == "+56 **** 5678"
    assert p.destino_enmascarado("+54 11 1234 5678") == "+54 **** 5678"
    assert p.destino_enmascarado("teams-usuario-12345678") == "**** 5678"
    assert p.destino_enmascarado("ana@empresa.cl") == "a***@empresa.cl"
    assert p.destino_enmascarado("123") == "****"
