"""Plantillas de correo: invitación, avisos y correos de cuenta (01 RF-PLAT-111.CA4, RF-PLAT-114; Tarea 7 de B1).

Cada plantilla tiene un asunto, un texto y un HTML con campos `{campo}`. El reemplazo es el mismo en Python y en la web
(`apps/web/src/lib/correo.ts`, que lee la exportación generada): el valor pasa por `limpiar_linea` en el asunto y en el texto, y
además se escapa en el HTML. Los textos van en español de Chile, con tuteo y sin datos comerciales.

Comandos: `uv run python -m abasto_api.correo.plantillas --exportar` escribe `apps/web/src/lib/correo.plantillas.generado.json` y
`--casos`, `apps/api/pruebas/datos/correo_casos.json` (los casos dorados que comparten las dos piezas).
"""

import argparse
import json
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from abasto_api.ubicaciones import RAIZ_API, RAIZ_REPO

ZONA_SANTIAGO = ZoneInfo("America/Santiago")

ETIQUETA_DE_ROL = {"administrador": "Administrador", "comprador": "Comprador", "encargado_sucursal": "Encargado de sucursal"}

RUTA_EXPORTACION = RAIZ_REPO / "apps" / "web" / "src" / "lib" / "correo.plantillas.generado.json"
RUTA_CASOS = RAIZ_API / "pruebas" / "datos" / "correo_casos.json"

_CAMPO = re.compile(r"\{([a-z_]+)\}")
_ESPACIOS = re.compile("[\\x00-\\x20\\x7f-\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000\\ufeff]+")
"""Todo espacio Unicode y todo carácter de control. La web usa exactamente la misma clase."""
_ESCAPES_HTML = (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ('"', "&quot;"), ("'", "&#x27;"))


class ErrorPlantilla(KeyError):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 7
    """La plantilla no existe, o los datos no calzan con sus campos. Dice el código y los nombres de campo, nunca un valor."""


@dataclass(frozen=True)
class Plantilla:
    """Una plantilla: `asunto`, `texto` y `html` con campos `{campo}`, y el conjunto de `campos` que exige."""

    codigo: str
    asunto: str
    texto: str
    html: str
    campos: frozenset[str]


# ----------------------------------------------------------------------------------------------------- armado del HTML

_PALETA_FONDO = "#F7F3EA"
_PALETA_TEXTO = "#12262E"
_PALETA_BOTON = "#0E5A74"
_ESTILO_PAGINA = (
    f"margin:0;padding:24px;background:{_PALETA_FONDO};color:{_PALETA_TEXTO};"
    "font-family:Arial,Helvetica,sans-serif;font-size:16px;line-height:1.5"
)
_ESTILO_TARJETA = "max-width:560px;margin:0 auto;padding:24px;background:#FFFFFF;border-radius:8px"
_ESTILO_PARRAFO = "margin:0 0 16px 0"
_ESTILO_BOTON = (
    f"display:inline-block;padding:12px 20px;background:{_PALETA_BOTON};color:#FFFFFF;text-decoration:none;"
    "border-radius:6px;font-weight:bold"
)
_ESTILO_ENLACE = f"color:{_PALETA_BOTON};word-break:break-all"
_ESTILO_PIE = f"margin:24px 0 0 0;font-size:13px;color:{_PALETA_TEXTO}"


def _html(titulo: str, parrafos: Sequence[str], boton: tuple[str, str] | None = None, pie: str | None = None) -> str:
    """El documento HTML con estilos en línea y sin imágenes remotas. `boton` es (texto, campo del enlace)."""
    partes = [
        f'<!doctype html><html lang="es"><body style="{_ESTILO_PAGINA}"><div style="{_ESTILO_TARJETA}">',
        f'<h1 style="margin:0 0 16px 0;font-size:20px;color:{_PALETA_TEXTO}">{titulo}</h1>',
    ]
    partes.extend(f'<p style="{_ESTILO_PARRAFO}">{p}</p>' for p in parrafos)
    if boton is not None:
        texto, campo = boton
        partes.append(f'<p style="{_ESTILO_PARRAFO}"><a href="{{{campo}}}" style="{_ESTILO_BOTON}">{texto}</a></p>')
        partes.append(f'<p style="{_ESTILO_PARRAFO}">Si el botón no funciona, copia este enlace en tu navegador:<br>')
        partes.append(f'<a href="{{{campo}}}" style="{_ESTILO_ENLACE}">{{{campo}}}</a></p>')
    if pie is not None:
        partes.append(f'<p style="{_ESTILO_PIE}">{pie}</p>')
    partes.append("</div></body></html>")
    return "".join(partes)


def _plantilla(
    codigo: str,
    asunto: str,
    campos: Sequence[str],
    texto: str,
    titulo: str,
    parrafos: Sequence[str],
    boton: tuple[str, str] | None = None,
    pie: str | None = None,
) -> Plantilla:
    html = _html(titulo, parrafos, boton, pie)
    plantilla = Plantilla(codigo, asunto, texto, html, frozenset(campos))
    for nombre, contenido in (("asunto", asunto), ("texto", texto), ("html", html)):
        sobran = set(_CAMPO.findall(contenido)) - plantilla.campos
        if sobran:
            raise ValueError(f"{codigo}: el {nombre} usa campos que no declara: {sorted(sobran)}")
    faltan = plantilla.campos - set(_CAMPO.findall(texto))
    if faltan:
        raise ValueError(f"{codigo}: el texto no usa todos sus campos: {sorted(faltan)}")
    return plantilla


def _todas() -> dict[str, Plantilla]:
    lista = [
        _plantilla(
            "invitacion",
            "{invitador} te invitó a {empresa} en Abasto como {rol}",
            ("invitador", "empresa", "rol", "enlace", "vence"),
            "Hola:\n\n{invitador} te invitó a {empresa} en Abasto como {rol}.\n\n"
            "Para aceptar la invitación, abre este enlace:\n{enlace}\n\n"
            "El enlace sirve una sola vez y vence el {vence}.\n\n"
            "Si no esperabas esta invitación, puedes ignorar este correo.\n\nEquipo Abasto\n",
            "Te invitaron a Abasto",
            ["{invitador} te invitó a {empresa} en Abasto como {rol}.", "El enlace sirve una sola vez y vence el {vence}."],
            ("Aceptar la invitación", "enlace"),
            "Si no esperabas esta invitación, puedes ignorar este correo.",
        ),
        _plantilla(
            "aviso",
            "[Abasto] {texto}",
            ("texto", "empresa", "enlace", "enlace_preferencias"),
            "{texto}\n\nEmpresa: {empresa}\n\nVer en Abasto: {enlace}\n\n"
            "Recibes este aviso por correo porque así lo tienes configurado. "
            "Puedes elegir qué avisos recibir en: {enlace_preferencias}\n",
            "Tienes un aviso en Abasto",
            ["{texto}", "Empresa: {empresa}"],
            ("Ver en Abasto", "enlace"),
            "Recibes este aviso por correo porque así lo tienes configurado. "
            'Puedes elegir qué avisos recibir en <a href="{enlace_preferencias}" style="'
            + _ESTILO_ENLACE
            + '">tus preferencias</a>.',
        ),
        _plantilla(
            "aviso_obligatorio",
            "[Abasto] {texto}",
            ("texto", "empresa", "enlace"),
            "{texto}\n\nEmpresa: {empresa}\n\nVer en Abasto: {enlace}\n\n"
            "Este aviso es parte del servicio y no se puede desactivar.\n",
            "Tienes un aviso en Abasto",
            ["{texto}", "Empresa: {empresa}"],
            ("Ver en Abasto", "enlace"),
            "Este aviso es parte del servicio y no se puede desactivar.",
        ),
        _plantilla(
            "verificacion",
            "Confirma tu correo en Abasto",
            ("nombre", "enlace", "vigencia"),
            "Hola {nombre}:\n\nPara terminar de crear tu cuenta en Abasto, confirma tu correo abriendo este enlace:\n{enlace}\n\n"
            "El enlace vence en {vigencia}.\n\n"
            "Si no creaste una cuenta en Abasto, puedes ignorar este correo.\n\nEquipo Abasto\n",
            "Confirma tu correo",
            ["Hola {nombre}:", "Para terminar de crear tu cuenta en Abasto, confirma tu correo. El enlace vence en {vigencia}."],
            ("Confirmar mi correo", "enlace"),
            "Si no creaste una cuenta en Abasto, puedes ignorar este correo.",
        ),
        _plantilla(
            "recuperacion",
            "Crea una contraseña nueva en Abasto",
            ("nombre", "enlace", "vigencia"),
            "Hola {nombre}:\n\nRecibimos una solicitud para crear una contraseña nueva en tu cuenta de Abasto. "
            "Abre este enlace para elegirla:\n{enlace}\n\nEl enlace sirve una sola vez y vence en {vigencia}.\n\n"
            "Si no lo pediste tú, ignora este correo: tu contraseña actual sigue siendo la misma.\n\nEquipo Abasto\n",
            "Crea una contraseña nueva",
            [
                "Hola {nombre}:",
                "Recibimos una solicitud para crear una contraseña nueva en tu cuenta. "
                "El enlace sirve una sola vez y vence en {vigencia}.",
            ],
            ("Crear contraseña nueva", "enlace"),
            "Si no lo pediste tú, ignora este correo: tu contraseña actual sigue siendo la misma.",
        ),
        _plantilla(
            "ya_tienes_cuenta",
            "Ya tienes una cuenta en Abasto",
            ("enlace_entrar", "enlace_recuperar"),
            "Hola:\n\nAlguien intentó registrarse en Abasto con este correo, pero ya tienes una cuenta.\n\n"
            "Para entrar, usa este enlace:\n{enlace_entrar}\n\n"
            "Si olvidaste tu contraseña, puedes crear una nueva aquí:\n{enlace_recuperar}\n\n"
            "Si no fuiste tú, no necesitas hacer nada.\n\nEquipo Abasto\n",
            "Ya tienes una cuenta",
            [
                "Alguien intentó registrarse en Abasto con este correo, pero ya tienes una cuenta.",
                'Si olvidaste tu contraseña, <a href="{enlace_recuperar}" style="'
                + _ESTILO_ENLACE
                + '">crea una nueva aquí</a>.',
            ],
            ("Entrar a Abasto", "enlace_entrar"),
            "Si no fuiste tú, no necesitas hacer nada.",
        ),
        _plantilla(
            "contrasena_cambiada",
            "Tu contraseña de Abasto cambió",
            ("nombre", "enlace_recuperar"),
            "Hola {nombre}:\n\nLa contraseña de tu cuenta de Abasto acaba de cambiar.\n\n"
            "Si fuiste tú, no necesitas hacer nada. Si no fuiste tú, crea una contraseña nueva de inmediato en este enlace:\n"
            "{enlace_recuperar}\n\nEquipo Abasto\n",
            "Tu contraseña cambió",
            ["Hola {nombre}:", "La contraseña de tu cuenta de Abasto acaba de cambiar. Si fuiste tú, no necesitas hacer nada."],
            ("Crear una contraseña nueva", "enlace_recuperar"),
            "Si no fuiste tú, crea una contraseña nueva de inmediato.",
        ),
        _plantilla(
            "cuenta_eliminada",
            "Tu cuenta de Abasto fue eliminada",
            ("nombre",),
            "Hola {nombre}:\n\nTu cuenta de Abasto fue eliminada y ya no puedes entrar con este correo.\n\n"
            "Si no pediste esto, avísanos de inmediato.\n\nEquipo Abasto\n",
            "Tu cuenta fue eliminada",
            ["Hola {nombre}:", "Tu cuenta de Abasto fue eliminada y ya no puedes entrar con este correo."],
            None,
            "Si no pediste esto, avísanos de inmediato.",
        ),
        _plantilla(
            "bloqueo_por_intentos",
            "Bloqueamos tu entrada a Abasto por unos minutos",
            ("minutos", "enlace_recuperar"),
            "Hola:\n\nDetectamos varios intentos fallidos de entrar a tu cuenta de Abasto, "
            "así que bloqueamos la entrada por {minutos} minutos.\n\n"
            "Si fuiste tú, espera ese tiempo y vuelve a intentarlo. "
            "Si no fuiste tú, crea una contraseña nueva aquí:\n{enlace_recuperar}\n\n"
            "Equipo Abasto\n",
            "Bloqueamos tu entrada por unos minutos",
            ["Detectamos varios intentos fallidos de entrar a tu cuenta, así que bloqueamos la entrada por {minutos} minutos."],
            ("Crear una contraseña nueva", "enlace_recuperar"),
            "Si fuiste tú, espera ese tiempo y vuelve a intentarlo.",
        ),
        # Comprador digital (04 RF-COM-011 tabla 3.6-B y 05 RF-ABA-143). El pie es fijo: nadie escribe un mensaje libre.
        _plantilla(
            "oc_proveedor",
            "Orden de compra N° {numero} · {empresa}",
            ("proveedor", "numero", "empresa", "sucursal", "total", "firmante", "correo_firmante"),
            "Hola, {proveedor}:\n\nTe enviamos la orden de compra N° {numero} de {empresa}, para despachar a {sucursal}.\n\n"
            "Total neto: {total}.\nAdjuntamos el detalle en PDF y en Excel.\n\n"
            "Por favor confirma la fecha de entrega respondiendo este correo.\n\n{firmante}\n{correo_firmante}\n\n"
            "--\nEste correo lo envió {empresa} con Abasto.\n",
            "Orden de compra N° {numero}",
            [
                "Hola, {proveedor}:",
                "Te enviamos la orden de compra N° {numero} de {empresa}, para despachar a {sucursal}.",
                "Total neto: {total}. Adjuntamos el detalle en PDF y en Excel.",
                "Por favor confirma la fecha de entrega respondiendo este correo.",
                "{firmante} · {correo_firmante}",
            ],
            None,
            "Este correo lo envió {empresa} con Abasto.",
        ),
        _plantilla(
            "oc_proveedor_con_enlace",
            "Orden de compra N° {numero} · {empresa}",
            ("proveedor", "numero", "empresa", "sucursal", "total", "firmante", "correo_firmante", "enlace"),
            "Hola, {proveedor}:\n\nTe enviamos la orden de compra N° {numero} de {empresa}, para despachar a {sucursal}.\n\n"
            "Total neto: {total}.\nAdjuntamos el detalle en PDF y en Excel.\n\n"
            "Confirma la fecha de entrega (o propón otra) y avísanos cuando despaches en este enlace, sin crear cuenta:\n"
            "{enlace}\n\nEl enlace vence en 30 días.\n\n{firmante}\n{correo_firmante}\n\n"
            "--\nEste correo lo envió {empresa} con Abasto.\n",
            "Orden de compra N° {numero}",
            [
                "Hola, {proveedor}:",
                "Te enviamos la orden de compra N° {numero} de {empresa}, para despachar a {sucursal}.",
                "Total neto: {total}. Adjuntamos el detalle en PDF y en Excel.",
                "Confirma la fecha de entrega (o propón otra) y avísanos cuando despaches, sin crear cuenta. "
                "El enlace vence en 30 días.",
                "{firmante} · {correo_firmante}",
            ],
            ("Confirmar la entrega", "enlace"),
            "Este correo lo envió {empresa} con Abasto.",
        ),
        _plantilla(
            "oc_seguimiento",
            "Seguimiento de la orden de compra N° {numero} · {empresa}",
            (
                "proveedor",
                "numero",
                "empresa",
                "fecha_envio",
                "fecha_esperada",
                "pendiente",
                "nota",
                "firmante",
                "correo_firmante",
            ),
            "Hola, {proveedor}:\n\nEl {fecha_envio} te enviamos la orden de compra N° {numero} de {empresa} y esperábamos "
            "recibirla el {fecha_esperada}. Todavía nos falta: {pendiente}.\n\n"
            "¿Nos confirmas cuándo llega? Puedes responder este correo.\n\n{nota}\n\n{firmante}\n{correo_firmante}\n\n"
            "--\nEste correo lo envió {empresa} con Abasto.\n",
            "Seguimiento de la OC N° {numero}",
            [
                "Hola, {proveedor}:",
                "El {fecha_envio} te enviamos la orden de compra N° {numero} de {empresa} y esperábamos recibirla el "
                "{fecha_esperada}. Todavía nos falta: {pendiente}.",
                "¿Nos confirmas cuándo llega? Puedes responder este correo.",
                "{nota}",
                "{firmante} · {correo_firmante}",
            ],
            None,
            "Este correo lo envió {empresa} con Abasto.",
        ),
        _plantilla(
            "contratacion",
            "[Abasto] {titulo}: {empresa}",
            ("titulo", "empresa", "detalle"),
            "Hola:\n\n{titulo}.\n\nEmpresa: {empresa}\n\n{detalle}\n\nEquipo Abasto\n",
            "{titulo}",
            ["Empresa: {empresa}", "{detalle}"],
            None,
            "Te escribimos porque hubo un cambio en el plan o la contratación de Abasto.",
        ),
    ]
    return {p.codigo: p for p in lista}


PLANTILLAS: Mapping[str, Plantilla] = _todas()
"""Las nueve plantillas de la Tarea 7, las dos del correo al proveedor (comprador digital, 05 RF-ABA-142 y RF-ABA-143) y la de
la contratación directa (01 RF-PLAT-073.CA4)."""


# ----------------------------------------------------------------------------------------------------------- reemplazo


def limpiar_linea(valor: str) -> str:
    """Toda secuencia de espacios Unicode y de caracteres de control pasa a un espacio, y se recorta."""
    return _ESPACIOS.sub(" ", valor).strip(" ")


def _escapar_html(valor: str) -> str:
    for caracter, entidad in _ESCAPES_HTML:
        valor = valor.replace(caracter, entidad)
    return valor


def renderizar(codigo: str, datos: Mapping[str, str]) -> tuple[str, str, str]:
    """(asunto, texto, html) de la plantilla con `datos`. Un campo que falta o que sobra lanza `ErrorPlantilla`."""
    plantilla = PLANTILLAS.get(codigo)
    if plantilla is None:
        raise ErrorPlantilla(codigo)
    nombres = set(datos)
    if nombres != plantilla.campos:
        faltan, sobran = sorted(plantilla.campos - nombres), sorted(nombres - plantilla.campos)
        raise ErrorPlantilla(f"{codigo}: faltan {faltan} y sobran {sobran}")
    limpios = {nombre: limpiar_linea(valor) for nombre, valor in datos.items()}
    asunto = _CAMPO.sub(lambda m: limpios[m.group(1)], plantilla.asunto)
    texto = _CAMPO.sub(lambda m: limpios[m.group(1)], plantilla.texto)
    html = _CAMPO.sub(lambda m: _escapar_html(limpios[m.group(1)]), plantilla.html)
    return asunto, texto, html


def texto_de_instante(instante: datetime) -> str:
    """`dd-mm-aaaa HH:MM` en America/Santiago."""
    return instante.astimezone(ZONA_SANTIAGO).strftime("%d-%m-%Y %H:%M")


# --------------------------------------------------------------------------------------------------- exportación y casos


def exportar_plantillas() -> dict[str, dict[str, object]]:
    """`{codigo: {"asunto", "texto", "html", "campos": [ordenados]}}` con las claves ordenadas: lo que lee la web."""
    return {
        codigo: {"asunto": p.asunto, "campos": sorted(p.campos), "html": p.html, "texto": p.texto}
        for codigo, p in sorted(PLANTILLAS.items())
    }


_ENLACE_RECUPERAR = "http://localhost:3000/recuperar-contrasena"
_CASOS: tuple[tuple[str, str, dict[str, str]], ...] = (
    (
        "verificación normal",
        "verificacion",
        {"nombre": "Ana", "enlace": "http://localhost:3000/api/auth/verify-email?token=T1", "vigencia": "24 horas"},
    ),
    (
        "invitación con saltos de línea y etiquetas en los datos",
        "invitacion",
        {
            "invitador": "Ana\r\nBcc: x@abasto.test",
            "empresa": "Empresa <b>X</b>",
            "rol": "Comprador",
            "enlace": "http://localhost:3000/invitacion/TOKEN123",
            "vence": "09-11-2026 10:00",
        },
    ),
    (
        "aviso con comillas y ampersand",
        "aviso",
        {
            "texto": 'La carga "ventas" de O\'Higgins & Cía. fue rechazada.',
            "empresa": "Ferretería Prueba Uno SpA",
            "enlace": "http://localhost:3000/avisos?aviso=AAA&x=1",
            "enlace_preferencias": "http://localhost:3000/perfil/avisos",
        },
    ),
    ("bloqueo por intentos", "bloqueo_por_intentos", {"minutos": "15", "enlace_recuperar": _ENLACE_RECUPERAR}),
)


def casos_dorados() -> list[dict[str, object]]:
    """Los casos que comparten Python y la web: `nombre`, `plantilla`, `datos` y lo `esperado` según Python."""
    resultado: list[dict[str, object]] = []
    for nombre, codigo, datos in _CASOS:
        asunto, texto, html = renderizar(codigo, datos)
        resultado.append(
            {"nombre": nombre, "plantilla": codigo, "datos": datos, "esperado": {"asunto": asunto, "texto": texto, "html": html}}
        )
    return resultado


def _escribir(ruta: Path, contenido: object) -> None:
    ruta.write_text(json.dumps(contenido, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def principal(argv: Sequence[str] | None = None) -> int:
    """`--exportar` y `--casos`: escriben los dos archivos generados."""
    analizador = argparse.ArgumentParser(prog="python -m abasto_api.correo.plantillas")
    analizador.add_argument("--exportar", action="store_true", help=f"escribe {RUTA_EXPORTACION.name}")
    analizador.add_argument("--casos", action="store_true", help=f"escribe {RUTA_CASOS.name}")
    args = analizador.parse_args(argv)
    if not (args.exportar or args.casos):
        analizador.error("pide --exportar, --casos o los dos")
    if args.exportar:
        _escribir(RUTA_EXPORTACION, exportar_plantillas())
        print(f"Escrito {RUTA_EXPORTACION}")
    if args.casos:
        _escribir(RUTA_CASOS, casos_dorados())
        print(f"Escrito {RUTA_CASOS}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
