"""La sesión de la persona: su cuenta, sus empresas y la empresa que abre (07 RF-API-008; 01 RF-PLAT-012; Tarea 10 de B1).

`armar_sesion` lee con una transacción de usuario la fila de `usuario` y `app.empresas_del_usuario`; si el `emp` del token es una
membresía activa, abre además una `sesion_de_empresa` con el contexto de esa membresía para leer las sucursales que la RLS deja
ver (`app.sucursal_permitida`: el Encargado solo las suyas) y el plan (C6). El `empresa_id` nunca sale de la solicitud: es el
del token firmado (RF-PLAT-012.CA4).
"""

import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.autenticacion.contexto import ContextoSolicitud, armar_contexto_de_empresa
from abasto_api.autenticacion.reautenticacion import verificar_reautenticacion_con_codigo
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa
from abasto_api.claves import ClavesSolicitud
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.cuentas import (
    CifrasPlan,
    CupoPlan,
    EmpresaActiva,
    EmpresaDelUsuario,
    EmpresaNoDisponible,
    FuncionesPlan,
    RespuestaSesion,
    UsuarioSalida,
)
from abasto_api.planes import ClaveFuncion, ClaveLimite, Uso, Valor, resumen_c6
from abasto_api.solicitud import solicitud_o_nueva

_USUARIO = text(
    "SELECT id, correo, nombre, es_super_admin, revision, terminos_version, ultima_empresa_id "
    "FROM abasto.usuario WHERE id = app.usuario_actual()"
)
_EMPRESAS = text("SELECT empresa_id, nombre_fantasia, estado, rol FROM app.empresas_del_usuario(app.usuario_actual())")
_SUCURSALES = text(
    "SELECT id FROM abasto.sucursal WHERE activa AND eliminado_en IS NULL AND app.sucursal_permitida(id) ORDER BY codigo, id"
)
_FIJAR_ULTIMA_EMPRESA = text("UPDATE abasto.usuario SET ultima_empresa_id = :empresa_id WHERE id = app.usuario_actual()")

_MOTIVO_DE_ERROR = {
    CodigoError.MEMBRESIA_DESACTIVADA: "membresia_desactivada",
    CodigoError.SIN_EMPRESA_ACTIVA: "sin_membresia",
}


def clave_alfabetica(nombre: str) -> str:
    """La clave para ordenar nombres como los lee una persona: sin tildes ni mayúsculas (NFKD sin marcas y `casefold`)."""
    descompuesto = unicodedata.normalize("NFKD", nombre)
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn").casefold()


def ordenar_empresas(empresas: Sequence[EmpresaDelUsuario]) -> list[EmpresaDelUsuario]:
    """Las empresas por nombre (`clave_alfabetica`), con desempate por `empresa_id` (01 RF-PLAT-012.CA1)."""
    return sorted(empresas, key=lambda e: (clave_alfabetica(e.nombre_fantasia), str(e.empresa_id)))


def empresa_sugerida(empresas: Sequence[EmpresaDelUsuario], ultima_empresa_id: UUID | None) -> UUID | None:
    """La última empresa que usó la persona si sigue entre las suyas; si no, la primera alfabética; sin empresas, nada."""
    if not empresas:
        return None
    if ultima_empresa_id is not None and any(e.empresa_id == ultima_empresa_id for e in empresas):
        return ultima_empresa_id
    return ordenar_empresas(empresas)[0].empresa_id


def reautenticacion_vigente(
    identidad: ContextoSolicitud,
    claves: ClavesSolicitud,
    ahora: datetime,
    *,
    obligatoria: bool = False,
    contexto_empresa: ContextoC7 | None = None,
) -> bool:
    """La misma regla de `exigir_reautenticacion_con_codigo` (B10): con la segunda clave activa, o exigida a quien es
    Administrador de la empresa activa, solo vale un código reciente (`mfa_en`); si no, también la contraseña (`reauth_en`)."""
    con_rol = identidad if contexto_empresa is None else replace(identidad, contexto=contexto_empresa)
    try:
        verificar_reautenticacion_con_codigo(con_rol, claves.reautenticacion_vigencia_minutos, obligatoria, ahora)
    except ErrorAbasto:
        return False
    return True


def contexto_de_usuario_de(identidad: ContextoSolicitud) -> ContextoC7:
    """El contexto de la persona sin empresa (rol `usuario`), con el actor y la solicitud de la identidad."""
    return replace(identidad.contexto, empresa_id=None, rol=RolContexto.USUARIO, sucursal_ids=TODAS, es_plataforma=False)


async def leer_empresas(motor: AsyncEngine, identidad: ContextoSolicitud) -> list[EmpresaDelUsuario]:
    """Las empresas con membresía activa de la persona, ordenadas."""
    async with sesion_de_empresa(motor, contexto_de_usuario_de(identidad)) as sesion:
        filas = (await sesion.execute(_EMPRESAS)).all()
    return ordenar_empresas([EmpresaDelUsuario.model_validate(f, from_attributes=True) for f in filas])


def _entero(valor: Valor) -> int:
    """Un límite NOT NULL del plan (sucursales, usuarios, productos) como entero."""
    if valor is None:
        raise RuntimeError("Un límite de sucursales, usuarios o productos no puede ser nulo")
    return int(valor)


def _cifras(valores: Mapping[ClaveLimite, Valor] | Mapping[ClaveLimite, Uso]) -> CifrasPlan:
    return CifrasPlan(
        limite_sucursales=_entero(valores[ClaveLimite.LIMITE_SUCURSALES]),
        limite_usuarios=_entero(valores[ClaveLimite.LIMITE_USUARIOS]),
        limite_productos=_entero(valores[ClaveLimite.LIMITE_PRODUCTOS]),
    )


async def _empresa_activa(motor: AsyncEngine, contexto: ContextoC7, empresa: EmpresaDelUsuario) -> EmpresaActiva:
    async with sesion_de_empresa(motor, contexto) as sesion:
        sucursales = [UUID(str(f[0])) for f in (await sesion.execute(_SUCURSALES)).all()]
        resumen = await resumen_c6(sesion)
    return EmpresaActiva(
        id=empresa.empresa_id,
        nombre_fantasia=empresa.nombre_fantasia,
        estado=empresa.estado,  # type: ignore[arg-type]
        rol=empresa.rol,  # type: ignore[arg-type]
        sucursal_ids=sucursales,
        plan_codigo=resumen.plan_codigo,  # type: ignore[arg-type]
        funciones=FuncionesPlan(**{clave.value: bool(resumen.funciones[clave]) for clave in ClaveFuncion}),
        limites=_cifras(resumen.limites),
        uso=None if resumen.uso is None else _cifras(resumen.uso),
        prueba_vence_en=resumen.prueba_vence_en,
        prueba_vencida=resumen.prueba_vencida,
        cupos=[CupoPlan.model_validate(asdict(c)) for c in resumen.cupos],
    )


async def armar_sesion(
    motor: AsyncEngine,
    identidad: ContextoSolicitud,
    claves: ClavesSolicitud,
    ahora: datetime | None = None,
    *,
    segunda_clave_obligatoria: bool = False,
) -> RespuestaSesion:
    """`GET /api/v1/sesion`: la persona, sus empresas, la empresa activa del token y lo que la web debe pedirle."""
    async with sesion_de_empresa(motor, contexto_de_usuario_de(identidad)) as sesion:
        usuario = (await sesion.execute(_USUARIO)).one()
        filas = (await sesion.execute(_EMPRESAS)).all()
    empresas = ordenar_empresas([EmpresaDelUsuario.model_validate(f, from_attributes=True) for f in filas])

    activa: EmpresaActiva | None = None
    no_disponible: EmpresaNoDisponible | None = None
    contexto: ContextoC7 | None = None
    if identidad.emp is not None and not identidad.sa:
        try:
            contexto = await armar_contexto_de_empresa(motor, identidad, identidad.emp)
        except ErrorAbasto as error:
            motivo = _MOTIVO_DE_ERROR.get(error.codigo)
            if motivo is None:
                raise
            no_disponible = EmpresaNoDisponible(empresa_id=identidad.emp, motivo=motivo)  # type: ignore[arg-type]
        else:
            propia = next((e for e in empresas if e.empresa_id == identidad.emp), None)
            if propia is None:  # la membresía dejó de estar activa entre las dos lecturas
                no_disponible = EmpresaNoDisponible(empresa_id=identidad.emp, motivo="membresia_desactivada")
            else:
                activa = await _empresa_activa(motor, contexto, propia)

    return RespuestaSesion(
        usuario=UsuarioSalida(
            id=usuario.id,
            correo=usuario.correo,
            nombre=usuario.nombre,
            es_super_admin=bool(usuario.es_super_admin),
            revision=usuario.revision,
        ),
        empresa_activa=activa,
        empresa_sugerida_id=empresa_sugerida(empresas, usuario.ultima_empresa_id) if activa is None else None,
        empresa_no_disponible=no_disponible,
        empresas=empresas,
        terminos_pendientes=identidad.terminos_pendientes,
        terminos_version_vigente=identidad.terminos_version_vigente,
        requiere_reautenticacion=not reautenticacion_vigente(
            identidad, claves, ahora or datetime.now(UTC), obligatoria=segunda_clave_obligatoria, contexto_empresa=contexto
        ),
    )


async def fijar_empresa_activa(motor: AsyncEngine, identidad: ContextoSolicitud, empresa_id: UUID) -> None:
    """Valida la membresía activa de la persona en `empresa_id` y guarda `usuario.ultima_empresa_id` (RF-PLAT-012.CA2).

    Lanza 403 `SIN_EMPRESA_ACTIVA` o `MEMBRESIA_DESACTIVADA` sin cambiar nada. Acepta empresas suspendidas y por eliminar.
    """
    await armar_contexto_de_empresa(motor, identidad, empresa_id)
    async with sesion_de_empresa(motor, contexto_de_usuario_de(identidad)) as sesion:
        await sesion.execute(_FIJAR_ULTIMA_EMPRESA, {"empresa_id": empresa_id})


def _contexto_de_auditoria(identidad: ContextoSolicitud, empresa: EmpresaDelUsuario) -> ContextoC7:
    rol = RolContexto(empresa.rol)
    return ContextoC7(
        empresa_id=empresa.empresa_id,
        usuario_id=identidad.usuario_id,
        rol=rol,
        sucursal_ids=() if rol is RolContexto.ENCARGADO_SUCURSAL else TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.USUARIO,
        solicitud_id=solicitud_o_nueva(),
    )


async def auditar_en_cada_empresa(
    motor: AsyncEngine,
    identidad: ContextoSolicitud,
    empresas: Sequence[EmpresaDelUsuario],
    accion: Accion,
    entidad_id: UUID,
    antes: Mapping[str, object] | None,
    despues: Mapping[str, object] | None,
) -> None:
    """Escribe la acción de cuenta en la auditoría de cada empresa donde la persona tiene una membresía activa.

    Una transacción `sesion_de_empresa` por empresa, con su rol y `actor_tipo` = `usuario`: en contexto de usuario sin empresa la
    API no puede insertar en `auditoria` (07 RF-BD-006.CA6). Una persona sin empresas no deja fila.
    """
    for empresa in empresas:
        async with sesion_de_empresa(motor, _contexto_de_auditoria(identidad, empresa)) as sesion:
            await registrar_auditoria(sesion, accion, "usuario", entidad_id, antes, despues)
