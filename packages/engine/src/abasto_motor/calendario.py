"""Base de tiempo en días hábiles por sucursal (03 §3.2, RF-MOT-010 a RF-MOT-013).

El día hábil sigue la regla de 02 RF-DAT-023.CA1, gana la primera que aplica:

    (1) día especial de la sucursal en d; (2) día especial de toda la empresa en d  (cerrado: no hábil; abierto: hábil)
    (3) feriado irrenunciable: no hábil
    (4) otro feriado (nacional o regional): no hábil, salvo que la sucursal abra los feriados
    (5) hábil si el día de la semana está entre los de atención

Los feriados llegan ya filtrados para la sucursal (RF-MOT-010.CA2): nacionales e irrenunciables, y los regionales de su
región y comuna (`feriados_de_sucursal`).

    dh(a, b)              = días hábiles d con a < d ≤ b (0 si b ≤ a)                          [días hábiles]
    sumar_habiles(a, n)   = el día hábil d con dh(a, d) = n
    H_m                   = días hábiles del mes m;  H_m^disp, los del mes desde la primera disponibilidad
    H_año                 = Σ H_m de los 12 meses cerrados que terminan en el último mes cerrado a la fecha D
    H̄                     = H_año / 12
    duración(a, b)        = dh(siguiente_habil(a), siguiente_habil(b))                         (RF-MOT-012)

Oportunidades de pedido (RF-MOT-013): o1 = primera oportunidad posterior a D, o2 = la siguiente;
E = dh(D, o1) − 1 y R = dh(o1, o2). Sin días de pedido: R = 5 y E = 0 en el modo periódico; en mínimo-máximo R = 1 y E = 0.
"""

import calendar as _cal
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Final

LUNES_A_VIERNES: Final = frozenset({0, 1, 2, 3, 4})
"""`calendario_dias_semana_defecto` (03 §3.16): lunes a viernes, con `date.weekday()` (0 = lunes)."""
TIPOS_FERIADO: Final = frozenset({"nacional", "irrenunciable", "regional"})
_MAX_DIAS_BUSQUEDA: Final = 3660
"""Tope de búsqueda de un día hábil: diez años. Un calendario sin ningún día de atención no tiene días hábiles."""


@dataclass(frozen=True)
class Feriado:
    fecha: date
    tipo: str
    region_codigo: str | None = None
    comuna: str | None = None


def feriados_de_sucursal(feriados: Iterable[Feriado], region_codigo: str | None, comuna: str | None = None) -> dict[date, str]:
    """Los feriados que aplican a una sucursal (RF-DAT-021.CA2): nacionales e irrenunciables siempre; los regionales de su
    región, y de su comuna cuando el feriado la indica. Si dos aplican el mismo día, gana el irrenunciable."""
    salida: dict[date, str] = {}
    for f in feriados:
        if f.tipo not in TIPOS_FERIADO:
            raise ValueError(f"tipo de feriado desconocido: {f.tipo}")
        if f.tipo == "regional" and (f.region_codigo != region_codigo or (f.comuna is not None and f.comuna != comuna)):
            continue
        if salida.get(f.fecha) != "irrenunciable":
            salida[f.fecha] = f.tipo
    return salida


@dataclass(frozen=True)
class Calendario:
    """El calendario de una sucursal. `dias_especiales_*`: fecha → es_cerrado."""

    dias_semana: frozenset[int] = LUNES_A_VIERNES
    feriados: Mapping[date, str] = field(default_factory=dict)
    abre_feriados: bool = False
    dias_especiales_sucursal: Mapping[date, bool] = field(default_factory=dict)
    dias_especiales_empresa: Mapping[date, bool] = field(default_factory=dict)
    anios_con_feriados: frozenset[int] | None = None
    """Los años con feriados cargados; `None` si no se informa. Un año fuera de la lista da CALENDARIO_INCOMPLETO."""

    def es_habil(self, d: date) -> bool:
        if d in self.dias_especiales_sucursal:
            return not self.dias_especiales_sucursal[d]
        if d in self.dias_especiales_empresa:
            return not self.dias_especiales_empresa[d]
        tipo = self.feriados.get(d)
        if tipo == "irrenunciable":
            return False
        if tipo is not None and not self.abre_feriados:
            return False
        return d.weekday() in self.dias_semana

    def siguiente_habil(self, d: date) -> date:
        """d si es hábil; si no, el primer día hábil posterior."""
        for i in range(_MAX_DIAS_BUSQUEDA):
            dia = d + timedelta(days=i)
            if self.es_habil(dia):
                return dia
        raise ValueError("el calendario no tiene días hábiles")

    def dh(self, a: date, b: date) -> int:
        """Días hábiles d con a < d ≤ b; 0 si b ≤ a."""
        if b <= a:
            return 0
        return sum(1 for i in range(1, (b - a).days + 1) if self.es_habil(a + timedelta(days=i)))

    def sumar_habiles(self, a: date, n: int) -> date:
        """El día hábil d con dh(a, d) = n (con n negativo, el d con dh(d, a) = −n); con n = 0, a."""
        if n == 0:
            return a
        if n > 0:
            dia, contados = a, 0
            for _ in range(_MAX_DIAS_BUSQUEDA * n):
                dia += timedelta(days=1)
                if self.es_habil(dia):
                    contados += 1
                    if contados == n:
                        return dia
            raise ValueError("el calendario no tiene días hábiles")
        # Hacia atrás: d es el día hábil con exactamente −n días hábiles en (d, a].
        dia, contados = a, 0
        for _ in range(_MAX_DIAS_BUSQUEDA * -n):
            if self.es_habil(dia):
                contados += 1
                if contados == -n + 1:
                    return dia
            dia -= timedelta(days=1)
        raise ValueError("el calendario no tiene días hábiles")

    def duracion(self, a: date, b: date) -> int:
        """Duración entre dos fechas en días hábiles (RF-MOT-012.CA1)."""
        return self.dh(self.siguiente_habil(a), self.siguiente_habil(b))

    def dias_habiles_mes(self, anio: int, mes: int, desde: date | None = None) -> int:
        """H_m; con `desde`, H_m^disp: solo los días del mes desde esa fecha."""
        ultimo = _cal.monthrange(anio, mes)[1]
        inicio = date(anio, mes, 1)
        if desde is not None and desde > inicio:
            inicio = desde
        fin = date(anio, mes, ultimo)
        if inicio > fin:
            return 0
        return sum(1 for i in range((fin - inicio).days + 1) if self.es_habil(inicio + timedelta(days=i)))

    def h_anio(self, fecha_datos: date) -> int:
        """H_año: los 12 meses cerrados que terminan en el último mes cerrado a la fecha de datos."""
        return sum(self.dias_habiles_mes(a, m) for a, m in meses_cerrados(fecha_datos, 12))

    def h_medio(self, fecha_datos: date) -> float:
        return self.h_anio(fecha_datos) / 12

    def calendario_incompleto(self, desde: date, hasta: date) -> bool:
        """Verdadero si algún año entre las dos fechas no tiene feriados cargados (RF-MOT-010.CA4)."""
        if self.anios_con_feriados is None:
            return False
        return any(a not in self.anios_con_feriados for a in range(desde.year, hasta.year + 1))


def ultimo_dia(anio: int, mes: int) -> date:
    return date(anio, mes, _cal.monthrange(anio, mes)[1])


def mes_cerrado(anio: int, mes: int, fecha_datos: date) -> bool:
    """Un mes está cerrado cuando su último día es la fecha de datos o anterior."""
    return ultimo_dia(anio, mes) <= fecha_datos


def ultimo_mes_cerrado(fecha_datos: date) -> tuple[int, int]:
    if mes_cerrado(fecha_datos.year, fecha_datos.month, fecha_datos):
        return fecha_datos.year, fecha_datos.month
    return mes_anterior(fecha_datos.year, fecha_datos.month)


def mes_anterior(anio: int, mes: int) -> tuple[int, int]:
    return (anio - 1, 12) if mes == 1 else (anio, mes - 1)


def sumar_meses(anio: int, mes: int, n: int) -> tuple[int, int]:
    total = anio * 12 + (mes - 1) + n
    return total // 12, total % 12 + 1


def meses_cerrados(fecha_datos: date, n: int) -> list[tuple[int, int]]:
    """Los n últimos meses cerrados, del más antiguo al más nuevo."""
    anio, mes = ultimo_mes_cerrado(fecha_datos)
    return [sumar_meses(anio, mes, -i) for i in range(n - 1, -1, -1)]


def sumar_meses_fecha(d: date, n: int) -> date:
    anio, mes = sumar_meses(d.year, d.month, n)
    return date(anio, mes, min(d.day, _cal.monthrange(anio, mes)[1]))


@dataclass(frozen=True)
class Revision:
    """Oportunidades de pedido de un proveedor para una sucursal (RF-MOT-013)."""

    o1: date
    o2: date | None
    espera: int
    """E [días hábiles]."""
    revision: int
    """R [días hábiles]."""
    por_defecto: bool
    """Verdadero si R salió de `revision_defecto_dias_habiles` porque el proveedor no tiene días de pedido."""


def oportunidades(
    cal: Calendario,
    fecha_datos: date,
    *,
    dias_semana: frozenset[int] | None = None,
    cada_dias_habiles: int | None = None,
    ancla: date | None = None,
    minimo_maximo: bool = False,
    revision_defecto: int = 5,
) -> Revision:
    """o1, o2, E y R (RF-MOT-013). `dias_semana` con `date.weekday()`; `ancla`, el envío de la última OC enviada."""
    if minimo_maximo:
        o1 = cal.siguiente_habil(fecha_datos + timedelta(days=1))
        return Revision(o1, cal.siguiente_habil(o1 + timedelta(days=1)), 0, 1, False)
    if cada_dias_habiles:
        base = ancla if ancla is not None else cal.siguiente_habil(fecha_datos + timedelta(days=1))
        o1 = base if base > fecha_datos else _siguiente_ciclo(cal, base, cada_dias_habiles, fecha_datos)
        o2 = cal.sumar_habiles(o1, cada_dias_habiles)
        return Revision(o1, o2, cal.dh(fecha_datos, o1) - 1, cal.dh(o1, o2), False)
    if dias_semana:
        o1 = _siguiente_dia_semana(cal, fecha_datos, dias_semana)
        o2 = _siguiente_dia_semana(cal, o1, dias_semana)
        return Revision(o1, o2, cal.dh(fecha_datos, o1) - 1, cal.dh(o1, o2), False)
    o1 = cal.siguiente_habil(fecha_datos + timedelta(days=1))
    return Revision(o1, cal.sumar_habiles(o1, revision_defecto), 0, revision_defecto, True)


def _siguiente_dia_semana(cal: Calendario, desde: date, dias: frozenset[int]) -> date:
    for i in range(1, _MAX_DIAS_BUSQUEDA):
        d = desde + timedelta(days=i)
        if d.weekday() in dias and cal.es_habil(d):
            return d
    raise ValueError("el proveedor no tiene días de pedido hábiles")


def _siguiente_ciclo(cal: Calendario, ancla: date, n: int, fecha_datos: date) -> date:
    o = ancla
    while o <= fecha_datos:
        o = cal.sumar_habiles(o, n)
    return o


def plazo_habil_desde_corridos(cal: Calendario, desde: date, dias_corridos: int) -> int:
    """Un plazo declarado en días corridos llevado a días hábiles de la sucursal: dh(D, D + n), al menos 1 si n > 0.

    TODO(definitiva): 02 guarda `plazo_declarado_dias_habiles`; el prototipo lo carga en días corridos.
    """
    if dias_corridos <= 0:
        return 0
    return max(1, cal.dh(desde, desde + timedelta(days=dias_corridos)))
