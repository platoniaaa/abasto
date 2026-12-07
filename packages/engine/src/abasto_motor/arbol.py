"""Árbol de decisión (Pasos 0 a 15), modos de reposición y política efectiva (03 §3.8 y §3.9).

Pasos 1 a 8, gana el primero que se cumple (`paso_arbol`):
    1 ciclo de vida declarado o kit virtual → no_comprar (solo_a_pedido → contra_pedido)
    2 producto nuevo → minimo_fijo M = máx(piso; techo(V_esp × (E + R + L) / H̄)), al menos 1
    3 estacional confirmado → en la ventana, Paso 7 u 8 con DD de temporada; fuera, 0 salvo piso
    4 sin movimiento → no_comprar (crítico o con piso: minimo_fijo)
    5 venta escasa (m12 < 4, no crítico) → contra_pedido o stock base de 1, según qué cuesta menos
    6 grumoso (m12 ≥ 4) → contra_pedido o minimo_fijo del tamaño típico (crítico: siempre minimo_fijo)
    7 λ < 10 → periódico con Poisson;  8 λ ≥ 10 → periódico con la normal
Modificadores (`pasos_modificadores`): 9 lote mínimo (C_Q > R → rss), 10 CSL por segmento, 11 piso y crítico,
13 monto mínimo (por proveedor, en `motor`), 14 importado o L ≥ 60 (rss), 15 política asignada.

Modos (todo en unidades base; la fórmula que ve la persona es `explicacion.FORMULA_POR_MODO`, la fuente única en símbolos):
    periodico rs:   PI = E + R + L;  S = nivel(PI);  Q = máx(0, S − IP)
    periodico rss:  s = nivel(PI);  Q_lote = techo_a_multiplo(máx(MOQ; DD × 5), m);  S = s + Q_lote;  Q = S − IP si IP ≤ s
    minimo_maximo:  R = 1, E = 0;  s = nivel(L + 1);  S = s + Q_lote;  Q = S − IP si IP ≤ s
    contra_pedido:  Q = máx(0, −IP)
    minimo_fijo M:  S = M;  Q = M − IP si IP < M
    no_comprar:     Q = 0 con motivo
    piso P:         S = máx(S, P);  s = máx(s, P − 1);  en rs, Q = máx(0, S − IP)
"""

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, fields, replace
from datetime import date
from typing import Any, Final

from abasto_motor.cantidades import (
    DatosCompra,
    piso_a_multiplo,
    redondear,
    redondear_fraccionable,
    techo_a_multiplo,
    umbral,
)
from abasto_motor.clasificacion import PATRON_GRUMOSO, Estados, Frecuencia, Patron, Temporada
from abasto_motor.plazo import FUENTE_DECLARADO, FUENTE_DEFECTO, FUENTE_MEDIDO_PROVEEDOR, FUENTE_MEDIDO_SUCURSAL
from abasto_motor.servicio import TABLA_CSL, Nivel, csl_economico, csl_objetivo, nivel, quiebres_y_fill_rate
from abasto_motor.temporada_alta import TemporadaAlta

PERIODICO: Final = "periodico"
MINIMO_MAXIMO: Final = "minimo_maximo"
CONTRA_PEDIDO: Final = "contra_pedido"
MINIMO_FIJO: Final = "minimo_fijo"
NO_COMPRAR: Final = "no_comprar"
TEXTO_MODO: Final = {
    PERIODICO: "reposición periódica",
    MINIMO_MAXIMO: "mínimo y máximo revisado a diario",
    CONTRA_PEDIDO: "compra contra pedido",
    MINIMO_FIJO: "mínimo fijo",
    NO_COMPRAR: "no comprar",
}

MOTIVO_FUERA_DEL_PLAN: Final = "FUERA_DEL_PLAN"
"""El producto quedó fuera de los que calcula el plan gratis (T2 de confianza): la API le asigna `NO_COMPRAR` con este motivo."""

TEXTO_MOTIVO: Final = {
    "FORMULA_PIDE": "Te falta para llegar a tu nivel objetivo.",
    "FORMULA_CUBIERTO": "Lo que tienes y lo que viene alcanza hasta el próximo pedido.",
    "CONTRA_PEDIDO": "Se compra solo cuando un cliente lo pide.",
    "MINIMO_FIJO_PIDE": "Bajaste de tu mínimo.",
    "MINIMO_FIJO_CUBIERTO": "Tienes tu mínimo.",
    "NUEVO_MINIMO_PROVISIONAL": "Producto nuevo: mínimo provisional hasta tener historia.",
    "NO_COMPRAR_CICLO_VIDA": "Lo marcaste como descontinuado, en liquidación o reemplazado.",
    "NO_COMPRAR_KIT": "Es un kit que se arma al vender: compra sus componentes.",
    "NO_COMPRAR_SIN_MOVIMIENTO": "No se vende hace más de 180 días.",
    "NO_COMPRAR_POLITICA": "Decidiste no comprarlo.",
    "ESTACIONAL_FUERA_DE_TEMPORADA": "Está fuera de temporada.",
    "ESPERAR_MOQ": "Te falta menos que el mínimo del proveedor y todavía no lo necesitas: espera.",
    "ESPERAR_MONTO_MINIMO": "No llegas al mínimo del proveedor y puedes esperar al próximo pedido.",
    "MONTO_MINIMO_NO_ALCANZADO": "No llegas al mínimo: paga el flete o espera, cada opción con su costo.",
    "ERROR_CALCULO": "No pudimos calcular este producto hoy; ya le avisamos al equipo.",
    "FALTA_STOCK": "Falta el stock",
    "LOTE_MINIMO": "Pides solo cuando bajas del punto de pedido, por el mínimo del proveedor.",
    "PLAZO_LARGO": "Plazo largo: pides por ciclo de embarque.",
    "PISO_APLICADO": "Nunca baja de tu mínimo de exhibición.",
    "CRITICO_PISO": "Es crítico: siempre al menos su piso.",
    "RELLENO_MONTO_MINIMO": "Puedes adelantar unidades para llegar al mínimo.",
    "POLITICA_ASIGNADA": "Sigue tu regla.",
    "TRASLADO_EXCESO_REACTIVO": "Trae desde otra sucursal antes de comprar.",
    "TRASLADO_EXCESO_PROACTIVO": "A otra sucursal le sobran: trae en vez de comprar.",
    "SIN_DATOS": "Me faltan datos; súbeme más meses.",
    "FUERA_DEL_PLAN": (
        "Tu plan gratis calcula solo una parte de tus productos (los críticos y los que más vendes). Este quedó fuera; "
        "con Premium entran todos."
    ),
    "PROVISIONAL_ROJO": "Estimación provisional: con menos de 3 meses de ventas pido poco, solo para unos días.",
    "COBERTURA_SOBRE_TOPE": "Con esto tendrías más días de stock que tu tope: no lo sugiero.",
    "TOPE_BAJO_MINIMO_PROVEEDOR": "El mínimo del proveedor es más de lo prudente para lo que vendes: no lo sugiero; decide tú.",
}
"""03 RF-MOT-131. FALTA_STOCK es del prototipo: sin foto de stock no se calcula (TODO(definitiva): 02 exige la foto)."""

ORDEN_BANDERAS: Final = (
    "REFERENCIAL", "SIN_DATOS", "STOCK_NEGATIVO", "COMPROMETIDO_SIN_DATO", "DATOS_ANTIGUOS", "CARGA_EN_CUARENTENA",
    "CALENDARIO_INCOMPLETO", "DOCUMENTO_SIN_MAPEO", "MINIMO_POR_DEFECTO", "MULTIPLO_POR_DEFECTO", "FACTOR_POR_DEFECTO",
    "UNIDAD_DUDOSA", "MULTIPLO_AJUSTADO", "SIN_PROVEEDOR", "COSTO_SIN_DATO", "MARGEN_SIN_DATO", "HISTORIA_CORTA",
    "MUESTRA_INSUFICIENTE", "CENSURA_ALTA", "WINSOR_SIN_BASE", "PLAZO_DECLARADO", "PLAZO_POR_DEFECTO",
    "RUTA_POR_DEFECTO", "CICLO_EMBARQUE_SIN_DATO", "PROVEEDOR_PLAZO_MAYOR", "OC_ATRASADA", "YA_EN_BORRADOR",
    "RECEPCION_INFERIDA_PENDIENTE", "STOCK_SUBIO_SIN_OC", "MOQ_EXCESIVO", "COBERTURA_EXCESIVA", "TOPE_MES_MAYOR",
    "TOPE_COBERTURA", "TOPE_SUPERADO_POR_TI", "PISO_POR_REVISAR",
    "QUIEBRE_ANTES_DE_ETA", "REPARTO_INSUFICIENTE", "VENTA_ESPECIAL_CANDIDATA", "ESTACIONAL_CANDIDATO",
    "ESTACIONAL_NO_VALIDADO", "TEMPORADA_ALTA_CANDIDATA", "TEMPORADA_ALTA_NO_VALIDADA", "TEMPORADA_ALTA_SIN_FACTOR",
    "TEMPORADA_ALTA_DECLARADA", "REEMPLAZO_CANDIDATO", "REEMPLAZO_CICLO", "CLASE_EN_OBSERVACION", "NUEVO_SIN_REFERENCIA",
    "FRACCIONABLE_NORMAL", "AJUSTE_SIN_DEMANDA", "ERROR_CALCULO",
)  # fmt: skip
"""03 RF-MOT-132: `banderas[]` sale ordenada como esta tabla."""

CICLO_VIDA_NO_COMPRA: Final = frozenset({"descontinuado", "liquidacion", "reemplazado"})
P_PERDIDA: Final = {"se_va": 1.0, "sustituto": 0.5, "espera": 0.1}


@dataclass(frozen=True)
class Configuracion:
    """Parámetros del motor de la empresa (03 §3.16) que usa el árbol."""

    tabla_csl: Mapping[tuple[str, str], float] = field(default_factory=lambda: dict(TABLA_CSL))
    poisson_lambda_max: float = 10
    costo_mantener_anual: float = 0.25
    cliente_ante_quiebre: str = "sustituto"
    p_perdida: Mapping[str, float] = field(default_factory=lambda: dict(P_PERDIDA))
    contra_pedido_costo_extra_clp: float = 0
    lote_cobertura_dias_habiles: int = 5
    redondeo_umbral_b: float = 0.25
    alerta_cobertura_max_dias_habiles: float = 90
    plazo_largo_min_dias_habiles: float = 60
    nuevo_credibilidad_k: float = 3
    minimo_fijo_revision_dias_corridos: int = 90
    grumoso_revision_meses: int = 3
    venta_escasa_meses_min: int = 4
    semaforo_verde_historia_meses: int = 12
    semaforo_verde_quiebre_max_fraccion: float = 0.30
    semaforo_rojo_historia_meses: int = 3
    semaforo_rojo_negativo_dias_habiles: int = 7
    sin_datos_min_dias_corridos: int = 30
    """Con menos días corridos de historia no sugiero cantidad (banda `sin_datos`)."""
    rojo_cobertura_max_dias_habiles: float = 20.0
    """Elegido por Claude, ajustable: en rojo, días hábiles de stock como máximo cuando llega el pedido."""
    rojo_tope_mes_mayor: float = 1.0
    """Elegido por Claude, ajustable: en rojo, la cantidad no pasa de este múltiplo del mes de mayor venta."""
    tope_multiplo_mes_mayor: float = 3.0
    """Elegido por Claude, ajustable: nunca más de este múltiplo del mes de mayor venta (o lo que cubra E + L + R)."""
    tope_cobertura_dias_corridos: int = 90
    """Pedido del fundador: nunca más de 90 días corridos de stock cuando llega el pedido."""
    frecuencia_min_dias_habiles: float = 1.0
    """Elegido por Claude, ajustable: la frecuencia óptima no pide más seguido que esto (confianza T3)."""
    frecuencia_max_dias_habiles: float = 40.0
    """Elegido por Claude, ajustable: ni más espaciado que esto, para no chocar con el tope de 90 días corridos (~63 hábiles)."""
    simulacion_min_historia_meses: int = 6
    """Elegido por Claude, ajustable: meses de ventas que pide la prueba con el pasado (3 simulados + 3 previos; T5)."""
    simulacion_min_fraccion_evaluable: float = 0.5
    """Elegido por Claude, ajustable: parte de los productos que debe tener foto de stock al inicio de la prueba."""
    simulacion_min_fraccion_dias_con_foto: float = 0.5
    """Elegido por Claude, ajustable: con fotos en menos de esta parte de los días hábiles no cuento los días sin stock reales."""
    simulacion_max_productos: int = 300
    """Elegido por Claude, ajustable: cuántos productos × sucursal (A y B por valor) simula como máximo la prueba."""
    ahorro_minutos_por_producto: float = 2.0
    """Elegido por Claude, ajustable: minutos que toma revisar a mano un producto para decidir cuánto pedir (T6)."""
    ahorro_minutos_por_pedido: float = 15.0
    """Elegido por Claude, ajustable: minutos que toma armar a mano un pedido a un proveedor (T6)."""


@dataclass(frozen=True)
class Politica:
    """Política asignada ya resuelta por alcance (RF-MOT-075): cada campo con el alcance que lo definió."""

    modo: str | None = None
    origen_modo: str | None = None
    csl: float | None = None
    origen_csl: str | None = None
    piso: float | None = None
    minimo_fijo: float | None = None
    motivo: str | None = None
    motivo_codigo: str | None = None
    """«No reponer» (bloque 4): `descontinuado_proveedor`, `sale_de_linea` u `otro`, del alcance que fijó el modo."""
    vigente_desde: date | None = None
    """Desde cuándo rige la política que fijó el modo (la API ya descartó las que rigen después de la fecha de datos)."""


def configuracion_desde(parametros: Mapping[str, Any], base: Configuracion | None = None) -> Configuracion:
    """La `Configuracion` de una versión de `configuracion_motor` (03 RF-MOT-140): las claves que el árbol conoce reemplazan
    su valor por defecto y el resto se ignora (las usan otras etapas). `tabla_csl` llega como {"F-A|V-A": 0,95, ...}."""
    actual = base or Configuracion()
    cambios: dict[str, Any] = {}
    for f in fields(Configuracion):
        if f.name not in parametros:
            continue
        valor = parametros[f.name]
        if f.name == "tabla_csl":
            tabla = dict(actual.tabla_csl)
            for clave, csl in dict(valor).items():
                frec, _, val = str(clave).partition("|")
                tabla[(frec, val)] = float(csl)
            cambios[f.name] = tabla
        elif f.name == "p_perdida":
            cambios[f.name] = {**actual.p_perdida, **{str(k): float(v) for k, v in dict(valor).items()}}
        elif isinstance(getattr(actual, f.name), str):
            cambios[f.name] = str(valor)
        elif isinstance(getattr(actual, f.name), int):
            cambios[f.name] = int(valor)
        else:
            cambios[f.name] = float(valor)
    return replace(actual, **cambios)


ALCANCES_POR_ESPECIFICIDAD: Final = (
    "producto_sucursal",
    "producto",
    "proveedor_sucursal",
    "proveedor",
    "segmento",
    "empresa",
)
"""Orden de RF-MOT-075, de más a menos específico."""


@dataclass(frozen=True)
class Asignada:
    """Una `politica_asignada` que puede aplicar al ítem; `alcance` ya distingue con o sin sucursal."""

    alcance: str
    modo: str | None = None
    csl: float | None = None
    piso: float | None = None
    minimo_fijo: float | None = None
    motivo: str | None = None
    segmento_codigo: str | None = None
    motivo_codigo: str | None = None
    vigente_desde: date | None = None


ALCANCES_DE_PRODUCTO: Final = ("producto", "producto_sucursal")


def es_no_reponer(politica: Politica | None) -> bool:
    """«No reponer» (bloque 4): la persona decidió no comprar este producto (política `no_comprar` de alcance producto).

    Gana a todo lo demás menos al Paso 1: al piso, al crítico y a los Pasos 3 y 4. No incluye `FUERA_DEL_PLAN`, que lo pone la
    API y no la persona.
    """
    return (
        politica is not None
        and politica.modo == NO_COMPRAR
        and politica.origen_modo in ALCANCES_DE_PRODUCTO
        and politica.motivo != MOTIVO_FUERA_DEL_PLAN
    )


def segmento(clase_frecuencia: str, clase_valor: str | None, es_critico: bool) -> str:
    """`segmento_codigo` de 00 §5: `CRITICO` o `F{A..D}_V{A..C}` (sin clase de valor, `V-C`)."""
    if es_critico:
        return "CRITICO"
    return f"{clase_frecuencia.replace('-', '')}_{(clase_valor or 'V-C').replace('-', '')}"


def resolver_politica(asignadas: Sequence[Asignada], codigo_segmento: str) -> Politica | None:
    """RF-MOT-075: cada campo sale del alcance más específico que lo define; las de segmento valen solo para el suyo."""
    validas = [a for a in asignadas if a.alcance != "segmento" or a.segmento_codigo == codigo_segmento]
    if not validas:
        return None
    orden = {a: i for i, a in enumerate(ALCANCES_POR_ESPECIFICIDAD)}
    validas.sort(key=lambda a: orden.get(a.alcance, len(orden)))

    def primero(campo: str) -> Asignada | None:
        return next((a for a in validas if getattr(a, campo) is not None), None)

    modo, csl, piso = primero("modo"), primero("csl"), primero("piso")
    minimo = modo if modo is not None and modo.minimo_fijo is not None else primero("minimo_fijo")
    return Politica(
        modo=modo.modo if modo else None,
        origen_modo=modo.alcance if modo else None,
        csl=csl.csl if csl else None,
        origen_csl=csl.alcance if csl else None,
        piso=piso.piso if piso else None,
        minimo_fijo=minimo.minimo_fijo if minimo else None,
        motivo=modo.motivo if modo else None,
        motivo_codigo=modo.motivo_codigo if modo else None,
        vigente_desde=modo.vigente_desde if modo else None,
    )


@dataclass(frozen=True)
class EntradaFila:
    producto_id: str
    sucursal_id: str
    codigo: str
    stock: float | None
    transito: float
    plazo: float
    fuente_plazo: str
    n_recepciones: int
    espera: int
    revision: int
    revision_por_defecto: bool
    compra: DatosCompra
    frecuencia: Frecuencia
    clase_valor: str | None
    patron: Patron
    estados: Estados
    dd: float
    sigma_mensual: float
    muestra_insuficiente: bool
    h_medio: float
    h_anio: float
    comprometido: float = 0.0
    comprometido_informado: bool = False
    comprometido_calzado: float = 0.0
    """Lo reservado para compras calzadas ya enviadas y no entregadas (bloque 4): se suma a C en la posición."""
    tiene_proveedor: bool = True
    costo: float | None = None
    precio_venta: float | None = None
    es_critico: bool = False
    estado_ciclo_vida: str = "activo"
    es_kit_virtual: bool = False
    es_fraccionable: bool = False
    es_importado: bool = False
    ciclo_embarque: int | None = None
    venta_mensual_esperada: float | None = None
    demanda_mensual_propia: Sequence[float] = ()
    """D_m de los meses cerrados con disponibilidad (Paso 2)."""
    cantidades_lineas: Sequence[float] = ()
    """Cantidades por línea de venta base de 12 meses (Pasos 5 y 6). En el prototipo, una por día con venta."""
    meses_con_venta_d: Sequence[float] = ()
    """D_m de los meses con venta (Paso 6, sin líneas con número de documento)."""
    es_estacional: bool = False
    temporada: Temporada | None = None
    temporada_alta: TemporadaAlta | None = None
    """Meses fuertes de un producto de todo el año (`abasto_motor.temporada_alta`); solo cambia los Pasos 7 y 8."""
    historia_meses: int = 0
    fraccion_quiebre: float = 0.0
    dias_negativo: int = 0
    politica: Politica | None = None
    piso: float | None = None
    banderas_entrada: tuple[str, ...] = ()
    historia_dias: int | None = None
    """Días corridos desde máx(inicio_historia, primera_disponibilidad) hasta fecha_datos. `None`: no medido (llamadas
    directas de antes); la banda sale solo de `historia_meses` y nunca es `sin_datos`."""
    mes_mayor_unidades: float = 0.0
    """La mayor D_m de los últimos 12 meses cerrados depurados (unidades base). 0: el tope por mes mayor no recorta."""
    dias_habiles_tope_cobertura: float | None = None
    """`tope_cobertura_dias_corridos` en días hábiles de la sucursal. `None`: sin tope de cobertura general."""
    fijado_por_persona: bool = False
    """La persona fijó un piso o un mínimo fijo de producto (excepción de `sin_datos`)."""


BANDAS_HISTORIA: Final = ("sin_datos", "rojo", "amarillo", "verde")


def banda_historia(e: EntradaFila, cfg: Configuracion) -> str:
    """La banda por historia del producto × sucursal (también para productos nuevos); no cambia el semáforo."""
    if e.historia_dias is not None and e.historia_dias < cfg.sin_datos_min_dias_corridos:
        return "sin_datos"
    if e.historia_meses < cfg.semaforo_rojo_historia_meses:
        return "rojo"
    if e.historia_meses < cfg.semaforo_verde_historia_meses:
        return "amarillo"
    return "verde"


def _fijado_por_persona(e: EntradaFila) -> bool:
    p = e.politica
    minimo_producto = p is not None and p.minimo_fijo is not None and p.origen_modo in ("producto", "producto_sucursal")
    return e.fijado_por_persona or bool(e.piso) or (p is not None and bool(p.piso)) or minimo_producto


def _cantidad_para_nivel(nivel: float, ip: float, compra: DatosCompra) -> float:
    falta = nivel - ip
    if falta <= 1e-9:
        return 0.0
    return techo_a_multiplo(max(falta, compra.moq), compra.multiplo)


def aplicar_topes(fila: dict[str, Any], e: EntradaFila, cfg: Configuracion) -> dict[str, Any]:
    """Banda de historia y topes de seguridad sobre la fila ya redondeada, antes del monto mínimo (Paso 13).

    - `sin_datos`: no sugiere (motivo SIN_DATOS), salvo el piso o el mínimo fijo de la persona.
    - Tope por mes mayor: múltiplo × mes_mayor (en rojo `rojo_tope_mes_mayor`; si no, máx(tope; ⌈(E + L + R) / H̄⌉ + 1)).
    - Tope de cobertura tras la llegada: Q_max = piso_a_múltiplo(DD × (E + L + C_max) − IP) (en rojo, el C_max de rojo).
    - No recortan: contra pedido ni lo que pide el piso o el mínimo fijo de la persona (ni el piso de crítico).
    Si el tope deja la cantidad bajo el MOQ, sugiere 0 y expone `cantidad_minima_posible`.
    """
    banda = banda_historia(e, cfg)
    q0 = fila["sugerido"]
    banderas = list(fila["banderas"])
    motivos = list(fila["motivos"])
    principal = fila["motivo"]
    referencial = fila["semaforo"] == "rojo" or banda in ("sin_datos", "rojo")
    if referencial:
        banderas.append("REFERENCIAL")
    fila.update(
        banda_historia=banda,
        historia_dias=e.historia_dias,
        mes_mayor_unidades=e.mes_mayor_unidades,
        es_referencial=referencial,
        sugerido_antes_de_tope=q0,
        tope_aplicado=None,
        tope_unidades=None,
        tope_multiplo_mes_mayor=None,
        tope_cobertura_dias_habiles=None,
        cantidad_minima_posible=None,
        cobertura_tras_llegada=None,
    )
    q = q0
    dd, ip, modo, compra = fila["dd"], fila["posicion"], fila["modo"], e.compra
    llegada = fila["espera_dias_habiles"] + fila["plazo_dias_habiles"]
    if fila["stock"] is not None and modo != CONTRA_PEDIDO:
        niveles = [x for x in (fila["piso"], fila["minimo_fijo"] if fila["origen_politica"] != "arbol" else None) if x]
        q_persona = _cantidad_para_nivel(max(niveles), ip, compra) if niveles else 0.0
        if banda == "sin_datos":
            if _fijado_por_persona(e):
                q = min(q0, q_persona)
                banderas.append("SIN_DATOS")
            else:
                q = 0.0
            if q <= 0 and modo != NO_COMPRAR:
                principal = "SIN_DATOS"
        elif modo != NO_COMPRAR:
            rojo = banda == "rojo"
            pi = llegada + fila["revision_dias_habiles"]
            cubre_plazo = math.ceil(pi / e.h_medio - 1e-9) + 1 if e.h_medio > 0 else 0
            mult = cfg.rojo_tope_mes_mayor if rojo else max(cfg.tope_multiplo_mes_mayor, float(cubre_plazo))
            topes: list[tuple[float, str]] = []
            if e.mes_mayor_unidades > 0:
                topes.append((max(0.0, piso_a_multiplo(mult * e.mes_mayor_unidades, compra.multiplo)), "mes_mayor"))
            c_max = e.dias_habiles_tope_cobertura
            if rojo:
                c_max = min(cfg.rojo_cobertura_max_dias_habiles, c_max if c_max is not None else math.inf)
            if c_max is not None and dd > 0:
                topes.append((max(0.0, piso_a_multiplo(dd * (llegada + c_max) - ip, compra.multiplo)), "cobertura"))
            if topes:
                unidades, tipo = min(topes, key=lambda t: t[0])
                fila.update(
                    tope_unidades=unidades,
                    tope_multiplo_mes_mayor=mult if e.mes_mayor_unidades > 0 else None,
                    tope_cobertura_dias_habiles=c_max if dd > 0 else None,
                )
                limite = max(unidades, q_persona)
                if q0 > limite + 1e-9:
                    q = limite if limite >= compra.moq - 1e-9 else 0.0
                    fila["tope_aplicado"] = tipo
                    if q <= 0:
                        sobre = tipo == "cobertura" and not rojo
                        principal = "COBERTURA_SOBRE_TOPE" if sobre else "TOPE_BAJO_MINIMO_PROVEEDOR"
                        fila["cantidad_minima_posible"] = techo_a_multiplo(compra.moq, compra.multiplo)
                    elif not rojo:
                        banderas.append("TOPE_MES_MAYOR" if tipo == "mes_mayor" else "TOPE_COBERTURA")
            if rojo and q > 0:
                motivos.append("PROVISIONAL_ROJO")
    fila["sugerido"] = q
    fila["sugerido_unidades_compra"] = q / compra.factor if compra.factor else q
    fila["monto_sugerido_clp"] = q * (e.costo or 0.0)
    fila["motivo"] = principal
    fila["motivos"] = [principal, *dict.fromkeys(m for m in motivos[1:] if m != principal)]
    fila["banderas"] = sorted(set(banderas), key=lambda b: ORDEN_BANDERAS.index(b) if b in ORDEN_BANDERAS else 999)
    if dd > 0 and fila["stock"] is not None:
        fila["cobertura_tras_llegada"] = (ip + q - dd * llegada) / dd
    return fila


def _cobertura_excesiva(m: float, dd: float, cfg: Configuracion) -> bool:
    return dd > 0 and m / dd > cfg.alerta_cobertura_max_dias_habiles


def semaforo(e: EntradaFila, cfg: Configuracion) -> tuple[str, list[str]]:
    """RF-MOT-125: verde, amarillo o rojo y lo que falta."""
    rojo = []
    if e.historia_meses < cfg.semaforo_rojo_historia_meses and not e.estados.es_nuevo:
        rojo.append("Tienes pocos meses de historia")
    if e.dias_negativo > cfg.semaforo_rojo_negativo_dias_habiles:
        rojo.append("El stock está negativo hace varios días")
    if "UNIDAD_DUDOSA" in e.banderas_entrada:
        rojo.append("Revisa la unidad")
    if rojo:
        return "rojo", rojo
    falta = []
    if e.historia_meses < cfg.semaforo_verde_historia_meses:
        falta.append("Tienes pocos meses de historia")
    if e.fraccion_quiebre >= cfg.semaforo_verde_quiebre_max_fraccion:
        falta.append("Hubo muchos días sin stock")
    if e.fuente_plazo not in (FUENTE_MEDIDO_SUCURSAL, FUENTE_MEDIDO_PROVEEDOR):
        falta.append("Uso un plazo por defecto" if e.fuente_plazo == FUENTE_DEFECTO else "Uso el plazo que declaraste")
    return ("amarillo" if falta else "verde"), falta


def _percentil80(valores: Sequence[float]) -> float:
    orden = sorted(valores)
    pos = 0.8 * (len(orden) - 1)
    bajo = math.floor(pos)
    alto = min(bajo + 1, len(orden) - 1)
    return orden[bajo] + (pos - bajo) * (orden[alto] - orden[bajo])


@dataclass
class _Decision:
    paso: int
    modo: str
    motivo: str | None = None
    minimo_fijo: float | None = None
    dd: float | None = None
    sigma: float | None = None
    alta: bool = False
    """Usa los meses fuertes (`temporada_alta`): `dd` y `sigma` son los del pedido, no los de un estacional."""
    extra: dict[str, Any] = field(default_factory=dict)


def _arbol(e: EntradaFila, cfg: Configuracion, banderas: list[str]) -> _Decision:
    """Pasos 1 a 8."""
    if e.es_kit_virtual:
        return _Decision(1, NO_COMPRAR, "NO_COMPRAR_KIT")
    if e.estado_ciclo_vida in CICLO_VIDA_NO_COMPRA:
        return _Decision(1, NO_COMPRAR, "NO_COMPRAR_CICLO_VIDA")
    if e.estado_ciclo_vida == "solo_a_pedido":
        return _Decision(1, CONTRA_PEDIDO, "CONTRA_PEDIDO")
    pi = e.espera + e.revision + e.plazo
    if e.estados.es_nuevo:
        propio = list(e.demanda_mensual_propia)
        n = len(propio)
        v_propio = statistics.fmean(propio) if propio else 0.0
        if e.venta_mensual_esperada is None:
            banderas.append("NUEVO_SIN_REFERENCIA")
            v_esp = v_propio
        else:
            w = n / (n + cfg.nuevo_credibilidad_k)
            v_esp = w * v_propio + (1 - w) * e.venta_mensual_esperada
        m = max(e.piso or 0.0, math.ceil(v_esp * pi / e.h_medio - 1e-9) if e.h_medio else 0)
        m = m or 1
        if v_esp > 0 and _cobertura_excesiva(m, v_esp / e.h_medio, cfg):
            banderas.append("COBERTURA_EXCESIVA")
        return _Decision(2, MINIMO_FIJO, "NUEVO_MINIMO_PROVISIONAL", float(m), extra={"v_esp": v_esp})
    if e.es_estacional and e.temporada is not None:
        if not e.temporada.en_ventana:
            return _Decision(3, NO_COMPRAR, "ESTACIONAL_FUERA_DE_TEMPORADA")
        dd = e.temporada.dd_temporada
        lam = dd * pi
        return _Decision(7 if lam < cfg.poisson_lambda_max and not e.es_fraccionable else 8, PERIODICO, dd=dd)
    if e.estados.es_sin_movimiento:
        if e.es_critico or e.piso:
            return _Decision(4, MINIMO_FIJO, None, max(e.piso or 0.0, 1.0 if e.es_critico else 0.0))
        return _Decision(4, NO_COMPRAR, "NO_COMPRAR_SIN_MOVIMIENTO")
    m12 = e.frecuencia.m12
    if not e.es_critico and m12 is not None and m12 < cfg.venta_escasa_meses_min:
        if cfg.cliente_ante_quiebre == "espera" or e.clase_valor == "V-A":
            return _Decision(5, CONTRA_PEDIDO, "CONTRA_PEDIDO")
        if e.precio_venta is None or e.costo is None:
            banderas.append("MARGEN_SIN_DATO")
            return _Decision(5, MINIMO_FIJO, None, 1.0)
        costo_tener = cfg.costo_mantener_anual * e.costo
        lineas = list(e.cantidades_lineas)
        por_linea = statistics.fmean(lineas) if lineas else 0.0
        p_perd = cfg.p_perdida.get(cfg.cliente_ante_quiebre, 0.5)
        perdida = len(lineas) * (p_perd * (e.precio_venta - e.costo) * por_linea + cfg.contra_pedido_costo_extra_clp)
        extra = {"costo_tener": costo_tener, "perdida": perdida}
        if costo_tener < perdida:
            return _Decision(5, MINIMO_FIJO, None, 1.0, extra=extra)
        return _Decision(5, CONTRA_PEDIDO, "CONTRA_PEDIDO", extra=extra)
    if m12 is not None and m12 >= cfg.venta_escasa_meses_min and e.patron.patron == PATRON_GRUMOSO:
        lineas = list(e.cantidades_lineas)
        if len(lineas) >= 4:
            tipico = math.ceil(_percentil80(lineas) - 1e-9)
        else:
            tipico = math.ceil(statistics.median(e.meses_con_venta_d) - 1e-9) if e.meses_con_venta_d else 1
        extra = {"min_linea": min(lineas, default=0), "max_linea": max(lineas, default=0)}
        if e.es_critico:
            return _Decision(6, MINIMO_FIJO, None, float(max(tipico, 1)), extra=extra)
        if e.clase_valor == "V-A" or cfg.cliente_ante_quiebre == "espera":
            return _Decision(6, CONTRA_PEDIDO, "CONTRA_PEDIDO", extra=extra)
        return _Decision(6, MINIMO_FIJO, None, float(max(tipico, 1)), extra=extra)
    alta = e.temporada_alta
    if alta is not None and alta.aplicados:
        # Meses fuertes: se compra antes de la fecha especial y, cuando ya pasó, con la DD sin su alza.
        if "TEMPORADA_ALTA_DECLARADA" in alta.banderas:
            banderas.append("TEMPORADA_ALTA_DECLARADA")
        lam = alta.dd_pedido * pi
        paso = 7 if lam < cfg.poisson_lambda_max and not e.es_fraccionable else 8
        return _Decision(paso, PERIODICO, dd=alta.dd_pedido, sigma=alta.sigma_base, alta=True)
    lam = e.dd * pi
    return _Decision(7 if lam < cfg.poisson_lambda_max and not e.es_fraccionable else 8, PERIODICO)


def calcular_fila(e: EntradaFila, cfg: Configuracion = Configuracion()) -> dict[str, Any]:  # noqa: B008
    """Una fila de resultado (03 RF-MOT-130) con sus intermedios, motivos y banderas."""
    banderas: list[str] = list(e.banderas_entrada)
    if not e.tiene_proveedor:
        banderas.append("SIN_PROVEEDOR")
    if e.fuente_plazo == FUENTE_DECLARADO:
        banderas.append("PLAZO_DECLARADO")
    elif e.fuente_plazo == FUENTE_DEFECTO:
        banderas.append("PLAZO_POR_DEFECTO")
    banderas.extend(e.compra.banderas)
    if e.costo is None:
        banderas.append("COSTO_SIN_DATO")
    if e.frecuencia.en_observacion:
        banderas.append("CLASE_EN_OBSERVACION")
    if e.muestra_insuficiente and e.dd > 0:
        banderas.append("MUESTRA_INSUFICIENTE")
    if cfg.semaforo_rojo_historia_meses <= e.historia_meses < cfg.semaforo_verde_historia_meses:
        banderas.append("HISTORIA_CORTA")
    if not e.comprometido_informado:
        banderas.append("COMPROMETIDO_SIN_DATO")
    stock_real = e.stock
    if stock_real is not None and stock_real < 0:
        banderas.append("STOCK_NEGATIVO")
    f = max(0.0, stock_real or 0.0)
    comprometido = e.comprometido + e.comprometido_calzado
    ip = f - comprometido + e.transito
    color, falta = semaforo(e, cfg)
    if color == "rojo":
        banderas.append("REFERENCIAL")

    decision = _arbol(e, cfg, banderas)
    pasos_mod: list[int] = []
    motivos_ajuste: list[str] = []
    modo, minimo_fijo = decision.modo, decision.minimo_fijo
    origen = "arbol"
    politica = e.politica
    no_reponer = decision.paso != 1 and es_no_reponer(politica)
    # Paso 15: política asignada, salvo Paso 1.
    if politica is not None and decision.paso != 1:
        if politica.modo is not None:
            modo = politica.modo
            origen = politica.origen_modo or "empresa"
            if politica.modo == MINIMO_FIJO:
                minimo_fijo = politica.minimo_fijo
            alcance_producto = origen in ("producto", "producto_sucursal")
            if e.es_critico and modo in (NO_COMPRAR, CONTRA_PEDIDO) and not alcance_producto:
                modo, minimo_fijo = MINIMO_FIJO, max(politica.piso or e.piso or 0.0, 1.0)
            motivos_ajuste.append("POLITICA_ASIGNADA")
            pasos_mod.append(15)
    piso_base = (politica.piso if politica and politica.piso is not None else None) or e.piso
    dd = decision.dd if decision.dd is not None else e.dd
    sigma = decision.sigma if decision.sigma is not None else e.sigma_mensual
    revision, espera = e.revision, e.espera
    variante: str | None = None
    if modo == PERIODICO:
        variante = "rs"
    if modo == MINIMO_MAXIMO:
        revision, espera = 1, 0
    # Paso 14: importado o plazo largo.
    if modo == PERIODICO and (e.es_importado or e.plazo >= cfg.plazo_largo_min_dias_habiles):
        variante = "rss"
        pasos_mod.append(14)
        motivos_ajuste.append("PLAZO_LARGO")
        if e.ciclo_embarque:
            revision = e.ciclo_embarque
        else:
            banderas.append("CICLO_EMBARQUE_SIN_DATO")
    # Paso 9: lote mínimo.
    lote_base = max(e.compra.moq, e.compra.multiplo)
    c_q = lote_base / dd if dd > 0 else None
    costo_moq = None
    # Con lote de 1 unidad no hay lote que esperar: GD-23 y GD-35 siguen en rs aunque 1 / DD > R.
    if c_q is not None and modo == PERIODICO and c_q > revision and variante == "rs" and lote_base > 1:
        variante = "rss"
        pasos_mod.append(9)
        motivos_ajuste.append("LOTE_MINIMO")
    if c_q is not None and c_q > cfg.alerta_cobertura_max_dias_habiles and modo in (PERIODICO, MINIMO_MAXIMO):
        banderas.append("MOQ_EXCESIVO")
        if e.costo:
            moq = e.compra.moq
            costo_moq = e.costo * cfg.costo_mantener_anual * (moq / 2) * (moq / (dd * e.h_anio))
    # Paso 10: CSL.
    csl = None
    k = None
    n: Nivel | None = None
    s_bajo: float | None = None
    s_alto: float | None = None
    q_lote: float | None = None
    pi = espera + revision + e.plazo
    quiebres = fill = None
    if modo in (PERIODICO, MINIMO_MAXIMO):
        pasos_mod.append(10)
        c = csl_objetivo(
            e.frecuencia.clase, e.clase_valor, es_critico=e.es_critico, politica=politica.csl if politica else None,
            tabla=cfg.tabla_csl,
        )  # fmt: skip
        csl = c.valor
        q_lote = techo_a_multiplo(max(e.compra.moq, dd * cfg.lote_cobertura_dias_habiles), e.compra.multiplo)
        if modo == MINIMO_MAXIMO:
            pi = e.plazo + 1
        n = nivel(dd, sigma, pi, e.h_medio, csl, fraccionable=e.es_fraccionable, poisson_lambda_max=cfg.poisson_lambda_max)
        if e.muestra_insuficiente and n.distribucion == "normal":
            n = Nivel("normal", n.lam, n.lam, 0.0, 0.0, csl, n.k)
        k = n.k
        if e.es_fraccionable and n.lam < cfg.poisson_lambda_max:
            banderas.append("FRACCIONABLE_NORMAL")
        if variante == "rs":
            s_alto = n.nivel
        else:
            s_bajo = n.nivel
            s_alto = n.nivel + q_lote
    elif modo == MINIMO_FIJO:
        s_alto = minimo_fijo or 0.0
    # Paso 11: piso.
    piso = None
    # «No reponer» de la persona (bloque 4) gana al piso y al crítico también en los Pasos 3 y 4.
    if decision.paso != 1 and not no_reponer and (modo != NO_COMPRAR or decision.paso in (3, 4)):
        if e.es_critico:
            piso = max(piso_base or 0.0, 1.0)
        elif piso_base:
            piso = piso_base
    s_calculado = s_alto
    if piso is not None and decision.paso != 1:
        pasos_mod.append(11)
        motivos_ajuste.append("CRITICO_PISO" if e.es_critico else "PISO_APLICADO")
        if modo == NO_COMPRAR and decision.paso in (3, 4):
            modo, s_alto = MINIMO_FIJO, piso
            minimo_fijo = piso
        elif s_alto is not None:
            s_alto = max(s_alto, piso)
            if s_bajo is not None:
                s_bajo = max(s_bajo, piso - 1)
            if modo == MINIMO_FIJO:
                minimo_fijo = s_alto
        if _cobertura_excesiva(piso, dd, cfg):
            banderas.append("COBERTURA_EXCESIVA")
    if modo == MINIMO_FIJO and minimo_fijo and decision.paso != 2 and _cobertura_excesiva(minimo_fijo, dd, cfg):
        banderas.append("COBERTURA_EXCESIVA")
    # Cantidad bruta.
    if modo == PERIODICO and variante == "rs":
        q_bruta = max(0.0, (s_alto or 0.0) - ip)
    elif modo in (PERIODICO, MINIMO_MAXIMO):
        q_bruta = (s_alto or 0.0) - ip if ip <= (s_bajo or 0.0) + 1e-9 else 0.0
    elif modo == CONTRA_PEDIDO:
        q_bruta = max(0.0, -ip)
    elif modo == MINIMO_FIJO:
        q_bruta = (minimo_fijo or 0.0) - ip if ip < (minimo_fijo or 0.0) - 1e-9 else 0.0
    else:
        q_bruta = 0.0
    if n is not None and modo in (PERIODICO, MINIMO_MAXIMO):
        v = "minmax" if modo == MINIMO_MAXIMO else variante or "rs"
        quiebres, fill = quiebres_y_fill_rate(
            n, dd=dd, revision=revision, h_anio=e.h_anio, variante=v, lote=q_lote, pi_menos_r=pi - revision
        )
    # Redondeo.
    if modo in (PERIODICO, MINIMO_MAXIMO) and variante == "rss" or modo == MINIMO_MAXIMO:
        s_ref = s_bajo or 0.0
    elif modo == PERIODICO:
        s_ref = (s_alto or 0.0) - (n.stock_seguridad if n else 0.0)
    elif modo == MINIMO_FIJO:
        s_ref = (minimo_fijo or 0.0) - 1
    else:
        s_ref = 0.0
    u = umbral(
        critico=e.es_critico, clase_frecuencia=e.frecuencia.clase, lento=decision.paso == 7,
        umbral_b=cfg.redondeo_umbral_b,
    )  # fmt: skip
    motivo_redondeo = None
    if e.es_fraccionable and "MULTIPLO_POR_DEFECTO" in e.compra.banderas:
        q, aplicado = redondear_fraccionable(q_bruta), "arriba" if q_bruta > 0 else "sin_cambio"
    else:
        r = redondear(q_bruta, e.compra.moq, e.compra.multiplo, u, ip, s_ref)
        q, aplicado, motivo_redondeo = r.q, r.aplicado, r.motivo
    if stock_real is None:
        q, q_bruta, aplicado = 0.0, 0.0, "sin_cambio"
    # Motivo principal.
    if stock_real is None:
        principal = "FALTA_STOCK"
    elif decision.motivo and modo == decision.modo and origen == "arbol":
        principal = decision.motivo
    elif modo == NO_COMPRAR:
        principal = (
            MOTIVO_FUERA_DEL_PLAN if politica is not None and politica.motivo == MOTIVO_FUERA_DEL_PLAN else "NO_COMPRAR_POLITICA"
        )
    elif modo == CONTRA_PEDIDO:
        principal = "CONTRA_PEDIDO"
    elif modo == MINIMO_FIJO:
        principal = (
            "NUEVO_MINIMO_PROVISIONAL"
            if decision.paso == 2 and origen == "arbol"
            else ("MINIMO_FIJO_PIDE" if q_bruta > 0 else "MINIMO_FIJO_CUBIERTO")
        )
    else:
        principal = "FORMULA_PIDE" if q > 0 else "FORMULA_CUBIERTO"
    if motivo_redondeo and stock_real is not None:
        principal = motivo_redondeo
    # Paso 14: quiebre antes de la llegada.
    if 14 in pasos_mod and dd > 0:
        ss = n.stock_seguridad if n else 0.0
        if (f - e.comprometido - ss) / dd < espera + e.plazo:  # lo calzado lo cubre su propio tránsito
            banderas.append("QUIEBRE_ANTES_DE_ETA")
    exceso_lote = max(e.compra.moq, e.compra.multiplo) or 1.0
    nivel_obj = s_alto if s_alto is not None else 0.0
    exceso = max(0.0, ip - (nivel_obj + exceso_lote)) if stock_real is not None else 0.0
    riesgo = dd > 0 and modo not in (CONTRA_PEDIDO, NO_COMPRAR) and stock_real is not None and ip / dd < e.plazo
    estado_producto = (
        "nuevo" if decision.paso == 2 else "sin_movimiento" if decision.paso == 4 else
        ("estacional_en_ventana" if modo != NO_COMPRAR else "estacional_fuera_de_ventana") if decision.paso == 3 else
        "clasificado"
    )  # fmt: skip
    segmento = "CRITICO" if e.es_critico else f"F{e.frecuencia.clase[-1]}_V{(e.clase_valor or 'V-C')[-1]}"
    banderas_ordenadas = sorted(set(banderas), key=lambda b: ORDEN_BANDERAS.index(b) if b in ORDEN_BANDERAS else 999)
    fila: dict[str, Any] = {
        "producto_id": e.producto_id,
        "sucursal_id": e.sucursal_id,
        "codigo": e.codigo,
        "dd": dd,
        "dd_historica": e.dd,
        "sigma_mensual": sigma,
        "sigma_mensual_historica": e.sigma_mensual,
        "plazo_dias_habiles": e.plazo,
        "fuente_plazo": e.fuente_plazo,
        "n_recepciones_plazo": e.n_recepciones,
        "revision_dias_habiles": revision,
        "revision_por_defecto": e.revision_por_defecto,
        "espera_dias_habiles": espera,
        "intervalo_proteccion_dias_habiles": pi,
        "stock_fisico": stock_real,
        "stock": stock_real,
        "comprometido": comprometido,
        "comprometido_cargado": e.comprometido,
        "comprometido_calzado": e.comprometido_calzado,
        "politica_motivo": politica.motivo if politica is not None and origen != "arbol" else None,
        "politica_motivo_codigo": politica.motivo_codigo if politica is not None and origen != "arbol" else None,
        "politica_vigente_desde": politica.vigente_desde if politica is not None and origen != "arbol" else None,
        "transito": e.transito,
        "posicion": ip,
        "clase_frecuencia": e.frecuencia.clase,
        "m3": e.frecuencia.m3,
        "m6": e.frecuencia.m6,
        "m12": e.frecuencia.m12,
        "clase_valor": e.clase_valor,
        "patron_demanda": e.patron.patron,
        "adi": e.patron.adi,
        "cv2": e.patron.cv2,
        "segmento": segmento,
        "es_critico": e.es_critico,
        "semaforo": color,
        "semaforo_motivos": falta,
        "es_referencial": color == "rojo",
        "paso_arbol": decision.paso,
        "pasos_modificadores": sorted(set(pasos_mod)),
        "modo": modo,
        "variante": variante,
        "origen_politica": origen,
        "csl_objetivo": csl,
        "factor_seguridad": k,
        "distribucion": n.distribucion if n else None,
        "lambda_intervalo": n.lam if n else None,
        "csl_logrado": n.csl_logrado if n else None,
        "stock_seguridad": n.stock_seguridad if n and modo in (PERIODICO, MINIMO_MAXIMO) else 0.0,
        "punto_pedido": s_bajo,
        "nivel_objetivo": nivel_obj,
        "nivel_calculado": s_calculado,
        "lote_minimo": q_lote if variante == "rss" or modo == MINIMO_MAXIMO else None,
        "piso": piso,
        "minimo_fijo": minimo_fijo if modo == MINIMO_FIJO else None,
        "quiebres_esperados_anio": quiebres,
        "fill_rate_estimado": fill,
        "csl_economico": csl_economico(e.precio_venta, e.costo, dd, revision, e.h_anio, cfg.costo_mantener_anual),
        "cobertura_lote_dias_habiles": c_q,
        "costo_mantener_moq_clp": costo_moq,
        "q_bruta": q_bruta,
        "cantidad_bruta": q_bruta,
        "sugerido": q,
        "sugerido_unidades_compra": q / e.compra.factor if e.compra.factor else q,
        "factor_compra": e.compra.factor,
        "unidad_compra": e.compra.unidad_compra,
        "minimo": e.compra.moq,
        "multiplo": e.compra.multiplo,
        "umbral_redondeo": u,
        "redondeo_aplicado": aplicado,
        "motivo": principal,
        "motivos": [principal, *dict.fromkeys(motivos_ajuste)],
        "banderas": banderas_ordenadas,
        "estado_producto": estado_producto,
        "historia_meses": e.historia_meses,
        "duv": e.estados.duv,
        "dias_para_agotar": ip / dd if dd > 0 and stock_real is not None else None,
        "cobertura_dias_habiles": ip / dd if dd > 0 else None,
        "stock_muerto_clp": e.estados.stock_muerto_clp,
        "tramo_sin_movimiento": e.estados.tramo,
        "costo_unitario_clp": e.costo,
        "monto_sugerido_clp": q * (e.costo or 0.0),
        "riesgo_quiebre": riesgo,
        "exceso": exceso,
        "dd_temporada": None if decision.alta else decision.dd,
        "usa_temporada_alta": decision.alta,
        "decision": decision.extra,
        "cantidad_relleno": 0.0,
        "monto_minimo": None,
    }
    return aplicar_topes(fila, e, cfg)
