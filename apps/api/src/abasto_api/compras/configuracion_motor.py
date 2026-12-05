"""Versiones de la configuración del motor de la empresa (03 RF-MOT-140 a RF-MOT-142, §3.16).

Cada cambio crea una versión nueva con los parámetros completos y su motivo; ninguna se modifica (la tabla es de solo inserción).
Los valores se validan contra el rango de §3.16 y, mientras la empresa tenga una corrida, un cambio que altera el cálculo se
confirma solo después de su vista previa (RF-MOT-141.CA4): la vista previa devuelve una huella de los parámetros probados y otra
de los datos, y la confirmación las compara (RF-MOT-142.CA4).

Los valores por defecto salen del motor (`abasto_motor.arbol.Configuracion`) y de `plazo_oc` (gracia de RF-COM-020), no se
repiten aquí. TODO(definitiva): la tabla de CSL por segmento, las probabilidades de pérdida y el resto de las claves de §3.16
que el motor todavía no lee; encolar la corrida `manual` al confirmar (hoy se pide con «Calcular»).
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion as AccionAuditada
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.compras import motor_entrada, servicio
from abasto_api.compras.planillas import ValorInvalido, leer_numero
from abasto_api.compras.plazo_oc import GRACIA_FRACCION_PLAZO, GRACIA_MIN_DIAS_HABILES
from abasto_api.errores import CampoInvalido, CodigoCampo, CodigoError, ErrorAbasto
from abasto_api.sucursales.servicio import bloquear_empresa
from abasto_motor.arbol import Configuracion

MOTIVO_INICIAL: Final = "valores iniciales"
"""El motivo de la versión 1 (RF-MOT-140.CA1)."""
MAYORES_CAMBIOS: Final = 50
"""Cuántos productos con mayor cambio de monto muestra la vista previa (RF-MOT-142.CA2)."""

_DEFECTO = Configuracion()


@dataclass(frozen=True)
class Parametro:
    """Un parámetro editable de nivel E con su rango de §3.16."""

    clave: str
    grupo: str
    nombre: str
    unidad: str
    minimo: float | None = None
    maximo: float | None = None
    entero: bool = False
    opciones: tuple[str, ...] = ()
    altera_calculo: bool = True
    defecto: Any = field(default=None)

    def valor_defecto(self) -> Any:
        return getattr(_DEFECTO, self.clave) if self.defecto is None else self.defecto


PARAMETROS: Final[tuple[Parametro, ...]] = (
    Parametro(
        "plazo_largo_min_dias_habiles",
        "Plazo",
        "Desde cuántos días hábiles de plazo trato a un proveedor como de plazo largo",
        "días hábiles",
        20,
        260,
    ),
    Parametro(
        "venta_escasa_meses_min",
        "Segmentación",
        "Con cuántos meses con venta en el año un producto deja de ser de venta escasa",
        "meses",
        2,
        8,
        entero=True,
    ),
    Parametro(
        "nuevo_credibilidad_k",
        "Segmentación",
        "Cuánto pesa la historia propia de un producto nuevo frente a sus parecidos",
        "meses",
        1,
        12,
    ),
    Parametro(
        "poisson_lambda_max",
        "Servicio",
        "Hasta cuántas unidades por período uso el cálculo para productos de poca venta",
        "unidades",
        5,
        30,
    ),
    Parametro(
        "costo_mantener_anual",
        "Servicio",
        "Cuánto te cuesta al año tener la mercadería guardada, como parte de su costo",
        "fracción",
        0.05,
        0.60,
    ),
    Parametro(
        "cliente_ante_quiebre",
        "Servicio",
        "Qué hace tu cliente si no tienes el producto",
        "",
        opciones=("espera", "sustituto", "se_va"),
    ),
    Parametro(
        "contra_pedido_costo_extra_clp",
        "Servicio",
        "Cuánto más te cuesta traer un producto solo cuando te lo piden",
        "$",
        0,
        1_000_000,
    ),
    Parametro(
        "lote_cobertura_dias_habiles",
        "Cantidades",
        "Cuántos días hábiles de venta debe cubrir como mínimo cada pedido",
        "días hábiles",
        1,
        60,
        entero=True,
    ),
    Parametro("redondeo_umbral_b", "Cantidades", "Desde qué fracción de caja redondeo hacia arriba", "fracción", 0, 0.5),
    Parametro(
        "alerta_cobertura_max_dias_habiles",
        "Cantidades",
        "Desde cuántos días hábiles de venta aviso que un mínimo es demasiado",
        "días hábiles",
        20,
        260,
    ),
    Parametro(
        "minimo_fijo_revision_dias_corridos",
        "Cantidades",
        "Cada cuántos días te pido revisar un mínimo fijo",
        "días",
        30,
        365,
        entero=True,
    ),
    Parametro(
        "grumoso_revision_meses",
        "Cantidades",
        "Cada cuántos meses te pido revisar los productos de venta irregular",
        "meses",
        1,
        12,
        entero=True,
    ),
    Parametro(
        "semaforo_verde_historia_meses",
        "Semáforo",
        "Cuántos meses de historia necesita un producto para quedar en verde",
        "meses",
        6,
        24,
        entero=True,
    ),
    Parametro(
        "semaforo_verde_quiebre_max_fraccion",
        "Semáforo",
        "Qué parte de los días puede estar sin stock un producto en verde",
        "fracción",
        0.1,
        0.6,
    ),
    Parametro(
        "semaforo_rojo_historia_meses",
        "Semáforo",
        "Con menos de cuántos meses de historia un producto queda en rojo",
        "meses",
        1,
        6,
        entero=True,
    ),
    Parametro(
        "semaforo_rojo_negativo_dias_habiles",
        "Semáforo",
        "Cuántos días hábiles con stock negativo dejan un producto en rojo",
        "días hábiles",
        1,
        30,
        entero=True,
    ),
    Parametro(
        "sin_datos_min_dias_corridos",
        "Topes de seguridad",
        "Con menos de cuántos días de ventas no sugiero cantidades",
        "días",
        15,
        60,
        entero=True,
    ),
    Parametro(
        "rojo_cobertura_max_dias_habiles",
        "Topes de seguridad",
        "Con pocos meses de ventas, para cuántos días hábiles pido como máximo",
        "días hábiles",
        5,
        40,
    ),
    Parametro(
        "rojo_tope_mes_mayor",
        "Topes de seguridad",
        "Con pocos meses de ventas, cuántas veces tu mejor mes pido como máximo",
        "veces",
        0.5,
        2,
    ),
    Parametro(
        "tope_multiplo_mes_mayor",
        "Topes de seguridad",
        "Cuántas veces tu mejor mes sugiero como máximo",
        "veces",
        1,
        6,
    ),
    Parametro(
        "tope_cobertura_dias_corridos",
        "Topes de seguridad",
        "Para cuántos días de stock, cuando llega el pedido, sugiero como máximo",
        "días",
        30,
        180,
        entero=True,
    ),
    Parametro(
        "frecuencia_min_dias_habiles",
        "Frecuencia de pedido",
        "Con el costo de pedir, cada cuántos días hábiles como mínimo te sugiero pedirle a un proveedor",
        "días hábiles",
        1,
        10,
    ),
    Parametro(
        "frecuencia_max_dias_habiles",
        "Frecuencia de pedido",
        "Y cada cuántos días hábiles como máximo (más espaciado llena la bodega)",
        "días hábiles",
        10,
        60,
    ),
    Parametro(
        "simulacion_min_historia_meses",
        "Prueba con el pasado",
        "Cuántos meses de ventas necesito para probar con el pasado",
        "meses",
        6,
        24,
        entero=True,
        altera_calculo=False,
    ),
    Parametro(
        "simulacion_min_fraccion_evaluable",
        "Prueba con el pasado",
        "Qué parte de los productos debe tener foto de stock de hace 3 meses",
        "fracción",
        0.3,
        1,
        altera_calculo=False,
    ),
    Parametro(
        "simulacion_min_fraccion_dias_con_foto",
        "Prueba con el pasado",
        "Con fotos de stock en menos de esta parte de los días no cuento los días sin stock que tuviste",
        "fracción",
        0.3,
        1,
        altera_calculo=False,
    ),
    Parametro(
        "simulacion_max_productos",
        "Prueba con el pasado",
        "Cuántos productos simulo como máximo (los de más valor)",
        "productos",
        50,
        300,
        entero=True,
        altera_calculo=False,
    ),
    Parametro(
        "ahorro_minutos_por_producto",
        "Lo que habrías ahorrado",
        "Cuántos minutos calculo que te toma revisar a mano un producto para decidir cuánto pedir",
        "minutos",
        0.5,
        15,
        altera_calculo=False,
    ),
    Parametro(
        "ahorro_minutos_por_pedido",
        "Lo que habrías ahorrado",
        "Cuántos minutos calculo que te toma armar a mano un pedido a un proveedor",
        "minutos",
        2,
        60,
        altera_calculo=False,
    ),
    Parametro(
        "oc_gracia_min_dias_habiles",
        "Compras",
        "Cuántos días hábiles espero como mínimo antes de dar por atrasada una orden",
        "días hábiles",
        0,
        20,
        entero=True,
        altera_calculo=False,
        defecto=GRACIA_MIN_DIAS_HABILES,
    ),
    Parametro(
        "oc_gracia_fraccion_plazo",
        "Compras",
        "Qué parte del plazo del proveedor espero antes de dar por atrasada una orden",
        "fracción",
        0,
        1,
        altera_calculo=False,
        defecto=GRACIA_FRACCION_PLAZO,
    ),
)
"""Los parámetros de §3.16 que el motor ya lee (y la gracia de las OC), en el orden de la pantalla."""

POR_CLAVE: Final[Mapping[str, Parametro]] = {p.clave: p for p in PARAMETROS}


def valores_iniciales() -> dict[str, Any]:
    """Los parámetros completos con sus valores por defecto (RF-MOT-140.CA1)."""
    return {p.clave: p.valor_defecto() for p in PARAMETROS}


def _numero(texto: float) -> str:
    return f"{texto:g}".replace(".", ",")


def validar(cambios: Mapping[str, Any]) -> dict[str, Any]:
    """Los valores de `cambios` con su tipo, o 422 `VALIDACION` con cada campo que falla (RF-MOT-140.CA3): nada se guarda."""
    salida: dict[str, Any] = {}
    errores: list[CampoInvalido] = []
    for clave, valor in cambios.items():
        p = POR_CLAVE.get(clave)
        if p is None:
            errores.append(CampoInvalido(campo=clave, codigo=CodigoCampo.CAMPO_NO_PERMITIDO, mensaje="Este parámetro no existe."))
            continue
        if p.opciones:
            if valor not in p.opciones:
                mensaje = f"El valor de {clave} debe ser uno de estos: {', '.join(p.opciones)}."
                errores.append(CampoInvalido(campo=clave, codigo=CodigoCampo.VALOR_NO_PERMITIDO, mensaje=mensaje))
            else:
                salida[clave] = valor
            continue
        try:  # a la chilena, como en las planillas: «10.000» es diez mil, no diez
            numero = float(leer_numero(valor))
        except ValorInvalido:
            numero = None
        rango = f"El valor de {clave} debe estar entre {_numero(p.minimo or 0)} y {_numero(p.maximo or 0)}."
        if numero is None or numero != numero:  # noqa: PLR0124 -- NaN
            errores.append(CampoInvalido(campo=clave, codigo=CodigoCampo.FORMATO_INVALIDO, mensaje=rango))
        elif p.minimo is not None and p.maximo is not None and not p.minimo <= numero <= p.maximo:
            errores.append(CampoInvalido(campo=clave, codigo=CodigoCampo.FUERA_DE_RANGO, mensaje=rango))
        elif p.entero and numero != int(numero):
            mensaje = f"El valor de {clave} debe ser un número entero."
            errores.append(CampoInvalido(campo=clave, codigo=CodigoCampo.FORMATO_INVALIDO, mensaje=mensaje))
        else:
            salida[clave] = int(numero) if p.entero else numero
    if errores:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=errores[0].mensaje, campos=errores)
    return salida


@dataclass(frozen=True)
class Version:
    version: int
    parametros: dict[str, Any]
    motivo: str
    creado_por: str | None
    creado_en: Any


async def versiones(sesion: AsyncSession) -> list[Version]:
    """Las versiones de la empresa, de la más nueva a la más antigua, con el nombre de quien la creó."""
    filas = await sesion.execute(
        text(
            "SELECT c.version, c.parametros, c.motivo, c.creado_en, u.nombre AS creado_por FROM abasto.configuracion_motor c "
            "LEFT JOIN abasto.usuario u ON u.id = c.creado_por ORDER BY c.version DESC"
        )
    )
    return [Version(f.version, dict(f.parametros), f.motivo, f.creado_por, f.creado_en) for f in filas]


def completos(parametros: Mapping[str, Any] | None) -> dict[str, Any]:
    """Los parámetros de una versión con los que le faltan en su valor por defecto (las versiones viejas no traen todos).

    Conserva las claves que la pantalla no edita (por ejemplo `tabla_csl` o `p_perdida`, que `configuracion_desde` sí lee): una
    versión nueva creada desde la pantalla no las borra y el «antes» de la vista previa es lo mismo que usa la corrida.
    """
    return {**valores_iniciales(), **(parametros or {})}


def diferencias(antes: Mapping[str, Any], despues: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Qué parámetros cambiaron, de qué valor a qué valor (RF-MOT-141.CA3)."""
    return [
        {"clave": p.clave, "nombre": p.nombre, "antes": antes.get(p.clave), "despues": despues.get(p.clave)}
        for p in PARAMETROS
        if antes.get(p.clave) != despues.get(p.clave)
    ]


async def _propuesta(
    sesion: AsyncSession, cambios: Mapping[str, Any], desde_version: int | None
) -> tuple[int, dict[str, Any], dict[str, Any]]:
    """(versión vigente, parámetros vigentes completos, parámetros propuestos completos)."""
    vigente = await motor_entrada.configuracion_vigente(sesion)
    numero, actuales = (0, completos(None)) if vigente is None else (vigente[0], completos(vigente[1]))
    base = actuales
    if desde_version is not None:
        fila = (
            await sesion.execute(
                text("SELECT parametros FROM abasto.configuracion_motor WHERE version = :v"), {"v": desde_version}
            )
        ).first()
        if fila is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        base = completos(dict(fila.parametros))
    return numero, actuales, {**base, **validar(cambios)}


def _huella(*partes: Any) -> str:
    return hashlib.sha256(json.dumps(partes, sort_keys=True, default=str).encode()).hexdigest()


_EDITABLES_LEIDAS: Final = (
    "producto",
    "producto_proveedor",
    "proveedor",
    "sucursal",
    "orden_compra",
    "orden_compra_linea",
    "compra_calzada",
    "recepcion",
    "recepcion_linea",
    "traslado",
    "traslado_linea",
    "politica_asignada",
    "producto_equivalencia",
    "comprometido",
)
"""Tablas que lee el motor (o la red de traslados) con `actualizado_en`: un cambio en cualquier fila mueve su máximo."""


def _parte(tabla: str, columnas: str) -> str:
    return f"(SELECT concat_ws('/', count(*), {columnas}) FROM abasto.{tabla}) AS {tabla}"


_HUELLA_DATOS = text(
    "SELECT "
    + ", ".join(
        [
            *(_parte(t, "max(actualizado_en)") for t in _EDITABLES_LEIDAS),
            # Subir de nuevo un período de ventas borra e inserta: `creado_en` cambia. La foto de stock se reescribe en su lugar,
            # así que entra fila por fila: la misma suma repartida distinto entre productos también cambia la huella.
            _parte("venta", "sum(cantidad), max(fecha), max(creado_en)"),
            _parte(
                "foto_stock",
                "md5(string_agg(concat_ws(':', producto_id, sucursal_id, fecha_datos, stock_fisico), ',' "
                "ORDER BY producto_id, sucursal_id, fecha_datos))",
            ),
            _parte("traslado_recepcion", "max(creado_en)"),
            "(SELECT concat_ws('/', count(*), max(actualizado_en)) FROM abasto.carga_previa "
            "WHERE estado = 'confirmada') AS cargas",
            "(SELECT concat_ws('/', count(*), max(fecha)) FROM abasto.feriado) AS feriados",
        ]
    )
)


async def huella_de_datos(sesion: AsyncSession) -> str:
    """Una huella de todo lo que lee el motor (RF-MOT-142.CA4): ventas, stock, comprometido, maestros con costos y plazos,
    sucursales y su calendario, feriados, OC, recepciones, traslados, políticas, equivalencias y cada carga aceptada."""
    return _huella(*(await sesion.execute(_HUELLA_DATOS)).one())


async def tiene_corrida(sesion: AsyncSession) -> bool:
    return (await sesion.execute(text("SELECT EXISTS (SELECT 1 FROM abasto.corrida_motor)"))).scalar_one() is True


def _resumen(filas: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    return {
        "monto_sugerido_clp": sum(f["sugerido"] * (f["costo_unitario_clp"] or 0.0) for f in filas),
        "s_por_v_clp": sum((f["nivel_objetivo"] or 0.0) * (f["costo_unitario_clp"] or 0.0) for f in filas),
        "quiebres_esperados_anio": sum(f["quiebres_esperados_anio"] or 0.0 for f in filas),
    }


async def vista_previa(sesion: AsyncSession, cambios: Mapping[str, Any], desde_version: int | None) -> dict[str, Any]:
    """Corre el motor con lo vigente y con lo propuesto sobre los mismos datos y compara (RF-MOT-142.CA2). No guarda nada."""
    numero, actuales, propuestos = await _propuesta(sesion, cambios, desde_version)
    hay_ventas = (await sesion.execute(text("SELECT EXISTS (SELECT 1 FROM abasto.venta)"))).scalar_one()
    salida: dict[str, Any] = {
        "version_vigente": numero,
        "parametros": propuestos,
        "cambios": diferencias(actuales, propuestos),
        "huella": _huella(numero, propuestos),
        "huella_datos": await huella_de_datos(sesion),
        "con_datos": bool(hay_ventas),
        "antes": None,
        "despues": None,
        "productos": 0,
        "cambian_modo": 0,
        "mayores_cambios": [],
    }
    if not hay_ventas:
        return salida
    antes = await servicio.filas_de_prueba(sesion, actuales)
    despues = await servicio.filas_de_prueba(sesion, propuestos)
    nombres = {str(s.id): s.nombre for s in await sesion.execute(text("SELECT id, nombre FROM abasto.sucursal"))}
    por_par = {(f["producto_id"], f["sucursal_id"]): f for f in antes}
    cambios_fila = []
    cambian_modo = 0
    for d in despues:
        a = por_par.get((d["producto_id"], d["sucursal_id"]))
        if a is None:
            continue
        cambian_modo += a["modo"] != d["modo"]
        costo = d["costo_unitario_clp"] or 0.0
        cambios_fila.append(
            {
                "codigo": d["codigo"],
                "sucursal": nombres.get(d["sucursal_id"], ""),
                "modo_antes": a["modo"],
                "modo_despues": d["modo"],
                "sugerido_antes": a["sugerido"],
                "sugerido_despues": d["sugerido"],
                "monto_antes_clp": a["sugerido"] * costo,
                "monto_despues_clp": d["sugerido"] * costo,
            }
        )
    cambios_fila.sort(key=lambda c: (-abs(c["monto_despues_clp"] - c["monto_antes_clp"]), c["codigo"], c["sucursal"]))
    salida.update(
        antes=_resumen(antes),
        despues=_resumen(despues),
        productos=len(despues),
        cambian_modo=cambian_modo,
        mayores_cambios=[c for c in cambios_fila if c["monto_antes_clp"] != c["monto_despues_clp"]][:MAYORES_CAMBIOS],
    )
    return salida


async def crear_version(
    sesion: AsyncSession,
    cambios: Mapping[str, Any],
    motivo: str,
    *,
    desde_version: int | None = None,
    huella: str | None = None,
    huella_datos: str | None = None,
    con_datos_nuevos: bool = False,
) -> int:
    """La versión nueva con los parámetros completos (RF-MOT-140.CA2 y CA4); devuelve su número.

    Con corrida y un cambio que altera el cálculo, pide la huella de su vista previa (409 `VISTA_PREVIA_REQUERIDA`) y, si los
    datos cambiaron desde la prueba, la confirmación explícita (409 `CONFIRMACION_REQUERIDA`, RF-MOT-142.CA4).
    """
    await bloquear_empresa(sesion)  # dos confirmaciones a la vez no deben pedir el mismo número de versión
    numero, actuales, propuestos = await _propuesta(sesion, cambios, desde_version)
    cambiados = diferencias(actuales, propuestos)
    if not cambiados:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="No cambiaste ningún parámetro.")
    altera = any(POR_CLAVE[c["clave"]].altera_calculo for c in cambiados)
    if altera and await tiene_corrida(sesion):
        if huella != _huella(numero, propuestos):
            raise ErrorAbasto(
                CodigoError.VISTA_PREVIA_REQUERIDA, mensaje="Prueba los cambios antes de confirmarlos: así ves su efecto."
            )
        if not con_datos_nuevos and huella_datos != await huella_de_datos(sesion):
            raise ErrorAbasto(
                CodigoError.CONFIRMACION_REQUERIDA,
                mensaje="Llegaron datos nuevos desde que probaste: los números de la prueba pueden cambiar.",
            )
    if desde_version is not None:
        motivo = f"vuelta a la versión {desde_version}: {motivo}"
    nueva = numero + 1
    version_id = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.configuracion_motor (version, parametros, motivo) VALUES (:v, CAST(:p AS jsonb), :m) "
                "RETURNING id"
            ),
            {"v": nueva, "p": json.dumps(propuestos), "m": motivo[:300]},
        )
    ).scalar_one()
    await registrar_auditoria(
        sesion,
        AccionAuditada.CONFIGURACION_MOTOR_VERSION_CREADA,
        "configuracion_motor",
        version_id,
        {c["clave"]: c["antes"] for c in cambiados},
        {c["clave"]: c["despues"] for c in cambiados},
        {"version": nueva},
    )
    return nueva


async def crear_version_inicial(sesion: AsyncSession) -> None:
    """La versión 1 con los valores por defecto, al crear la empresa (RF-MOT-140.CA1). Sin auditoría: es parte del alta."""
    await sesion.execute(
        text("INSERT INTO abasto.configuracion_motor (version, parametros, motivo) VALUES (1, CAST(:p AS jsonb), :m)"),
        {"p": json.dumps(valores_iniciales()), "m": MOTIVO_INICIAL},
    )
