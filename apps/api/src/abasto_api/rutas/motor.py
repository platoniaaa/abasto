"""Rutas de las entradas del motor que la empresa ingresa a mano (03 RF-MOT-076, RF-MOT-140 a RF-MOT-142; 02 RF-DAT-012).

- Políticas por alcance: ver con `motor.ver` (Administrador, Comprador y soporte); crear, cambiar y borrar con `motor.editar`
  (Administrador y soporte LE). El Encargado no ve esta pantalla (RF-MOT-076.CA1).
- Configuración del motor: igual que las políticas (RF-MOT-141.CA1). La vista previa corre el motor sin guardar nada.
- Selector de modelo (confianza T4): vista previa y elección con `motor.editar`, como las políticas que guarda.
- Equivalencias: ver con `productos.ver`; crear y borrar con `equivalencias.editar` (02 RF-DAT-140).

Como en el resto de la API, crear pide `Idempotency-Key` y cambiar o borrar pide `If-Match` con la revisión de la fila. Borrar es
`POST …/borrar` y marca `eliminado_en`.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, BeforeValidator, Field

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, contexto_de_empresa
from abasto_api.compras import configuracion_motor, equivalencias, modelos, politicas
from abasto_api.compras.planillas import ValorInvalido, leer_numero
from abasto_api.controles import dependencias_de_empresa
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.idempotencia import ClaveRegistrada, con_idempotencia
from abasto_api.permisos import Accion
from abasto_api.revision_fila import exigir_if_match

enrutador = APIRouter(tags=["motor"])

_VER = dependencias_de_empresa(Accion.MOTOR_VER)
_EDITAR = dependencias_de_empresa(Accion.MOTOR_EDITAR)
_VER_EQUIVALENCIAS = dependencias_de_empresa(Accion.PRODUCTOS_VER)
_EDITAR_EQUIVALENCIAS = dependencias_de_empresa(Accion.EQUIVALENCIAS_EDITAR)
_control = con_idempotencia(contexto_de_empresa)

_CANTIDAD = Field(ge=0, max_digits=14, decimal_places=4)


def _a_la_chilena(valor: Any) -> Any:
    """Un número escrito por una persona se lee como en las planillas: «1.000» es mil y «0,95» es 0,95 (02 RF-DAT-052)."""
    if not isinstance(valor, str) or not valor.strip():
        return None if isinstance(valor, str) else valor
    try:
        return leer_numero(valor)
    except ValorInvalido as error:
        raise ValueError(f"«{valor}» no es un número: usa punto para los miles y coma para los decimales.") from error


_NUMERO = BeforeValidator(_a_la_chilena)


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _f(valor: Any) -> float | None:
    return None if valor is None else float(valor)


class Creado(BaseModel):
    id: UUID


# Políticas


class PoliticaEntrada(ModeloEntrada):
    alcance: Annotated[str, Field(max_length=20)]
    sucursal_id: UUID | None = None
    segmento_codigo: Annotated[str | None, Field(max_length=20)] = None
    proveedor_codigo: Annotated[str | None, Field(max_length=80)] = None
    producto_codigo: Annotated[str | None, Field(max_length=80)] = None
    modo: Annotated[str | None, Field(max_length=20)] = None
    csl_objetivo: Annotated[Decimal | None, Field(max_digits=6, decimal_places=4), _NUMERO] = None
    piso: Annotated[Decimal | None, _CANTIDAD, _NUMERO] = None
    minimo_fijo: Annotated[Decimal | None, _CANTIDAD, _NUMERO] = None
    revisar_en: datetime | None = None
    motivo: Annotated[str, Field(max_length=300)] = ""
    confirmar_cobertura: bool = False


class PoliticaCambio(ModeloEntrada):
    modo: Annotated[str | None, Field(max_length=20)] = None
    csl_objetivo: Annotated[Decimal | None, Field(max_digits=6, decimal_places=4), _NUMERO] = None
    piso: Annotated[Decimal | None, _CANTIDAD, _NUMERO] = None
    minimo_fijo: Annotated[Decimal | None, _CANTIDAD, _NUMERO] = None
    revisar_en: datetime | None = None
    motivo: Annotated[str | None, Field(max_length=300)] = None
    confirmar_cobertura: bool = False


class PoliticaSalida(BaseModel):
    id: UUID
    revision: int
    alcance: str
    sucursal_id: UUID | None
    sucursal: str | None
    segmento_codigo: str | None
    proveedor_codigo: str | None
    proveedor: str | None
    producto_codigo: str | None
    producto: str | None
    modo: str | None
    csl_objetivo: float | None
    piso: float | None
    minimo_fijo: float | None
    revisar_en: datetime | None
    motivo: str
    origen: str
    actualizado_por: str | None
    actualizado_en: datetime


@enrutador.get("/politicas", dependencies=_VER)
async def listar_politicas(solicitud: Request, alcance: str | None = None) -> dict[str, list[PoliticaSalida]]:
    """Las reglas propias de la empresa, de la más específica a la más general (RF-MOT-076)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        filas = await politicas.listar(sesion, alcance)
    datos = []
    for f in filas:
        m = dict(f._mapping)
        datos.append(PoliticaSalida(**{**m, **{c: _f(m[c]) for c in ("csl_objetivo", "piso", "minimo_fijo")}}))
    return {"datos": datos}


@enrutador.post("/politicas", status_code=201, response_model=Creado, dependencies=_EDITAR)
async def crear_politica(
    solicitud: Request, _clave: Annotated[ClaveRegistrada, Depends(_control)], cuerpo: PoliticaEntrada
) -> Creado:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        nueva = await politicas.crear(sesion, politicas.DatosPolitica(**cuerpo.model_dump()))
    return Creado(id=nueva)


@enrutador.patch("/politicas/{politica_id}", status_code=204, dependencies=_EDITAR)
async def cambiar_politica(
    solicitud: Request, politica_id: UUID, revision: Annotated[int, Depends(exigir_if_match)], cuerpo: PoliticaCambio
) -> None:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await politicas.cambiar(sesion, politica_id, revision, cuerpo.model_dump(exclude_unset=True))


@enrutador.post("/politicas/{politica_id}/borrar", status_code=204, dependencies=_EDITAR)
async def borrar_politica(solicitud: Request, politica_id: UUID, revision: Annotated[int, Depends(exigir_if_match)]) -> None:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await politicas.borrar(sesion, politica_id, revision)


# Equivalencias


class EquivalenciaEntrada(ModeloEntrada):
    producto_antiguo_codigo: Annotated[str, Field(min_length=1, max_length=80)]
    producto_nuevo_codigo: Annotated[str, Field(min_length=1, max_length=80)]
    factor: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=6), _NUMERO] = Decimal(1)
    es_intercambiable: bool = False
    fecha_desde: date | None = None


class EquivalenciaSalida(BaseModel):
    id: UUID
    revision: int
    antiguo_codigo: str
    antiguo: str | None
    nuevo_codigo: str
    nuevo: str | None
    factor: float
    es_intercambiable: bool
    fecha_desde: date | None
    en_ciclo: bool
    banderas: list[str]
    actualizado_por: str | None
    actualizado_en: datetime


@enrutador.get("/equivalencias", dependencies=_VER_EQUIVALENCIAS)
async def listar_equivalencias(solicitud: Request) -> dict[str, Any]:
    """Las equivalencias vigentes; las que forman un ciclo vienen con REEMPLAZO_CICLO (03 RF-MOT-031.CA4)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        filas = await equivalencias.listar(sesion)
    datos = [EquivalenciaSalida(**{**f, "factor": float(f["factor"])}) for f in filas]
    return {"datos": datos, "en_ciclo": sum(1 for d in datos if d.en_ciclo)}


@enrutador.post("/equivalencias", status_code=201, response_model=Creado, dependencies=_EDITAR_EQUIVALENCIAS)
async def crear_equivalencia(
    solicitud: Request, _clave: Annotated[ClaveRegistrada, Depends(_control)], cuerpo: EquivalenciaEntrada
) -> Creado:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        nueva = await equivalencias.crear(sesion, equivalencias.DatosEquivalencia(**cuerpo.model_dump()))
    return Creado(id=nueva)


@enrutador.post("/equivalencias/{equivalencia_id}/borrar", status_code=204, dependencies=_EDITAR_EQUIVALENCIAS)
async def borrar_equivalencia(
    solicitud: Request, equivalencia_id: UUID, revision: Annotated[int, Depends(exigir_if_match)]
) -> None:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await equivalencias.borrar(sesion, equivalencia_id, revision)


# Configuración del motor


class ParametroSalida(BaseModel):
    clave: str
    grupo: str
    nombre: str
    unidad: str
    valor: Any
    defecto: Any
    minimo: float | None
    maximo: float | None
    entero: bool
    opciones: list[str]


class VersionSalida(BaseModel):
    version: int
    motivo: str
    creado_por: str | None
    creado_en: datetime
    cambios: list[dict[str, Any]]


class ConfiguracionSalida(BaseModel):
    version_vigente: int | None
    tiene_corrida: bool
    parametros: list[ParametroSalida]
    versiones: list[VersionSalida]


class CambioConfiguracion(ModeloEntrada):
    parametros: Annotated[dict[str, Any], Field(max_length=100)] = {}
    desde_version: Annotated[int | None, Field(ge=1)] = None


class VersionEntrada(CambioConfiguracion):
    motivo: Annotated[str, Field(min_length=3, max_length=250)]
    huella: Annotated[str | None, Field(max_length=64)] = None
    huella_datos: Annotated[str | None, Field(max_length=64)] = None
    confirmar_con_datos_nuevos: bool = False


class VersionCreada(BaseModel):
    version: int


@enrutador.get("/motor/configuracion", response_model=ConfiguracionSalida, dependencies=_VER)
async def ver_configuracion(solicitud: Request) -> ConfiguracionSalida:
    """Los parámetros vigentes con su rango y el historial con lo que cambió cada versión (RF-MOT-141)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        historial = await configuracion_motor.versiones(sesion)
        tiene_corrida = await configuracion_motor.tiene_corrida(sesion)
    vigentes = configuracion_motor.completos(historial[0].parametros if historial else None)
    salida_versiones = []
    for i, v in enumerate(historial):
        anterior = configuracion_motor.completos(historial[i + 1].parametros) if i + 1 < len(historial) else None
        cambios = (
            [] if anterior is None else configuracion_motor.diferencias(anterior, configuracion_motor.completos(v.parametros))
        )
        salida_versiones.append(
            VersionSalida(version=v.version, motivo=v.motivo, creado_por=v.creado_por, creado_en=v.creado_en, cambios=cambios)
        )
    return ConfiguracionSalida(
        version_vigente=historial[0].version if historial else None,
        tiene_corrida=tiene_corrida,
        parametros=[
            ParametroSalida(
                clave=p.clave,
                grupo=p.grupo,
                nombre=p.nombre,
                unidad=p.unidad,
                valor=vigentes[p.clave],
                defecto=p.valor_defecto(),
                minimo=p.minimo,
                maximo=p.maximo,
                entero=p.entero,
                opciones=list(p.opciones),
            )
            for p in configuracion_motor.PARAMETROS
        ],
        versiones=salida_versiones,
    )


@enrutador.post("/motor/configuracion/vista_previa", dependencies=_EDITAR)
async def vista_previa(solicitud: Request, cuerpo: CambioConfiguracion) -> dict[str, Any]:
    """Corre el motor con lo vigente y con lo propuesto sobre los mismos datos, sin guardar nada (RF-MOT-142)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return await configuracion_motor.vista_previa(sesion, cuerpo.parametros, cuerpo.desde_version)


@enrutador.post("/motor/configuracion/versiones", status_code=201, response_model=VersionCreada, dependencies=_EDITAR)
async def crear_version(
    solicitud: Request, _clave: Annotated[ClaveRegistrada, Depends(_control)], cuerpo: VersionEntrada
) -> VersionCreada:
    """La versión nueva (RF-MOT-140.CA2); con `desde_version`, la vuelta a esa versión (CA4)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        nueva = await configuracion_motor.crear_version(
            sesion,
            cuerpo.parametros,
            cuerpo.motivo.strip(),
            desde_version=cuerpo.desde_version,
            huella=cuerpo.huella,
            huella_datos=cuerpo.huella_datos,
            con_datos_nuevos=cuerpo.confirmar_con_datos_nuevos,
        )
    return VersionCreada(version=nueva)


# Selector de modelo con vista previa (confianza T4)


class SeleccionModelos(ModeloEntrada):
    alcance: Literal["producto", "proveedor", "segmento"] = "producto"
    producto_ids: Annotated[list[UUID], Field(max_length=300)] = []
    """Con alcance `producto`: los productos elegidos (hasta 300)."""
    proveedor_id: UUID | None = None
    segmento: Annotated[str | None, Field(max_length=20)] = None


class EleccionModelo(SeleccionModelos):
    modo: Literal["periodico", "minimo_maximo", "minimo_fijo", "contra_pedido", "no_comprar"] | None
    """`null`: volver al modelo que elige Abasto."""
    motivo: Annotated[str | None, Field(max_length=300)] = None
    confirmar_cobertura: bool = False
    minimo_fijo: Annotated[Decimal | None, Field(gt=0, max_digits=14, decimal_places=4), _NUMERO] = None
    """Con `minimo_fijo` y un producto: las unidades que escribe la persona. Sin ellas, las de la vista previa."""


class OpcionModeloSalida(BaseModel):
    modo: str
    texto_modo: str
    sugerido: float
    monto_clp: int
    cobertura_dias_habiles: float | None
    cobertura_dias_corridos: float | None
    es_actual: bool
    es_del_motor: bool
    bloqueado: str | None
    nota: str | None
    es_provisional: bool


class OpcionFilaSalida(OpcionModeloSalida):
    motivo: str
    minimo_fijo: float | None


class OpcionGrupoSalida(OpcionModeloSalida):
    n_actual: int
    n_del_motor: int
    todas_bloqueadas: bool


class FilaModelosSalida(BaseModel):
    producto_id: str
    sucursal_id: str
    sucursal: str | None
    codigo: str
    opciones: list[OpcionFilaSalida]


class VistaModelosSalida(BaseModel):
    alcance: str
    n_productos: int
    n_filas: int
    opciones: list[OpcionGrupoSalida]
    """Por modelo: suma de unidades y de monto y la cobertura mediana de las filas (producto × sucursal)."""
    filas: list[FilaModelosSalida]
    """El detalle por sucursal, solo cuando la vista previa es de un producto."""
    pie: str
    leyenda: str


class EleccionSalida(BaseModel):
    cambiadas: int
    mensaje: str


def _seleccion(cuerpo: SeleccionModelos) -> modelos.Seleccion:
    return modelos.Seleccion(cuerpo.alcance, tuple(cuerpo.producto_ids), cuerpo.proveedor_id, cuerpo.segmento)


@enrutador.post("/modelos/vista_previa", response_model=VistaModelosSalida, dependencies=_EDITAR)
async def vista_previa_modelos(solicitud: Request, cuerpo: SeleccionModelos) -> VistaModelosSalida:
    """Cantidad, monto y días de cobertura de cada modelo para lo elegido, sin guardar nada (confianza T4)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return VistaModelosSalida(**await modelos.vista_previa_modelos(sesion, _seleccion(cuerpo)))


@enrutador.post("/modelos/elegir", response_model=EleccionSalida, dependencies=_EDITAR)
async def elegir_modelo(
    solicitud: Request, _clave: Annotated[ClaveRegistrada, Depends(_control)], cuerpo: EleccionModelo
) -> EleccionSalida:
    """Guarda el modelo que eligió la persona como su regla (origen `usuario`, con auditoría), o vuelve al de Abasto."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        datos = await modelos.elegir_modelo(
            sesion,
            _seleccion(cuerpo),
            cuerpo.modo,
            cuerpo.motivo,
            confirmar_cobertura=cuerpo.confirmar_cobertura,
            minimo_fijo=cuerpo.minimo_fijo,
        )
    return EleccionSalida(**datos)
