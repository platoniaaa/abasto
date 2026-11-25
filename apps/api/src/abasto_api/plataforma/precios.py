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
DIGITOS_MINIMOS_CUENTA: Final = 3

CAMPOS_CUENTA: Final = (
    ("banco", "Banco"),
    ("tipo_cuenta", "Tipo de cuenta"),
    ("numero", "Número de cuenta"),
    ("titular", "Titular"),
    ("rut", "RUT"),
    ("correo", "Correo"),
)
"""Los datos de la cuenta, por campo. Es el valor (un objeto) de la clave `transferencia_datos`; antes era un texto libre."""
CAMPO_OTROS: Final = "otros"
"""Lo demás que quiso decirle el fundador al cliente, en sus propias líneas."""
_LINEA: Final = re.compile(r"\s*([\w°º. ]{2,30}):\s*(\S.*)")
_ETIQUETAS: Final = (
    ("rut", "rut"),
    ("tipo", "tipo_cuenta"),
    ("titular", "titular"),
    ("nombre", "titular"),
    ("correo", "correo"),
)
_ETIQUETA_BANCO: Final = re.compile(r"(?:nombre (?:del |de )?)?banco(?: de)?(?: destino| receptor)?")
_TIPO: Final = r"corriente|cte\.?|vista|(?:de )?ahorro|rut|chequera electr[oó]nica"
_ETIQUETA_NUMERO: Final = re.compile(
    rf"(?:(?:n[°º]\.?|n[uú]mero)(?: de)? ?)?(?:(?:cuenta|cta\.?)(?: bancaria)?(?: (?P<tipo>{_TIPO}))?)?"
    r"(?: ?(?:n[°º]\.?|n[uú]mero))?"
)
"""«Cuenta», «Cuenta corriente», «N° de cuenta vista», «Número»… entera. «Cuenta 2» o «Número de RUT» no lo son."""
_NUMERO: Final = r"(?P<numero>\d[\d .-]+\d)"
_VALOR_CUENTA: Final = re.compile(rf"(?:(?P<tipo>[^\d]*[^\W\d][^\d]*?)\s+)?{_NUMERO}")
"""El valor de «Cuenta: …»: el número, con o sin el tipo antes («Corriente 000123»)."""
_CUENTA_SUELTA: Final = re.compile(
    r"(?:cuenta|cta\.?)\s*(?P<tipo>corriente|cte\.?|vista|de ahorro|ahorro|rut|chequera electr[oó]nica)?\s*(?:n[°º]\.?\s*)?"
    rf"{_NUMERO}(?:\s+en\s+(?P<banco>banco.*))?",
    re.IGNORECASE,
)
_CON_CUENTA: Final = re.compile(r"\d(?:[ .-]?\d){2}")
"""Tres o más dígitos seguidos: pueden ser un número de cuenta."""
_NOMBRA_CUENTA: Final = re.compile(r"\b(?:cuenta|cta|banco)\b", re.IGNORECASE)
_BANCO_SUELTO: Final = re.compile(r"banco\s*\S.*", re.IGNORECASE)

_VIGENTE = text("SELECT app.configuracion_vigente(:clave)")


async def valor(sesion: AsyncSession, clave: str) -> Any:
    return (await sesion.execute(_VIGENTE, {"clave": clave})).scalar()


def _de_una_parte(parte: str) -> dict[str, str]:
    """Los campos que dice una parte del texto de antes: «Banco: Uno», «Banco Estado», «cuenta vista 123456»… Vacío si no se
    reconoce: no se adivina."""
    etiquetada = _LINEA.fullmatch(parte)
    if etiquetada is None:
        suelta = _CUENTA_SUELTA.fullmatch(parte)
        if suelta is not None:
            partes = {"banco": suelta["banco"], "tipo_cuenta": suelta["tipo"], "numero": suelta["numero"]}
            return {campo: valor.strip() for campo, valor in partes.items() if valor}
        es_banco = _BANCO_SUELTO.fullmatch(parte) and ":" not in parte and not _CON_CUENTA.search(parte)
        return {"banco": parte} if es_banco else {}
    etiqueta, dato = " ".join(etiquetada.group(1).lower().split()), etiquetada.group(2).strip()
    if _ETIQUETA_BANCO.fullmatch(etiqueta):
        return {} if _CON_CUENTA.search(dato) else {"banco": dato}
    de_numero = _ETIQUETA_NUMERO.fullmatch(etiqueta)
    if de_numero is None:
        campo = next((c for inicio, c in _ETIQUETAS if etiqueta.startswith(inicio)), None)
        return {} if campo is None else {campo: dato}
    cuenta, tipo = _VALOR_CUENTA.fullmatch(dato), de_numero["tipo"]
    if cuenta is None:  # sin número: «Cuenta: Corriente» es el tipo
        es_tipo = etiqueta.startswith(("cuenta", "cta")) and tipo is None and not any(c.isdigit() for c in dato)
        return {"tipo_cuenta": dato} if es_tipo else {}
    if cuenta["tipo"] and tipo:
        return {}
    tipo = tipo or (cuenta["tipo"] and cuenta["tipo"].strip())
    return {"numero": cuenta["numero"]} | ({"tipo_cuenta": tipo} if tipo else {})


def _parece_otra_cuenta(parte: str) -> bool:
    """Lo no reconocido trae un número que podría ser de una cuenta."""
    return bool(re.fullmatch(_NUMERO, parte) or (_NOMBRA_CUENTA.search(parte) and _CON_CUENTA.search(parte)))


def _campos(datos: object) -> dict[str, str]:
    """Los campos de la cuenta: del objeto guardado o, del texto de antes, lo que se reconoce; el resto queda en `otros`. Si el
    texto trae dos valores para un campo o lo que parece otra cuenta, no se elige: queda entero en `otros`."""
    if isinstance(datos, dict):
        return {campo: str(datos[campo]) for campo in (*dict(CAMPOS_CUENTA), CAMPO_OTROS) if datos.get(campo)}
    campos: dict[str, str] = {}
    otros: list[str] = []
    for linea in str(datos or "").replace(";", "\n").splitlines():
        # Una línea con etiqueta va entera: su valor puede llevar comas («Titular: Abasto, SpA»).
        partes = [linea] if _LINEA.fullmatch(linea) else linea.split(",")
        for parte in filter(None, (p.strip() for p in partes)):
            hallados = _de_una_parte(parte)
            choca = any(campos.get(campo, valor) != valor for campo, valor in hallados.items())
            if choca or (not hallados and _parece_otra_cuenta(parte)):
                return {CAMPO_OTROS: str(datos)}
            campos |= hallados
            if not hallados:
                otros.append(parte)
    return campos | ({CAMPO_OTROS: "\n".join(otros)} if otros else {})


def cuenta_de_transferencia(datos: object) -> dict[str, str] | None:
    """La cuenta por campo si trae lo mínimo para transferir, banco y número de cuenta; si no, `None`."""
    campos = _campos(datos)
    con_banco = any(c.isalnum() for c in campos.get("banco", ""))
    con_numero = sum(c.isdigit() for c in campos.get("numero", "")) >= DIGITOS_MINIMOS_CUENTA
    return campos if con_banco and con_numero else None


def transferencia_usable(datos: object) -> bool:
    return cuenta_de_transferencia(datos) is not None


def texto_transferencia(datos: object) -> str | None:
    """Lo que lee el cliente: una línea por campo cargado, o el texto de antes tal cual."""
    if not isinstance(datos, dict):
        return str(datos) if datos else None
    lineas = [f"{nombre}: {datos[campo]}" for campo, nombre in CAMPOS_CUENTA if datos.get(campo)]
    return "\n".join([*lineas, *([datos[CAMPO_OTROS]] if datos.get(CAMPO_OTROS) else [])]) or None


async def vigentes(sesion: AsyncSession) -> dict[str, Any]:
    """Lo que muestra la web: precios, datos de transferencia, plazo de confirmación y enlace de agenda."""
    precios = await valor(sesion, CLAVE_PRECIOS)
    if precios is None:
        raise RuntimeError(f"Falta la clave {CLAVE_PRECIOS} en configuracion_plataforma")
    precios = {**precios, "planes": {codigo: dict(SIN_PRECIO) for codigo in PLANES_OBLIGATORIOS} | precios["planes"]}
    transferencia = await valor(sesion, CLAVE_TRANSFERENCIA)
    return {
        "precios": precios,
        "transferencia_datos": texto_transferencia(transferencia),
        "transferencia_cuenta": cuenta_de_transferencia(transferencia),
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


_HAY_POR_CONFIRMAR = text(
    "SELECT 1 FROM abasto.solicitud_plan_pago WHERE estado = 'activo' AND transferencia_confirmar_antes_de IS NOT NULL "
    "AND transferencia_confirmada_en IS NULL LIMIT 1"
)


def _sin_crlf(datos: Any) -> Any:
    """Un formulario manda los saltos de línea como CRLF: el mismo texto no es un cambio."""
    return "\n".join(datos.splitlines()).strip() if isinstance(datos, str) else datos


async def guardar(
    sesion: AsyncSession,
    *,
    planes: dict[str, dict[str, Any]],
    transferencia: dict[str, str] | str | None,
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
        CLAVE_TRANSFERENCIA: _sin_crlf(transferencia) or None,
        CLAVE_PLAZO_TRANSFERENCIA: plazo_dias,
        CLAVE_AGENDA: (enlace_agenda or "").strip() or None,
    }
    actuales = {
        CLAVE_PRECIOS: antes["precios"],
        CLAVE_TRANSFERENCIA: _sin_crlf(await valor(sesion, CLAVE_TRANSFERENCIA)),
        CLAVE_PLAZO_TRANSFERENCIA: antes["transferencia_plazo_confirmacion_dias"],
        CLAVE_AGENDA: antes["enlace_agenda"],
    }
    guardada = actuales[CLAVE_TRANSFERENCIA]
    if guardada and cambios[CLAVE_TRANSFERENCIA] != guardada and not transferencia_usable(transferencia):
        if (await sesion.execute(_HAY_POR_CONFIRMAR)).first() is not None:
            raise ErrorAbasto(
                CodigoError.TRANSICION_NO_PERMITIDA,
                mensaje="Hay transferencias por confirmar: los clientes necesitan tu cuenta. Cámbiala, no la borres.",
            )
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
    """Las cuatro condiciones, con los datos de transferencia y la agenda que ve el cliente al contratar. La auditoría no guarda
    correos: el de la cuenta va como «[correo]»."""
    return {
        "precios": v["precios"],
        "transferencia_datos": v["transferencia_datos"] and re.sub(r"\S*@\S*", "[correo]", v["transferencia_datos"]),
        "plazo": v["transferencia_plazo_confirmacion_dias"],
        "enlace_agenda": v["enlace_agenda"],
    }
