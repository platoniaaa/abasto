"""Rutas de la carga en dos pasos (02 RF-DAT-040 a RF-DAT-046): crear, subir partes, analizar, ver, confirmar y descartar.

Todas piden `productos.editar`; una carga de proveedores pide además `proveedores.editar` (como `POST /cargas/proveedores`).
La empresa sale de la sesión y la RLS deja ver solo sus cargas: el id de una carga de otra empresa da 404.
Un archivo grande (`cargas_previas.es_grande`) se analiza y confirma en segundo plano: la respuesta es 202 y la web consulta
`GET /cargas/previas/{id}` hasta que el estado deja de ser `analizando` o `confirmando`. Si el proceso murió a mitad, esa misma
consulta la da por interrumpida (`interrumpida: true`, con mensaje) y la persona reintenta sin subir el archivo de nuevo.
TODO(definitiva): las rutas de 07 son `/cargas` con `Idempotency-Key` y el archivo va directo al almacenamiento firmado.
"""

from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from pydantic import Field

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion
from abasto_api.autenticacion.tasa import exigir_tasa
from abasto_api.compras import cargas_previas, ejemplo
from abasto_api.controles import dependencias_de_empresa
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.permisos import Accion, actor_de, permitido, verificar_permiso

enrutador = APIRouter(tags=["cargas"])

_EDITAR = dependencias_de_empresa(Accion.PRODUCTOS_EDITAR)
_CREAR = [*_EDITAR, Depends(exigir_tasa("tasa_cargas_por_hora"))]
"""Crear una carga cuenta en `tasa_cargas_por_hora` (06 RF-SEG-017; revisión 12-12-2026 #1): sin tope, una cuenta Gratis llenaba
la base de Supabase Free con cargas sin confirmar."""


class CargaNueva(ModeloEntrada):
    tipo: Literal["proveedores", "productos", "ventas", "stock"]
    nombre_archivo: Annotated[str, Field(min_length=1, max_length=255)]
    tamano_bytes: Annotated[int, Field(ge=1)]


class FusionEntrada(ModeloEntrada):
    variantes: Annotated[list[Annotated[str, Field(max_length=200)]], Field(min_length=2, max_length=50)]
    destino: Annotated[str, Field(min_length=1, max_length=200)]


class OpcionesCarga(ModeloEntrada):
    hoja: Annotated[str | None, Field(max_length=200)] = None
    fila_encabezado: Annotated[int | None, Field(ge=1, le=100000)] = None
    mapeo: Annotated[dict[str, Annotated[str, Field(max_length=60)] | None], Field(max_length=500)] = Field(default_factory=dict)
    """Posición de la columna (desde 0, como texto) → campo, o nulo para "No usar esta columna"."""
    fusiones: Annotated[list[FusionEntrada], Field(max_length=500)] = Field(default_factory=list)
    reemplazar: Literal["periodo", "pares"] | None = None
    """Ventas: reemplazar todo el período del archivo, o solo los productos que trae."""
    elige_reemplazo: bool = False
    """El cliente sabe preguntar cómo reemplazar. Sin esto y sin `reemplazar`, se reemplaza solo lo que trae el archivo."""
    fecha_stock: date | None = None
    """Stock: de qué fecha son las filas que no traen Fecha. No puede ser futura ni de hace más de 10 años. Sin ella, esas
    filas quedan con la fecha de hoy en Chile y el resumen lo dice."""
    elige_fecha_stock: bool = False
    """Ya no cambia nada: desde el 04-12-2026 la fecha del stock no se pregunta antes de guardar. Se acepta por la web
    publicada."""
    sin_cantidad: Literal["omitir", "cero"] | None = None
    """Ventas: qué hacer con las filas sin Cantidad. Sin elegir, se omiten (no se guardan)."""


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def _exigir_tipo(identidad: ContextoSolicitud, tipo: str) -> None:
    if tipo == "proveedores":
        verificar_permiso(identidad.contexto, Accion.PROVEEDORES_EDITAR)


def _cuerpo(opciones: OpcionesCarga | None) -> dict[str, Any]:
    return (opciones or OpcionesCarga()).model_dump(mode="json")


@enrutador.post("/cargas/previas", status_code=201, dependencies=_CREAR)
async def crear(solicitud: Request, cuerpo: CargaNueva) -> dict[str, Any]:
    """Declara el archivo que se va a subir; responde el id y en cuántas partes mandarlo."""
    identidad = _identidad(solicitud)
    _exigir_tipo(identidad, cuerpo.tipo)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await cargas_previas.crear(sesion, cuerpo.tipo, cuerpo.nombre_archivo, cuerpo.tamano_bytes)


@enrutador.get("/cargas/previas", dependencies=_EDITAR)
async def abiertas(solicitud: Request) -> list[dict[str, Any]]:
    """Las cargas que ocupan espacio sin confirmarse (subiendo, listas o rechazadas con su archivo), para descartarlas."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        # Cuarta vuelta (T51): el Comprador no ve ni descarta las cargas de proveedores del Administrador.
        con_proveedores = permitido(Accion.PROVEEDORES_EDITAR, actor_de(identidad.contexto))
        return await cargas_previas.abiertas(sesion, con_proveedores=con_proveedores)


@enrutador.post("/cargas/previas/{carga_id}/partes/{numero}", dependencies=_EDITAR)
async def subir_parte(solicitud: Request, carga_id: UUID, numero: int) -> dict[str, Any]:
    """Una parte del archivo (hasta 1 MB); el cuerpo son los bytes. Repetir una parte la reemplaza."""
    identidad = _identidad(solicitud)
    contenido = await solicitud.body()
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await cargas_previas.guardar_parte(sesion, carga_id, numero, contenido)


async def _paso(
    solicitud: Request,
    tareas: BackgroundTasks,
    respuesta: Response,
    carga_id: UUID,
    cuerpo: dict[str, Any],
    *,
    confirmar: bool,
) -> dict[str, Any]:
    identidad = _identidad(solicitud)
    estado, desde, vuelta = (
        ("confirmando", ("lista",), "lista") if confirmar else ("analizando", ("subiendo", "lista", "rechazada"), "rechazada")
    )
    mensaje = "Primero revisa el archivo." if confirmar else "Esta carga ya se confirmó o se descartó."
    paso = cargas_previas.confirmar_en_sesion if confirmar else cargas_previas.analizar_en_sesion
    async with abrir_transaccion(solicitud, identidad) as sesion:
        if confirmar:
            _exigir_tipo(identidad, (await cargas_previas.estado(sesion, carga_id))["tipo"])  # el 403 va antes que el cupo
            if (esperando := await cargas_previas.cupo_para_confirmar(sesion, carga_id)) is not None:
                return esperando  # 200: la carga queda guardada y lista; se confirma el mes siguiente o con Premium
        previa, intento = await cargas_previas.pasar_a(sesion, carga_id, estado, desde, mensaje)
        _exigir_tipo(identidad, previa.tipo)
        cargas_previas.validar_mapeo(previa.tipo, cuerpo)  # un mapeo mal armado es un 422, no un fallo del segundo plano
        if previa.tipo == "stock":
            cargas_previas.validar_fecha_stock(cuerpo)  # al rechazar, la transacción se deshace: la carga sigue como estaba
        if not cargas_previas.es_grande(previa.tamano_bytes):
            return await paso(sesion, carga_id, cuerpo, None)
    motor = solicitud.app.state.motores.api
    tareas.add_task(cargas_previas.en_segundo_plano, motor, identidad.contexto, paso, carga_id, cuerpo, vuelta, intento)
    respuesta.status_code = 202
    return {"estado": estado}


@enrutador.post("/cargas/previas/{carga_id}/analizar", dependencies=_EDITAR)
async def analizar(
    solicitud: Request, tareas: BackgroundTasks, respuesta: Response, carga_id: UUID, cuerpo: OpcionesCarga | None = None
) -> dict[str, Any]:
    """Lee el archivo con las opciones (hoja, fila de encabezados, mapeo, fusiones) y muestra qué se guardaría. No guarda."""
    return await _paso(solicitud, tareas, respuesta, carga_id, _cuerpo(cuerpo), confirmar=False)


@enrutador.get("/cargas/previas/{carga_id}", dependencies=_EDITAR)
async def ver(solicitud: Request, carga_id: UUID) -> dict[str, Any]:
    """Estado, avance, último análisis y resultado de la confirmación."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await cargas_previas.estado(sesion, carga_id)


@enrutador.post("/cargas/previas/{carga_id}/confirmar", dependencies=_EDITAR)
async def confirmar(
    solicitud: Request, tareas: BackgroundTasks, respuesta: Response, carga_id: UUID, cuerpo: OpcionesCarga | None = None
) -> dict[str, Any]:
    """Guarda los datos con las opciones revisadas, si ninguna fila tiene errores, y recuerda el mapeo de la empresa."""
    return await _paso(solicitud, tareas, respuesta, carga_id, _cuerpo(cuerpo), confirmar=True)


@enrutador.post("/cargas/previas/{carga_id}/descartar", status_code=204, dependencies=_EDITAR)
async def descartar(solicitud: Request, carga_id: UUID) -> None:
    """Descarta la carga y borra el archivo; no se guardó nada."""
    identidad = _identidad(solicitud)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        _exigir_tipo(identidad, (await cargas_previas.estado(sesion, carga_id))["tipo"])  # T51: como crear y confirmar
        await cargas_previas.descartar(sesion, carga_id)


@enrutador.post("/cargas/ejemplo/quitar", status_code=204, dependencies=dependencias_de_empresa(Accion.PROVEEDORES_EDITAR))
async def quitar_ejemplo(solicitud: Request) -> None:
    """Quita los datos de ejemplo (productos y proveedores con código `EJEMPLO-`) y lo armado con ellos, en una transacción.

    Pide `proveedores.editar` (el Administrador; como `POST /cargas/proveedores`). Borra sus ventas, fotos de stock y
    comprometidos, las órdenes y traslados que no salieron, y las corridas del motor que los contienen; marca eliminados los
    productos, proveedores y asociaciones. Sin ejemplo no hace nada (204). 409 `EJEMPLO_EN_USO` si una orden de compra o un
    traslado que ya salió usa el ejemplo: entonces no cambia nada.
    """
    identidad = _identidad(solicitud)
    verificar_permiso(identidad.contexto, Accion.PRODUCTOS_EDITAR)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await ejemplo.quitar_ejemplo(sesion)
