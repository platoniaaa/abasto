"""Explicación paso a paso (03 RF-MOT-133, C3) con las plantillas de 03.

Se arma solo con los campos ya calculados de la fila (RNF-MOT-004): ningún número se recalcula aquí, salvo sumas y
restas de campos que la misma frase muestra. Cada paso es `{codigo_paso, titulo, texto, valores}`; `valores` guarda los
campos citados para que una prueba compare el texto con la fila. Números en es-CL (miles con punto, decimales con coma).
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Final

from abasto_motor.clasificacion import NOMBRE_MES, TEXTO_PATRON
from abasto_motor.temporada_alta import nombre_meses

FUENTE_EN_PALABRAS: Final = {
    "medido_sucursal": "mediana de tus últimas {n} recepciones en esta sucursal",
    "medido_proveedor": "mediana de {n} recepciones en todas tus sucursales",
    "declarado": "el plazo que declaraste",
    "defecto": "valor por defecto: todavía no tenemos recepciones; confírmalo",
}
TEXTO_BANDERA: Final = {
    "REFERENCIAL": "Número referencial: confírmalo antes de pedir.",
    "STOCK_NEGATIVO": "Tu sistema muestra stock negativo: lo tomo como 0.",
    "COMPROMETIDO_SIN_DATO": "No sé cuánto tienes vendido por entregar: uso 0.",
    "CALENDARIO_INCOMPLETO": "Faltan los feriados de algún año del cálculo.",
    "MINIMO_POR_DEFECTO": "No sé el mínimo de compra: uso el múltiplo.",
    "MULTIPLO_POR_DEFECTO": "No sé la caja: uso la unidad de compra.",
    "FACTOR_POR_DEFECTO": "No sé cuántas unidades trae la unidad de compra: uso 1.",
    "MULTIPLO_AJUSTADO": "La caja no calza con la unidad de compra: la ajusté.",
    "SIN_PROVEEDOR": "Este producto no tiene proveedor asignado.",
    "COSTO_SIN_DATO": "No tengo el costo de este producto.",
    "MARGEN_SIN_DATO": "No tengo el precio de venta: supuse que conviene tener 1.",
    "HISTORIA_CORTA": "Solo hay {historia_meses} meses de ventas: sin un año completo no veo la temporada.",
    "SIN_DATOS": "Me faltan datos de este producto; respeto el mínimo que fijaste.",
    "TOPE_MES_MAYOR": "Recorté la cantidad: nunca sugiero más de {n} veces tu mejor mes ({mes_mayor} u.).",
    "TOPE_COBERTURA": "Recorté la cantidad para no pasar de tu tope de días de stock cuando llegue el pedido.",
    "TOPE_SUPERADO_POR_TI": "Pediste más que el tope prudente. Es tu decisión.",
    "MUESTRA_INSUFICIENTE": "Muy pocos meses para medir la variación.",
    "CENSURA_ALTA": "Hubo demasiados días sin stock para saber cuánto se habría vendido.",
    "WINSOR_SIN_BASE": "Pocos meses con venta: no recorté meses atípicos.",
    "PLAZO_DECLARADO": "Uso el plazo que declaraste.",
    "PLAZO_POR_DEFECTO": "Uso un plazo por defecto de {plazo} días hábiles.",
    "CICLO_EMBARQUE_SIN_DATO": "Dime cada cuánto embarcas o cada cuánto le pides a {proveedor}.",
    "MOQ_EXCESIVO": "El mínimo del proveedor cubre {cobertura_lote} días hábiles de venta.",
    "COBERTURA_EXCESIVA": "Este mínimo cubre más de 90 días hábiles de venta.",
    "QUIEBRE_ANTES_DE_ETA": "Te quedarías sin stock antes de que llegue el embarque.",
    "ESTACIONAL_CANDIDATO": "Parece un producto de temporada: confírmalo.",
    "ESTACIONAL_NO_VALIDADO": "Lo marcaste de temporada, pero las ventas no lo muestran.",
    "CLASE_EN_OBSERVACION": "Todavía no hay meses confiables para clasificarlo: lo trato como de venta poco frecuente.",
    "NUEVO_SIN_REFERENCIA": "Dime cuánto esperas vender de este producto.",
    "FRACCIONABLE_NORMAL": "Se vende por medida: uso la fórmula normal.",
    "REEMPLAZO_CICLO": "Los reemplazos de este código forman un ciclo.",
    "TEMPORADA_ALTA_CANDIDATA": "Parece que vende más en {alta_candidatos}: confírmalo para comprar antes.",
    "TEMPORADA_ALTA_NO_VALIDADA": "Marcaste {alta_no_validados} como mes fuerte, pero tus ventas del año pasado no lo "
    "muestran: no lo uso.",
    "TEMPORADA_ALTA_SIN_FACTOR": "Marcaste {alta_sin_factor} como mes fuerte: dime cuántas veces más vendes para usarlo.",
    "TEMPORADA_ALTA_DECLARADA": "Sin un año de ventas para medirlo, uso lo que declaraste para los meses fuertes.",
}


def n(valor: float | None, decimales: int = 2) -> str:
    """Un número en es-CL, sin ceros de más."""
    if valor is None:
        return "—"
    texto = f"{valor:,.{decimales}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return texto.rstrip("0").rstrip(",") if "," in texto else texto


def pesos(valor: float | None) -> str:
    return "$" + n(round(valor or 0.0), 0)


def pct(valor: float | None, decimales: int = 1) -> str:
    return n((valor or 0.0) * 100, decimales) + "%"


def fecha(d: date | None) -> str:
    return "—" if d is None else d.strftime("%d-%m-%Y")


def _paso(codigo: str, titulo: str, texto: str, **valores: Any) -> dict[str, Any]:
    return {"codigo_paso": codigo, "titulo": titulo, "texto": texto, "valores": valores}


MOTIVO_NO_REPONER: Final = {
    "descontinuado_proveedor": "descontinuado por el proveedor",
    "sale_de_linea": "sale de la línea",
}
"""Los motivos de «No reponer» (bloque 4) en palabras; con `otro`, el texto que escribió la persona."""


def texto_no_reponer(motivo_codigo: str, motivo: str | None, desde: date | None) -> str:
    """«No reponer desde el {fecha}: {motivo}. Por eso no lo pido. Tu historia de ventas se mantiene.»"""
    razon = MOTIVO_NO_REPONER.get(motivo_codigo) or (motivo or "lo decidiste tú").strip().rstrip(".")
    cuando = f" desde el {fecha(desde)}" if desde is not None else ""
    return f"No reponer{cuando}: {razon}. Por eso no lo pido. Tu historia de ventas se mantiene."


def _politica(f: Mapping[str, Any]) -> str:
    paso = f["paso_arbol"]
    d = f.get("decision") or {}
    if f["modo"] == "no_comprar" and f.get("politica_motivo_codigo") and f["origen_politica"] != "arbol":
        return texto_no_reponer(f["politica_motivo_codigo"], f.get("politica_motivo"), f.get("politica_vigente_desde"))
    if f["motivo"] == "NO_COMPRAR_CICLO_VIDA":
        return (
            "Lo marcaste como descontinuado, en liquidación o reemplazado, así que no te lo vuelvo a sugerir. "
            f"Te quedan {n(f['posicion'])} unidades"
            + (f"; al ritmo actual se venden en {n(f['dias_para_agotar'], 0)} días hábiles." if f["dias_para_agotar"] else ".")
        )
    if f["motivo"] == "NO_COMPRAR_KIT":
        return "Es un kit que se arma al vender: compra sus componentes, no el kit."
    if paso == 2:
        fuente = "lo que llevas vendido" if "NUEVO_SIN_REFERENCIA" in f.get("banderas", ()) else "lo que esperas vender"
        return (
            f"Este producto es nuevo y todavía no tiene historia propia. Mientras tanto mantengo {n(f['minimo_fijo'])} "
            f"unidades, según {fuente} ({n(d.get('v_esp'))} al mes)."
        )
    if f["motivo"] == "ESTACIONAL_FUERA_DE_TEMPORADA":
        return "Ahora está fuera de temporada: no te sugiero comprar."
    if paso == 3 and f.get("temporada"):
        meses = f["temporada"]
        return (
            f"{f['codigo']} se vende casi todo entre {NOMBRE_MES[meses[0] - 1]} y {NOMBRE_MES[meses[-1] - 1]} "
            f"({pct(f['ic_estacional'][0] if f['ic_estacional'] else 0, 0)} del año). Para esta temporada calculo con "
            f"{n(f['dd_temporada'], 3)} por día hábil."
        )
    if f["motivo"] == "NO_COMPRAR_SIN_MOVIMIENTO":
        return (
            f"Tienes {n(f['stock'])} unidades de {f['codigo']} ({pesos(f['stock_muerto_clp'])}) que no se venden hace "
            f"{f['duv']} días. No te sugiero comprar más."
        )
    if paso == 5 and d:
        decision = "tener siempre 1 unidad" if f["modo"] == "minimo_fijo" else "comprarlo solo por encargo"
        return (
            f"Lo vendiste en {f['m12']} de los últimos 12 meses. Tener 1 en bodega te cuesta unos {pesos(d['costo_tener'])} "
            f"al año; no tenerlo te hace perder unos {pesos(d['perdida'])}. Por eso te conviene {decision}."
        )
    if paso == 5:
        return f"Lo vendiste en {f['m12']} de los últimos 12 meses: no se repone con fórmula."
    if paso == 6:
        propuesta = (
            f"mantener {n(f['minimo_fijo'])} unidades, lo de una venta típica"
            if f["modo"] == "minimo_fijo"
            else "comprarlo cuando el cliente lo pida, avisándote con tiempo"
        )
        return (
            f"Este producto se vende pocas veces y en cantidades muy distintas: a veces {n(d.get('min_linea'))}, a veces "
            f"{n(d.get('max_linea'))}. Aquí un promedio engaña. Te propongo {propuesta}."
        )
    if f["distribucion"] == "poisson":
        return (
            f"Entre que pides y llega el pedido siguiente pasan {n(f['intervalo_proteccion_dias_habiles'])} días hábiles, y en "
            f"ese tiempo vendes en promedio {n(f['lambda_intervalo'])} unidades: calculo en unidades enteras."
        )
    if f["modo"] in ("periodico", "minimo_maximo"):
        return (
            f"Vendes unas {n(f['dd'], 3)} unidades por día hábil. {f.get('proveedor') or 'Tu proveedor'} demora "
            f"{n(f['plazo_dias_habiles'])} días hábiles, así que cada pedido tiene que durarte "
            f"{n(f['intervalo_proteccion_dias_habiles'])} días: {n(f['lambda_intervalo'])} unidades, más "
            f"{n(f['stock_seguridad'])} de colchón por si vendes más de lo normal."
        )
    if f["modo"] == "contra_pedido":
        return "Este producto se compra solo cuando un cliente lo pide."
    if f["modo"] == "minimo_fijo":
        return f"Mantengo un mínimo fijo de {n(f['minimo_fijo'])} unidades."
    return "No te sugiero comprarlo."


def _origen(f: Mapping[str, Any]) -> str:
    origen = f["origen_politica"]
    modo = {
        "periodico": "reposición periódica", "minimo_maximo": "mínimo y máximo", "contra_pedido": "contra pedido",
        "minimo_fijo": "mínimo fijo", "no_comprar": "no comprar",
    }[f["modo"]]  # fmt: skip
    de_donde = {
        "arbol": f"la recomendación de Abasto (Paso {f['paso_arbol']})",
        "proveedor": "tu regla para el proveedor",
        "proveedor_sucursal": "tu regla para el proveedor en esta sucursal",
        "producto": "tu regla para este producto",
        "producto_sucursal": "tu regla para este producto en esta sucursal",
        "segmento": "tu regla para el segmento",
        "empresa": "tu regla para la empresa",
    }.get(origen, origen)
    return f"La política de {f['codigo']} es {modo} y viene de {de_donde}."


def _paso_topes(f: Mapping[str, Any]) -> dict[str, Any]:
    """Paso TOPES (T1): por qué se recortó la cantidad, con los números de la fila."""
    antes, despues = f["sugerido_antes_de_tope"], f["sugerido"]
    if f["tope_aplicado"] == "mes_mayor":
        texto = (
            f"Tu mejor mes de los últimos 12 fue de {n(f['mes_mayor_unidades'])} u. y nunca sugiero más de "
            f"{n(f['tope_multiplo_mes_mayor'])} veces eso ({n(f['tope_unidades'])} u.)."
        )
    else:
        texto = (
            f"Con {n(antes)} u. te quedarían más de {n(f['tope_cobertura_dias_habiles'], 0)} días hábiles de stock cuando "
            f"llegue el pedido; el tope es {n(f['tope_unidades'])} u."
        )
    if despues > 0:
        texto += f" Recorté de {n(antes)} a {n(despues)} unidades."
    else:
        texto += (
            f" El mínimo del proveedor ({n(f['cantidad_minima_posible'])} u.) pasa ese tope: no lo sugiero; si igual lo "
            "necesitas, ajústalo tú."
        )
    return _paso(
        "TOPES",
        "Topes",
        texto,
        sugerido_antes_de_tope=antes,
        mes_mayor_unidades=f["mes_mayor_unidades"],
        tope_multiplo_mes_mayor=f["tope_multiplo_mes_mayor"],
        cobertura_tras_llegada=f["cobertura_tras_llegada"],
    )


# ---------- "¿Por qué esta cantidad?" (confianza T4) ----------

FORMULA_POR_MODO: Final[dict[str, str]] = {
    "periodico": "Q = S − IP;  S = d·(E + R + L) + SS;  SS = z·σ·√((E + R + L) / H̄)",
    "minimo_maximo": "si IP ≤ s: Q = S − IP;  s = d·(L + 1) + SS;  S = s + lote",
    "minimo_fijo": "si IP < mínimo: Q = mínimo − IP",
    "contra_pedido": "Q = pedidos de clientes − IP",
    "no_comprar": "Q = 0",
}
"""La fórmula de cada modo en símbolos: la fuente única que cita el docstring de `arbol.py`. d: venta por día hábil; E, R y L:
espera hasta el pedido, días entre pedidos y plazo (días hábiles); σ: variación de la venta mensual; H̄: días hábiles del mes;
z: factor de seguridad del nivel de servicio; IP: posición (en bodega + en camino − vendido por entregar)."""
FORMULA_VARIANTE: Final[dict[str, str]] = {
    "periodico_rss": "si IP ≤ s: Q = S − IP;  s = d·(E + R + L) + SS;  S = s + lote",
    "periodico_poisson": "Q = S − IP;  S = Poisson⁻¹(CSL; λ);  λ = d·(E + R + L)",
    "periodico_rss_poisson": "si IP ≤ s: Q = S − IP;  s = Poisson⁻¹(CSL; λ);  λ = d·(E + R + L);  S = s + lote",
    "minimo_maximo_poisson": "si IP ≤ s: Q = S − IP;  s = Poisson⁻¹(CSL; λ);  λ = d·(L + 1);  S = s + lote",
}
"""Variantes: lote mínimo o plazo largo (`rss`) y venta lenta en unidades enteras (Poisson, según `distribucion`)."""
FORMULA_POSICION: Final = "IP = en bodega + en camino − vendido por entregar"
FORMULA_REDONDEO: Final = "Q se lleva a la caja y al mínimo del proveedor, y nunca pasa los topes de seguridad."
PASOS_DETALLE: Final = frozenset({"FORMULA", "DATOS_USADOS"})
"""Pasos que van solo a la pantalla de detalle, no al texto corrido de `explicacion`."""


def _clave_formula(f: Mapping[str, Any]) -> str:
    modo = str(f["modo"])
    poisson = f.get("distribucion") == "poisson"
    if modo == "periodico":
        return "periodico" + ("_rss" if f.get("variante") == "rss" else "") + ("_poisson" if poisson else "")
    if modo == "minimo_maximo" and poisson:
        return "minimo_maximo_poisson"
    return modo


def _simbolica(f: Mapping[str, Any]) -> str:
    clave = _clave_formula(f)
    return FORMULA_VARIANTE.get(clave) or FORMULA_POR_MODO[clave]


def _nivel_con_numeros(f: Mapping[str, Any], simbolo: str) -> str:
    """S (o s) con los números de la fila: λ = d·PI y el colchón, o Poisson⁻¹."""
    pi = f["intervalo_proteccion_dias_habiles"]
    calculado = f["nivel_calculado"] if simbolo == "S" else f["punto_pedido"]
    if f.get("distribucion") == "poisson":
        return (
            f"{simbolo} = Poisson⁻¹({pct(f['csl_objetivo'])}; λ = {n(f['dd'], 3)}·{n(pi)} = {n(f['lambda_intervalo'])}) "
            f"= {n(calculado)}"
        )
    texto = f"{simbolo} = {n(f['dd'], 3)}·{n(pi)} + {n(f['stock_seguridad'])} = {n(calculado)}"
    if f.get("h_medio") and f.get("factor_seguridad") is not None:
        texto += (
            f";  SS = {n(f['factor_seguridad'], 3)}·{n(f['sigma_mensual'])}·√({n(pi)} / {n(f['h_medio'])}) "
            f"= {n(f['stock_seguridad'])}"
        )
    return texto


def _flecha(f: Mapping[str, Any]) -> str:
    """Del Q bruto a lo sugerido: la caja y el mínimo del proveedor, y el tope si recortó."""
    q, sug = f["q_bruta"], f["sugerido"]
    if f.get("tope_aplicado"):
        return f" → {n(f['sugerido_antes_de_tope'])} u. con la caja; con el tope de {n(f['tope_unidades'])} u.: {n(sug)} u."
    if q > 0 and sug != q:
        return f" → {n(sug)} u. (caja de {n(f['multiplo'])}, mínimo {n(f['minimo'])})"
    return f" → {n(sug)} u."


def _con_numeros(f: Mapping[str, Any]) -> str:
    """La fórmula con los valores de la fila (RNF-MOT-004: nada se recalcula; solo se muestran los campos)."""
    modo, ip, s_obj, q = f["modo"], f["posicion"], f["nivel_objetivo"], f["q_bruta"]
    stock = f["stock"]
    posicion = (
        f"IP = {n(max(stock, 0.0))} + {n(f['transito'])} − {n(f['comprometido'])} = {n(ip)}"
        if stock is not None
        else f"IP = sin stock cargado = {n(ip)}"
    )
    flecha = _flecha(f)
    if modo in ("periodico", "minimo_maximo"):
        if f.get("punto_pedido") is not None:
            s_bajo = f["punto_pedido"]
            partes = [_nivel_con_numeros(f, "s"), f"S = {n(s_bajo)} + {n(f['lote_minimo'])} = {n(s_obj)}"]
            if ip <= s_bajo + 1e-9:
                cuenta = f"IP = {n(ip)} ≤ s = {n(s_bajo)}: Q = {n(s_obj)} − {n(ip)} = {n(q)}{flecha}"
            else:
                cuenta = f"IP = {n(ip)} > s = {n(s_bajo)}: no pides (S = {n(s_obj)}){flecha}"
        else:
            partes = [_nivel_con_numeros(f, "S")]
            if f.get("piso") is not None and f["nivel_calculado"] is not None and s_obj > f["nivel_calculado"] + 1e-9:
                partes.append(f"con tu piso de {n(f['piso'])}, S = {n(s_obj)}")
            if q > 0:
                cuenta = f"Q = {n(s_obj)} − {n(ip)} = {n(q)}{flecha}"
            else:
                cuenta = f"Q = {n(s_obj)} − {n(ip)} ≤ 0: no pides{flecha}"
        return ";  ".join([cuenta, *partes, posicion])
    if modo == "minimo_fijo":
        minimo = f["minimo_fijo"] if f.get("minimo_fijo") is not None else s_obj
        if q > 0:
            cuenta = f"IP = {n(ip)} < mínimo = {n(minimo)}: Q = {n(minimo)} − {n(ip)} = {n(q)}{flecha}"
        else:
            cuenta = f"IP = {n(ip)} ≥ mínimo = {n(minimo)}: no pides{flecha}"
        return ";  ".join([cuenta, f"S = {n(s_obj)}", posicion])
    if modo == "contra_pedido":
        cuenta = f"Q = máx(0; 0 − {n(ip)}) = {n(q)}{flecha} (no mantengo stock: nivel objetivo {n(s_obj)})"
        return ";  ".join([cuenta, posicion])
    return ";  ".join([f"Q = 0 (no se repone; nivel objetivo {n(s_obj)}){flecha}", posicion])


def formula(f: Mapping[str, Any]) -> dict[str, str]:
    """La fórmula del modo de la fila: `simbolica` y `con_numeros` (con los números reales del producto)."""
    return {
        "simbolica": f"{_simbolica(f)};  {FORMULA_POSICION}. {FORMULA_REDONDEO}",
        "con_numeros": _con_numeros(f),
    }


@dataclass(frozen=True)
class DatosUsados:
    """Los datos con que el motor calculó la fila, para «Datos que usé»."""

    meses_ventas: int
    dias_ventas: int
    banda_historia: str
    plazo_dias_habiles: float
    fuente_plazo: str
    fuente_plazo_texto: str
    n_recepciones_plazo: int
    stock: float | None
    transito: float
    comprometido: float
    semaforo: str
    semaforo_motivos: list[str]


def datos_usados(f: Mapping[str, Any]) -> DatosUsados:
    fuente = str(f["fuente_plazo"])
    return DatosUsados(
        meses_ventas=int(f["historia_meses"]),
        dias_ventas=int(f.get("historia_dias") or 0),
        banda_historia=str(f.get("banda_historia") or ""),
        plazo_dias_habiles=float(f["plazo_dias_habiles"]),
        fuente_plazo=fuente,
        fuente_plazo_texto=FUENTE_EN_PALABRAS.get(fuente, fuente).format(n=f["n_recepciones_plazo"]),
        n_recepciones_plazo=int(f["n_recepciones_plazo"]),
        stock=f["stock"],
        transito=float(f["transito"]),
        comprometido=float(f["comprometido"]),
        semaforo=str(f["semaforo"]),
        semaforo_motivos=list(f["semaforo_motivos"]),
    )


def _vendido_por_entregar(f: Mapping[str, Any]) -> str:
    """«{C} vendido por entregar»; con compras calzadas, separa lo cargado de tu sistema y lo reservado para clientes."""
    calzado = float(f.get("comprometido_calzado") or 0.0)
    if calzado <= 0:
        return f"{n(f['comprometido'])} vendido por entregar"
    cargado = float(f.get("comprometido_cargado") or 0.0)
    return (
        f"{n(f['comprometido'])} vendido por entregar ({n(cargado)} cargado de tu sistema y {n(calzado)} reservado para "
        "compras calzadas)"
    )


def _pasos_detalle(f: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Los pasos FORMULA y DATOS_USADOS: `detalle` trae la fórmula o los datos; `valores`, los campos de la fila citados."""
    fo = formula(f)
    du = datos_usados(f)
    formula_paso = _paso(
        "FORMULA",
        "Fórmula",
        fo["con_numeros"],
        sugerido=f["sugerido"],
        nivel_objetivo=f["nivel_objetivo"],
        posicion=f["posicion"],
    )
    formula_paso["detalle"] = fo
    motivos = f": {', '.join(m.lower() for m in du.semaforo_motivos)}" if du.semaforo_motivos else ""
    datos_paso = _paso(
        "DATOS_USADOS",
        "Datos que usé",
        f"{du.meses_ventas} meses de ventas; plazo {n(du.plazo_dias_habiles)} días hábiles ({du.fuente_plazo_texto}); "
        f"{n(du.stock)} en bodega, {n(du.transito)} en camino y {_vendido_por_entregar(f)}; "
        f"confianza {du.semaforo}{motivos}.",
        historia_meses=f["historia_meses"],
        plazo_dias_habiles=f["plazo_dias_habiles"],
        stock=f["stock"],
        transito=f["transito"],
        comprometido=f["comprometido"],
        semaforo=f["semaforo"],
    )
    datos_paso["detalle"] = asdict(du)
    return [formula_paso, datos_paso]


def _fechas_alta(alta: Mapping[str, Any]) -> dict[int, list[str]]:
    return {int(m): nombres for m, nombres in alta.get("fechas", {}).items()}


def _meses_alta(f: Mapping[str, Any]) -> dict[str, str]:
    alta = f.get("temporada_alta")
    if not alta:
        return {"alta_candidatos": "", "alta_no_validados": "", "alta_sin_factor": ""}
    fechas = _fechas_alta(alta)

    def texto(meses: list[int]) -> str:
        return nombre_meses(meses, fechas) if meses else ""

    return {
        "alta_candidatos": texto([m["mes"] for m in alta["candidatos"]]),
        "alta_no_validados": texto(alta["no_validados"]),
        "alta_sin_factor": texto(alta["sin_factor"]),
    }


def _veces(factor: float) -> str:
    return f"{n(factor, 1)} {'vez' if round(factor, 1) == 1 else 'veces'}"


def _paso_temporada_alta(f: Mapping[str, Any]) -> dict[str, Any] | None:
    """Fechas especiales: el alza de los meses fuertes, comprar antes y no sobrecomprar después (spec 2026-11-27)."""
    alta = f.get("temporada_alta")
    if not alta or not f.get("usa_temporada_alta"):
        return None
    fechas = _fechas_alta(alta)
    partes = []
    for m in alta["aplicados"]:
        fuente = (
            "medido con tus ventas del año pasado"
            if m["fuente"] == "medido"
            else "según lo que declaraste (todavía no hay un año de ventas para medirlo)"
        )
        partes.append(f"en {nombre_meses([m['mes']], fechas)}: {_veces(m['factor'])} lo de un mes normal, {fuente}")
    texto = f"{f['codigo']} vende más " + "; y ".join(partes) + "."
    texto += f" Un mes normal: {n(alta['dd_base'], 3)} por día hábil."
    if alta["meses_en_pedido"]:
        texto += (
            f" Este pedido cubre hasta el {fecha(alta['hasta'])} y toca {nombre_meses(alta['meses_en_pedido'], fechas)}: "
            f"calculo con {n(f['dd'], 3)} por día hábil para comprar antes."
        )
    elif alta["meses_en_media"]:
        texto += (
            f" Ya pasó {nombre_meses(alta['meses_en_media'], fechas)}: calculo con un mes normal, sin el alza de la fecha "
            "especial, para no comprar de más."
        )
    else:
        texto += " Este pedido no toca esos meses: calculo con un mes normal."
    return _paso("TEMPORADA_ALTA", "Fechas especiales", texto, dd=f["dd"], dd_base=alta["dd_base"])


def explicar(f: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Los pasos que aplican, en el orden de la tabla de RF-MOT-133, con FORMULA y DATOS_USADOS al inicio (confianza T4)."""
    pasos: list[dict[str, Any]] = []
    if f["motivo"] == "FALTA_STOCK":
        return [
            _paso(
                "DATOS",
                "Datos",
                "No hay stock cargado para este producto en esta sucursal: sube la planilla de stock para calcularlo.",
            )
        ]
    pasos.extend(_pasos_detalle(f))
    falta = f["semaforo_motivos"]
    quiebre = f["dias_censurados_ventana"] / f["ventana_censura"] if f["ventana_censura"] else 0
    pasos.append(
        _paso(
            "DATOS",
            "Datos",
            f"Datos: {f['historia_meses']} meses de historia; {pct(quiebre)} "
            f"de días sin stock en los últimos {f['ventana_censura']} días hábiles. Confianza: {f['semaforo']}"
            + (f": falta {', '.join(m.lower() for m in falta)}." if falta else "."),
            historia_meses=f["historia_meses"],
            semaforo=f["semaforo"],
        )
    )
    if f["dd_historica"] > 0 or f["serie"]:
        serie = ", ".join(f"{e} {n(x)}" for e, x, _, _ in f["serie"]) or "sin meses cerrados"
        texto = f"Venta de los últimos {len(f['serie'])} meses cerrados: {serie}."
        if f["unidades_reconstruidas"] > 0:
            texto += (
                f" En {f['dias_censurados_ventana']} días no tuviste stock: sumé {n(f['unidades_reconstruidas'])} unidades "
                f"({n(f['tasa_censura'], 3)} por día × la parte de clientes que no vuelve)."
            )
        if f["unidades_especiales"] > 0:
            texto += f" Saqué {n(f['unidades_especiales'])} unidades de ventas especiales que confirmaste."
        for mes, x in f["recortados"]:
            texto += f" El mes {mes} ({n(x)}) se recortó a {n(f['tope_winsor'])} por ser atípico."
        texto += f" Promedio: {n(f['dd_historica'], 3)} por día hábil ({n(f['dd_historica'] * f['h_medio'])} al mes)."
        pasos.append(_paso("DEMANDA", "Demanda", texto, dd=f["dd_historica"]))
    alta = _paso_temporada_alta(f)
    if alta:
        pasos.append(alta)
    if f["sigma_mensual"] > 0:
        pasos.append(
            _paso(
                "VARIABILIDAD",
                "Variabilidad",
                f"La venta mensual varía ± {n(f['sigma_mensual'])} unidades "
                f"(últimos {f['meses_sigma']} meses sin quiebres largos).",
                sigma_mensual=f["sigma_mensual"],
            )
        )
    clases = (
        f"Se vendió en {f['m6'] if f['m6'] is not None else '—'} de los últimos 6 meses (frecuencia {f['clase_frecuencia']}). "
        f"Por valor está en {f['clase_valor'] or '—'}. {TEXTO_PATRON[f['patron_demanda']].capitalize()}."
    )
    if f["es_critico"]:
        clases += " Lo marcaste como crítico."
    pasos.append(_paso("CLASES", "Clases", clases, clase_frecuencia=f["clase_frecuencia"], clase_valor=f["clase_valor"]))
    if f.get("proveedor"):
        fuente = FUENTE_EN_PALABRAS[f["fuente_plazo"]].format(n=f["n_recepciones_plazo"])
        pasos.append(
            _paso(
                "PLAZO",
                "Plazo",
                f"{f['proveedor']} demora {n(f['plazo_dias_habiles'])} días hábiles ({fuente}).",
                plazo_dias_habiles=f["plazo_dias_habiles"],
            )
        )
    if f["modo"] == "periodico":
        texto = (
            f"Tu próximo día de pedido es el {fecha(f['proximo_dia_pedido'])}; el siguiente, el "
            f"{fecha(f['siguiente_dia_pedido'])}. Este pedido tiene que durar {n(f['intervalo_proteccion_dias_habiles'])} días "
            f"hábiles ({f['espera_dias_habiles']} de espera + {f['revision_dias_habiles']} hasta el siguiente pedido + "
            f"{n(f['plazo_dias_habiles'])} de plazo)."
        )
        if f["revision_por_defecto"]:
            texto += (
                f" Uso {f['revision_dias_habiles']} días hábiles entre pedidos porque no me has dicho qué días te toma pedidos."
            )
        pasos.append(_paso("REVISION", "Revisión", texto, intervalo=f["intervalo_proteccion_dias_habiles"]))
    pasos.append(_paso("POLITICA", "Política", _politica(f) + " " + _origen(f), modo=f["modo"], paso_arbol=f["paso_arbol"]))
    if f["modo"] in ("periodico", "minimo_maximo") and f["quiebres_esperados_anio"] is not None:
        pasos.append(
            _paso(
                "SERVICIO",
                "Servicio",
                f"Con {pct(f['csl_objetivo'])} de nivel de servicio por ciclo (factor k {n(f['factor_seguridad'], 3)}) te "
                f"quedarías sin {f['codigo']} unas {n(f['quiebres_esperados_anio'])} veces al año. De cada 100 unidades que te "
                f"pidan, atiendes unas {n((f['fill_rate_estimado'] or 0) * 100, 0)} al tiro. A los productos baratos que se "
                "venden siempre les doy más servicio, porque asegurarlos cuesta poco; a los caros y lentos, menos.",
                csl_objetivo=f["csl_objetivo"],
                quiebres_esperados_anio=f["quiebres_esperados_anio"],
            )
        )
    if f["modo"] in ("periodico", "minimo_maximo"):
        if f["distribucion"] == "poisson":
            texto = f"Con {n(f['nivel_calculado'])} en bodega te alcanza en el {pct(f['csl_logrado'])} de los ciclos."
        else:
            texto = (
                f"En {n(f['intervalo_proteccion_dias_habiles'])} días hábiles vendes en promedio {n(f['lambda_intervalo'])}; el "
                f"colchón es {n(f['factor_seguridad'], 3)} × la variación = {n(f['stock_seguridad'])}. Nivel objetivo: "
                f"{n(f['nivel_objetivo'])}."
            )
        if f["punto_pedido"] is not None:
            texto += f" Pides cuando bajes de {n(f['punto_pedido'])}, hasta {n(f['nivel_objetivo'])}."
        if f["piso"] is not None:
            texto += f" Nunca bajo de {n(f['piso'])} unidades, aunque el cálculo dé {n(f['nivel_calculado'])}."
        pasos.append(_paso("NIVELES", "Niveles", texto, nivel_objetivo=f["nivel_objetivo"], punto_pedido=f["punto_pedido"]))
    stock = f["stock"]
    posicion = (
        f"Tienes {n(max(stock, 0))} en bodega"
        + (f" (tu sistema muestra {n(stock)}, lo tomo como 0)" if stock < 0 else "")
        + f", {n(f['transito'])} en camino y {_vendido_por_entregar(f)}: posición {n(f['posicion'])}."
    )
    pasos.append(_paso("POSICION", "Posición", posicion, posicion=f["posicion"]))
    if f["q_bruta"] > 0 and f["sugerido"] > 0:
        if f["modo"] == "contra_pedido":
            cantidad = f"Hoy tienes {n(f['q_bruta'])} vendidos sin stock: pides eso."
        else:
            cantidad = f"{n(f['nivel_objetivo'])} − {n(f['posicion'])} = {n(f['q_bruta'])} unidades."
    else:
        from abasto_motor.arbol import TEXTO_MOTIVO

        cantidad = f"No pides: {TEXTO_MOTIVO.get(f['motivo'], f['motivo']).rstrip('.').lower()}."
    pasos.append(_paso("CANTIDAD", "Cantidad", cantidad, q_bruta=f["q_bruta"]))
    tope = f.get("tope_aplicado")
    if f["sugerido"] > 0 and not tope:
        unidad = f.get("unidad_compra") or "unidad de compra"
        pasos.append(
            _paso(
                "REDONDEO",
                "Redondeo",
                f"{f.get('proveedor') or 'El proveedor'} vende de a {n(f['multiplo'])} ({unidad} de {n(f['factor_compra'])}), "
                f"mínimo {n(f['minimo'])}: {n(f['q_bruta'])} → {n(f['sugerido'])} unidades = "
                f"{n(f['sugerido_unidades_compra'])} {unidad}.",
                sugerido=f["sugerido"],
                sugerido_unidades_compra=f["sugerido_unidades_compra"],
            )
        )
    elif tope and f["sugerido_antes_de_tope"] > 0:
        pasos.append(
            _paso(
                "REDONDEO",
                "Redondeo",
                f"{f.get('proveedor') or 'El proveedor'} vende de a {n(f['multiplo'])}, mínimo {n(f['minimo'])}: "
                f"{n(f['q_bruta'])} → {n(f['sugerido_antes_de_tope'])} unidades.",
                sugerido_antes_de_tope=f["sugerido_antes_de_tope"],
            )
        )
    if tope:
        pasos.append(_paso_topes(f))
    mm = f.get("monto_minimo")
    if mm and f["modo"] != "no_comprar":
        if mm["resultado"] == "RELLENO_MONTO_MINIMO":
            lista = ", ".join(f"{q:g} de {c}" for c, q in mm["rellenos"])
            texto = (
                f"A {f.get('proveedor')} le pides {pesos(mm['valor'])} y su mínimo es {pesos(mm['minimo'])}: te faltan "
                f"{pesos(mm['minimo'] - mm['valor'])}. Te propongo sumar {lista}, que igual ibas a pedir pronto: adelantarlos "
                f"cuesta {pesos(mm['costo_relleno'])}" + (f" y te ahorras {pesos(mm['flete'])} de flete." if mm["flete"] else ".")
            )
        elif mm["conviene_flete"]:
            texto = f"Te conviene pagar el flete: adelantar cuesta {pesos(mm['costo_relleno'])}."
        elif mm["resultado"] == "ESPERAR_MONTO_MINIMO":
            texto = (
                f"Te faltan {pesos(mm['faltante'])} para el mínimo y nada se te acaba antes del "
                f"{fecha(f['siguiente_dia_pedido'])}: puedes esperar a ese pedido."
            )
        elif mm["resultado"] == "MONTO_MINIMO_NO_ALCANZADO":
            texto = (
                f"Te faltan {pesos(mm['faltante'])} para el mínimo: puedes pagar el flete"
                + (f" de {pesos(mm['flete'])}" if mm["flete"] else "")
                + f" o esperar al {fecha(f['siguiente_dia_pedido'])}."
            )
        else:
            texto = f"Con {pesos(mm['valor'])} ya llegas al mínimo de {pesos(mm['minimo'])} de {f.get('proveedor')}."
        if mm["ciclo_minimo"] and mm["ciclo_minimo"] > f["revision_dias_habiles"]:
            texto += f" Con ese mínimo lo natural es pedirle cada {n(mm['ciclo_minimo'], 0)} días hábiles."
        pasos.append(_paso("MONTO_MINIMO", "Monto mínimo", texto, cantidad_relleno=f["cantidad_relleno"]))
    textos = []
    for b in f["banderas"]:
        if b in TEXTO_BANDERA:
            textos.append(
                TEXTO_BANDERA[b].format(
                    historia_meses=f["historia_meses"],
                    plazo=n(f["plazo_dias_habiles"]),
                    proveedor=f.get("proveedor") or "tu proveedor",
                    cobertura_lote=n(f["cobertura_lote_dias_habiles"], 0),
                    n=n(f.get("tope_multiplo_mes_mayor")),
                    mes_mayor=n(f.get("mes_mayor_unidades")),
                    **_meses_alta(f),
                )  # fmt: skip
            )
    if textos:
        pasos.append(_paso("BANDERAS", "Avisos", "Ojo: " + " ".join(textos), banderas=list(f["banderas"])))
    return pasos
