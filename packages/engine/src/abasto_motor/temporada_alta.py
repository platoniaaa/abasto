"""Meses fuertes de los productos que se venden todo el año (decisión del fundador del 26-11-2026; spec 2026-11-27-temporadas).

Un producto de todo el año puede vender más en algunos meses (pipeño en septiembre). El motor compra antes de esos meses y no
sobrecompra después. La persona marca meses («sep») o fechas especiales del calendario de la empresa («Fiestas Patrias»): una
fecha marcada sigue al calendario (si la empresa la cambia de mes, el producto se compra antes del mes nuevo) y Semana Santa
cae cada año en el mes de su Viernes Santo (marzo o abril).

    base      = mediana de DD_m de los otros meses de los 12 últimos cerrados (sin censurados ni meses fuertes marcados)
    k_m       = (x_m / H_m) / base                 medido, con 12 meses o más de historia y el mes no censurado
    marcado   → k_m ≥ factor_validado_min y venta improbable sin alza (binomial negativa, validado_alfa): se usa
                (tope factor_max para comprar antes); si no, TEMPORADA_ALTA_NO_VALIDADA
    sin medir → con factor declarado se usa (tope factor_max, TEMPORADA_ALTA_DECLARADA); sin él, TEMPORADA_ALTA_SIN_FACTOR
    candidato → no marcado, k_m ≥ factor_candidato_min, venta en ≥ meses_regulares_min de los otros 11 meses, al menos
                candidato_exceso_min unidades sobre lo normal, P(X ≥ x_m | BN(base × H_m; φ)) ≤ candidato_alfa y, si está el
                mismo mes del año anterior, que también haya vendido ≥ factor_validado_min × base
    φ         = cuánto varía la venta entre los otros meses más allá de Poisson (momentos, × dispersion_holgura), sin los
                meses altos que ya son un alza clara frente a los de más abajo (hasta alzas_fuera_max) ni los bajos que ya
                son una baja clara frente a los de más arriba (hasta bajas_fuera_max)
    DD base   = la media y la σ de siempre, con cada mes fuerte usado contado como mín(DD_m; (x_m / H_m) / descuento)
                descuento = k_m sin tope (medido), o el alza que se vio ese mes (declarado; el factor declarado si no se vio)
    DD pedido = DD base × promedio de k(día) en los días hábiles de [D + 1; D + PI]   (k = 1 fuera de los meses fuertes)

Un candidato no cambia la cantidad: Abastín pregunta y la persona confirma. Marcar un mes nunca sube la DD base por sobre la de
no marcarlo. Es puro (RNF-MOT-005).
"""

import math
import re
import statistics
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Final

from abasto_motor.calendario import Calendario, meses_cerrados
from abasto_motor.clasificacion import NOMBRE_MES
from abasto_motor.demanda import PARAMETROS_DEMANDA, Demanda, MesDemanda, ParametrosDemanda, media_y_sigma

SEMANA_SANTA: Final = "semana_santa"
MOVILES: Final = (SEMANA_SANTA,)
"""Las fechas que cambian de mes según el año."""


def pascua(anio: int) -> date:
    """El domingo de Pascua (algoritmo gregoriano anónimo)."""
    a, b, c = anio % 19, anio // 100, anio % 100
    d, e = b // 4, b % 4
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    dia_semana = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * dia_semana) // 451
    total = h + dia_semana - 7 * m + 114
    return date(anio, total // 31, total % 31 + 1)


@dataclass(frozen=True)
class FechaEspecial:
    """Una fecha especial del calendario de la empresa, por mes (la decisión es «peak por mes»)."""

    nombre: str
    mes: int
    """El mes de la fecha; en una fecha móvil, el de la mayoría de los años (solo para mostrarla)."""
    movil: str | None = None
    """`semana_santa`: cae en el mes del Viernes Santo de cada año (marzo o abril)."""

    def mes_en(self, anio: int) -> int:
        if self.movil == SEMANA_SANTA:
            return (pascua(anio) - timedelta(days=2)).month
        return self.mes

    def proximo_mes(self, fecha_datos: date) -> int:
        """El mes de la próxima vez que cae (la de este año si todavía no termina su mes)."""
        mes = self.mes_en(fecha_datos.year)
        return mes if mes >= fecha_datos.month else self.mes_en(fecha_datos.year + 1)


FECHAS_ESPECIALES_CHILE: Final[tuple[FechaEspecial, ...]] = (
    FechaEspecial("Vuelta a clases", 3),
    FechaEspecial("Semana Santa", 4, SEMANA_SANTA),
    FechaEspecial("Día de la Madre", 5),
    FechaEspecial("Día del Padre", 6),
    FechaEspecial("Vacaciones de invierno", 7),
    FechaEspecial("Fiestas Patrias", 9),
    FechaEspecial("Halloween", 10),
    FechaEspecial("Navidad y Año Nuevo", 12),
)
"""El calendario de Chile por defecto; cada empresa lo edita. Semana Santa sigue al Viernes Santo de cada año."""

MAX_FECHAS: Final = 30
LARGO_NOMBRE_MAX: Final = 60
FACTOR_DECLARADO_MIN: Final = 1.1
FACTOR_DECLARADO_MAX: Final = 10.0


@dataclass(frozen=True)
class ParametrosAlta:
    factor_candidato_min: float = 1.5
    factor_validado_min: float = 1.2
    factor_max: float = 4.0
    """Tope del alza con que se compra antes; el alza que se descuenta después no lleva tope."""
    meses_regulares_min: int = 8
    historia_min_meses: int = 12
    candidato_alfa: float = 0.0002
    """Probabilidad máxima de ver esa venta sin alza (binomial negativa) para proponer un mes candidato: 12 meses por
    producto y miles de productos de poco movimiento no deben llenar de preguntas a la persona."""
    candidato_exceso_min: float = 5.0
    """Unidades mínimas sobre lo normal en el mes candidato (con menos, no vale la pena preguntar)."""
    validado_alfa: float = 0.05
    """Para usar el alza medida de un mes que la persona marcó: que no sea solo ruido."""
    base_meses_min: int = 3
    """Meses normales mínimos para medir el alza que se vio en un mes fuerte."""
    dispersion_holgura: float = 2.0
    """Las ventas varían de un mes a otro más que Poisson: la cola se mide con una binomial negativa cuya φ sale de los otros
    meses. Con 11 meses esa φ se queda corta por azar seguido, así que se usa el doble (cerca del límite superior al 90 % de
    una varianza con 10 grados de libertad: 10 / χ²₀,₁₀ ≈ 2,1). Revisión del 28-11: con Poisson, 1 de cada 3 productos de
    venta plana con variación normal entre meses quedaba como candidato."""
    alzas_fuera_max: int = 3
    """Meses altos, como máximo, que se dejan fuera al medir φ cuando ya son un alza clara frente a los meses de más abajo.
    Revisión del 28-11: con dos alzas sin marcar (Fiestas Patrias y Navidad), cada una inflaba la φ con que se medía la otra
    y ninguna se preguntaba (0 de 40 productos; con Poisson, 40 de 40)."""
    alzas_fuera_alfa: float = 0.00001
    """Qué tan improbable, frente a los meses de más abajo, tiene que ser un mes alto para dejarlo fuera de φ. Estricta porque
    el mes más alto de 11 siempre está sobre los demás: con 0,001 la venta plana que varía entre meses dejaba 2,5 veces más
    falsos candidatos; con 0,00001, 1,4 veces (75 contra 55 en 7.020 productos), y las dos alzas se siguen preguntando."""
    bajas_fuera_max: int = 3
    """Meses bajos, como máximo, que se dejan fuera al medir φ cuando ya son una baja clara frente a los meses de más arriba
    (con `bajas_fuera_alfa`). Revisión del 28-11 (ronda 3): la temporada baja real (enero y febrero x0,3) inflaba φ y
    tapaba las alzas: septiembre x3 con sd 0,15 se preguntaba en 6 a 9 de 40 y, con diciembre x3 también, en 0 a 1 (con
    Poisson, 40)."""
    bajas_fuera_alfa: float = 0.0001
    """Qué tan improbable, frente a los meses de más arriba, tiene que ser un mes bajo para dejarlo fuera de φ. Algo menos
    estricta que la de las alzas porque la cola de abajo es más corta: con 0,00001 un febrero x0,3 a 3 por día quedaba
    dentro la mitad de las veces. Costo en venta plana: 26 falsos candidatos contra 23 en 3.600 productos (con 0,001, 35)."""
    alzas_fuera_quedan_min: int = 6
    """Meses que quedan, como mínimo, para medir φ (contando los altos y los bajos que se dejan fuera)."""
    phi_min: float = 1e-8
    """Bajo esta φ la binomial negativa es Poisson: con r = 1/φ enorme, lgamma(n + r) − lgamma(r) pierde la precisión."""


PARAMETROS_ALTA: Final = ParametrosAlta()


@dataclass(frozen=True)
class MesAlto:
    mes: int
    factor: float
    """El alza con que se compra antes (con tope)."""
    fuente: str
    """`medido` (con las ventas del año pasado) o `declarado` (lo que dijo la persona)."""
    fechas: tuple[str, ...]
    descuento: float = 1.0
    """El alza que se saca de ese mes en la DD base (sin tope)."""


@dataclass(frozen=True)
class TemporadaAlta:
    aplicados: tuple[MesAlto, ...]
    candidatos: tuple[MesAlto, ...]
    no_validados: tuple[int, ...]
    sin_factor: tuple[int, ...]
    dd_base: float
    sigma_base: float
    dd_pedido: float
    hasta: date | None
    """El último día hábil del intervalo de protección con que se promedia la DD del pedido."""
    meses_en_pedido: tuple[int, ...]
    """Los meses fuertes aplicados que caen en el intervalo de protección."""
    meses_en_media: tuple[int, ...]
    """Los meses fuertes aplicados que estaban en la ventana de la media y se sacaron."""
    nombres: Mapping[int, tuple[str, ...]] = field(default_factory=dict)
    """Mes → fechas especiales que caen en él (la próxima vez), para nombrar los meses."""

    @property
    def banderas(self) -> tuple[str, ...]:
        salida = []
        if self.candidatos:
            salida.append("TEMPORADA_ALTA_CANDIDATA")
        if self.no_validados:
            salida.append("TEMPORADA_ALTA_NO_VALIDADA")
        if self.sin_factor:
            salida.append("TEMPORADA_ALTA_SIN_FACTOR")
        if any(m.fuente == "declarado" for m in self.aplicados):
            salida.append("TEMPORADA_ALTA_DECLARADA")
        return tuple(salida)


def fechas_por_mes(fechas: Iterable[FechaEspecial], fecha_datos: date | None = None) -> dict[int, tuple[str, ...]]:
    """Mes → nombres. Una fecha móvil va en el mes de su próxima vez desde `fecha_datos` (sin ella, en su mes de siempre)."""
    salida: dict[int, list[str]] = {}
    for f in fechas:
        mes = f.proximo_mes(fecha_datos) if fecha_datos is not None else f.mes
        salida.setdefault(mes, []).append(f.nombre)
    return {m: tuple(n) for m, n in salida.items()}


def nombre_meses(meses: Sequence[int], fechas: Mapping[int, Sequence[str]]) -> str:
    """«septiembre (Fiestas Patrias) y diciembre»."""
    partes = [NOMBRE_MES[m - 1] + (f" ({', '.join(fechas[m])})" if fechas.get(m) else "") for m in meses]
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]


def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _normalizar(texto: str) -> str:
    return re.sub(r"[^a-z0-9]", "", _sin_tildes(texto))


def clave_fecha(nombre: str) -> str:
    """Cómo se comparan los nombres de las fechas (sin tildes, mayúsculas ni espacios)."""
    return _normalizar(nombre)


_FACTOR = re.compile(r"\(?\s*x\s*(\d+(?:[.,]\d+)?)\s*\)?", re.IGNORECASE)


@dataclass(frozen=True)
class Marca:
    """Lo que dice la celda «Temporada»: meses, fechas especiales (por nombre) y cuánto sube."""

    meses: tuple[int, ...]
    fechas: tuple[str, ...]
    """Los nombres tal como están en el calendario de la empresa."""
    factor: float | None


def leer_meses(texto: str, fechas: Sequence[FechaEspecial]) -> Marca:
    """Los meses, las fechas y el factor de «sep, dic x2», «Fiestas Patrias (x 1,5)» o «9 y 12».

    Los nombres se buscan sin tildes ni mayúsculas en `fechas` (y quedan como fecha, para que sigan al calendario) y en los
    meses (basta el comienzo, de 3 letras o más). Lanza `ValueError` con un mensaje para la persona si algo no se entiende.
    """
    factor: float | None = None
    encontrados = _FACTOR.findall(texto)
    if len(encontrados) > 1:
        raise ValueError("indica un solo «x»: cuántas veces más vendes en esos meses")
    if encontrados:
        factor = float(encontrados[0].replace(",", "."))
        if not FACTOR_DECLARADO_MIN <= factor <= FACTOR_DECLARADO_MAX:
            raise ValueError(f"cuánto sube va entre x{str(FACTOR_DECLARADO_MIN).replace('.', ',')} y x10")
        texto = _FACTOR.sub(" ", texto)
    # Las fechas van primero, enteras: «Navidad y Año Nuevo» lleva una «y» que no separa.
    texto = " ".join(_sin_tildes(texto).split())
    for i in sorted(range(len(fechas)), key=lambda i: -len(fechas[i].nombre)):
        nombre = re.escape(" ".join(_sin_tildes(fechas[i].nombre).split()))
        texto = re.sub(rf"(?<![a-z0-9#]){nombre}(?![a-z0-9])", f", #{i} ,", texto)
    meses: list[int] = []
    nombres: list[str] = []
    for parte in re.split(r"[,;/]|\s+y\s+|\s+e\s+", texto):
        if re.fullmatch(r"\s*#\d+\s*", parte):
            nombre = fechas[int(parte.strip()[1:])].nombre
            if nombre not in nombres:
                nombres.append(nombre)
            continue
        clave = _normalizar(parte)
        if not clave:
            continue
        mes: int | None = None
        if clave.isdigit():
            mes = int(clave) if 1 <= int(clave) <= 12 else None
        elif len(clave) >= 3:
            coinciden = [i + 1 for i, n in enumerate(NOMBRE_MES) if n.startswith(clave)]
            mes = coinciden[0] if len(coinciden) == 1 else None
            if clave == "set":
                mes = 9
        if mes is None:
            raise ValueError(f"no entiendo «{parte.strip()}»: escribe meses (sep, dic) o una fecha especial (Fiestas Patrias)")
        if mes not in meses:
            meses.append(mes)
    if not meses and not nombres:
        raise ValueError("faltan los meses: escribe por ejemplo «sep» o «Fiestas Patrias»")
    return Marca(tuple(sorted(meses)), tuple(nombres), factor)


@dataclass(frozen=True)
class _Fuerte:
    """Un mes fuerte marcado: un mes fijo o una fecha móvil del calendario."""

    mes: int | None
    fecha: FechaEspecial | None

    def en(self, anio: int) -> int:
        if self.fecha is not None:
            return self.fecha.mes_en(anio)
        assert self.mes is not None
        return self.mes

    def proximo(self, fecha_datos: date) -> int:
        return self.fecha.proximo_mes(fecha_datos) if self.fecha is not None else self.en(fecha_datos.year)


def _fuertes(meses: Iterable[int], nombres: Iterable[str], fechas: Sequence[FechaEspecial]) -> list[_Fuerte]:
    """Los meses fijos (los marcados y los de las fechas fijas, con el mes que tienen hoy en el calendario) y las fechas
    móviles. Una fecha que ya no está en el calendario no cuenta."""
    por_clave = {clave_fecha(f.nombre): f for f in fechas}
    fijos = set(meses)
    moviles: list[FechaEspecial] = []
    for nombre in nombres:
        f = por_clave.get(clave_fecha(nombre))
        if f is None:
            continue
        if f.movil is None:
            fijos.add(f.mes)
        elif f not in moviles:
            moviles.append(f)
    return [_Fuerte(m, None) for m in sorted(fijos)] + [_Fuerte(None, f) for f in moviles]


def _ventana(demanda: Demanda, fecha_datos: date, n: int) -> list[MesDemanda]:
    ventana = set(meses_cerrados(fecha_datos, n))
    return [m for m in demanda.meses if (m.anio, m.mes) in ventana]


def _por_dia(m: MesDemanda) -> float:
    return max(0.0, m.x) / m.h_disp


def cola_poisson(x: float, lam: float) -> float:
    """P(X ≥ ⌊x⌋) con X ~ Poisson(lam): qué tan probable es esa venta sin alza. 1 si la venta no supera lo esperado."""
    n = math.floor(x)
    if n <= 0 or n <= lam:
        return 1.0
    if lam <= 0:
        return 0.0
    termino = math.exp(-lam + n * math.log(lam) - math.lgamma(n + 1))
    total = termino
    i = n
    while termino > total * 1e-12 and i < n + 1_000_000:
        i += 1
        termino *= lam / i
        total += termino
    return min(1.0, total)


def dispersion(otros: Sequence[MesDemanda], holgura: float = 1.0) -> float:
    """φ de la binomial negativa (Var X = μ + φ μ²) medida con los meses normales: cuánto varía la venta de un mes a otro
    más allá del azar de Poisson. 0 si no varía más que eso (o con menos de 3 meses).

    Por momentos: con la tasa λ de esos meses y μ_o = λ × H_o, φ = Σ((x_o − μ_o)² − μ_o) / Σ μ_o², con la corrección por
    estimar λ de los mismos datos (n / (n − 1)), por `holgura`."""
    meses = [o for o in otros if o.h_disp]
    if len(meses) < 3:
        return 0.0
    dias = sum(o.h_disp for o in meses)
    lam = sum(max(0.0, o.x) for o in meses) / dias
    if lam <= 0:
        return 0.0
    mu = [lam * o.h_disp for o in meses]
    exceso = sum((max(0.0, o.x) - u) ** 2 - u for o, u in zip(meses, mu, strict=True))
    return holgura * max(0.0, exceso * len(meses) / (len(meses) - 1) / sum(u * u for u in mu))


def _tasa(meses: Sequence[MesDemanda]) -> float:
    return sum(max(0.0, o.x) for o in meses) / sum(o.h_disp for o in meses)


def _cola_alta(m: MesDemanda, abajo: Sequence[MesDemanda], p: ParametrosAlta) -> float:
    return cola_binomial_negativa(m.x, _tasa(abajo) * m.h_disp, dispersion(abajo, p.dispersion_holgura), p.phi_min)


def _cola_baja(m: MesDemanda, arriba: Sequence[MesDemanda], p: ParametrosAlta) -> float:
    return cola_inferior_binomial_negativa(m.x, _tasa(arriba) * m.h_disp, dispersion(arriba, p.dispersion_holgura), p.phi_min)


def dispersion_robusta(otros: Sequence[MesDemanda], p: ParametrosAlta) -> float:
    """φ de `dispersion` sin los meses que ya son un alza o una baja clara: una segunda alza sin marcar o la temporada baja
    (enero y febrero) no deben tapar el alza que se mide.

    Se ordenan los meses de más a menos venta por día. Para cada uno de los `alzas_fuera_max` más altos se mide qué tan
    improbable es su venta frente a los meses de más abajo (su tasa y su φ, binomial negativa); para cada uno de los
    `bajas_fuera_max` más bajos, qué tan improbable es una venta tan baja frente a los de más arriba. Se dejan fuera ese mes
    y todos los que están más allá de él si la cola es ≤ `alzas_fuera_alfa` (abajo, `bajas_fuera_alfa`); así dos alzas, o
    dos bajas, no se tapan entre sí al medirse. La primera vuelta mide las alzas sin los meses más bajos; luego las alzas se
    miden sin las bajas que salieron y al revés, hasta que no cambia. Quedan al menos `alzas_fuera_quedan_min` meses. Sin
    alzas ni bajas claras queda igual que `dispersion`."""
    meses = sorted((o for o in otros if o.h_disp), key=lambda o: (-_por_dia(o), o.anio, o.mes))
    n = len(meses)
    # La primera vuelta mide las alzas sin los meses más bajos posibles: si no, una temporada baja y otra alza se tapan
    # entre sí (enero y febrero x0,3 con diciembre x3 inflan φ tanto que ni diciembre ni febrero se ven claros).
    altos, bajos = 0, max(0, min(p.bajas_fuera_max, n - p.alzas_fuera_quedan_min))
    for _ in range(2 * (p.alzas_fuera_max + p.bajas_fuera_max) + 1):
        medio = meses[: n - bajos]
        nuevos_altos = 0
        for j in range(min(p.alzas_fuera_max, n - bajos - p.alzas_fuera_quedan_min)):
            if _cola_alta(medio[j], medio[j + 1 :], p) <= p.alzas_fuera_alfa:
                nuevos_altos = j + 1
        medio = meses[nuevos_altos:]
        nuevos_bajos = 0
        for j in range(min(p.bajas_fuera_max, n - nuevos_altos - p.alzas_fuera_quedan_min)):
            if _cola_baja(medio[-1 - j], medio[: len(medio) - 1 - j], p) <= p.bajas_fuera_alfa:
                nuevos_bajos = j + 1
        if (nuevos_altos, nuevos_bajos) == (altos, bajos):
            break
        altos, bajos = nuevos_altos, nuevos_bajos
    return dispersion(meses[altos : n - bajos], p.dispersion_holgura)


def cola_inferior_binomial_negativa(x: float, mu: float, phi: float, phi_min: float = 1e-8) -> float:
    """P(X ≤ ⌈x⌉) con X binomial negativa de media `mu` y Var = μ + φ μ² (Poisson si φ < `phi_min`): qué tan probable es una
    venta tan baja. 1 si no queda bajo lo esperado."""
    n = math.ceil(max(0.0, x))
    if mu <= 0 or n >= mu:
        return 1.0
    if phi < phi_min:
        r, q = math.inf, 0.0
        logp = -mu + n * math.log(mu) - math.lgamma(n + 1)
    else:
        r = 1.0 / phi
        q = mu / (r + mu)
        logp = math.lgamma(n + r) - math.lgamma(r) - math.lgamma(n + 1) + r * math.log1p(-q) + n * math.log(q)
    termino = math.exp(logp)
    total = termino
    i = n
    while i > 0:
        anterior = termino
        # P(i − 1) / P(i): i / μ con Poisson; i / ((i − 1 + r) q) con la binomial negativa.
        termino *= i / mu if r == math.inf else i / ((i - 1 + r) * q)
        i -= 1
        total += termino
        if termino <= anterior and termino <= total * 1e-12:
            break
    return min(1.0, total)


def cola_binomial_negativa(x: float, mu: float, phi: float, phi_min: float = 1e-8) -> float:
    """P(X ≥ ⌊x⌋) con X binomial negativa de media `mu` y Var = μ + φ μ² (Poisson si φ < `phi_min`). 1 si no supera lo
    esperado."""
    if phi < phi_min:
        return cola_poisson(x, mu)
    n = math.floor(x)
    if n <= 0 or n <= mu:
        return 1.0
    if mu <= 0:
        return 0.0
    r = 1.0 / phi
    q = mu / (r + mu)
    termino = math.exp(math.lgamma(n + r) - math.lgamma(r) - math.lgamma(n + 1) + r * math.log1p(-q) + n * math.log(q))
    total = termino
    i = n
    while termino > total * 1e-12 and i < n + 1_000_000:
        termino *= (i + r) / (i + 1) * q
        i += 1
        total += termino
    return min(1.0, total)


def temporada_alta(
    cal: Calendario,
    demanda: Demanda,
    fecha_datos: date,
    *,
    historia_meses: int,
    clase_frecuencia: str,
    h_medio: float,
    pi: int,
    declarados: Sequence[int] = (),
    fechas_declaradas: Sequence[str] = (),
    factor_declarado: float | None = None,
    fechas: Sequence[FechaEspecial] = FECHAS_ESPECIALES_CHILE,
    p_demanda: ParametrosDemanda = PARAMETROS_DEMANDA,
    p: ParametrosAlta = PARAMETROS_ALTA,
) -> TemporadaAlta | None:
    """Los meses fuertes de un producto de todo el año; `None` si no hay nada que decir."""
    marcas = _fuertes(declarados, fechas_declaradas, fechas)
    nombres = fechas_por_mes(fechas, fecha_datos)

    def fuerte(anio: int, mes: int) -> bool:
        return any(f.en(anio) == mes for f in marcas)

    meses12 = _ventana(demanda, fecha_datos, 12)
    medible = historia_meses >= p.historia_min_meses and len(meses12) == 12
    utiles = [m for m in meses12 if not m.censurado and m.h_disp and m.dd is not None]

    def normales(m: MesDemanda) -> list[MesDemanda]:
        return [o for o in utiles if o is not m and o.dd is not None and not fuerte(o.anio, o.mes)]

    def base_sin(m: MesDemanda) -> tuple[float, int]:
        bases = [o.dd for o in normales(m) if o.dd is not None]
        return (statistics.median(bases) if bases else 0.0), len(bases)

    aplicados: list[tuple[_Fuerte, MesAlto]] = []
    no_validados: list[int] = []
    sin_factor: list[int] = []
    for marca in marcas:
        mes = marca.proximo(fecha_datos)
        nombre = (marca.fecha.nombre,) if marca.fecha is not None else nombres.get(mes, ())
        ocurrencias = [m for m in utiles if m.mes == marca.en(m.anio)]
        visto: tuple[MesDemanda, float] | None = None
        if ocurrencias:
            base, n_base = base_sin(ocurrencias[-1])
            if base > 0 and n_base >= p.base_meses_min:
                visto = (ocurrencias[-1], base)
        if medible and visto is not None:
            m, base = visto
            k = _por_dia(m) / base
            phi = dispersion_robusta(normales(m), p)
            if k >= p.factor_validado_min and cola_binomial_negativa(m.x, base * m.h_disp, phi, p.phi_min) <= p.validado_alfa:
                aplicados.append((marca, MesAlto(mes, min(k, p.factor_max), "medido", nombre, k)))
            else:
                no_validados.append(mes)
        elif factor_declarado is not None:
            # Lo declarado sirve para comprar antes; para sacar el alza de un mes que ya pasó vale lo que se vio ese mes.
            descuento = max(1.0, _por_dia(visto[0]) / visto[1]) if visto is not None else max(factor_declarado, 1.0)
            factor = min(max(factor_declarado, 1.0), p.factor_max)
            aplicados.append((marca, MesAlto(mes, factor, "declarado", nombre, descuento)))
        else:
            sin_factor.append(mes)
    candidatos: list[MesAlto] = []
    if medible:
        for m in utiles:
            if fuerte(m.anio, m.mes):
                continue
            base, _ = base_sin(m)
            if base <= 0:
                continue
            # Para preguntar se compara contra lo más alto entre la mediana y el promedio de los otros meses: con poca venta,
            # la mediana sola queda baja por azar y cualquier mes parece fuerte.
            otros = [o.dd for o in utiles if o is not m and o.dd is not None and not fuerte(o.anio, o.mes)]
            base = max(base, statistics.fmean(otros))
            k = _por_dia(m) / base
            esperado = base * m.h_disp
            regulares = sum(1 for o in meses12 if o is not m and o.d > 0)
            # Si está el mismo mes del año anterior, también tiene que haber vendido más (un alza de un solo año puede ser ruido).
            anterior = next(
                (o for o in demanda.meses if (o.anio, o.mes) == (m.anio - 1, m.mes) and not o.censurado and o.h_disp), None
            )
            repite = anterior is None or _por_dia(anterior) / base >= p.factor_validado_min
            if (
                k >= p.factor_candidato_min
                and regulares >= p.meses_regulares_min
                and m.x - esperado >= p.candidato_exceso_min
                and cola_binomial_negativa(m.x, esperado, dispersion_robusta(normales(m), p), p.phi_min) <= p.candidato_alfa
                and repite
            ):
                candidatos.append(MesAlto(m.mes, k, "medido", nombres.get(m.mes, ()), k))
    candidatos.sort(key=lambda c: c.mes)
    if not (aplicados or candidatos or no_validados or sin_factor):
        return None

    def alza(anio: int, mes: int, campo: str) -> float | None:
        valores = [float(getattr(a, campo)) for f, a in aplicados if f.en(anio) == mes]
        return max(valores) if valores else None

    reemplazos: dict[tuple[int, int], float] = {}
    for m in demanda.meses:
        k_desc = alza(m.anio, m.mes, "descuento")
        if k_desc is not None and m.h_disp and m.dd is not None:
            # Nunca por sobre la DD_m ya recortada: marcar un mes no puede comprar más que no marcarlo.
            reemplazos[(m.anio, m.mes)] = min(m.dd, _por_dia(m) / k_desc)
    ms = media_y_sigma(demanda, clase_frecuencia, h_medio, p_demanda, reemplazos=reemplazos)
    n_media = p_demanda.ventana_media_ab_meses if clase_frecuencia in ("F-A", "F-B") else p_demanda.ventana_cd_meses
    en_media = tuple(sorted({m.mes for m in demanda.ultimos(n_media) if (m.anio, m.mes) in reemplazos}))
    suma = 0.0
    contados = 0
    d = cal.siguiente_habil(fecha_datos + timedelta(days=1))
    hasta: date | None = None
    en_pedido: set[int] = set()
    while contados < pi:
        k_dia = alza(d.year, d.month, "factor")
        suma += k_dia if k_dia is not None else 1.0
        if k_dia is not None:
            en_pedido.add(d.month)
        hasta = d
        contados += 1
        d = cal.siguiente_habil(d + timedelta(days=1))
    dd_pedido = ms.dd * suma / contados if contados else ms.dd
    return TemporadaAlta(
        tuple(a for _, a in aplicados), tuple(candidatos), tuple(no_validados), tuple(sin_factor), ms.dd, ms.sigma_mensual,
        dd_pedido, hasta, tuple(sorted(en_pedido)), en_media, nombres,
    )  # fmt: skip


def preguntas(t: TemporadaAlta, producto: str) -> list[str]:
    """Lo que Abastín le pregunta a la persona, tal cual (Abastín no calcula ni reescribe estos números)."""
    fechas = t.nombres
    salida = []
    for c in t.candidatos:
        salida.append(
            f"¿{producto} se vende más en {nombre_meses([c.mes], fechas)}? El año pasado vendiste "
            f"{_veces(c.factor)} que en un mes normal. Si me lo confirmas, lo compro antes."
        )
    if t.sin_factor:
        salida.append(
            f"Marcaste {nombre_meses(t.sin_factor, fechas)} como mes fuerte de {producto}, pero todavía no tengo un año de "
            "ventas para medirlo. ¿Cuántas veces más vendes en esos meses que en un mes normal?"
        )
    if t.no_validados:
        salida.append(
            f"Marcaste {nombre_meses(t.no_validados, fechas)} como mes fuerte de {producto}, pero tus ventas del año pasado "
            "no lo muestran. ¿Sigue siendo así? Si no, quita la marca."
        )
    return salida


def _veces(factor: float) -> str:
    redondeado = round(factor, 1)
    texto = f"{redondeado:.1f}".replace(".", ",").removesuffix(",0")
    return f"{texto} veces lo"


def a_dict(t: TemporadaAlta | None, producto: str) -> dict[str, Any] | None:
    """La parte de la fila de resultado (serializable)."""
    if t is None:
        return None

    def mes(m: MesAlto) -> dict[str, Any]:
        return {"mes": m.mes, "factor": m.factor, "descuento": m.descuento, "fuente": m.fuente, "fechas": list(m.fechas)}

    fechas: dict[int, tuple[str, ...]] = dict(t.nombres)
    for m in (*t.aplicados, *t.candidatos):
        if m.fechas:
            fechas[m.mes] = m.fechas
    usados = {*(x.mes for x in (*t.aplicados, *t.candidatos)), *t.no_validados, *t.sin_factor, *t.meses_en_pedido,
              *t.meses_en_media}  # fmt: skip
    return {
        "aplicados": [mes(m) for m in t.aplicados],
        "candidatos": [mes(m) for m in t.candidatos],
        "no_validados": list(t.no_validados),
        "sin_factor": list(t.sin_factor),
        "dd_base": t.dd_base,
        "sigma_base": t.sigma_base,
        "dd_pedido": t.dd_pedido,
        "hasta": t.hasta,
        "meses_en_pedido": list(t.meses_en_pedido),
        "meses_en_media": list(t.meses_en_media),
        "preguntas": preguntas(t, producto),
        "fechas": {str(m): list(fechas[m]) for m in sorted(usados) if fechas.get(m)},
    }
