"""Alta de una empresa en una sola transacción (07 RF-BD-029.CA2, RF-API-008.CA2; 01 RF-PLAT-010; Tarea 10 de B1).

`crear_empresa` corre dentro de la `sesion_de_empresa` de quien registra (rol `usuario`, sin empresa) y no confirma: si algún
paso falla, no queda ninguna fila (RF-PLAT-010.CA4). Es de las pocas rutas que cambian de contexto a mitad de una transacción:
`cambiar_contexto_a_sistema` la deja con rol `sistema` en la empresa nueva hasta el fin de la transacción (07 RF-BD-004.CA7).

Cada bloque que crea una de las filas de RF-BD-029.CA2 agrega su paso a `PASOS_AL_CREAR_EMPRESA` y lo quita de `FILAS_PENDIENTES`
(D21); una prueba compara las dos listas con el texto de 07.
"""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Final, Literal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.avisos.emision import ContenidoEvento, emitir_evento
from abasto_api.bd.adaptador import cambiar_contexto_a_sistema
from abasto_api.compras.configuracion_motor import crear_version_inicial
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.planes import FILA_PLAN_ASIGNADO, PLAN_DE_ALTA, asignar_plan, dias_de_prueba

EVENTO_EMPRESA_CREADA: Final = "empresa.creada"
NOMBRE_SUCURSAL_PRINCIPAL: Final = "Sucursal principal"
CODIGO_SUCURSAL_PRINCIPAL: Final = "principal"


@dataclass(frozen=True)
class DatosEmpresaNueva:
    """Lo que hace falta para crear una empresa. B2 usa `asistida` y `administrador_id = None` (el alta asistida)."""

    nombre_fantasia: str
    origen_alta: Literal["autoservicio", "asistida"]
    administrador_id: UUID | None


@dataclass(frozen=True)
class EmpresaNueva:
    """La empresa recién insertada, para que cada paso cuelgue sus filas de ella."""

    id: UUID
    creada_en: datetime
    datos: DatosEmpresaNueva


@dataclass(frozen=True)
class PasoAlCrearEmpresa:
    """Un paso del alta: `fila` es la tabla de RF-BD-029.CA2 que crea."""

    nombre: str
    fila: str
    ejecutar: Callable[[AsyncSession, EmpresaNueva], Awaitable[None]]


_BLOQUEAR_USUARIO = text("SELECT id FROM abasto.usuario WHERE id = app.usuario_actual() FOR UPDATE")
_EMPRESAS_DEL_USUARIO = text("SELECT empresa_id FROM app.empresas_del_usuario(app.usuario_actual())")
_INSERTAR_EMPRESA = text(
    "INSERT INTO abasto.empresa (id, nombre_fantasia, estado, origen_alta, ultima_actividad_en) "
    "VALUES (:id, :nombre, 'activa', :origen, now()) RETURNING creado_en"
)
_INSERTAR_SUCURSAL = text(
    "INSERT INTO abasto.sucursal (empresa_id, codigo, nombre, rol, vende_al_publico, activa) "
    "VALUES (:empresa_id, :codigo, :nombre, 'sucursal', true, true)"
)
_INSERTAR_MEMBRESIA = text(
    "INSERT INTO abasto.membresia (empresa_id, usuario_id, rol, estado) "
    "VALUES (:empresa_id, :usuario_id, 'administrador', 'activa')"
)
_FIJAR_ULTIMA_EMPRESA = text("UPDATE abasto.usuario SET ultima_empresa_id = :empresa_id WHERE id = app.usuario_actual()")


async def _bloquear_usuario(sesion: AsyncSession) -> None:
    """Bloquea la fila de la persona: dos registros a la vez se turnan y el segundo ve la empresa del primero (CA5)."""
    await sesion.execute(_BLOQUEAR_USUARIO)


async def _plan_asignado(sesion: AsyncSession, empresa: EmpresaNueva) -> None:
    motivo = "Alta en autoservicio" if empresa.datos.origen_alta == "autoservicio" else "Alta asistida"
    # Decisión del fundador del 17-11-2026: la empresa nueva parte en la prueba, con término a `prueba_dias` días.
    vence_en = datetime.now(UTC) + timedelta(days=await dias_de_prueba(sesion))
    await asignar_plan(sesion, empresa.id, PLAN_DE_ALTA, motivo, precio_acordado_clp=Decimal(0), vence_en=vence_en)


async def _sucursal_principal(sesion: AsyncSession, empresa: EmpresaNueva) -> None:
    await sesion.execute(
        _INSERTAR_SUCURSAL,
        {"empresa_id": empresa.id, "codigo": CODIGO_SUCURSAL_PRINCIPAL, "nombre": NOMBRE_SUCURSAL_PRINCIPAL},
    )


async def _membresia_administrador(sesion: AsyncSession, empresa: EmpresaNueva) -> None:
    if empresa.datos.administrador_id is None:
        return
    await sesion.execute(_INSERTAR_MEMBRESIA, {"empresa_id": empresa.id, "usuario_id": empresa.datos.administrador_id})


async def _configuracion_motor(sesion: AsyncSession, _empresa: EmpresaNueva) -> None:
    await crear_version_inicial(sesion)  # 03 RF-MOT-140.CA1: la versión 1 con los valores por defecto


PASOS_AL_CREAR_EMPRESA: tuple[PasoAlCrearEmpresa, ...] = (
    PasoAlCrearEmpresa(FILA_PLAN_ASIGNADO, FILA_PLAN_ASIGNADO, _plan_asignado),
    PasoAlCrearEmpresa("sucursal_principal", "sucursal", _sucursal_principal),
    PasoAlCrearEmpresa("membresia_administrador", "membresia", _membresia_administrador),
    PasoAlCrearEmpresa("configuracion_motor", "configuracion_motor", _configuracion_motor),
)
"""Los pasos del alta, en orden. Cada bloque agrega el suyo (D21)."""

FILAS_PENDIENTES: Final[Mapping[str, str]] = {
    "resumen_empresa": "B2",
    "calendario": "B3",
    "correlativo": "B6",
    "onboarding": "B7",
}
"""Las filas de RF-BD-029.CA2 que aún no tienen paso, con el bloque que las trae (D21)."""


async def crear_empresa(sesion: AsyncSession, datos: DatosEmpresaNueva) -> EmpresaNueva:
    """Crea la empresa y todo lo que RF-BD-029.CA2 manda en B1, en la transacción de `sesion`. No hace `commit`.

    Si la persona ya tiene una membresía activa, 409 `YA_TIENE_EMPRESA` sin escribir nada.
    """
    se_registra_a_si_misma = datos.administrador_id is not None
    if se_registra_a_si_misma:
        await _bloquear_usuario(sesion)
        if (await sesion.execute(_EMPRESAS_DEL_USUARIO)).first() is not None:
            raise ErrorAbasto(CodigoError.YA_TIENE_EMPRESA)
    empresa_id = uuid4()
    await cambiar_contexto_a_sistema(sesion, empresa_id)
    creada_en = (
        await sesion.execute(_INSERTAR_EMPRESA, {"id": empresa_id, "nombre": datos.nombre_fantasia, "origen": datos.origen_alta})
    ).scalar_one()
    empresa = EmpresaNueva(id=empresa_id, creada_en=creada_en, datos=datos)
    for paso in PASOS_AL_CREAR_EMPRESA:
        await paso.ejecutar(sesion, empresa)
    if se_registra_a_si_misma:
        await sesion.execute(_FIJAR_ULTIMA_EMPRESA, {"empresa_id": empresa_id})
    await registrar_auditoria(
        sesion,
        Accion(EVENTO_EMPRESA_CREADA),
        "empresa",
        empresa_id,
        None,
        {"nombre_fantasia": datos.nombre_fantasia, "estado": "activa", "origen_alta": datos.origen_alta},
    )
    await emitir_evento(
        sesion,
        EVENTO_EMPRESA_CREADA,
        ContenidoEvento(
            proceso_id=f"{EVENTO_EMPRESA_CREADA}:{empresa_id}",
            texto=f"Se creó la empresa {datos.nombre_fantasia}.",
            entidad="empresa",
            entidad_id=empresa_id,
        ),
    )
    return empresa
