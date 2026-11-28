"""Meses fuertes de los productos que se venden todo el año (decisión del fundador del 26-11-2026; spec 2026-11-27-temporadas).

Un producto de todo el año puede vender más en algunos meses (pipeño en septiembre). El motor compra antes de esos meses y no
sobrecompra después:

    base      = mediana de DD_m de los otros meses de los 12 últimos cerrados (sin censurados ni meses fuertes declarados)
    k_m       = (x_m / H_m) / base                 medido, con 12 meses o más de historia y el mes no censurado
    declarado → k_m ≥ factor_validado_min: se usa k_m (tope factor_max); si no, TEMPORADA_ALTA_NO_VALIDADA
    sin medir → con factor declarado se usa (tope factor_max, TEMPORADA_ALTA_DECLARADA); sin él, TEMPORADA_ALTA_SIN_FACTOR
    candidato → no declarado, k_m ≥ factor_candidato_min y venta en ≥ meses_regulares_min de los otros 11 meses
    DD base   = la media y la σ de siempre, con cada mes fuerte usado contado como (x_m / H_m) / k_m
    DD pedido = DD base × promedio de k(mes) en los días hábiles de [D + 1; D + PI]   (k = 1 fuera de los meses fuertes)

Un candidato no cambia la cantidad: Abastín pregunta y la persona confirma. Es puro (RNF-MOT-005).
"""

import re
import statistics
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Final

from abasto_motor.calendario import Calendario, meses_cerrados
from abasto_motor.clasificacion import NOMBRE_MES
from abasto_motor.demanda import PARAMETROS_DEMANDA, Demanda, MesDemanda, ParametrosDemanda, media_y_sigma


@dataclass(frozen=True)
class FechaEspecial:
    """Una fecha especial del calendario de la empresa, por mes (la decisión es «peak por mes»)."""

    nombre: str
    mes: int


FECHAS_ESPECIALES_CHILE: Final[tuple[FechaEspecial, ...]] = (
    FechaEspecial("Vuelta a clases", 3),
    FechaEspecial("Semana Santa", 4),
    FechaEspecial("Día de la Madre", 5),
    FechaEspecial("Día del Padre", 6),
    FechaEspecial("Vacaciones de invierno", 7),
    FechaEspecial("Fiestas Patrias", 9),
    FechaEspecial("Halloween", 10),
    FechaEspecial("Navidad y Año Nuevo", 12),
)
"""El calendario de Chile por defecto; cada empresa lo edita (Semana Santa cae en marzo o abril según el año)."""

MAX_FECHAS: Final = 30
LARGO_NOMBRE_MAX: Final = 60
FACTOR_DECLARADO_MIN: Final = 1.1
FACTOR_DECLARADO_MAX: Final = 10.0


@dataclass(frozen=True)
class ParametrosAlta:
    factor_candidato_min: float = 1.5
    factor_validado_min: float = 1.2
    factor_max: float = 4.0
    meses_regulares_min: int = 8
    historia_min_meses: int = 12


PARAMETROS_ALTA: Final = ParametrosAlta()


@dataclass(frozen=True)
class MesAlto:
    mes: int
    factor: float
    fuente: str
    """`medido` (con las ventas del año pasado) o `declarado` (lo que dijo la persona)."""
    fechas: tuple[str, ...]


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


def fechas_por_mes(fechas: Iterable[FechaEspecial]) -> dict[int, tuple[str, ...]]:
    salida: dict[int, list[str]] = {}
    for f in fechas:
        salida.setdefault(f.mes, []).append(f.nombre)
    return {m: tuple(n) for m, n in salida.items()}


def nombre_meses(meses: Sequence[int], fechas: Mapping[int, Sequence[str]]) -> str:
    """«septiembre (Fiestas Patrias) y diciembre»."""
    partes = [NOMBRE_MES[m - 1] + (f" ({', '.join(fechas[m])})" if fechas.get(m) else "") for m in meses]
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]


def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _normalizar(texto: str) -> str:
    return re.sub(r"[^a-z0-9]", "", _sin_tildes(texto))


_FACTOR = re.compile(r"\(?\s*x\s*(\d+(?:[.,]\d+)?)\s*\)?", re.IGNORECASE)


def leer_meses(texto: str, fechas: Sequence[FechaEspecial]) -> tuple[tuple[int, ...], float | None]:
    """Los meses fuertes y el factor de «sep, dic x2», «Fiestas Patrias (x 1,5)» o «9 y 12».

    Los nombres se buscan sin tildes ni mayúsculas en `fechas` y en los meses (basta el comienzo, de 3 letras o más). Lanza
    `ValueError` con un mensaje para la persona si algo no se entiende.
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
    for f in sorted(fechas, key=lambda f: -len(f.nombre)):
        nombre = re.escape(" ".join(_sin_tildes(f.nombre).split()))
        texto = re.sub(rf"(?<![a-z0-9]){nombre}(?![a-z0-9])", f", {f.mes} ,", texto)
    meses: list[int] = []
    for parte in re.split(r"[,;/]|\s+y\s+|\s+e\s+", texto):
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
    if not meses:
        raise ValueError("faltan los meses: escribe por ejemplo «sep» o «Fiestas Patrias»")
    return tuple(sorted(meses)), factor


def _ventana(demanda: Demanda, fecha_datos: date, n: int) -> list[MesDemanda]:
    ventana = set(meses_cerrados(fecha_datos, n))
    return [m for m in demanda.meses if (m.anio, m.mes) in ventana]


def _medir(meses12: Sequence[MesDemanda], declarados: frozenset[int]) -> tuple[dict[int, float], dict[int, int]]:
    """k_m de cada mes medible y en cuántos de los otros meses hubo venta."""
    factores: dict[int, float] = {}
    con_venta: dict[int, int] = {}
    for m in meses12:
        if m.censurado or not m.h_disp:
            continue
        otros = [o for o in meses12 if o is not m]
        bases = [o.dd for o in otros if o.dd is not None and not o.censurado and o.mes not in declarados]
        base = statistics.median(bases) if bases else 0.0
        if base <= 0:
            continue
        factores[m.mes] = max(0.0, m.x) / m.h_disp / base
        con_venta[m.mes] = sum(1 for o in otros if o.d > 0)
    return factores, con_venta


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
    factor_declarado: float | None = None,
    fechas: Sequence[FechaEspecial] = FECHAS_ESPECIALES_CHILE,
    p_demanda: ParametrosDemanda = PARAMETROS_DEMANDA,
    p: ParametrosAlta = PARAMETROS_ALTA,
) -> TemporadaAlta | None:
    """Los meses fuertes de un producto de todo el año; `None` si no hay nada que decir."""
    marcados = frozenset(declarados)
    por_mes = fechas_por_mes(fechas)
    meses12 = _ventana(demanda, fecha_datos, 12)
    medible = historia_meses >= p.historia_min_meses and len(meses12) == 12
    factores, con_venta = _medir(meses12, marcados) if medible else ({}, {})
    aplicados: list[MesAlto] = []
    no_validados: list[int] = []
    sin_factor: list[int] = []
    for mes in sorted(marcados):
        if mes in factores:
            if factores[mes] >= p.factor_validado_min:
                aplicados.append(MesAlto(mes, min(factores[mes], p.factor_max), "medido", por_mes.get(mes, ())))
            else:
                no_validados.append(mes)
        elif factor_declarado is not None:
            aplicados.append(MesAlto(mes, min(max(factor_declarado, 1.0), p.factor_max), "declarado", por_mes.get(mes, ())))
        else:
            sin_factor.append(mes)
    candidatos = tuple(
        MesAlto(mes, k, "medido", por_mes.get(mes, ()))
        for mes, k in sorted(factores.items())
        if mes not in marcados and k >= p.factor_candidato_min and con_venta[mes] >= p.meses_regulares_min
    )
    if not (aplicados or candidatos or no_validados or sin_factor):
        return None
    k = {m.mes: m.factor for m in aplicados}
    reemplazos = {
        (m.anio, m.mes): max(0.0, m.x) / m.h_disp / k[m.mes] for m in demanda.meses if m.mes in k and m.h_disp
    }  # fmt: skip
    ms = media_y_sigma(demanda, clase_frecuencia, h_medio, p_demanda, reemplazos=reemplazos)
    n_media = p_demanda.ventana_media_ab_meses if clase_frecuencia in ("F-A", "F-B") else p_demanda.ventana_cd_meses
    en_media = tuple(sorted({m.mes for m in demanda.ultimos(n_media) if (m.anio, m.mes) in reemplazos}))
    suma = 0.0
    contados = 0
    d = cal.siguiente_habil(fecha_datos + timedelta(days=1))
    hasta: date | None = None
    en_pedido: set[int] = set()
    while contados < pi:
        suma += k.get(d.month, 1.0)
        if d.month in k:
            en_pedido.add(d.month)
        hasta = d
        contados += 1
        d = cal.siguiente_habil(d + timedelta(days=1))
    dd_pedido = ms.dd * suma / contados if contados else ms.dd
    return TemporadaAlta(
        tuple(aplicados), candidatos, tuple(no_validados), tuple(sin_factor), ms.dd, ms.sigma_mensual, dd_pedido, hasta,
        tuple(sorted(en_pedido)), en_media,
    )  # fmt: skip


def preguntas(t: TemporadaAlta, producto: str, fechas: Mapping[int, Sequence[str]]) -> list[str]:
    """Lo que Abastín le pregunta a la persona, tal cual (Abastín no calcula ni reescribe estos números)."""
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


def a_dict(t: TemporadaAlta | None, producto: str, fechas: Mapping[int, Sequence[str]]) -> dict[str, Any] | None:
    """La parte de la fila de resultado (serializable)."""
    if t is None:
        return None

    def mes(m: MesAlto) -> dict[str, Any]:
        return {"mes": m.mes, "factor": m.factor, "fuente": m.fuente, "fechas": list(m.fechas)}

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
        "preguntas": preguntas(t, producto, fechas),
        "fechas": {
            str(m): list(fechas[m])
            for m in sorted({*(x.mes for x in (*t.aplicados, *t.candidatos)), *t.no_validados, *t.sin_factor})
            if fechas.get(m)
        },
    }
