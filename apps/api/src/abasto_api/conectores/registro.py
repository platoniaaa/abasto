"""El registro de conectores: qué sistemas se pueden conectar, qué credenciales pide cada uno y cómo se construye.

Agregar un sistema nuevo es escribir su clase con la interfaz de `base.Conector` y una `Ficha` aquí: la pantalla del asistente,
la API y el trabajador la toman del registro sin cambios.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final, Literal
from uuid import UUID

from abasto_api.conectores import archivo
from abasto_api.conectores.base import Conector, ErrorConector
from abasto_api.conectores.bsale import ConectorBsale
from abasto_api.conectores.defontana import ConectorDefontana
from abasto_api.conectores.http import ClienteHttp, Dormir

TipoConector = Literal["bsale", "defontana", "archivo", "webhook"]
TIPOS: Final[tuple[TipoConector, ...]] = ("bsale", "defontana", "archivo", "webhook")


@dataclass(frozen=True)
class CampoCredencial:
    nombre: str
    etiqueta: str
    ayuda: str
    obligatorio: bool = True


@dataclass(frozen=True)
class Ficha:
    tipo: TipoConector
    nombre: str
    descripcion: str
    pasos: tuple[str, ...]
    """Qué hace el fundador en el sistema del cliente para sacar las credenciales, en palabras simples."""
    credenciales: tuple[CampoCredencial, ...] = ()
    con_api: bool = False
    """Con API: se prueba la conexión, se mapean sucursales y se sincroniza solo. Sin API: llegan archivos."""
    tipos_dato: tuple[str, ...] = ()
    configuracion: Mapping[str, Any] = field(default_factory=dict)
    """Configuración inicial sugerida."""


FICHAS: Final[Mapping[TipoConector, Ficha]] = {
    "bsale": Ficha(
        "bsale",
        "Bsale",
        "Lee productos, stock por sucursal y ventas (boletas, facturas y notas de crédito) desde la API de Bsale.",
        (
            "Entra a Bsale con un usuario administrador del cliente.",
            "Ve a Configuración → Integraciones → API (o pide el token a soporte de Bsale) y copia el access token.",
            "Pégalo aquí y prueba la conexión.",
        ),
        (CampoCredencial("access_token", "Access token de Bsale", "Una cadena larga de letras y números."),),
        con_api=True,
        tipos_dato=("productos", "stock", "ventas", "compras"),
        configuracion={"dias_historia_inicial": 90},
    ),
    "defontana": Ficha(
        "defontana",
        "Defontana",
        "Lee proveedores, productos, stock por bodega, ventas y órdenes de compra desde la API de Defontana.",
        (
            "En Defontana, crea un usuario dedicado para Abasto, solo con permisos de lectura.",
            "Anota el código de cliente y de empresa que muestra Defontana al entrar.",
            "Pega los cuatro datos aquí y prueba la conexión.",
        ),
        (
            CampoCredencial("cliente", "Código de cliente", "El que Defontana muestra al entrar."),
            CampoCredencial("empresa", "Código de empresa", "La empresa dentro de ese cliente."),
            CampoCredencial("usuario", "Usuario dedicado", "Uno creado solo para Abasto."),
            CampoCredencial("contrasena", "Contraseña", "La del usuario dedicado."),
        ),
        con_api=True,
        tipos_dato=("proveedores", "productos", "stock", "ventas", "compras"),
        configuracion={"dias_historia_inicial": 90},
    ),
    "archivo": Ficha(
        "archivo",
        "Archivo en carpeta o URL",
        "Para cualquier sistema que exporte un Excel o CSV cada día a una carpeta o a un enlace.",
        (
            "En el sistema del cliente, programa la exportación diaria de stock y ventas (y de productos si cambian).",
            "Déjala en la carpeta de la empresa en Abasto o publícala en un enlace https.",
            "Sube cada archivo una vez a mano en Datos para que Abasto aprenda sus columnas.",
        ),
        (
            CampoCredencial(
                "autorizacion",
                "Encabezado de autorización (opcional)",
                "Solo si el enlace lo pide, por ejemplo «Bearer …».",
                obligatorio=False,
            ),
        ),  # fmt: skip
        tipos_dato=("proveedores", "productos", "stock", "ventas"),
        configuracion={"fuentes": []},
    ),
    "webhook": Ficha(
        "webhook",
        "Receptor (webhook)",
        "Para un sistema o un integrador que pueda mandar los datos a Abasto con una firma HMAC.",
        (
            "Al crear el receptor, Abasto muestra una sola vez su dirección y su secreto de firma: cópialos.",
            "El sistema manda cada archivo (CSV o Excel) o filas en JSON a esa dirección, firmado con el secreto.",
            "Abasto procesa cada envío una vez y lo deja en la bitácora.",
        ),
        tipos_dato=("proveedores", "productos", "stock", "ventas"),
    ),
}


Fabrica = Callable[[TipoConector, UUID, Mapping[str, Any], Mapping[str, Any]], Any]


def construir(
    tipo: TipoConector,
    http: ClienteHttp,
    empresa_id: UUID,
    credenciales: Mapping[str, Any],
    configuracion: Mapping[str, Any],
    dormir: Dormir | None = None,
) -> Conector | archivo.ConectorArchivo:
    """El conector listo para leer. Lanza `ErrorConector` si faltan credenciales o la configuración no sirve."""
    if tipo == "bsale":
        return ConectorBsale(http, str(credenciales.get("access_token", "")), dormir=dormir)
    if tipo == "defontana":
        return ConectorDefontana(
            http,
            cliente=str(credenciales.get("cliente", "")),
            empresa=str(credenciales.get("empresa", "")),
            usuario=str(credenciales.get("usuario", "")),
            contrasena=str(credenciales.get("contrasena", "")),
            dormir=dormir,
        )
    if tipo == "archivo":
        return archivo.ConectorArchivo(
            http,
            empresa_id,
            archivo.validar_fuentes(configuracion.get("fuentes")),
            autorizacion=credenciales.get("autorizacion") or None,
            dormir=dormir,
        )
    raise ErrorConector("El receptor no se sincroniza: espera los envíos del sistema del cliente.")


def ficha_publica(ficha: Ficha) -> dict[str, Any]:
    """Lo que ve el asistente: sin valores, solo qué pedir y cómo conseguirlo."""
    return {
        "tipo": ficha.tipo,
        "nombre": ficha.nombre,
        "descripcion": ficha.descripcion,
        "pasos": list(ficha.pasos),
        "credenciales": [
            {"nombre": c.nombre, "etiqueta": c.etiqueta, "ayuda": c.ayuda, "obligatorio": c.obligatorio}
            for c in ficha.credenciales
        ],
        "con_api": ficha.con_api,
        "tipos_dato": list(ficha.tipos_dato),
    }
