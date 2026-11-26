"""Los comandos de `abasto-admin`: `otorgar-super-admin <correo>` (07 RF-BD-026.CA6; 01 RF-ADM-001.CA1 y CA4; 06
RF-SEG-009.CA6), `activar-terminos <versión>` (01 RF-PLAT-007.CA4)
y `pasar-prueba-a-gratis [--simular]` (Gratis para siempre, decisión del fundador del 25-11-2026). `pasar-gratis-a-prueba`
(17-11-2026) ya no existe: responde que las empresas están en Gratis para siempre.

Es la única forma de fijar la marca de super-admin: corre con el rol `abasto_migraciones` (`BD_MIGRACIONES_URL`), el único que la
guarda de `app.espejo_usuario` deja escribir `better_auth."user".role = 'admin'`. Este módulo es el único de `abasto_api`
que nombra esa variable: ni `Configuracion` ni la API la leen. La cuenta la crea y la verifica el fundador en la web antes;
ningún agente la crea ni escribe su contraseña.

Reglas (decisión 5.10 del plan B1): la cuenta debe existir, no estar eliminada, tener el correo verificado y ninguna membresía
`activa`; no se pasa de `super_admin_max` (un candado de transacción evita que dos comandos a la vez lo superen);
otorgarlo a quien ya lo es no cambia ni audita nada. La fila de auditoría es del sistema y de canal `script` (el canal sale
del rol de la conexión).
"""

import argparse
import asyncio
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final, Literal
from uuid import UUID, uuid4

from sqlalchemy import text

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.bd.adaptador import (
    TODAS,
    ActorTipo,
    ContextoC7,
    ErrorBaseInalcanzable,
    ErrorConfiguracionBase,
    ErrorRolIndebido,
    RolContexto,
    crear_motor_de_comando,
    fabrica_de_bucle,
    sesion_de_plataforma,
    verificar_rol_de_comando,
)
from abasto_api.planes import (
    FILA_PLAN_ASIGNADO,
    PLAN_DE_ALTA,
    PLAN_PRUEBA,
    ClaveLimite,
    asignar_plan,
    empresas_en_plan,
    limites_del_plan,
    limites_propios_para_cambiar,
)
from abasto_api.plataforma import resumen

VARIABLE_DE_URL: Final = "BD_MIGRACIONES_URL"
CLAVE_MAXIMO: Final = "super_admin_max"

CodigoOtorgamiento = Literal[
    "CUENTA_NO_EXISTE", "CORREO_NO_VERIFICADO", "CUENTA_ELIMINADA", "TIENE_MEMBRESIAS", "SUPER_ADMIN_MAX"
]

_CANDADO = text("SELECT pg_advisory_xact_lock(hashtext('abasto.otorgar_super_admin'))")
_CUENTA = text(
    'SELECT id, lower(email) AS correo, "emailVerified" AS verificado FROM better_auth."user" '
    "WHERE lower(email) = :correo FOR UPDATE"
)
_USUARIO = text(
    "SELECT u.id, u.es_super_admin, u.eliminado_en IS NOT NULL AS eliminado, "
    "EXISTS (SELECT 1 FROM abasto.membresia m WHERE m.usuario_id = u.id AND m.estado = 'activa') AS con_membresias "
    "FROM abasto.usuario u WHERE u.auth_user_id = :auth_user_id"
)
_TOTAL = text("SELECT count(*) FROM abasto.usuario WHERE es_super_admin AND eliminado_en IS NULL")
_MAXIMO = text("SELECT (app.configuracion_vigente(:clave) #>> '{}')::integer")
_MARCAR = text("""UPDATE better_auth."user" SET role = 'admin', "updatedAt" = now() WHERE id = :id""")


@dataclass(frozen=True)
class ResultadoOtorgamiento:
    """Lo que dejó el comando: la cuenta, si ya era super-admin, cuántas hay ahora y el máximo."""

    usuario_id: UUID
    correo: str
    ya_lo_era: bool
    total: int
    maximo: int


class ErrorOtorgamiento(Exception):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 5 de B1
    """El comando rechazó la cuenta. `mensaje` está listo para mostrarse al fundador."""

    def __init__(self, codigo: CodigoOtorgamiento, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


def _contexto() -> ContextoC7:
    return ContextoC7(
        empresa_id=None,
        usuario_id=None,
        rol=RolContexto.PLATAFORMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=True,
        actor_tipo=ActorTipo.SISTEMA,
        solicitud_id=str(uuid4()),
    )


async def otorgar_super_admin(url_migraciones: str, correo: str) -> ResultadoOtorgamiento:
    """Marca como super-admin la cuenta de `correo` y deja la fila de auditoría, todo en una transacción.

    Lanza `ErrorRolIndebido` si la conexión no es de `abasto_migraciones` y `ErrorOtorgamiento` si la cuenta no califica.
    """
    correo = correo.strip().lower()
    motor = crear_motor_de_comando(url_migraciones)
    try:
        await verificar_rol_de_comando(motor)
        async with sesion_de_plataforma(motor, _contexto()) as sesion:
            await sesion.execute(_CANDADO)
            cuenta = (await sesion.execute(_CUENTA, {"correo": correo})).first()
            if cuenta is None:
                raise ErrorOtorgamiento("CUENTA_NO_EXISTE", f"No hay una cuenta con {correo}.")
            auth_user_id: str = cuenta.id
            usuario = (await sesion.execute(_USUARIO, {"auth_user_id": auth_user_id})).first()
            if usuario is None or usuario.eliminado:
                raise ErrorOtorgamiento("CUENTA_ELIMINADA", f"La cuenta {correo} fue eliminada.")
            if not cuenta.verificado:
                raise ErrorOtorgamiento(
                    "CORREO_NO_VERIFICADO",
                    f"La cuenta {correo} todavía no verifica su correo. Pídele que use el enlace que le llegó.",
                )
            if usuario.con_membresias:
                raise ErrorOtorgamiento(
                    "TIENE_MEMBRESIAS",
                    f"La cuenta {correo} pertenece a una empresa, y un super-admin no puede tener membresías. Usa otro correo.",
                )
            usuario_id: UUID = usuario.id
            total = int((await sesion.execute(_TOTAL)).scalar_one())
            maximo = int((await sesion.execute(_MAXIMO, {"clave": CLAVE_MAXIMO})).scalar_one())
            if usuario.es_super_admin:
                return ResultadoOtorgamiento(usuario_id, correo, ya_lo_era=True, total=total, maximo=maximo)
            if total >= maximo:
                raise ErrorOtorgamiento(
                    "SUPER_ADMIN_MAX", f"Ya hay {total} cuentas de super-admin, el máximo que permite {CLAVE_MAXIMO}."
                )
            await sesion.execute(_MARCAR, {"id": auth_user_id})  # el espejo copia la marca a abasto.usuario
            await registrar_auditoria(
                sesion,
                Accion.USUARIO_SUPER_ADMIN_OTORGADO,
                "usuario",
                usuario_id,
                {"id": usuario_id, "es_super_admin": False},
                {"id": usuario_id, "es_super_admin": True},
                None,
                sin_empresa=True,
            )
            return ResultadoOtorgamiento(usuario_id, correo, ya_lo_era=False, total=total + 1, maximo=maximo)
    finally:
        await motor.dispose()


# --- pasar las empresas de la prueba a Gratis para siempre (decisión del fundador del 25-11-2026)

MOTIVO_PASO_A_GRATIS: Final = "Paso a Gratis para siempre (2026-11-25)"
TEXTO_PASO_RETIRADO: Final = "pasar-gratis-a-prueba ya no existe: las empresas están en Gratis para siempre."
_USO_DE_LA_EMPRESA = text(
    "SELECT (SELECT count(*) FROM abasto.sucursal WHERE empresa_id = :e AND activa AND eliminado_en IS NULL) AS sucursales, "
    "(SELECT count(*) FROM abasto.membresia WHERE empresa_id = :e AND estado = 'activa') "
    "+ (SELECT count(*) FROM abasto.invitacion WHERE empresa_id = :e AND estado = 'pendiente' AND vence_en > clock_timestamp()) "
    "AS usuarios"
)


@dataclass(frozen=True)
class PasoAGratis:
    """Una empresa que pasó (o pasaría) de la prueba a Gratis, con los límites propios que queda (o quedaría) teniendo."""

    empresa_id: UUID
    limites_propios: Mapping[str, Any]
    agregados: Mapping[str, int]
    """Los límites propios nuevos: sucursales o usuarios iguales a su uso de hoy, si pasa el de Gratis."""


@dataclass(frozen=True)
class ResultadoPasoAGratis:
    empresas: tuple[PasoAGratis, ...]
    simulado: bool


async def _paso_de(sesion: Any, empresa_id: UUID, tope_sucursales: int, tope_usuarios: int) -> PasoAGratis:
    propios = await limites_propios_para_cambiar(sesion, empresa_id)
    uso = (await sesion.execute(_USO_DE_LA_EMPRESA, {"e": empresa_id})).one()
    agregados: dict[str, int] = {}
    for clave, usado, tope in (
        ("limite_sucursales", int(uso.sucursales), tope_sucursales),
        ("limite_usuarios", int(uso.usuarios), tope_usuarios),
    ):
        vigente = propios.get(clave, tope)
        if usado > vigente:
            agregados[clave] = usado
    return PasoAGratis(empresa_id, {**propios, **agregados}, agregados)


async def pasar_prueba_a_gratis(url_migraciones: str, *, simular: bool = False) -> ResultadoPasoAGratis:
    """Pasa cada empresa con la prueba vigente (vencida o no) a Gratis para siempre, sin término.

    Una sola transacción de plataforma: cierra la fila de la prueba y abre la de Gratis con `vence_en` nulo, conservando los
    `limites_propios` y agregando sucursales o usuarios iguales a su uso de hoy solo si pasa el límite de Gratis (nadie pierde
    sucursales ni usuarios; solo no puede agregar más). Deja la auditoría `plan_asignado.creado` del sistema por empresa.
    Correrlo otra vez no hace nada. Con `simular`, solo cuenta y muestra qué límites propios quedarían. Lanza
    `ErrorRolIndebido` si la conexión no es de `abasto_migraciones`.
    """
    motor = crear_motor_de_comando(url_migraciones)
    try:
        await verificar_rol_de_comando(motor)
        contexto = _contexto()
        async with sesion_de_plataforma(motor, contexto) as sesion:
            ids = await empresas_en_plan(sesion, PLAN_PRUEBA)
            topes = await limites_del_plan(sesion, PLAN_DE_ALTA)
            sucursales, usuarios = int(topes[ClaveLimite.LIMITE_SUCURSALES] or 0), int(topes[ClaveLimite.LIMITE_USUARIOS] or 0)
            pasos = tuple([await _paso_de(sesion, e, sucursales, usuarios) for e in ids])
            if simular or not pasos:
                return ResultadoPasoAGratis(pasos, simulado=simular)
            for paso in pasos:
                plan_id = await asignar_plan(
                    sesion,
                    paso.empresa_id,
                    PLAN_DE_ALTA,
                    MOTIVO_PASO_A_GRATIS,
                    limites_propios=paso.limites_propios,
                    precio_acordado_clp=Decimal(0),
                )
                await registrar_auditoria(
                    sesion,
                    Accion.PLAN_ASIGNADO_CREADO,
                    FILA_PLAN_ASIGNADO,
                    plan_id,
                    None,
                    {"plan": PLAN_DE_ALTA, "vence_en": None, "limites_propios": dict(paso.limites_propios)},
                    {"empresa_id": str(paso.empresa_id), "motivo": MOTIVO_PASO_A_GRATIS, "desde": PLAN_PRUEBA},
                    sin_empresa=True,
                )
        for paso in pasos:
            await resumen.refrescar_una(motor, paso.empresa_id, contexto.solicitud_id)
        return ResultadoPasoAGratis(pasos, simulado=False)
    finally:
        await motor.dispose()


# --- activar una versión de los términos, después de publicar la web y la API que la muestran (01 RF-PLAT-007.CA4)

CLAVE_TERMINOS: Final = "terminos_version_vigente"
_CANDADO_TERMINOS = text("SELECT pg_advisory_xact_lock(hashtext('abasto.activar_terminos'))")
_TERMINOS_VIGENTES = text("SELECT coalesce(app.configuracion_vigente(:clave) #>> '{}', '')")
_ACTIVAR_TERMINOS = text(
    "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
    "VALUES (:clave, to_jsonb(CAST(:version AS text)), now(), :motivo) RETURNING id"
)


class ErrorVersionTerminos(Exception):  # noqa: N818 -- como los demás errores de los comandos
    """La versión pedida no es la siguiente a la vigente."""


async def activar_terminos(url_migraciones: str, version: str) -> bool:
    """Deja `version` como la vigente desde ahora, con su auditoría. `False` si ya lo era (no cambia nada).

    Va después de publicar la web y la API con ese texto, nunca en una migración: el código anterior no sabe pedir la aceptación a
    quien ya tiene cuenta y lo dejaría fuera (06 RF-ARQ-012.CA3). Solo acepta la versión siguiente a la vigente.
    """
    motor = crear_motor_de_comando(url_migraciones)
    try:
        await verificar_rol_de_comando(motor)
        async with sesion_de_plataforma(motor, _contexto()) as sesion:
            await sesion.execute(_CANDADO_TERMINOS)
            vigente = str((await sesion.execute(_TERMINOS_VIGENTES, {"clave": CLAVE_TERMINOS})).scalar_one())
            if version == vigente:
                return False
            if not (vigente.isdecimal() and version.isdecimal() and int(version) == int(vigente) + 1):
                raise ErrorVersionTerminos(
                    f"La versión vigente es la {vigente or '(ninguna)'}: solo se puede activar la siguiente."
                )
            fila = await sesion.execute(
                _ACTIVAR_TERMINOS,
                {"clave": CLAVE_TERMINOS, "version": version, "motivo": f"Versión {version} de los términos y la política"},
            )
            await registrar_auditoria(
                sesion,
                Accion.CONFIGURACION_PLATAFORMA_CAMBIADA,
                "configuracion_plataforma",
                fila.scalar_one(),
                {CLAVE_TERMINOS: vigente},
                {CLAVE_TERMINOS: version},
                None,
                sin_empresa=True,
            )
            return True
    finally:
        await motor.dispose()


def _principal_terminos(url: str, version: str) -> int:
    try:
        activada = asyncio.run(activar_terminos(url, version), loop_factory=fabrica_de_bucle)
    except ErrorVersionTerminos as error:
        print(str(error), file=sys.stderr)
        return 1
    except ErrorRolIndebido:
        print(f"Este comando corre solo con el rol abasto_migraciones ({VARIABLE_DE_URL}).", file=sys.stderr)
        return 2
    except (ErrorConfiguracionBase, ErrorBaseInalcanzable) as error:
        print(f"No pude conectarme a la base: {error}", file=sys.stderr)
        return 2
    print(f"Listo: rige la versión {version} de los términos." if activada else f"La versión {version} ya regía. No cambié nada.")
    return 0


def _correo(valor: str) -> str:
    limpio = valor.strip().lower()
    if "@" not in limpio:
        raise argparse.ArgumentTypeError("escribe un correo, por ejemplo fundador@abasto.test")
    return limpio


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="abasto-admin", description="Comandos de administración de Abasto.")
    subcomandos = parser.add_subparsers(dest="comando", required=True)
    otorgar = subcomandos.add_parser(
        "otorgar-super-admin", help="Marca como super-admin una cuenta que ya existe, con correo verificado y sin empresas."
    )
    otorgar.add_argument("correo", type=_correo, help="correo de la cuenta")
    terminos = subcomandos.add_parser(
        "activar-terminos", help="Deja vigente la versión siguiente de los términos. Va después de publicar la web y la API."
    )
    terminos.add_argument("version", help="la versión que muestra la web publicada, por ejemplo 2")
    retirado = subcomandos.add_parser("pasar-gratis-a-prueba", help="Ya no existe: las empresas están en Gratis para siempre.")
    retirado.add_argument("--dias", type=int, default=None, help=argparse.SUPPRESS)
    retirado.add_argument("--simular", action="store_true", help=argparse.SUPPRESS)
    pasar = subcomandos.add_parser(
        "pasar-prueba-a-gratis", help="Pasa las empresas que siguen en la prueba de 30 días a Gratis para siempre."
    )
    pasar.add_argument("--simular", action="store_true", help="solo muestra las empresas y sus límites, sin cambiar nada")
    return parser


def principal(argv: Sequence[str] | None = None, entorno: Mapping[str, str] = os.environ) -> int:
    """Corre el comando. Devuelve 0 si quedó listo o ya lo era, 1 si rechazó la cuenta y 2 por un uso o un rol indebidos."""
    try:
        argumentos = _parser().parse_args(argv)
    except SystemExit as salida:
        return salida.code if isinstance(salida.code, int) else 2
    if argumentos.comando == "pasar-gratis-a-prueba":
        print(TEXTO_PASO_RETIRADO, file=sys.stderr)
        return 2
    url = entorno.get(VARIABLE_DE_URL, "")
    if not url:
        print(
            f"Falta {VARIABLE_DE_URL}. Corre: uv run --env-file .env abasto-admin otorgar-super-admin <correo>", file=sys.stderr
        )
        return 2
    if argumentos.comando == "activar-terminos":
        return _principal_terminos(url, argumentos.version)
    if argumentos.comando == "pasar-prueba-a-gratis":
        return _principal_paso(url, simular=argumentos.simular)
    try:
        resultado = asyncio.run(otorgar_super_admin(url, argumentos.correo), loop_factory=fabrica_de_bucle)
    except ErrorOtorgamiento as error:
        print(error.mensaje, file=sys.stderr)
        return 1
    except ErrorRolIndebido:
        print(f"Este comando corre solo con el rol abasto_migraciones ({VARIABLE_DE_URL}).", file=sys.stderr)
        return 2
    except (ErrorConfiguracionBase, ErrorBaseInalcanzable) as error:
        print(f"No pude conectarme a la base: {error}", file=sys.stderr)
        return 2
    if resultado.ya_lo_era:
        print(f"La cuenta {resultado.correo} ya era super-admin. No cambié nada.")
    else:
        print(f"Listo: {resultado.correo} ahora es super-admin ({resultado.total} de {resultado.maximo}).")
    return 0


def _principal_paso(url: str, *, simular: bool) -> int:
    try:
        resultado = asyncio.run(pasar_prueba_a_gratis(url, simular=simular), loop_factory=fabrica_de_bucle)
    except ErrorRolIndebido:
        print(f"Este comando corre solo con el rol abasto_migraciones ({VARIABLE_DE_URL}).", file=sys.stderr)
        return 2
    except (ErrorConfiguracionBase, ErrorBaseInalcanzable) as error:
        print(f"No pude conectarme a la base: {error}", file=sys.stderr)
        return 2
    total = len(resultado.empresas)
    if resultado.simulado:
        print(f"Hay {total} empresas en la prueba. No cambié nada (--simular).")
        for paso in resultado.empresas:
            agregados = ", ".join(f"{k}={v}" for k, v in paso.agregados.items()) or "sin límites propios nuevos"
            print(f"- {paso.empresa_id}: {agregados}")
    elif total == 0:
        print("No quedan empresas en la prueba. No cambié nada.")
    else:
        print(f"Listo: {total} empresas pasaron a Gratis para siempre.")
    return 0


def iniciar() -> None:
    """Punto de entrada `abasto-admin`."""
    sys.exit(principal())
