"""Precios visibles de los planes (decisión del fundador del 18-11-2026; 01 §6.4, 00 §7.2).

Los precios viven en `configuracion_plataforma` (clave `precios_planes`), no en el código: la portada, `/plan` y el aviso de
fin de prueba los leen de ahí, y el fundador los cambia en el panel con una fila nueva (la tabla es de solo inserción; rige la
de mayor `vigente_desde`). Van en UF + IVA. Lo mismo para `transferencia_datos` y `transferencia_plazo_confirmacion_dias`.
"""

import json
import re
from decimal import Decimal
from typing import Any, Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.revision_fila import comprobar_revision

CLAVE_PRECIOS: Final = "precios_planes"
CLAVE_TRANSFERENCIA: Final = "transferencia_datos"
CLAVE_PLAZO_TRANSFERENCIA: Final = "transferencia_plazo_confirmacion_dias"
CLAVE_AGENDA: Final = "enlace_agenda_externa"
PLANES_CON_PRECIO: Final = ("una_sucursal", "pago", "corporativo")
PLANES_OBLIGATORIOS: Final = ("pago", "corporativo")
"""Cambio del fundador del 18-11-2026: se ofrecen Premium (`pago`) y Corporativo; «1 sucursal» queda guardado, no se ofrece."""
SIN_PRECIO: Final = {
    "mensual_uf": None,
    "sucursal_adicional_uf": None,
    "puesta_en_marcha_uf": 0,
    "puesta_en_marcha_gratis_anual": False,
}
"""Lo que se muestra de un plan sin precio fijado: Corporativo «a conversar»."""
CAMPOS_PLAN: Final = ("mensual_uf", "sucursal_adicional_uf", "puesta_en_marcha_uf", "puesta_en_marcha_gratis_anual")
UF_MAXIMO: Final = Decimal(1000)

_CON_BANCO: Final = re.compile(r"banco[ \t]*:?[ \t]*\w", re.IGNORECASE)
_CON_CUENTA: Final = re.compile(r"(?:\b(?:cuenta|cta|n[uú]mero)|\bn[°º])[^\n;]*\d{3}", re.IGNORECASE)

_VIGENTE = text("SELECT app.configuracion_vigente(:clave)")


async def valor(sesion: AsyncSession, clave: str) -> Any:
    return (await sesion.execute(_VIGENTE, {"clave": clave})).scalar()


def transferencia_usable(datos: str | None) -> bool:
    """Si los datos que cargó el fundador traen lo mínimo para transferir: el banco y el número de la cuenta."""
    return bool(datos and _CON_BANCO.search(datos) and _CON_CUENTA.search(datos))


async def vigentes(sesion: AsyncSession) -> dict[str, Any]:
    """Lo que muestra la web: precios, datos de transferencia, plazo de confirmación y enlace de agenda."""
    precios = await valor(sesion, CLAVE_PRECIOS)
    if precios is None:
        raise RuntimeError(f"Falta la clave {CLAVE_PRECIOS} en configuracion_plataforma")
    precios = {**precios, "planes": {codigo: dict(SIN_PRECIO) for codigo in PLANES_OBLIGATORIOS} | precios["planes"]}
    return {
        "precios": precios,
        "transferencia_datos": await valor(sesion, CLAVE_TRANSFERENCIA),
        "transferencia_plazo_confirmacion_dias": await valor(sesion, CLAVE_PLAZO_TRANSFERENCIA),
        "enlace_agenda": await valor(sesion, CLAVE_AGENDA),
        "revision": await revision(sesion),
    }


async def revision(sesion: AsyncSession) -> int:
    """La del `If-Match` de `PUT /plataforma/precios`: cuántas filas tienen sus claves. La tabla solo crece, así que sube con
    cada cambio guardado."""
    return int(
        (
            await sesion.execute(
                text("SELECT count(*) FROM abasto.configuracion_plataforma WHERE clave = ANY(:claves)"),
                {"claves": [CLAVE_PRECIOS, CLAVE_TRANSFERENCIA, CLAVE_PLAZO_TRANSFERENCIA, CLAVE_AGENDA]},
            )
        ).scalar_one()
    )


def _uf(dato: object, campo: str, *, nulo: bool) -> float | None:
    if dato is None and nulo:
        return None
    try:
        numero = Decimal(str(dato))
    except Exception:  # noqa: BLE001 -- cualquier cosa que no sea número es un error de validación
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"{campo} debe ser un número en UF.") from None
    if not Decimal(0) <= numero <= UF_MAXIMO:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"{campo} va de 0 a {UF_MAXIMO} UF.")
    # jsonb guarda el número como numeric: json.dumps de un float ya cuantizado escribe "2.15", sin error binario.
    return float(numero.quantize(Decimal("0.0001")))


def validar_precios(planes: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if not set(PLANES_OBLIGATORIOS) <= set(planes) <= set(PLANES_CON_PRECIO):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Se fijan los precios de Premium y Corporativo.")
    limpio: dict[str, dict[str, Any]] = {}
    for codigo, datos in planes.items():
        limpio[codigo] = {
            # Corporativo sin precio mensual es «a conversar».
            "mensual_uf": _uf(datos.get("mensual_uf"), "El precio mensual", nulo=codigo == "corporativo"),
            "sucursal_adicional_uf": _uf(datos.get("sucursal_adicional_uf"), "La sucursal adicional", nulo=True),
            "puesta_en_marcha_uf": _uf(datos.get("puesta_en_marcha_uf"), "La puesta en marcha", nulo=False),
            "puesta_en_marcha_gratis_anual": bool(datos.get("puesta_en_marcha_gratis_anual")),
        }
    return {"moneda": "UF", "iva_incluido": False, "planes": limpio}


async def _insertar(sesion: AsyncSession, clave: str, nuevo: object, motivo: str) -> None:
    await sesion.execute(
        text(
            "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
            "VALUES (:clave, CAST(:valor AS jsonb), now(), :motivo)"
        ),
        {"clave": clave, "valor": json.dumps(nuevo, ensure_ascii=False), "motivo": motivo},
    )


async def guardar(
    sesion: AsyncSession,
    *,
    planes: dict[str, dict[str, Any]],
    transferencia_datos: str | None,
    plazo_dias: int,
    enlace_agenda: str | None,
    motivo: str,
    revision_vista: int | None = None,
) -> dict[str, Any]:
    """El fundador cambia precios y condiciones de contratación: filas nuevas, auditadas con el antes y el después."""
    if not 1 <= plazo_dias <= 60:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El plazo para confirmar la transferencia va de 1 a 60 días.")
    if enlace_agenda and not enlace_agenda.startswith("https://"):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El enlace de agenda debe empezar con https://.")
    antes = await vigentes(sesion)
    if revision_vista is not None:
        comprobar_revision(antes["revision"], revision_vista)
    # «1 sucursal» no se ofrece pero se guarda: si el formulario no lo trae, sigue el precio vigente.
    planes = {"una_sucursal": antes["precios"]["planes"].get("una_sucursal") or dict(SIN_PRECIO, mensual_uf=0)} | planes
    precios = validar_precios(planes)
    cambios = {
        CLAVE_PRECIOS: precios,
        CLAVE_TRANSFERENCIA: (transferencia_datos or "").strip() or None,
        CLAVE_PLAZO_TRANSFERENCIA: plazo_dias,
        CLAVE_AGENDA: (enlace_agenda or "").strip() or None,
    }
    actuales = {
        CLAVE_PRECIOS: antes["precios"],
        CLAVE_TRANSFERENCIA: antes["transferencia_datos"],
        CLAVE_PLAZO_TRANSFERENCIA: antes["transferencia_plazo_confirmacion_dias"],
        CLAVE_AGENDA: antes["enlace_agenda"],
    }
    cambiadas = [clave for clave, nuevo in cambios.items() if nuevo != actuales[clave]]
    for clave in cambiadas:
        await _insertar(sesion, clave, cambios[clave], motivo)
    despues = await vigentes(sesion)
    if cambiadas:
        await registrar_auditoria(
            sesion,
            AccionAuditada.PRECIOS_PLANES_CAMBIADOS,
            "configuracion_plataforma",
            None,
            _auditable(antes),
            _auditable(despues),
            sin_empresa=True,
        )
    return despues


def _auditable(v: dict[str, Any]) -> dict[str, Any]:
    """Las cuatro condiciones, con los datos de transferencia y la agenda que ve el cliente al contratar."""
    return {
        "precios": v["precios"],
        "transferencia_datos": v["transferencia_datos"],
        "plazo": v["transferencia_plazo_confirmacion_dias"],
        "enlace_agenda": v["enlace_agenda"],
    }
