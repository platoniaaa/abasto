"""El cálculo completo de una corrida, de los datos cargados a las filas de resultado (03 §3.1, etapas 2 a 21).

Funciones puras (RNF-MOT-005): reciben la foto de entrada ya leída y devuelven las filas. El orden es el de 03 §3.1:
calendario → demanda (censura, ventas especiales, winsorización) → clasificación (frecuencia, valor en la red, patrón,
estacional) y estados → DD y σ_m → plazos, R y E → semáforo → árbol y política efectiva → niveles → cantidad y redondeo →
monto mínimo por proveedor × sucursal → motivos, banderas y explicación.

TODO(definitiva): la red del plan Pago por regla única (RF-MOT-111: compra por escalón y reparto igualando cobertura) corre
en la API sobre estas filas (`abasto_motor.red`); `cantidades.compra_por_escalon` ya calcula el escalón.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from abasto_motor.arbol import (
    ALCANCES_DE_PRODUCTO,
    CONTRA_PEDIDO,
    MOTIVO_FUERA_DEL_PLAN,
    NO_COMPRAR,
    Asignada,
    Configuracion,
    EntradaFila,
    Politica,
    calcular_fila,
    resolver_politica,
    segmento,
)
from abasto_motor.calendario import Calendario, meses_cerrados, oportunidades, plazo_habil_desde_corridos
from abasto_motor.cantidades import LineaProveedor, ciclo_minimo, datos_de_compra, relleno_monto_minimo
from abasto_motor.clasificacion import (
    PATRON_REGULAR,
    clases_de_valor,
    estacionalidad,
    estados,
    frecuencia,
    patron,
    serie_mensual,
    temporada_vigente,
)
from abasto_motor.demanda import (
    PARAMETROS_DEMANDA,
    HistoriaDia,
    ParametrosDemanda,
    depurar,
    media_y_sigma,
    primera_disponibilidad,
)
from abasto_motor.explicacion import PASOS_DETALLE, explicar
from abasto_motor.plazo import plazo_medido, plazo_vigente
from abasto_motor.temporada_alta import FECHAS_ESPECIALES_CHILE, FechaEspecial, a_dict, temporada_alta


@dataclass(frozen=True)
class Proveedor:
    id: str
    nombre: str
    plazo_declarado_dias_corridos: float | None = None
    dias_pedido: frozenset[int] | None = None
    """Días de la semana en que toma pedidos, con `date.weekday()`."""
    cada_dias_habiles: int | None = None
    ultima_oc_enviada: Mapping[str, date] = field(default_factory=dict)
    """Sucursal → envío de la última OC (ancla de `cada_dias_habiles`)."""
    monto_minimo_clp: float = 0.0
    costo_flete_clp: float | None = None
    es_importado: bool = False
    plazos_observados: Mapping[str, Sequence[float]] = field(default_factory=dict)
    """Sucursal → LT_oc de sus OC con recepciones, en días hábiles de esa sucursal."""
    edades_abiertas: Mapping[str, Sequence[int]] = field(default_factory=dict)
    envios_oc: Mapping[str, Sequence[date]] = field(default_factory=dict)
    """Sucursal → fechas de envío de sus OC de los últimos 6 meses: la frecuencia con que se le pide de verdad (confianza T3)."""
    plazos_fechados: Mapping[str, Sequence[tuple[date, float]]] = field(default_factory=dict)
    """Sucursal → (fecha de la última recepción, LT_oc) de cada OC medida: la prueba con el pasado (confianza T5) usa solo los
    plazos medidos hasta cada día, sin mirar el futuro."""


@dataclass(frozen=True)
class Item:
    producto_id: str
    sucursal_id: str
    codigo: str
    historia: HistoriaDia
    stock: float | None
    transito: float = 0.0
    comprometido: float = 0.0
    comprometido_informado: bool = False
    comprometido_calzado: float = 0.0
    """Compras calzadas enviadas y no entregadas (bloque 4): reservadas para un cliente, no se cuentan como disponibles."""
    proveedor_id: str | None = None
    factor: float | None = None
    multiplo: float | None = None
    moq: float | None = None
    unidad_compra: str | None = None
    costo: float | None = None
    costo_compra: float | None = None
    precio_venta: float | None = None
    es_critico: bool = False
    estado_ciclo_vida: str = "activo"
    es_kit_virtual: bool = False
    es_fraccionable: bool = False
    es_importado: bool = False
    es_estacional_declarado: bool = False
    meses_alta: tuple[int, ...] = ()
    """Meses fuertes que declaró la persona (1 a 12) en un producto de todo el año (`abasto_motor.temporada_alta`)."""
    fechas_alta: tuple[str, ...] = ()
    """Fechas especiales del calendario de la empresa que la persona marcó (por nombre): siguen al calendario si cambia."""
    factor_alta_declarado: float | None = None
    """Cuántas veces más vende en un mes fuerte; se usa solo sin 12 meses de historia para medirlo."""
    venta_mensual_esperada: float | None = None
    vida_util_dias_corridos: int | None = None
    piso: float | None = None
    politica: Politica | None = None
    """Ya resuelta; si es `None`, se resuelve con `asignadas` y el segmento del ítem (RF-MOT-075)."""
    asignadas: tuple[Asignada, ...] = ()
    banderas_entrada: tuple[str, ...] = ()
    """Banderas que el ítem trae de antes del cálculo (REEMPLAZO_CICLO de `equivalencias.aplicar`)."""


@dataclass(frozen=True)
class Entrada:
    fecha_datos: date
    items: Sequence[Item]
    proveedores: Mapping[str, Proveedor]
    calendarios: Mapping[str, Calendario]
    inicio_historia: date | None
    configuracion: Configuracion = field(default_factory=Configuracion)
    demanda: ParametrosDemanda = PARAMETROS_DEMANDA
    nombres_sucursal: Mapping[str, str] = field(default_factory=dict)
    fechas_especiales: Sequence[FechaEspecial] = FECHAS_ESPECIALES_CHILE
    """El calendario de fechas especiales de la empresa (el de Chile si no lo editó)."""


def _no_reponer_en_la_empresa(item: Item) -> bool:
    """La persona marcó el producto «No reponer» para toda la empresa (bloque 4): no cuenta para la clase de valor.

    Una regla más específica de esta sucursal (`producto_sucursal`) que fija otro modo lo vuelve a comprar aquí: ahí sigue
    pesando en la red, para no perder su clase de valor justo donde sí se compra.
    """
    if any(a.alcance == ALCANCES_DE_PRODUCTO[1] and a.modo is not None and a.modo != NO_COMPRAR for a in item.asignadas):
        return False
    return any(
        a.alcance == ALCANCES_DE_PRODUCTO[0] and a.modo == NO_COMPRAR and a.motivo != MOTIVO_FUERA_DEL_PLAN
        for a in item.asignadas
    )


def _ultima_venta(historia: HistoriaDia) -> date | None:
    return max((d for d, q in historia.ventas_base.items() if q > 0), default=None)


@dataclass(frozen=True)
class Preparada:
    """Un ítem listo para el árbol: su `EntradaFila` y los campos que la fila suma después (proveedor, serie, censura...)."""

    item: Item
    entrada_fila: EntradaFila
    extra: dict[str, Any]


def preparar(
    entrada: Entrada,
    incluir: Callable[[Item], bool] | None = None,
    clases_valor: Mapping[str, str] | None = None,
) -> list[Preparada]:
    """Etapas 2 a 15 hasta la `EntradaFila` de cada ítem, en el orden de los ítems.

    La clase de valor se mide siempre con todos los ítems (es de la red, RF-MOT-041); `incluir` solo elige de qué ítems se
    arma la `EntradaFila` (la vista previa de modelos de confianza T4 no arma las de toda la empresa). Con `clases_valor` ya
    medidas (la prueba con el pasado de confianza T5 las fija al inicio), no se depura la demanda de los ítems no incluidos.
    """
    d = entrada.fecha_datos
    cfg = entrada.configuracion
    previos: list[dict[str, Any]] = []
    for item in entrada.items:
        if clases_valor is not None and incluir is not None and not incluir(item):
            continue
        cal = entrada.calendarios.get(item.sucursal_id, Calendario())
        primera = primera_disponibilidad(item.historia)
        demanda = depurar(cal, item.historia, d, primera, entrada.demanda)
        serie = serie_mensual(demanda)
        est = estacionalidad(serie, d, item.es_estacional_declarado)
        if est.es_estacional:
            demanda = depurar(cal, item.historia, d, primera, entrada.demanda, es_estacional=True)
            serie = serie_mensual(demanda)
        ventana12 = set(meses_cerrados(d, 12))
        meses12 = [m for m in demanda.meses if (m.anio, m.mes) in ventana12]
        previos.append(
            {"item": item, "cal": cal, "primera": primera, "demanda": demanda, "est": est, "meses12": meses12, "serie": serie}
        )
    # Clase de valor en la red (RF-MOT-041): w = v × Σ 12 meses de D en todas las sucursales.
    pesos: dict[str, float] = {}
    codigos: dict[str, str] = {}
    for p in previos:
        item = p["item"]
        if item.estado_ciclo_vida != "activo" or item.es_kit_virtual or _no_reponer_en_la_empresa(item):
            continue
        codigos[item.producto_id] = item.codigo
        pesos[item.producto_id] = pesos.get(item.producto_id, 0.0) + (item.costo or 0.0) * sum(m.d for m in p["meses12"])
    valor = dict(clases_valor) if clases_valor is not None else clases_de_valor(pesos, codigos)
    preparadas: list[Preparada] = []
    for p in previos:
        item, cal, demanda = p["item"], p["cal"], p["demanda"]
        if incluir is not None and not incluir(item):
            continue
        h_anio = cal.h_anio(d)
        h_medio = h_anio / 12
        frec = frecuencia(p["meses12"])
        ms = media_y_sigma(demanda, frec.clase, h_medio, entrada.demanda)
        prov = entrada.proveedores.get(item.proveedor_id) if item.proveedor_id else None
        suc_med = prov_med = None
        declarado = None
        if prov is not None:
            suc_med = plazo_medido(
                prov.plazos_observados.get(item.sucursal_id, ()), prov.edades_abiertas.get(item.sucursal_id, ())
            )
            todas = [x for obs in prov.plazos_observados.values() for x in obs]
            prov_med = plazo_medido(todas)
            if prov.plazo_declarado_dias_corridos:
                declarado = plazo_habil_desde_corridos(cal, d, int(prov.plazo_declarado_dias_corridos))
        plazo = plazo_vigente(suc_med, prov_med, declarado)
        rev = oportunidades(
            cal, d,
            dias_semana=prov.dias_pedido if prov else None,
            cada_dias_habiles=prov.cada_dias_habiles if prov else None,
            ancla=prov.ultima_oc_enviada.get(item.sucursal_id) if prov else None,
        )  # fmt: skip
        pi = rev.espera + rev.revision + plazo.dias_habiles
        temporada = None
        if p["est"].es_estacional and p["est"].temporada:
            temporada = temporada_vigente(cal, p["est"].temporada, p["serie"], d, int(pi), int(plazo.dias_habiles))
        e = estados(
            fecha_datos=d,
            primera_disp=p["primera"],
            inicio_historia=entrada.inicio_historia,
            ultima_venta=_ultima_venta(item.historia),
            stock=item.stock,
            costo=item.costo,
            dias_censurados=demanda.dias_censurados,
            estacional_fuera_de_temporada=temporada is not None and not temporada.en_ventana,
        )
        alta = None
        if not p["est"].es_estacional:
            alta = temporada_alta(
                cal, demanda, d, historia_meses=e.historia_meses, clase_frecuencia=frec.clase, h_medio=h_medio, pi=int(pi),
                declarados=item.meses_alta, fechas_declaradas=item.fechas_alta,
                factor_declarado=item.factor_alta_declarado, fechas=entrada.fechas_especiales,
                p_demanda=entrada.demanda,
            )  # fmt: skip
        banderas = list(item.banderas_entrada)
        if alta is not None:
            # TEMPORADA_ALTA_DECLARADA la pone el árbol, solo si de verdad usa el factor declarado (Pasos 7 y 8).
            banderas.extend(b for b in alta.banderas if b != "TEMPORADA_ALTA_DECLARADA")
        if demanda.reconstruccion.censura_alta:
            banderas.append("CENSURA_ALTA")
        if demanda.winsor.sin_base and demanda.meses:
            banderas.append("WINSOR_SIN_BASE")
        if p["est"].candidato and not item.es_estacional_declarado:
            banderas.append("ESTACIONAL_CANDIDATO")
        if p["est"].no_validado:
            banderas.append("ESTACIONAL_NO_VALIDADO")
        if cal.calendario_incompleto(d - timedelta(days=366), d + timedelta(days=int(pi * 2))):
            banderas.append("CALENDARIO_INCOMPLETO")
        desde12 = d - timedelta(days=365)
        lineas = [q for f, q in item.historia.ventas_base.items() if q > 0 and f > desde12]
        compra = datos_de_compra(item.factor, item.multiplo, item.moq, item.unidad_compra)
        desde_historia = max(entrada.inicio_historia, p["primera"]) if entrada.inicio_historia and p["primera"] else None
        politica = item.politica or (
            resolver_politica(item.asignadas, segmento(frec.clase, valor.get(item.producto_id), item.es_critico))
            if item.asignadas
            else None
        )
        minimo_producto = (
            politica is not None and politica.minimo_fijo is not None
            and politica.origen_modo in ("producto", "producto_sucursal")
        )  # fmt: skip
        fila_entrada = EntradaFila(
            producto_id=item.producto_id,
            sucursal_id=item.sucursal_id,
            codigo=item.codigo,
            stock=item.stock,
            transito=item.transito,
            plazo=plazo.dias_habiles,
            fuente_plazo=plazo.fuente,
            n_recepciones=plazo.n_recepciones,
            espera=rev.espera,
            revision=rev.revision,
            revision_por_defecto=rev.por_defecto,
            compra=compra,
            frecuencia=frec,
            clase_valor=valor.get(item.producto_id),
            patron=patron(p["meses12"]),
            estados=e,
            dd=ms.dd,
            sigma_mensual=ms.sigma_mensual,
            muestra_insuficiente=ms.muestra_insuficiente,
            h_medio=h_medio,
            h_anio=h_anio,
            comprometido=item.comprometido,
            comprometido_informado=item.comprometido_informado,
            comprometido_calzado=item.comprometido_calzado,
            tiene_proveedor=prov is not None,
            costo=item.costo,
            precio_venta=item.precio_venta,
            es_critico=item.es_critico,
            estado_ciclo_vida=item.estado_ciclo_vida,
            es_kit_virtual=item.es_kit_virtual,
            es_fraccionable=item.es_fraccionable,
            es_importado=item.es_importado or (prov.es_importado if prov else False),
            ciclo_embarque=prov.cada_dias_habiles if prov else None,
            venta_mensual_esperada=item.venta_mensual_esperada,
            demanda_mensual_propia=[m.d for m in demanda.meses],
            cantidades_lineas=lineas,
            meses_con_venta_d=[m.d for m in p["meses12"] if m.d > 0],
            es_estacional=p["est"].es_estacional,
            temporada=temporada,
            temporada_alta=alta,
            historia_meses=e.historia_meses,
            fraccion_quiebre=demanda.reconstruccion.fraccion_quiebre,
            politica=politica,
            piso=item.piso,
            banderas_entrada=tuple(banderas),
            historia_dias=(d - desde_historia).days if desde_historia else 0,
            mes_mayor_unidades=max((m.d for m in p["meses12"]), default=0.0),
            dias_habiles_tope_cobertura=float(cal.dh(d, d + timedelta(days=cfg.tope_cobertura_dias_corridos))),
            fijado_por_persona=bool(item.piso) or bool(politica and politica.piso) or minimo_producto,
        )
        extra: dict[str, Any] = {
            "proveedor_id": item.proveedor_id,
            "proveedor": prov.nombre if prov else None,
            "proximo_dia_pedido": rev.o1,
            "siguiente_dia_pedido": rev.o2,
            "h_medio": h_medio,
            "h_anio": h_anio,
            "serie": [(m.etiqueta, m.x, m.x_w, m.censurado) for m in demanda.meses[-12:]],
            "dias_censurados_ventana": demanda.reconstruccion.n_censurados,
            "ventana_censura": demanda.reconstruccion.ventana,
            "tasa_censura": demanda.reconstruccion.tasa,
            "unidades_reconstruidas": demanda.reconstruccion.unidades,
            "unidades_especiales": sum(m.especiales for m in demanda.meses[-12:]),
            "recortados": list(demanda.winsor.recortados),
            "tope_winsor": demanda.winsor.tope,
            "meses_media": ms.meses_media,
            "meses_sigma": ms.meses_sigma,
            "ic_estacional": p["est"].ic,
            "temporada": p["est"].temporada,
            "temporada_alta": a_dict(alta, item.codigo),
            "costo_compra": item.costo_compra,
            "vida_util_dias_corridos": item.vida_util_dias_corridos,
            "nombre_sucursal": entrada.nombres_sucursal.get(item.sucursal_id),
        }
        preparadas.append(Preparada(item, fila_entrada, extra))
    return preparadas


def calcular(entrada: Entrada) -> list[dict[str, Any]]:
    """Una fila por ítem, en el orden de los ítems."""
    filas: list[dict[str, Any]] = []
    for p in preparar(entrada):
        fila = calcular_fila(p.entrada_fila, entrada.configuracion)
        fila.update(p.extra)
        filas.append(fila)
    aplicar_monto_minimo(filas, entrada)
    for fila in filas:
        fila["explicacion_pasos"] = explicar(fila)
        # Los pasos de detalle (fórmula y datos usados, confianza T4) van a la pantalla, no al texto corrido de la explicación.
        fila["explicacion"] = [paso["texto"] for paso in fila["explicacion_pasos"] if paso["codigo_paso"] not in PASOS_DETALLE]
    return filas


def aplicar_monto_minimo(filas: list[dict[str, Any]], entrada: Entrada) -> None:
    """Paso 13 por proveedor × sucursal (RF-MOT-105 y RF-MOT-106). La cantidad de relleno no se suma a `sugerido`."""
    grupos: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for f in filas:
        if f.get("proveedor_id"):
            grupos.setdefault((f["proveedor_id"], f["sucursal_id"]), []).append(f)
    cfg = entrada.configuracion
    for (prov_id, suc_id), grupo in sorted(grupos.items()):
        prov = entrada.proveedores[prov_id]
        if prov.monto_minimo_clp <= 0:
            continue
        cal = entrada.calendarios.get(suc_id, Calendario())
        lineas = []
        for f in grupo:
            costo = f["costo_compra"] if f.get("costo_compra") else (f["costo_unitario_clp"] or 0.0)
            n_vida = None
            if f.get("vida_util_dias_corridos"):
                dias = int(0.5 * f["vida_util_dias_corridos"])
                n_vida = cal.dh(entrada.fecha_datos, entrada.fecha_datos + timedelta(days=dias))
            candidato = (
                f["clase_frecuencia"] in ("F-A", "F-B") and f["patron_demanda"] == PATRON_REGULAR
                and f["paso_arbol"] in (7, 8) and f["modo"] != CONTRA_PEDIDO and "MOQ_EXCESIVO" not in f["banderas"]
                and f["stock"] is not None and not f.get("es_referencial")
                and f["motivo"] != MOTIVO_FUERA_DEL_PLAN and f["modo"] != NO_COMPRAR
            )  # fmt: skip
            lineas.append(
                LineaProveedor(
                    clave=f["producto_id"],
                    codigo=f["codigo"],
                    q=f["sugerido"],
                    costo=costo,
                    ip=f["posicion"],
                    s=f["nivel_objetivo"],
                    dd=f["dd"],
                    plazo=f["plazo_dias_habiles"],
                    revision=f["revision_dias_habiles"],
                    espera=f["espera_dias_habiles"],
                    multiplo=f["multiplo"],
                    moq=f["minimo"],
                    es_candidato=candidato,
                    n_vida=n_vida,
                    tope=f.get("tope_unidades"),
                )  # fmt: skip
            )
        r = relleno_monto_minimo(
            lineas, prov.monto_minimo_clp, prov.costo_flete_clp, h=cfg.costo_mantener_anual, h_anio=grupo[0]["h_anio"]
        )
        c_anual = sum(x.dd * grupo[0]["h_anio"] * x.costo for x in lineas)
        r_min = ciclo_minimo(c_anual, prov.monto_minimo_clp, grupo[0]["h_anio"])
        resumen = {
            "resultado": r.resultado,
            "valor": r.valor,
            "minimo": r.minimo,
            "faltante": r.faltante,
            "costo_relleno": r.costo_relleno,
            "flete": r.flete,
            "conviene_flete": r.conviene_flete,
            "rellenos": [(next(f["codigo"] for f in grupo if f["producto_id"] == k), q) for k, q in r.rellenos],
            "ciclo_minimo": r_min,
        }
        for f, linea in zip(grupo, lineas, strict=True):
            f["monto_minimo"] = resumen
            f["pasos_modificadores"] = sorted({*f["pasos_modificadores"], 13})
            if linea.relleno:
                f["cantidad_relleno"] = linea.relleno
                f["motivos"] = [*f["motivos"], "RELLENO_MONTO_MINIMO"]
            if f["sugerido"] > 0 and r.resultado in ("ESPERAR_MONTO_MINIMO", "MONTO_MINIMO_NO_ALCANZADO"):
                if r.resultado == "ESPERAR_MONTO_MINIMO":
                    f["q_antes_monto_minimo"] = f["sugerido"]
                    f["sugerido"] = 0.0
                    f["sugerido_unidades_compra"] = 0.0
                    f["monto_sugerido_clp"] = 0.0
                f["motivo"] = r.resultado
                f["motivos"] = [r.resultado, *f["motivos"][1:]]
