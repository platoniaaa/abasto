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
_ETIQUETA = re.compile(r"<[^>]*>")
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
_PALETA_SUAVE = "#5B6B71"
_FUENTE = "font-family:Arial,Helvetica,sans-serif"
_ESTILO_PAGINA = f"margin:0;padding:0;background:{_PALETA_FONDO};color:{_PALETA_TEXTO};{_FUENTE}"
_ESTILO_CELDA = f"padding:24px;background:#FFFFFF;color:{_PALETA_TEXTO};{_FUENTE};font-size:16px;line-height:1.5"
_ESTILO_PARRAFO = "margin:0 0 16px 0"
_ESTILO_PIE_LEGAL = f"padding:16px 24px;{_FUENTE};font-size:12px;line-height:1.5;color:{_PALETA_SUAVE}"
_ESTILO_OCULTO = "display:none;max-height:0;overflow:hidden;opacity:0;mso-hide:all"
_ESTILO_SELLO = (
    f"display:inline-block;width:32px;height:32px;line-height:32px;border-radius:16px;background:#FFFFFF;color:{_PALETA_BOTON};"
    f"text-align:center;font-weight:bold;font-size:22px;{_FUENTE}"
)
_ESTILO_MARCA = f"color:#FFFFFF;font-weight:bold;font-size:20px;vertical-align:middle;padding-left:8px;{_FUENTE}"

LINEA_LEGAL = "Abasto · Santiago, Chile · Tratamos tus datos según nuestra política de privacidad."
"""Pie legal común. TODO(definitiva): razón social, RUT y dirección cuando el fundador constituya la sociedad."""
_LINEA_ESENCIAL = "Este correo es parte de tu cuenta y siempre llega. Los correos opcionales los eliges en tu perfil de Abasto."
_LINEA_EXTERNA = "Te escribimos por una orden de compra. Abasto es el sistema de compras de quien te la envía."
_ESTILO_BOTON = (
    f"display:inline-block;padding:12px 20px;background:{_PALETA_BOTON};color:#FFFFFF;text-decoration:none;"
    "border-radius:6px;font-weight:bold"
)
_ESTILO_ENLACE = f"color:{_PALETA_BOTON};word-break:break-all"
_ESTILO_PIE = f"margin:24px 0 0 0;font-size:13px;color:{_PALETA_TEXTO}"


def _pie_de_preferencias(campos: frozenset[str], externo: bool) -> tuple[str, str]:
    """(html, texto) de la línea de preferencias: baja de la categoría, enlace a preferencias o aviso de correo esencial."""
    if "enlace_baja" in campos:
        return (
            "¿No quieres recibir este tipo de correo? "
            f'<a href="{{enlace_baja}}" style="{_ESTILO_ENLACE}">Dejar de recibirlo</a>.',
            "Para dejar de recibir este tipo de correo: {enlace_baja}",
        )
    if "enlace_preferencias" in campos:
        return (
            f'<a href="{{enlace_preferencias}}" style="{_ESTILO_ENLACE}">Elige qué correos recibir</a>.',
            "Elige qué correos recibir: {enlace_preferencias}",
        )
    linea = _LINEA_EXTERNA if externo else _LINEA_ESENCIAL
    return linea, linea


def _html(
    titulo: str,
    parrafos: Sequence[str],
    boton: tuple[str, str] | None = None,
    pie: str | None = None,
    *,
    vista_previa: str = "",
    preferencias: str = "",
) -> str:
    """El documento HTML base: tablas y estilos en línea (Outlook y Gmail), ancho máximo 560 px (celular), sin imágenes remotas.

    Encabezado petróleo con el sello «a» de la marca, cuerpo blanco y pie con la línea legal y la de preferencias. La vista previa
    va oculta al comienzo: es lo que muestran las bandejas junto al asunto.
    """
    partes = [
        '<!doctype html><html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light">'
        f"<title>{titulo}</title></head>",
        f'<body style="{_ESTILO_PAGINA}"><div style="{_ESTILO_OCULTO}">{vista_previa}</div>',
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{_PALETA_FONDO}">'
        '<tr><td align="center" style="padding:24px 12px">',
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:560px">',
        f'<tr><td style="background:{_PALETA_BOTON};padding:16px 24px;border-radius:8px 8px 0 0">'
        f'<span style="{_ESTILO_SELLO}">a</span><span style="{_ESTILO_MARCA}">Abasto</span></td></tr>',
        f'<tr><td style="{_ESTILO_CELDA}">',
        f'<h1 style="margin:0 0 16px 0;font-size:20px;line-height:1.3;color:{_PALETA_TEXTO}">{titulo}</h1>',
    ]
    partes.extend(f'<p style="{_ESTILO_PARRAFO}">{p}</p>' for p in parrafos)
    if boton is not None:
        texto, campo = boton
        partes.append(f'<p style="{_ESTILO_PARRAFO}"><a href="{{{campo}}}" style="{_ESTILO_BOTON}">{texto}</a></p>')
        partes.append(f'<p style="{_ESTILO_PARRAFO}">Si el botón no funciona, copia este enlace en tu navegador:<br>')
        partes.append(f'<a href="{{{campo}}}" style="{_ESTILO_ENLACE}">{{{campo}}}</a></p>')
    if pie is not None:
        partes.append(f'<p style="{_ESTILO_PIE}">{pie}</p>')
    partes.append("</td></tr>")
    partes.append(
        f'<tr><td style="{_ESTILO_PIE_LEGAL}"><p style="margin:0 0 8px 0">{preferencias}</p>'
        f'<p style="margin:0">{LINEA_LEGAL}</p></td></tr>'
    )
    partes.append("</table></td></tr></table></body></html>")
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
    *,
    vista_previa: str | None = None,
    externo: bool = False,
) -> Plantilla:
    conjunto = frozenset(campos)
    pref_html, pref_texto = _pie_de_preferencias(conjunto, externo)
    if vista_previa is None:
        primero = next((p for p in parrafos if not p.startswith("Hola")), parrafos[0] if parrafos else titulo)
        vista_previa = _ETIQUETA.sub("", primero)
    html = _html(titulo, parrafos, boton, pie, vista_previa=vista_previa, preferencias=pref_html)
    ya_tiene_preferencias = pref_texto in texto or ("enlace_preferencias" in conjunto and "{enlace_preferencias}" in texto)
    pie_texto = LINEA_LEGAL if ya_tiene_preferencias else f"{pref_texto}\n{LINEA_LEGAL}"
    texto = f"{texto.rstrip(chr(10))}\n\n--\n{pie_texto}\n"
    plantilla = Plantilla(codigo, asunto, texto, html, conjunto)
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
            "Confirma tu correo: así entras a Abasto",
            ("nombre", "enlace", "vigencia"),
            "Hola {nombre}:\n\nTu cuenta en Abasto está casi lista. Confirma tu correo y entras directo a registrar tu negocio; "
            "con tus planillas Abasto te muestra qué comprar.\n\n"
            "Confirma tu correo abriendo este enlace:\n{enlace}\n\n"
            "El enlace vence en {vigencia}.\n\n"
            "Si no creaste una cuenta en Abasto, puedes ignorar este correo.\n\nEquipo Abasto\n",
            "Confirma tu correo: así entras a Abasto",
            [
                "Hola {nombre}:",
                "Tu cuenta en Abasto está casi lista. Confirma tu correo y entras directo a registrar tu negocio; con tus "
                "planillas Abasto te muestra qué comprar.",
                "El enlace vence en {vigencia}.",
            ],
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
            "crea_tu_contrasena",
            "Crea tu contraseña de Abasto",
            ("nombre", "enlace", "vigencia"),
            "Hola {nombre}:\n\nTu correo quedó confirmado desde otro equipo o navegador. Por seguridad quitamos la contraseña "
            "que se escribió al registrarse: así nadie más puede entrar a tu cuenta. Crea la tuya aquí:\n{enlace}\n\n"
            "El enlace sirve una sola vez y vence en {vigencia}. "
            "Si vence, pide otro en «¿Olvidaste tu contraseña?».\n\n"
            "Si no creaste una cuenta en Abasto, puedes ignorar este correo.\n\nEquipo Abasto\n",
            "Crea tu contraseña",
            [
                "Hola {nombre}:",
                "Tu correo quedó confirmado desde otro equipo o navegador. Por seguridad quitamos la contraseña que se escribió "
                "al registrarse: así nadie más puede entrar a tu cuenta.",
                "El enlace sirve una sola vez y vence en {vigencia}. Si vence, pide otro en «¿Olvidaste tu contraseña?».",
            ],
            ("Crear mi contraseña", "enlace"),
            "Si no creaste una cuenta en Abasto, puedes ignorar este correo.",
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
            "borrado_programado",
            "Programamos el borrado de {empresa} para el {fecha}",
            ("nombre", "empresa", "fecha", "dias_respaldo", "enlace"),
            "Hola {nombre}:\n\nProgramamos el borrado de {empresa} para el {fecha}. Hasta entonces nadie de la empresa puede "
            "usar Abasto y los datos siguen intactos. Después se borran y no se puede deshacer; las copias de respaldo con esos "
            "datos vencen solas a más tardar {dias_respaldo} días después.\n\n"
            "Si fue un error, cancela el borrado antes de esa fecha (también puedes descargar los datos ahí):\n{enlace}\n\n"
            "Equipo Abasto\n",
            "Programamos el borrado de {empresa}",
            [
                "Hola {nombre}:",
                "Programamos el borrado de <strong>{empresa}</strong> para el <strong>{fecha}</strong>. Hasta entonces nadie de "
                "la empresa puede usar Abasto y los datos siguen intactos.",
                "Después se borran y no se puede deshacer; las copias de respaldo con esos datos vencen solas a más tardar "
                "{dias_respaldo} días después. Mientras tanto puedes descargar los datos.",
            ],
            ("Cancelar el borrado", "enlace"),
        ),
        _plantilla(
            "borrado_recordatorio",
            "Falta poco: el {fecha} se borran los datos de {empresa}",
            ("nombre", "empresa", "fecha", "dias_respaldo", "enlace"),
            "Hola {nombre}:\n\nEl {fecha} se borran los datos de {empresa}. Después no se puede deshacer; las copias de respaldo "
            "vencen solas a más tardar {dias_respaldo} días después.\n\n"
            "Todavía puedes descargar los datos o cancelar el borrado aquí:\n{enlace}\n\nEquipo Abasto\n",
            "Falta poco para borrar los datos de {empresa}",
            [
                "Hola {nombre}:",
                "El <strong>{fecha}</strong> se borran los datos de <strong>{empresa}</strong>. Después no se puede deshacer; "
                "las copias de respaldo vencen solas a más tardar {dias_respaldo} días después.",
                "Todavía puedes descargar los datos o cancelar el borrado.",
            ],
            ("Descargar o cancelar", "enlace"),
        ),
        _plantilla(
            "borrado_cancelado",
            "Cancelamos el borrado de {empresa}",
            ("nombre", "empresa", "enlace"),
            "Hola {nombre}:\n\nEl borrado de {empresa} se canceló y sus datos siguen como estaban.\n\n"
            "Entra a Abasto: {enlace}\n\nEquipo Abasto\n",
            "Cancelamos el borrado de {empresa}",
            ["Hola {nombre}:", "El borrado de <strong>{empresa}</strong> se canceló y sus datos siguen como estaban."],
            ("Entrar a Abasto", "enlace"),
        ),
        # Sale justo antes de borrar (después ya no hay a quién escribirle), así que dice lo que va a pasar.
        _plantilla(
            "empresa_eliminada",
            "Vamos a eliminar {empresa} de Abasto",
            ("nombre", "empresa", "fecha", "cuenta", "dias_respaldo"),
            "Hola {nombre}:\n\nVamos a eliminar {empresa} de Abasto: el plazo para cancelar terminó y el borrado empieza el "
            "{fecha}. {cuenta}\n\n"
            "Ya no se puede deshacer. Quedarán fuera de Abasto, por un tiempo, los registros del correo, del monitoreo y del "
            "servidor (con identificadores) y lo que conserve el proveedor del modelo de lenguaje. Las copias de respaldo con "
            "esos datos vencen a más tardar a los {dias_respaldo} días corridos. Este es el último correo sobre esta empresa.\n\n"
            "Equipo Abasto\n",
            "Vamos a eliminar {empresa} de Abasto",
            [
                "Hola {nombre}:",
                "Vamos a eliminar <strong>{empresa}</strong> de Abasto: el plazo para cancelar terminó y el borrado "
                "empieza el {fecha}. {cuenta}",
                "Ya no se puede deshacer. Quedarán fuera de Abasto, por un tiempo, los registros del correo, del monitoreo y del "
                "servidor (con identificadores) y lo que conserve el proveedor del modelo de lenguaje. Las copias de respaldo "
                "con esos datos vencen a más tardar a los {dias_respaldo} días corridos. Este es el último correo sobre esta "
                "empresa.",
            ],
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
            externo=True,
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
            externo=True,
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
            externo=True,
        ),
        _plantilla(
            "oc_anulada",
            "Orden de compra N° {numero} anulada · {empresa}",
            ("proveedor", "numero", "empresa", "sucursal", "firmante", "correo_firmante"),
            "Hola, {proveedor}:\n\nTe avisamos que {empresa} anuló la orden de compra N° {numero}, que te enviamos para "
            "despachar a {sucursal}.\n\nPor favor no la despaches. Si ya la preparaste o tienes dudas, responde este correo.\n\n"
            "{firmante}\n{correo_firmante}\n\n--\nEste correo lo envió {empresa} con Abasto.\n",
            "Orden de compra N° {numero} anulada",
            [
                "Hola, {proveedor}:",
                "Te avisamos que {empresa} anuló la orden de compra N° {numero}, que te enviamos para despachar a {sucursal}.",
                "Por favor no la despaches. Si ya la preparaste o tienes dudas, responde este correo.",
                "{firmante} · {correo_firmante}",
            ],
            None,
            "Este correo lo envió {empresa} con Abasto.",
            externo=True,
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
        _plantilla(
            "reunion_puesta_en_marcha",
            "[Abasto] {titulo}: {empresa}",
            ("titulo", "empresa", "cuando", "persona", "detalle"),
            "Hola:\n\n{titulo}.\n\nEmpresa: {empresa}\nCuándo: {cuando}\nCon: {persona}\n\n{detalle}\n\n"
            "La invitación va adjunta (reunion-abasto.ics): ábrela para sumarla a tu calendario.\n\nEquipo Abasto\n",
            "{titulo}",
            [
                "Empresa: {empresa}",
                "<strong>Cuándo: {cuando}</strong><br>Con: {persona}",
                "{detalle}",
                "La invitación va adjunta (reunion-abasto.ics): ábrela para sumarla a tu calendario.",
            ],
            None,
            "Te escribimos por la reunión de puesta en marcha de Abasto (01 RF-PLAT-074).",
            vista_previa="{cuando} · Puesta en marcha de Abasto",
        ),
        *_plantillas_del_ciclo_de_vida(),
    ]
    return {p.codigo: p for p in lista}


def _plantillas_del_ciclo_de_vida() -> list[Plantilla]:
    """Prueba, pago, renovación, resúmenes, datos sin actualizar y seguridad (proto/correos).

    Todo número (montos, días, conteos) lo calcula Abasto y llega como campo: la plantilla nunca lo inventa ni lo redacta la IA.
    """
    firma = "\n\nEquipo Abasto\n"
    return [
        _plantilla(
            "bienvenida_gratis",
            "Bienvenido a Abasto",
            ("nombre", "empresa", "enlace"),
            "Hola {nombre}:\n\nTu cuenta gratis ya está lista, sin fecha de término. Sube tus ventas y Abasto te ayuda con el "
            "primer pedido.\n\nEmpresa: {empresa}\n\nEntra aquí: {enlace}" + firma,
            "Bienvenido a Abasto",
            [
                "Hola {nombre}:",
                "Tu cuenta gratis ya está lista, sin fecha de término. Sube tus ventas y Abasto te ayuda con el primer pedido.",
                "Empresa: {empresa}",
            ],
            ("Entrar a Abasto", "enlace"),
            vista_previa="Tu cuenta gratis no vence.",
        ),
        # La prueba de 30 días ya no existe (25-11-2026): estas tres quedan registradas para el historial, pero no se envían.
        _plantilla(
            "bienvenida_prueba",
            "Bienvenido a Abasto: tu prueba gratis de 30 días ya empezó",
            ("nombre", "empresa", "vence", "enlace"),
            "Hola {nombre}:\n\nTu prueba gratis de Abasto para {empresa} ya está activa y dura hasta el {vence}.\n\n"
            "Para partir, sube tus ventas y tu stock: con eso Abasto calcula qué comprar y te lo cuenta cada mañana.\n\n"
            "Entra aquí: {enlace}" + firma,
            "Tu prueba gratis ya empezó",
            [
                "Hola {nombre}:",
                "Tu prueba gratis de Abasto para {empresa} ya está activa y dura hasta el {vence}.",
                "Para partir, sube tus ventas y tu stock: con eso Abasto calcula qué comprar y te lo cuenta cada mañana.",
            ],
            ("Entrar a Abasto", "enlace"),
            vista_previa="Tienes 30 días para probar Abasto con tus propios datos.",
        ),
        _plantilla(
            "prueba_por_vencer",
            "Tu prueba de Abasto vence en {dias}",
            ("nombre", "empresa", "dias", "vence", "enlace_planes"),
            "Hola {nombre}:\n\nLa prueba gratis de {empresa} vence en {dias} (el {vence}).\n\n"
            "Para seguir usando Abasto sin cortes, elige un plan aquí: {enlace_planes}\n\n"
            "Si no eliges un plan, tus datos se guardan y puedes volver cuando quieras." + firma,
            "Tu prueba vence en {dias}",
            [
                "Hola {nombre}:",
                "La prueba gratis de {empresa} vence en {dias} (el {vence}).",
                "Si no eliges un plan, tus datos se guardan y puedes volver cuando quieras.",
            ],
            ("Elegir un plan", "enlace_planes"),
        ),
        _plantilla(
            "prueba_vencida",
            "Tu prueba de Abasto terminó",
            ("nombre", "empresa", "enlace_planes"),
            "Hola {nombre}:\n\nLa prueba gratis de {empresa} terminó. Tus datos siguen guardados.\n\n"
            "Para volver a usar Abasto, elige un plan aquí: {enlace_planes}" + firma,
            "Tu prueba terminó",
            ["Hola {nombre}:", "La prueba gratis de {empresa} terminó. Tus datos siguen guardados."],
            ("Elegir un plan", "enlace_planes"),
        ),
        _plantilla(
            "datos_transferencia",
            "Datos para pagar tu plan {plan} de Abasto",
            (
                "nombre",
                "empresa",
                "plan",
                "monto",
                "datos_cuenta",
                "correo_comprobante",
                "referencia",
                "vence",
            ),
            "Hola {nombre}:\n\nTu plan {plan} de {empresa} ya está activo y tiene un pago pendiente.\n\n"
            "Monto a pagar: {monto}.\nPaga por transferencia antes del {vence}:\n\n"
            "{datos_cuenta}\nReferencia: {referencia}\n\n"
            "Envía el comprobante a {correo_comprobante}. Te avisamos apenas registremos el pago." + firma,
            "Datos para pagar tu plan",
            [
                "Hola {nombre}:",
                "Tu plan {plan} de {empresa} ya está activo y tiene un pago pendiente.",
                "<strong>Monto a pagar: {monto}.</strong> Paga por transferencia antes del {vence}.",
                "{datos_cuenta}<br>Referencia: {referencia}",
                "Envía el comprobante a {correo_comprobante}. Te avisamos apenas registremos el pago.",
            ],
            vista_previa="El monto y los datos de la cuenta para transferir.",
        ),
        _plantilla(
            "transferencia_corregida",
            "El monto por transferir de tu plan {plan}",
            ("nombre", "empresa", "plan", "monto", "referencia", "vence", "enlace"),
            "Hola {nombre}:\n\nEste es el monto por transferir del plan {plan} de {empresa}: {monto} (referencia {referencia}). "
            "Reemplaza a cualquier monto que te hayamos mandado antes.\n\nPaga por transferencia antes del {vence}. "
            "Los datos para transferir están aquí: {enlace}" + firma,
            "El monto por transferir",
            [
                "Hola {nombre}:",
                "Este es el monto por transferir del plan {plan} de {empresa}: <strong>{monto}</strong> "
                "(referencia {referencia}). Reemplaza a cualquier monto que te hayamos mandado antes.",
                "Paga por transferencia antes del {vence}.",
            ],
            ("Ver los datos para transferir", "enlace"),
        ),
        _plantilla(
            "recordatorio_pago",
            "Recordatorio: falta registrar el pago de tu plan {plan}",
            ("nombre", "empresa", "plan", "monto", "referencia", "vence", "correo_comprobante", "enlace"),
            "Hola {nombre}:\n\nTodavía no registramos el pago del plan {plan} de {empresa} por {monto} "
            "(referencia {referencia}). Vence el {vence}.\n\n"
            "Si ya pagaste, envía el comprobante a {correo_comprobante} y lo revisamos. "
            "Los datos para transferir están aquí: {enlace}" + firma,
            "Falta registrar tu pago",
            [
                "Hola {nombre}:",
                "Todavía no registramos el pago del plan {plan} de {empresa} por {monto} (referencia {referencia}). "
                "Vence el {vence}.",
                "Si ya pagaste, envía el comprobante a {correo_comprobante} y lo revisamos.",
            ],
            ("Ver los datos para transferir", "enlace"),
        ),
        _plantilla(
            "cobro_emitido",
            "Tu cobro de {mes} en Abasto: {monto}",
            ("nombre", "empresa", "plan", "mes", "monto", "referencia", "vence", "correo_comprobante", "enlace"),
            "Hola {nombre}:\n\nEste es el cobro de {mes} del plan {plan} de {empresa}: {monto} (referencia {referencia}). "
            "Paga por transferencia antes del {vence}.\n\n"
            "Cuando pagues, envía el comprobante a {correo_comprobante}. Los datos para transferir están aquí: {enlace}" + firma,
            "Tu cobro del mes",
            [
                "Hola {nombre}:",
                "Este es el cobro de {mes} del plan {plan} de {empresa}: <strong>{monto}</strong> (referencia {referencia}).",
                "Paga por transferencia antes del {vence}. Cuando pagues, envía el comprobante a {correo_comprobante}.",
            ],
            ("Ver los datos para transferir", "enlace"),
            vista_previa="El monto del mes y la fecha para pagar.",
        ),
        _plantilla(
            "cobro_atrasado",
            "Tu pago de {mes} en Abasto está atrasado",
            ("nombre", "empresa", "mes", "monto", "referencia", "vence", "dias_atraso", "correo_comprobante", "enlace"),
            "Hola {nombre}:\n\nTodavía no registramos el pago de {mes} de {empresa} por {monto} (referencia {referencia}). "
            "Venció el {vence} y lleva {dias_atraso} de atraso.\n\n"
            "Tus datos están a salvo y puedes seguir usando Abasto. Si ya pagaste, envía el comprobante a {correo_comprobante} "
            "y lo revisamos. Los datos para transferir están aquí: {enlace}" + firma,
            "Tu pago está atrasado",
            [
                "Hola {nombre}:",
                "Todavía no registramos el pago de {mes} de {empresa} por <strong>{monto}</strong> (referencia {referencia}). "
                "Venció el {vence} y lleva {dias_atraso} de atraso.",
                "Tus datos están a salvo y puedes seguir usando Abasto. Si ya pagaste, envía el comprobante a "
                "{correo_comprobante} y lo revisamos.",
            ],
            ("Ver los datos para transferir", "enlace"),
        ),
        _plantilla(
            "pago_recibido",
            "Recibimos tu pago: plan {plan} de Abasto",
            ("nombre", "empresa", "plan", "monto", "fecha_pago", "vigencia"),
            "Hola {nombre}:\n\nRecibimos tu pago del plan {plan} de {empresa} (registrado el {fecha_pago}). "
            "Lo acordado: {monto}.\n\n{vigencia} ¡Gracias!" + firma,
            "Recibimos tu pago",
            [
                "Hola {nombre}:",
                "Recibimos tu pago del plan {plan} de {empresa} (registrado el {fecha_pago}). Lo acordado: {monto}.",
                "{vigencia} ¡Gracias!",
            ],
        ),
        _plantilla(
            "renovacion_proxima",
            "Tu plan {plan} de Abasto se renueva el {fecha_renovacion}",
            ("nombre", "empresa", "plan", "fecha_renovacion", "monto", "enlace", "enlace_baja"),
            "Hola {nombre}:\n\nEl contrato anual del plan {plan} de {empresa} se renueva el {fecha_renovacion}, por {monto}.\n\n"
            "Si quieres cambiar de plan o tienes dudas, revisa tu contratación aquí: {enlace}" + firma,
            "Tu plan se renueva pronto",
            [
                "Hola {nombre}:",
                "El contrato anual del plan {plan} de {empresa} se renueva el {fecha_renovacion}, por {monto}.",
                "Si quieres cambiar de plan o tienes dudas, revisa tu contratación.",
            ],
            ("Revisar mi contratación", "enlace"),
        ),
        _plantilla(
            "resumen_matutino",
            "Abasto: tu resumen del {fecha} en {empresa}",
            ("nombre", "empresa", "fecha", "por_aprobar", "quiebres", "entregas_hoy", "enlace", "enlace_baja"),
            "Buenos días, {nombre}. Te cuento cómo amaneció {empresa} este {fecha}:\n\n"
            "- Órdenes por aprobar: {por_aprobar}\n- Productos en quiebre o por quebrar: {quiebres}\n"
            "- Entregas esperadas hoy: {entregas_hoy}\n\nVer el detalle: {enlace}\n\nAbasto\n",
            "Buenos días, {nombre}",
            [
                "Te cuento cómo amaneció {empresa}:",
                "Órdenes por aprobar: <strong>{por_aprobar}</strong><br>"
                "Productos en quiebre o por quebrar: <strong>{quiebres}</strong><br>"
                "Entregas esperadas hoy: <strong>{entregas_hoy}</strong>",
            ],
            ("Ver el detalle", "enlace"),
            "Los números los calcula Abasto con tus datos; yo solo te los cuento.",
        ),
        _plantilla(
            "datos_sin_actualizar",
            "Tus datos en Abasto no se actualizan hace {dias}",
            ("nombre", "empresa", "dias", "ultima_actualizacion", "enlace", "enlace_baja"),
            "Hola {nombre}:\n\nLos datos de {empresa} no se actualizan hace {dias} (última carga o sincronización: "
            "{ultima_actualizacion}). Sin datos al día, las sugerencias de compra pierden precisión.\n\n"
            "Sube una carga nueva o revisa la conexión aquí: {enlace}" + firma,
            "Tus datos no están al día",
            [
                "Hola {nombre}:",
                "Los datos de {empresa} no se actualizan hace {dias} (última carga o sincronización: {ultima_actualizacion}).",
                "Sin datos al día, las sugerencias de compra pierden precisión.",
            ],
            ("Subir datos", "enlace"),
        ),
        _plantilla(
            "canal_vinculado",
            "Se vinculó tu {canal} a Abasto",
            ("nombre", "canal", "destino", "fecha", "enlace_seguridad"),
            "Hola {nombre}:\n\nEl {fecha} se vinculó {canal} ({destino}) a tu cuenta de Abasto. "
            "Desde ahora te podemos escribir por ahí.\n\n"
            "Si no fuiste tú, desvincúlalo y cambia tu contraseña aquí: {enlace_seguridad}" + firma,
            "Se vinculó tu {canal}",
            [
                "Hola {nombre}:",
                "El {fecha} se vinculó {canal} ({destino}) a tu cuenta de Abasto. Desde ahora te podemos escribir por ahí.",
                "Si no fuiste tú, desvincúlalo y cambia tu contraseña.",
            ],
            ("Revisar mi seguridad", "enlace_seguridad"),
        ),
        _plantilla(
            "canal_rechazado",
            "Rechazaste un WhatsApp que intentó conectarse a tu cuenta de Abasto",
            ("nombre", "destino", "fecha", "enlace_seguridad"),
            "Hola {nombre}:\n\nEl {fecha} el número {destino} mandó tu código para conectar WhatsApp y respondiste «No, no fui "
            "yo». No quedó conectado y el código ya no sirve.\n\n"
            "Si alguien más vio tu código, revisa tu seguridad aquí: {enlace_seguridad}" + firma,
            "No conectamos ese WhatsApp",
            [
                "Hola {nombre}:",
                "El {fecha} el número {destino} mandó tu código para conectar WhatsApp y respondiste «No, no fui yo».",
                "No quedó conectado y el código ya no sirve. Si alguien más vio tu código, revisa tu seguridad.",
            ],
            ("Revisar mi seguridad", "enlace_seguridad"),
        ),
        _plantilla(
            "nuevo_dispositivo",
            "Entraste a Abasto desde un dispositivo nuevo",
            ("nombre", "navegador", "lugar", "fecha", "enlace_seguridad"),
            "Hola {nombre}:\n\nEl {fecha} entraste a Abasto desde {navegador}, cerca de {lugar}.\n\n"
            "Si fuiste tú, no necesitas hacer nada. Si no, cierra las sesiones y cambia tu contraseña aquí: "
            "{enlace_seguridad}" + firma,
            "Entraste desde un dispositivo nuevo",
            [
                "Hola {nombre}:",
                "El {fecha} entraste a Abasto desde {navegador}, cerca de {lugar}.",
                "Si fuiste tú, no necesitas hacer nada. Si no, cierra las sesiones y cambia tu contraseña.",
            ],
            ("Revisar mi seguridad", "enlace_seguridad"),
            "El lugar es aproximado: sale de la dirección IP y no lo guardamos.",
        ),
        _plantilla(
            "resumen_fundador",
            "[Abasto] Resumen del {fecha}",
            ("fecha", "contrataciones", "empresas_en_limite", "pagos_pendientes", "alertas_abiertas", "reuniones", "enlace"),
            "Resumen del {fecha}:\n\n- Contrataciones nuevas (últimas 24 h): {contrataciones}\n"
            "- Empresas que llegaron a un límite este mes: {empresas_en_limite}\n- Pagos por registrar: {pagos_pendientes}\n"
            "- Alertas abiertas: {alertas_abiertas}\n- Reuniones de hoy: {reuniones}\n\nAbrir /plataforma: {enlace}\n",
            "Resumen del {fecha}",
            [
                "Contrataciones nuevas (últimas 24 h): <strong>{contrataciones}</strong><br>"
                "Empresas que llegaron a un límite este mes: <strong>{empresas_en_limite}</strong><br>"
                "Pagos por registrar: <strong>{pagos_pendientes}</strong><br>"
                "Alertas abiertas: <strong>{alertas_abiertas}</strong><br>"
                "Reuniones de hoy: <strong>{reuniones}</strong>",
            ],
            ("Abrir la plataforma", "enlace"),
            vista_previa="Contrataciones, límites, pagos y alertas del día.",
        ),
    ]


CATEGORIA_OPCIONAL: Mapping[str, str] = {
    "resumen_matutino": "resumen_matutino",
    "datos_sin_actualizar": "datos_sin_actualizar",
    "renovacion_proxima": "renovacion",
}
"""Las plantillas opcionales y su categoría de preferencia. Todas las demás (cuenta, seguridad, pago, prueba y órdenes) son
esenciales y siempre llegan. Los avisos del catálogo (`aviso`) ya tienen su preferencia por evento."""

CATEGORIAS: Mapping[str, str] = {
    "resumen_matutino": "Resumen matutino de Abasto",
    "datos_sin_actualizar": "Aviso de datos sin actualizar",
    "renovacion": "Aviso de renovación anual",
}
"""Las categorías opcionales que cada persona elige en su perfil, con el nombre que ve."""


PLANTILLAS: Mapping[str, Plantilla] = _todas()
PLANTILLAS_RETIRADAS: frozenset[str] = frozenset({"bienvenida_prueba", "prueba_por_vencer", "prueba_vencida"})
"""Las de la prueba de 30 días (ya no existe desde el 25-11-2026): siguen registradas para el historial, pero no se envían."""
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


_ENLACE_SEGURO = re.compile(r"^(https://|http://(localhost|127\.0\.0\.1)(:\d+)?(/|$))", re.IGNORECASE)
"""Todo campo `enlace*` se exige https (o localhost en local): nunca `javascript:` ni otro esquema, venga de donde venga."""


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
    for nombre, valor in limpios.items():
        if nombre.startswith("enlace") and not _ENLACE_SEGURO.match(valor):
            raise ErrorPlantilla(f"{codigo}: {nombre} debe ser https:// (o http://localhost en local)")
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
