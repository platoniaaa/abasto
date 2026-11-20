"""Cuándo sale cada correo programado (proto/correos): reglas puras, sin base ni red, que el trabajador consulta cada mañana.

Todo se decide con la fecha local de America/Santiago (un aviso «de hoy» es de hoy en Chile, no en UTC) y cada envío lleva una
clave de idempotencia `tipo:sujeto:fecha` que va en `envio_correo.clave_idempotencia`: el mismo aviso del mismo día no sale dos
veces aunque el trabajo corra de nuevo.
"""

import hashlib
import ipaddress
import re
from datetime import date, datetime
from uuid import UUID

from abasto_api.correo.plantillas import ZONA_SANTIAGO

DIAS_AVISO_PRUEBA = (7, 1)
DIAS_RECORDATORIO_PAGO = (3, 7)
DIAS_AVISO_RENOVACION = 30
DIAS_PRIMER_AVISO_DATOS = 3
CADA_DIAS_AVISO_DATOS = 7
HORA_RESUMEN_MATUTINO = 7
"""El resumen matutino y el del fundador salen desde las 7:00 de Santiago."""


def fecha_local(instante: datetime) -> date:
    return instante.astimezone(ZONA_SANTIAGO).date()


def clave_idempotencia(tipo: str, sujeto: UUID | str, dia: date) -> str:
    return f"{tipo}:{sujeto}:{dia.isoformat()}"


def _plural_dias(dias: int) -> str:
    return "1 día" if dias == 1 else f"{dias} días"


def correo_de_prueba(vence: date, hoy: date) -> tuple[str, str | None] | None:
    """(plantilla, días en texto) que toca hoy por la prueba gratis que vence el `vence` (último día incluido), o `None`."""
    faltan = (vence - hoy).days
    if faltan in DIAS_AVISO_PRUEBA:
        return "prueba_por_vencer", _plural_dias(faltan)
    if faltan == -1:
        return "prueba_vencida", None
    return None


def toca_recordatorio_pago(datos_enviados: date, hoy: date, pagado: bool) -> bool:
    return not pagado and (hoy - datos_enviados).days in DIAS_RECORDATORIO_PAGO


def toca_renovacion(fecha_renovacion: date, hoy: date, anual: bool) -> bool:
    return anual and (fecha_renovacion - hoy).days == DIAS_AVISO_RENOVACION


def dias_sin_datos_a_avisar(ultima_actualizacion: date | None, hoy: date) -> int | None:
    """Los días sin cargas ni sincronización si hoy toca avisar (al 3.º día y luego cada 7), o `None`."""
    if ultima_actualizacion is None:
        return None
    dias = (hoy - ultima_actualizacion).days
    if dias >= DIAS_PRIMER_AVISO_DATOS and (dias - DIAS_PRIMER_AVISO_DATOS) % CADA_DIAS_AVISO_DATOS == 0:
        return dias
    return None


def resumen_por_correo(tiene_canal_verificado: bool, ahora: datetime) -> bool:
    """El resumen de Abastín va por correo solo a quien no tiene WhatsApp ni Teams verificado, y desde las 7:00."""
    return not tiene_canal_verificado and ahora.astimezone(ZONA_SANTIAGO).hour >= HORA_RESUMEN_MATUTINO


# ------------------------------------------------------------------------------------------------- dispositivo nuevo

_NAVEGADORES = (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari"))
_SISTEMAS = (
    ("Windows", "Windows"),
    ("Android", "Android"),
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Mac OS X", "Mac"),
    ("Linux", "Linux"),
)


def navegador_legible(user_agent: str) -> str:
    """«Edge en Windows»: solo familia de navegador y sistema, sin versión ni más detalle."""
    navegador = next((nombre for marca, nombre in _NAVEGADORES if marca in user_agent), "un navegador")
    sistema = next((nombre for marca, nombre in _SISTEMAS if marca in user_agent), None)
    return f"{navegador} en {sistema}" if sistema else navegador


def _red_aproximada(ip: str) -> str:
    try:
        direccion = ipaddress.ip_address(ip)
    except ValueError:
        return "desconocida"
    prefijo = 24 if direccion.version == 4 else 48
    return str(ipaddress.ip_network(f"{direccion}/{prefijo}", strict=False))


def huella_de_dispositivo(usuario_id: UUID, user_agent: str, ip: str) -> str:
    """Un hash del navegador legible y la red aproximada (/24 o /48), atado a la persona.

    Ley 21.719 (minimización): no se guarda ni la IP ni el user agent, solo este hash, que basta para saber si el dispositivo ya
    se vio y no sirve para rastrear a nadie entre cuentas.
    """
    base = f"{usuario_id}|{navegador_legible(user_agent)}|{_red_aproximada(ip)}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def es_dispositivo_nuevo(huella: str, conocidas: set[str] | frozenset[str]) -> bool:
    """Nuevo si la huella no está entre las conocidas. La primera entrada de una cuenta no avisa (no hay con qué comparar)."""
    return bool(conocidas) and huella not in conocidas


_ESPACIOS = re.compile(r"\s+")


def destino_enmascarado(destino: str) -> str:
    """`+56 9 **** 1234` o `a***@dominio.cl`: lo justo para reconocerlo en el correo de seguridad."""
    destino = _ESPACIOS.sub("", destino)
    if "@" in destino:
        local, dominio = destino.split("@", 1)
        return f"{local[:1]}***@{dominio}"
    return f"{destino[:3]} 9 **** {destino[-4:]}" if len(destino) >= 8 else "****"
