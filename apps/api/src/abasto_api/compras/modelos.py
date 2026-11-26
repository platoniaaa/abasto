"""Selector de modelo con vista previa (confianza T4): ver qué pasaría con cada modelo y elegir uno, con registro.

- `vista_previa_modelos` corre el motor sobre los datos de hoy (como `servicio.filas_de_prueba`, sin guardar nada ni dejar
  avisos de cupo) para los productos elegidos, los de un proveedor o los de un segmento, y devuelve por modelo la cantidad,
  el monto y los días de cobertura. Abasto calcula: todos los números salen de `abasto_motor.vista_modelos`.
- `elegir_modelo` guarda la decisión de la persona en `politica_asignada` (origen `usuario`, con auditoría) por las rutas de
  `politicas`: si ya hay una regla de ese alcance, solo cambia el modo y conserva nivel de servicio, piso, mínimo fijo y
  revisión. Volver al del motor deja el modo en blanco, o borra la regla si no le queda nada fijado; el mínimo fijo era de ese
  modelo, así que al volver se borra también.
- Mínimo fijo: la persona puede escribir las unidades. Si no, se guarda el que mostró la vista previa; cuando lo calculó Abasto
  (no es su mínimo ni su piso) queda bajo los topes de seguridad y con fecha de revisión (`minimo_fijo_revision_dias_corridos`).
"""

import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.compras import hilos, motor_entrada, politicas, servicio
from abasto_api.compras.configuracion_motor import completos
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_motor.arbol import TEXTO_MODO
from abasto_motor.explicacion import n as numero_es
from abasto_motor.reposicion import Parametros
from abasto_motor.vista_modelos import LIMITE_PRODUCTOS, MODOS, PIE_VISTA_PREVIA, OpcionModelo, VistaFila, vista_previa

Alcance = Literal["producto", "proveedor", "segmento"]
LEYENDA_APROBACION: Final = "Abasto sugiere, tú decides: nada se pide sin tu aprobación."
TEXTO_VOLVER: Final = "Volviste al modelo que sugiere Abasto."


def motivo_por_defecto(modo: str | None) -> str:
    return TEXTO_VOLVER if modo is None else f"Elegiste el modelo {TEXTO_MODO[modo]} viendo la vista previa."


def confirmacion(modo: str | None, alcance: Alcance, n: int, sin_cambio: int = 0) -> str:
    """El texto que confirma la elección (spec T4). `sin_cambio`: en un grupo, los productos que siguen como estaban."""
    if modo is None:
        return "Listo: vuelve a mandar el modelo que sugiere Abasto."
    if alcance == "producto" and n == 1:
        quien = "este producto usa"
    elif alcance == "producto":
        quien = f"estos {n} productos usan"
    else:
        quien = "los productos de este proveedor usan" if alcance == "proveedor" else "los productos de este grupo usan"
    salvo = ""
    if sin_cambio and alcance != "producto":
        cuantos = "1 que sigue como estaba" if sin_cambio == 1 else f"{sin_cambio} que siguen como estaban"
        salvo = f", salvo {cuantos} (tienen su propia regla o este modelo no les aplica)"
    return f"Desde ahora {quien} {TEXTO_MODO[modo]}{salvo}. Queda registrado que lo decidiste tú."


@dataclass(frozen=True)
class Seleccion:
    alcance: Alcance
    producto_ids: tuple[UUID, ...] = ()
    proveedor_id: UUID | None = None
    segmento: str | None = None


def _error(mensaje: str) -> ErrorAbasto:
    return ErrorAbasto(CodigoError.VALIDACION, mensaje=mensaje)


async def _comprobar(sesion: AsyncSession, s: Seleccion) -> dict[UUID, str]:
    """Que lo elegido exista en la empresa del contexto (la RLS esconde lo de otra: 404). Devuelve id → código."""
    if s.alcance == "producto":
        if not s.producto_ids:
            raise _error("Elige al menos un producto.")
        if len(set(s.producto_ids)) > LIMITE_PRODUCTOS:
            raise _error(f"La vista previa llega hasta {LIMITE_PRODUCTOS} productos: elige menos.")
        filas = await sesion.execute(
            text("SELECT id, codigo FROM abasto.producto WHERE id = ANY(:ids) AND eliminado_en IS NULL"),
            {"ids": list(set(s.producto_ids))},
        )
        codigos = {UUID(str(f.id)): str(f.codigo) for f in filas}
        if len(codigos) != len(set(s.producto_ids)):
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        return codigos
    if s.alcance == "proveedor":
        fila = (
            await sesion.execute(
                text("SELECT id, codigo FROM abasto.proveedor WHERE id = :id AND eliminado_en IS NULL"), {"id": s.proveedor_id}
            )
        ).first()
        if s.proveedor_id is None or fila is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO)
        return {UUID(str(fila.id)): str(fila.codigo)}
    if not politicas.SEGMENTO.match((s.segmento or "").strip().upper()):
        raise _error("El segmento es CRITICO o F?_V? (por ejemplo FA_VA).")
    return {}


async def _filas(sesion: AsyncSession, s: Seleccion) -> tuple[list[VistaFila], dict[str, str]]:
    """El motor para lo elegido, sin guardar nada: la configuración vigente y el nivel de servicio de la última corrida."""
    hay_ventas = (await sesion.execute(text("SELECT EXISTS (SELECT 1 FROM abasto.venta)"))).scalar_one()
    if not hay_ventas:
        raise _error("Sube la planilla de ventas para ver qué pasaría con cada modelo.")
    ultima = await servicio.corrida_vigente(sesion)
    nivel = float(ultima.nivel_servicio) if ultima is not None else Parametros().nivel_servicio
    base = (await sesion.execute(servicio._ITEMS)).all()  # noqa: SLF001 -- la misma foto de entrada que el cálculo
    vigente = await motor_entrada.configuracion_vigente(sesion)
    await servicio.ampliar_espera_del_calculo(sesion)
    # Con los parámetros vigentes explícitos, `leer_entrada` solo lee el límite de productos: no deja el aviso de cupo.
    entrada = await motor_entrada.leer_entrada(sesion, list(base), nivel, {} if vigente is None else vigente[1])
    filas = await hilos.en_hilo(
        "motor",
        vista_previa,
        entrada,
        producto_ids=[str(p) for p in s.producto_ids] if s.alcance == "producto" else None,
        proveedor_id=str(s.proveedor_id) if s.alcance == "proveedor" else None,
        segmento_codigo=(s.segmento or "").strip().upper() if s.alcance == "segmento" else None,
        alcance=s.alcance,
    )
    if len({f.producto_id for f in filas}) > LIMITE_PRODUCTOS:
        raise _error(
            f"Este grupo tiene más de {LIMITE_PRODUCTOS} productos y la vista previa llega hasta ahí: elige un grupo más chico."
        )
    return filas, dict(entrada.nombres_sucursal)


def _opcion_salida(o: OpcionModelo) -> dict[str, Any]:
    return {
        "modo": o.modo,
        "texto_modo": TEXTO_MODO[o.modo],
        "sugerido": o.sugerido,
        "monto_clp": round(o.monto_clp),
        "cobertura_dias_habiles": None if o.cobertura_dias_habiles is None else round(o.cobertura_dias_habiles, 1),
        "cobertura_dias_corridos": None if o.cobertura_dias_corridos is None else round(o.cobertura_dias_corridos, 1),
        "motivo": o.motivo,
        "es_actual": o.es_actual,
        "es_del_motor": o.es_del_motor,
        "bloqueado": o.bloqueado,
        "minimo_fijo": o.minimo_fijo,
        "nota": o.nota,
        "es_provisional": o.es_provisional,
    }


def _agregado(filas: list[VistaFila]) -> list[dict[str, Any]]:
    """Por modelo: suma de unidades y de monto, cobertura mediana, y en cuántas filas es el actual, el del motor o no aplica."""
    salida = []
    for i, modo in enumerate(MODOS):
        opciones = [f.opciones[i] for f in filas]
        assert all(o.modo == modo for o in opciones)
        coberturas = [o.cobertura_dias_habiles for o in opciones if o.cobertura_dias_habiles is not None]
        corridos = [o.cobertura_dias_corridos for o in opciones if o.cobertura_dias_corridos is not None]
        bloqueadas = [o for o in opciones if o.bloqueado]
        notas = list(dict.fromkeys(o.nota for o in opciones if o.nota))
        n_actual = sum(o.es_actual for o in opciones)
        n_motor = sum(o.es_del_motor for o in opciones)
        bloqueado = None
        if bloqueadas:
            texto = str(bloqueadas[0].bloqueado)
            bloqueado = texto if len(bloqueadas) == len(opciones) else f"En {len(bloqueadas)} de {len(opciones)}: {texto}"
        salida.append(
            {
                "modo": modo,
                "texto_modo": TEXTO_MODO[modo],
                "sugerido": sum(o.sugerido for o in opciones),
                "monto_clp": round(sum(o.monto_clp for o in opciones)),
                "cobertura_dias_habiles": round(statistics.median(coberturas), 1) if coberturas else None,
                "cobertura_dias_corridos": round(statistics.median(corridos), 1) if corridos else None,
                "es_actual": bool(opciones) and n_actual == len(opciones),
                "es_del_motor": bool(opciones) and n_motor * 2 > len(opciones),
                "n_actual": n_actual,
                "n_del_motor": n_motor,
                "bloqueado": bloqueado,
                "todas_bloqueadas": bool(opciones) and len(bloqueadas) == len(opciones),
                "nota": notas[0] if len(notas) == 1 else None,
                "es_provisional": any(o.es_provisional for o in opciones),
            }
        )
    return salida


async def vista_previa_modelos(sesion: AsyncSession, s: Seleccion) -> dict[str, Any]:
    """La vista previa de los 5 modelos para lo elegido. No escribe nada."""
    await _comprobar(sesion, s)
    filas, nombres = await _filas(sesion, s)
    productos = {f.producto_id for f in filas}
    return {
        "alcance": s.alcance,
        "n_productos": len(productos),
        "n_filas": len(filas),
        "opciones": _agregado(filas),
        "filas": [
            {
                "producto_id": f.producto_id,
                "sucursal_id": f.sucursal_id,
                "sucursal": nombres.get(f.sucursal_id),
                "codigo": f.codigo,
                "opciones": [_opcion_salida(o) for o in f.opciones],
            }
            for f in filas
        ]
        if len(productos) == 1
        else [],
        "pie": PIE_VISTA_PREVIA,
        "leyenda": LEYENDA_APROBACION,
    }


_POLITICA_DEL_ALCANCE = text(
    """
    SELECT id, revision, modo, csl_objetivo, piso, minimo_fijo FROM abasto.politica_asignada
     WHERE eliminado_en IS NULL AND alcance = :alcance AND sucursal_id IS NULL
       AND producto_id IS NOT DISTINCT FROM CAST(:producto AS uuid)
       AND proveedor_id IS NOT DISTINCT FROM CAST(:proveedor AS uuid)
       AND segmento_codigo IS NOT DISTINCT FROM CAST(:segmento AS text)
     FOR UPDATE
    """
)


def _minimo_de(filas: list[VistaFila], producto: str, indice: int) -> tuple[Decimal | None, bool]:
    """Las unidades de mínimo fijo que mostró la vista previa (con varias sucursales, la mayor: no deja corta a ninguna) y si
    las calculó Abasto."""
    opciones = [f.opciones[indice] for f in filas if f.producto_id == producto]
    numeros = [o.minimo_fijo for o in opciones if o.minimo_fijo is not None]
    calculado = any(o.minimo_lo_calcula_abasto for o in opciones)
    return (Decimal(str(max(numeros))) if numeros else None), calculado


async def _revisar_minimo_en(sesion: AsyncSession) -> datetime:
    vigente = await motor_entrada.configuracion_vigente(sesion)
    dias = int(completos(None if vigente is None else vigente[1]).get("minimo_fijo_revision_dias_corridos", 90))
    return datetime.now(UTC) + timedelta(days=dias)


async def elegir_modelo(
    sesion: AsyncSession,
    s: Seleccion,
    modo: str | None,
    motivo: str | None,
    *,
    confirmar_cobertura: bool = False,
    minimo_fijo: Decimal | None = None,
) -> dict[str, Any]:
    """Guarda el modelo que eligió la persona (o vuelve al del motor con `modo=None`), todo en la transacción de la ruta.

    `minimo_fijo`: las unidades que escribió la persona (solo con el modelo mínimo fijo, producto por producto).
    """
    if modo is not None and modo not in MODOS:
        raise _error("Ese modelo no existe.")
    if minimo_fijo is not None and (modo != "minimo_fijo" or s.alcance != "producto"):
        raise _error("Las unidades del mínimo van solo con el modelo mínimo fijo, producto por producto.")
    if minimo_fijo is not None and minimo_fijo <= 0:
        raise _error("El mínimo fijo debe ser mayor que cero.")
    codigos = await _comprobar(sesion, s)
    texto = (motivo or "").strip() or motivo_por_defecto(modo)
    filas: list[VistaFila] = []
    omitidos: set[str] = set()
    sin_cambio = 0
    calculados: list[Decimal] = []
    if modo is not None:
        filas, _ = await _filas(sesion, s)
        indice = MODOS.index(modo)
        por_producto: dict[str, list[OpcionModelo]] = defaultdict(list)
        for f in filas:
            por_producto[f.producto_id].append(f.opciones[indice])
        bloqueadas = {p: ops for p, ops in por_producto.items() if all(o.bloqueado for o in ops)}
        if por_producto and len(bloqueadas) == len(por_producto):
            raise _error(str(next(iter(bloqueadas.values()))[0].bloqueado))
        # En una selección de varios, el producto al que el modelo no aplica (p. ej. descontinuado) queda como estaba.
        omitidos = set(bloqueadas) if s.alcance == "producto" else set()
        sin_cambio = len(bloqueadas)
    objetivos: list[dict[str, Any]]
    if s.alcance == "producto":
        objetivos = [{"producto": p, "proveedor": None, "segmento": None, "codigo": codigos[p]} for p in sorted(codigos)]
    elif s.alcance == "proveedor":
        proveedor = next(iter(codigos))
        objetivos = [{"producto": None, "proveedor": proveedor, "segmento": None, "codigo": codigos[proveedor]}]
    else:
        objetivos = [{"producto": None, "proveedor": None, "segmento": (s.segmento or "").strip().upper(), "codigo": None}]
    cambiadas = 0
    for o in objetivos:
        if str(o["producto"]) in omitidos:
            continue
        actual = (
            await sesion.execute(
                _POLITICA_DEL_ALCANCE,
                {"alcance": s.alcance, "producto": o["producto"], "proveedor": o["proveedor"], "segmento": o["segmento"]},
            )
        ).first()
        minimo = minimo_fijo
        revisar_en = None
        if modo == "minimo_fijo" and minimo is None and (actual is None or not actual.minimo_fijo):
            minimo, calculado = _minimo_de(filas, str(o["producto"]), MODOS.index(modo))
            if calculado and minimo is not None:
                # No lo fijó la persona: queda bajo los topes de hoy y con fecha para revisarlo cuando cambie la venta.
                revisar_en = await _revisar_minimo_en(sesion)
                calculados.append(minimo)
        if modo is None:
            if actual is None or actual.modo is None:
                continue
            # El mínimo fijo es de ese modelo: al volver al de Abasto no queda guardado para reusarlo más adelante.
            sin_minimo = actual.modo == "minimo_fijo" or actual.minimo_fijo is None
            if actual.csl_objetivo is None and actual.piso is None and sin_minimo:
                await politicas.borrar(sesion, actual.id, int(actual.revision))
            else:
                volver: dict[str, Any] = {"modo": None, "motivo": texto}
                if actual.modo == "minimo_fijo":
                    volver["minimo_fijo"] = None
                await politicas.cambiar(sesion, actual.id, int(actual.revision), volver)
            cambiadas += 1
            continue
        if actual is None:
            datos = politicas.DatosPolitica(
                alcance=s.alcance,
                producto_codigo=o["codigo"] if s.alcance == "producto" else None,
                proveedor_codigo=o["codigo"] if s.alcance == "proveedor" else None,
                segmento_codigo=o["segmento"],
                modo=modo,
                minimo_fijo=minimo,
                revisar_en=revisar_en,
                motivo=texto,
                confirmar_cobertura=confirmar_cobertura,
            )
            await politicas.crear(sesion, datos)
        else:
            cambios: dict[str, Any] = {"modo": modo, "motivo": texto, "confirmar_cobertura": confirmar_cobertura}
            if minimo is not None:
                cambios["minimo_fijo"] = minimo
            if revisar_en is not None:
                cambios["revisar_en"] = revisar_en
            # La persona ve en la vista previa lo que cubre el piso o el mínimo que queda: si pasa la alerta, lo confirma.
            if s.alcance == "producto" and not confirmar_cobertura:
                d = politicas.DatosPolitica(
                    alcance="producto", piso=actual.piso, minimo_fijo=minimo if minimo is not None else actual.minimo_fijo
                )
                await politicas.revisar_cobertura(sesion, o["producto"], None, d)
            await politicas.cambiar(sesion, actual.id, int(actual.revision), cambios)
        cambiadas += 1
    mensaje = confirmacion(modo, s.alcance, len(objetivos) - len(omitidos), sin_cambio)
    if len(calculados) == 1:
        mensaje += f" El mínimo de {numero_es(float(calculados[0]))} u. lo calculé con tu venta de hoy: revísalo si cambia."
    elif calculados:
        mensaje += " Los mínimos los calculé con tu venta de hoy: revísalos si cambia la venta."
    return {"cambiadas": cambiadas, "mensaje": mensaje}
