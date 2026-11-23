"""Cuándo sale cada correo programado (proto/correos): reglas puras, sin base ni red, que el trabajador consulta cada mañana.

Todo se decide con la fecha local de America/Santiago (un aviso «de hoy» es de hoy en Chile, no en UTC). Las reglas son ventanas,
no días exactos: si el trabajador no corre un día, el aviso sale al día siguiente. Cada envío lleva una clave de idempotencia
`tipo:empresa:sujeto:etapa` en `envio_correo.clave_idempotencia`, así que una etapa sale una sola vez por empresa aunque la
ventana dure varios días o el trabajo corra de nuevo.
"""

import hashlib
import hmac
import ipaddress
import re
from datetime import date, datetime
from uuid import UUID

from pydantic import SecretStr

from abasto_api.correo.plantillas import ZONA_SANTIAGO

DIAS_AVISO_PRUEBA = (7, 1)
DIAS_AVISO_VENCIDA = 7
"""Hasta cuántos días después de vencer la prueba todavía sale el aviso de «vencida» si no salió antes."""
DIAS_RECORDATORIO_PAGO = (3, 7)
DIAS_AVISO_RENOVACION = 30
DIAS_PRIMER_AVISO_DATOS = 3
CADA_DIAS_AVISO_DATOS = 7
HORA_RESUMEN_MATUTINO = 7
HORA_FIN_RESUMEN_MATUTINO = 10
"""El resumen matutino y el del fundador salen solo entre las 7:00 y las 10:00 de Santiago: no salen de noche."""


def fecha_local(instante: datetime) -> date:
    return instante.astimezone(ZONA_SANTIAGO).date()


def clave_idempotencia(tipo: str, empresa_id: UUID, sujeto: UUID | str, etapa: str) -> str:
    """`tipo:empresa:sujeto:etapa`. La empresa va siempre: una persona en dos empresas recibe el aviso de cada una.

    `etapa` es la que devuelve cada regla (por ejemplo `7`, `1`, `vencida`, `aviso-2`) o la fecha ISO para los diarios.
    """
    return f"{tipo}:{empresa_id}:{sujeto}:{etapa}"


def _plural_dias(dias: int) -> str:
    return "1 día" if dias == 1 else f"{dias} días"


def correo_de_prueba(vence: date, hoy: date) -> tuple[str, str, str | None] | None:
    """(plantilla, etapa, días en texto) por la prueba que vence el `vence` (último día incluido), o `None`.

    Ventanas: de 7 a 2 días antes es la etapa `7`; 1 o 0 días, la `1`; de 1 a 7 días después, `vencida`.
    """
    faltan = (vence - hoy).days
    mayor, menor = DIAS_AVISO_PRUEBA
    if menor < faltan <= mayor:
        return "prueba_por_vencer", str(mayor), _plural_dias(faltan)
    if 0 <= faltan <= menor:
        return "prueba_por_vencer", str(menor), "hoy" if faltan == 0 else _plural_dias(faltan)
    if -DIAS_AVISO_VENCIDA <= faltan < 0:
        return "prueba_vencida", "vencida", None
    return None


def etapa_recordatorio_pago(datos_enviados: date, hoy: date, pagado: bool) -> str | None:
    """`3` desde el 3.er día y `7` desde el 7.º, mientras no esté pagado; `None` si aún no toca."""
    if pagado:
        return None
    dias = (hoy - datos_enviados).days
    etapas = [d for d in DIAS_RECORDATORIO_PAGO if dias >= d]
    return str(max(etapas)) if etapas else None


def etapa_renovacion(fecha_renovacion: date, hoy: date, anual: bool) -> str | None:
    """La etapa `30` en los 30 días antes de la renovación anual (si el trabajador falla un día, sale al siguiente)."""
    faltan = (fecha_renovacion - hoy).days
    return str(DIAS_AVISO_RENOVACION) if anual and 0 <= faltan <= DIAS_AVISO_RENOVACION else None


def aviso_sin_datos(ultima_actualizacion: date | None, alta: date, hoy: date) -> tuple[str, int] | None:
    """(etapa, días sin datos) si toca avisar: al 3.er día y luego cada 7, o `None`.

    Sin ninguna carga se cuenta desde `alta` (alta de la empresa o inicio de la prueba): es justo a quien más le sirve el aviso.
    La etapa `aviso-N` cubre toda su semana, así que un día sin trabajador no pierde el aviso.
    """
    desde = ultima_actualizacion if ultima_actualizacion is not None else alta
    dias = (hoy - desde).days
    if dias < DIAS_PRIMER_AVISO_DATOS:
        return None
    return f"{desde.isoformat()}/aviso-{(dias - DIAS_PRIMER_AVISO_DATOS) // CADA_DIAS_AVISO_DATOS}", dias


def en_ventana_matutina(ahora: datetime) -> bool:
    """De 7:00 a 9:59 de Santiago. Si el trabajador no corrió en esa ventana, el resumen de ese día no sale."""
    return HORA_RESUMEN_MATUTINO <= ahora.astimezone(ZONA_SANTIAGO).hour < HORA_FIN_RESUMEN_MATUTINO


def resumen_por_correo(tiene_canal_verificado: bool, ahora: datetime) -> bool:
    """El resumen de Abastín va por correo solo a quien no tiene WhatsApp ni Teams verificado, y en la ventana matutina."""
    return not tiene_canal_verificado and en_ventana_matutina(ahora)


def un_anio_despues(dia: date) -> date:
    """El mismo día un año después; el 29 de febrero pasa al 28 (como `proximo_aniversario`)."""
    try:
        return dia.replace(year=dia.year + 1)
    except ValueError:
        return date(dia.year + 1, 2, 28)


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
    prefijo = 16 if direccion.version == 4 else 32
    return str(ipaddress.ip_network(f"{direccion}/{prefijo}", strict=False))


_PROPOSITO_DISPOSITIVO = b"abasto/correo/dispositivo/v1"
DIAS_DISPOSITIVO = 180
"""Un navegador que no se usa en 180 días se olvida (minimización): volver con él avisa de nuevo.

Se guarda siempre el más reciente de cada persona (la marca de que la cuenta ya tuvo dispositivos); purgan la entrada y
`correo.diario`."""


def clave_de_dispositivo(clave_hmac: SecretStr) -> bytes:
    """La clave del propósito «dispositivo», derivada de la clave HMAC del ambiente (como `baja.clave_de_baja`)."""
    return hmac.new(clave_hmac.get_secret_value().encode("utf-8"), _PROPOSITO_DISPOSITIVO, hashlib.sha256).digest()


def huella_de_dispositivo(clave: bytes, usuario_id: UUID, user_agent: str, ip: str) -> str:
    """Un HMAC (hash con clave) del navegador legible y la red amplia (/16 o /32), atado a la persona.

    Ley 21.719 (minimización): no se guarda ni la IP ni el user agent, solo este hash con clave; sin la clave no se puede probar
    combinaciones para recuperar la red. La red es amplia a propósito: un celular cambia de IP seguido dentro de su operador y
    con /24 daría falsas alarmas.
    """
    base = f"{usuario_id}|{navegador_legible(user_agent)}|{_red_aproximada(ip)}"
    return hmac.new(clave, base.encode("utf-8"), hashlib.sha256).hexdigest()


def es_dispositivo_nuevo(huella: str, vigentes: set[str] | frozenset[str], *, cuenta_con_historial: bool) -> bool:
    """Nuevo si la huella no está entre las vigentes (vistas en los últimos 180 días).

    Solo la primera entrada de una cuenta no avisa (no hay con qué comparar). `cuenta_con_historial` dice si la cuenta tuvo alguna
    huella, aunque esté vencida: una cuenta dormida que vuelve a entrar sí avisa (si no, quien entra con una contraseña robada a
    una cuenta sin uso pasaría sin aviso).
    """
    return cuenta_con_historial and huella not in vigentes


_ESPACIOS = re.compile(r"\s+")


def destino_enmascarado(destino: str) -> str:
    """`+56 **** 5678` o `a***@dominio.cl`: lo justo para reconocerlo en el correo de seguridad, sin suponer el país."""
    destino = _ESPACIOS.sub("", destino)
    if "@" in destino:
        local, dominio = destino.split("@", 1)
        return f"{local[:1]}***@{dominio}"
    if len(destino) < 8:
        return "****"
    prefijo = destino[:3] if destino.startswith("+") else ""
    return f"{prefijo} **** {destino[-4:]}".strip()
