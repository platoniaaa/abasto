"""La fixture `cuentas` de las pruebas de sesión, cuenta del usuario y registro de la empresa (Tarea 10 de B1).

Todos los datos son sintéticos (`@abasto.test`, "Ferretería Prueba Uno SpA"). La conexión de administración (`postgres`) solo
prepara datos y lee lo que la prueba comprueba; el aislamiento nunca se comprueba con ella. Lo que la prueba pide pasa por la
API, que se conecta con `abasto_api`.
"""

import asyncio
import contextlib
import json
from collections.abc import Callable, Iterator, Sequence
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.rows import namedtuple_row
from psycopg.types.json import Jsonb
from utiles_api import cliente_de
from utiles_auth import (
    ORIGEN_PRUEBA,
    EmisorDeTokens,
    RelojFalso,
    ServidorJwks,
    UsuarioBA,
    crear_membresia_prueba,
    crear_sesion_ba,
    crear_sucursal_prueba,
    llevar_empresa_a_estado,
)
from utiles_bd import UrlsBase, config_hacia
from utiles_correo import REMITENTE
from utiles_puerta import TERMINOS_VIGENTES, fijar_contexto, insertar_usuario_ba, marcar_super_admin

from abasto_api.aplicacion import crear_aplicacion
from abasto_api.autenticacion.tasa import CacheClavesSolicitud
from abasto_api.bd import adaptador
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, Motores, RolContexto, crear_motores
from abasto_api.claves import ClavesPlataforma
from abasto_api.config import Configuracion
from abasto_api.correo.adaptador import AdaptadorCorreo
from abasto_api.correo.buzon import BuzonArchivos
from abasto_api.correo.dependencias import adaptador_de_correo
from abasto_api.correo.mensaje import ErrorEnvioPermanente, MensajeCorreo, ResultadoEnvio


@dataclass(frozen=True)
class Persona:
    """Una cuenta de prueba: su fila de Better Auth y su fila espejo en `abasto.usuario`."""

    usuario_id: UUID
    auth_user_id: str
    correo: str
    nombre: str
    es_super_admin: bool = False

    @property
    def usuario_ba(self) -> UsuarioBA:
        return UsuarioBA(auth_user_id=self.auth_user_id, usuario_id=self.usuario_id, correo=self.correo)


class _AdaptadorEspiado:
    """Llama a `al_enviar` con cada mensaje y después lo entrega al buzón de archivos."""

    def __init__(self, buzon: BuzonArchivos, al_enviar: Callable[[MensajeCorreo], None]) -> None:
        self._buzon = buzon
        self._al_enviar = al_enviar

    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio:
        self._al_enviar(mensaje)
        return await self._buzon.enviar(mensaje)


class _AdaptadorQueFalla:
    async def enviar(self, mensaje: MensajeCorreo) -> ResultadoEnvio:
        raise ErrorEnvioPermanente


class Cuentas:
    """El mundo de una prueba: la API sobre una base desechable y los ayudantes para preparar y leer datos."""

    def __init__(
        self,
        *,
        base: UrlsBase,
        config: Configuracion,
        app: FastAPI,
        cliente: TestClient,
        motor_api: Any,
        emisor: EmisorDeTokens,
        admin: psycopg.Connection[Any],
        auth: psycopg.Connection[Any],
        migraciones: psycopg.Connection[Any],
        buzon: Path,
    ) -> None:
        self.base = base
        self.config = config
        self.app = app
        self.cliente = cliente
        self.motor_api = motor_api
        self._emisor = emisor
        self._admin = admin
        self._auth = auth
        self._migraciones = migraciones
        self._buzon = buzon
        self._ahora = datetime.now(UTC)

    @property
    def cliente_sin_relanzar(self) -> TestClient:
        """El mismo cliente, que responde 500 en vez de relanzar un error no previsto en la prueba."""
        self.cliente._transport.raise_server_exceptions = False  # type: ignore[attr-defined]
        return self.cliente

    @property
    def carpeta_buzon(self) -> Path:
        """La carpeta del buzón de archivos donde caen los correos de la prueba."""
        return self._buzon

    # --- personas, empresas y membresías
    def persona(
        self, correo: str, nombre: str = "Ana Prueba", *, super_admin: bool = False, terminos_version: str = TERMINOS_VIGENTES
    ) -> Persona:
        """Una cuenta de Better Auth con su `account` de contraseña; el espejo crea `abasto.usuario`.

        No deja `terminos_aceptados_en`: así crear a la persona no escribe en la auditoría.
        """
        auth_user_id = insertar_usuario_ba(
            self._auth, correo, nombre=nombre, terminos_version=terminos_version, terminos_aceptados_en=None
        )
        self._auth.execute(
            'INSERT INTO better_auth.account (id, "accountId", "providerId", "userId", password, "createdAt", "updatedAt") '
            "VALUES (%s, %s, 'credential', %s, 'valor-de-prueba', now(), now())",
            (uuid4().hex, auth_user_id, auth_user_id),
        )
        if super_admin:
            marcar_super_admin(self._migraciones, auth_user_id)
        usuario_id = self.valor("SELECT id FROM abasto.usuario WHERE auth_user_id = %(a)s", a=auth_user_id)
        return Persona(usuario_id, auth_user_id, correo, nombre, super_admin)

    def empresa(self, admin: Persona, nombre: str, *, estado: str = "activa", plan: str | None = "gratis") -> UUID:
        """Registra la empresa con `POST /api/v1/registro` y, si hace falta, la lleva a `suspendida` o `por_eliminar`.

        El registro deja la empresa en la prueba de 30 días (decisión del fundador, 17-11-2026).
        Las pruebas de B1 y B2 se escribieron
        con los límites de Gratis, así que por defecto se le cambia el plan a Gratis; `plan=None` la deja en la prueba.
        """
        r = self.cliente.post("/api/v1/registro", json={"nombre_fantasia": nombre}, headers=self.cabeceras(admin))
        assert r.status_code == 201, r.text
        empresa_id = UUID(r.json()["id"])
        if plan is not None:
            self.cambiar_plan(empresa_id, plan)
        if estado != "activa":
            llevar_empresa_a_estado(self._admin, empresa_id, estado)  # type: ignore[arg-type]
        return empresa_id

    def miembro(
        self, empresa_id: UUID, persona: Persona, rol: str, sucursal_ids: Sequence[UUID] = (), *, estado: str = "activa"
    ) -> UUID:
        return crear_membresia_prueba(
            self._admin,
            empresa_id,
            persona.usuario_ba,
            rol,
            estado=estado,  # type: ignore[arg-type]
            sucursal_ids=sucursal_ids,
        )

    def cambiar_plan(self, empresa_id: UUID, codigo: str, *, vence_en: str | None = None) -> None:
        """Pone la empresa en la versión vigente del plan `codigo`, sin pasar por la API (preparación de la prueba)."""
        self._admin.execute(
            "UPDATE abasto.plan_asignado SET plan_id = (SELECT id FROM app.plan_vigente(%(codigo)s)), "
            "desde = now() - interval '40 days', vence_en = CAST(%(vence)s AS timestamptz) "
            "WHERE empresa_id = %(empresa)s AND hasta IS NULL",
            {"codigo": codigo, "vence": vence_en, "empresa": empresa_id},
        )

    def fijar_tope_ia_de_gratis(self, tope: str) -> None:
        """Una versión nueva de Gratis, desde ahora, con otro tope de IA (USD/mes). Las pruebas de B7 se escribieron con el tope
        de 2 USD; desde Gratis para siempre (25-11-2026) es 5 USD. Va antes de crear las empresas de la prueba."""
        columnas = (
            "codigo, nombre, limite_sucursales, limite_usuarios, limite_productos, red_multisucursal, abastin_permanente, "
            "conectores, canales_mensajeria, cobro_en_linea, onboarding_conversacional, portal_b2b, precio_mensual_clp, "
            "limite_proveedores, limite_cargas_mes, limite_mensajes_abastin_mes, historial_meses, envio_pedidos_proveedor, "
            "avisos_externos"
        )
        self._admin.execute(
            f"INSERT INTO abasto.plan ({columnas}, ia_tope_mensual_usd, vigente_desde, motivo) "  # noqa: S608
            f"SELECT {columnas}, CAST(%(tope)s AS numeric), now(), 'Tope de IA de la prueba' FROM app.plan_vigente('gratis')",
            {"tope": tope},
        )

    def ver_historial_completo(self, empresa_id: UUID) -> None:
        """Límite propio de 120 meses de historial visible: las pruebas con fechas fijas (caso A1, marzo de 2026) siguen viendo
        sus ventas aunque el plan gratis muestre solo los últimos 3 meses (25-11-2026)."""
        self._admin.execute(
            "UPDATE abasto.plan_asignado SET limites_propios = limites_propios || '{\"historial_meses\": 120}'::jsonb "
            "WHERE empresa_id = %(e)s AND hasta IS NULL",
            {"e": empresa_id},
        )

    def llevar_empresa_a(self, empresa_id: UUID, estado: str) -> None:
        """Lleva una empresa `activa` a `suspendida` o `por_eliminar` con las transiciones de 00 §6.7."""
        llevar_empresa_a_estado(self._admin, empresa_id, estado)  # type: ignore[arg-type]

    def fijar_configuracion(self, clave: str, valor: object) -> None:
        """Inserta la fila vigente de `configuracion_plataforma` (de solo inserción) y obliga a la API a releer sus claves."""
        with self._admin.transaction():
            fijar_contexto(self._admin, rol="plataforma", es_plataforma=True, actor_tipo="super_admin")
            self._admin.execute(
                "INSERT INTO abasto.configuracion_plataforma (clave, valor, vigente_desde, motivo) "
                "VALUES (%s, %s, now(), 'Cambio de la prueba')",
                (clave, Jsonb(valor)),
            )
        self.app.state.claves_solicitud = CacheClavesSolicitud()

    def sucursal(self, empresa_id: UUID, codigo: str, nombre: str) -> UUID:
        sucursal_id = crear_sucursal_prueba(self._admin, empresa_id, codigo)
        self.ejecutar("UPDATE abasto.sucursal SET nombre = %(n)s WHERE id = %(i)s", n=nombre, i=sucursal_id)
        return sucursal_id

    def sucursal_principal(self, empresa_id: UUID) -> UUID:
        principal: UUID = self.valor(
            "SELECT id FROM abasto.sucursal WHERE empresa_id = %(e)s AND codigo = 'principal'", e=empresa_id
        )
        return principal

    # --- llamadas
    def cabeceras(
        self,
        persona: Persona,
        empresa_id: UUID | None = None,
        *,
        reautenticado_hace: timedelta | None = timedelta(minutes=1),
        con_clave: bool = True,
        segundo_factor_hace: timedelta | None = None,
    ) -> dict[str, str]:
        """`Authorization` con la sesión de `persona` (activa en `empresa_id`) y, si se pide, una `Idempotency-Key` nueva.

        Con `segundo_factor_hace`, la sesión verificó el código TOTP hace ese tiempo (B10): `mfa` y `mfa_en` en el token y
        `segundo_factor_verificado_en` en la base.
        """
        reautenticado_en = None if reautenticado_hace is None else datetime.now(UTC) - reautenticado_hace
        sesion = crear_sesion_ba(self._auth, persona.usuario_ba, empresa_id, reautenticado_en=reautenticado_en)
        mfa_en = None if segundo_factor_hace is None else (datetime.now(UTC) - segundo_factor_hace).replace(microsecond=0)
        if mfa_en is not None:
            self._auth.execute(
                "UPDATE better_auth.session SET segundo_factor_verificado_en = %s WHERE id = %s", (mfa_en, sesion.sid)
            )
        token = self._emisor.emitir(
            sub=persona.auth_user_id,
            sid=sesion.sid,
            emp=empresa_id,
            sa=persona.es_super_admin,
            reauth_en=None if reautenticado_en is None else reautenticado_en.replace(microsecond=0),
            mfa=None if mfa_en is None else True,
            mfa_en=mfa_en,
        )
        cabeceras = {"Authorization": f"Bearer {token}"}
        if con_clave:
            cabeceras["Idempotency-Key"] = str(uuid4())
        return cabeceras

    # --- lectura y preparación con la conexión de administración
    def valor(self, sql: str, **p: Any) -> Any:
        fila = self._admin.execute(sql, p).fetchone()
        assert fila is not None, sql
        return fila[0]

    def fila(self, sql: str, **p: Any) -> tuple[Any, ...]:
        fila = self._admin.execute(sql, p).fetchone()
        assert fila is not None, sql
        return tuple(fila)

    def filas(self, sql: str, **p: Any) -> list[tuple[Any, ...]]:
        return [tuple(f) for f in self._admin.execute(sql, p).fetchall()]

    def ejecutar(self, sql: str, **p: Any) -> None:
        self._admin.execute(sql, p)

    def auditoria(self, empresa_id: UUID) -> list[Any]:
        with self._admin.cursor(row_factory=namedtuple_row) as cursor:
            cursor.execute("SELECT * FROM abasto.auditoria WHERE empresa_id = %s ORDER BY instante, id", (empresa_id,))
            return cursor.fetchall()

    # --- correo
    def correos(self) -> list[dict[str, Any]]:
        """Los `.json` del buzón, en orden."""
        return [json.loads(ruta.read_text(encoding="utf-8")) for ruta in sorted(self._buzon.glob("*.json"))]

    def espiar_correo(self, al_enviar: Callable[[MensajeCorreo], None]) -> None:
        espiado: AdaptadorCorreo = _AdaptadorEspiado(BuzonArchivos(self._buzon, REMITENTE, "ci"), al_enviar)
        self.app.dependency_overrides[adaptador_de_correo] = lambda: espiado

    def correo_que_falla(self) -> None:
        falla: AdaptadorCorreo = _AdaptadorQueFalla()
        self.app.dependency_overrides[adaptador_de_correo] = lambda: falla

    # --- contexto C7 para las pruebas que abren la transacción ellas mismas
    def contexto(self, persona: Persona, empresa_id: UUID | None, *, rol: str, actor_tipo: str) -> ContextoC7:
        """Un C7 con ese rol y ese actor. Los roles de soporte llevan un acceso de soporte real de la empresa."""
        acceso_soporte_id = None
        if rol.startswith("soporte") and empresa_id is not None:
            acceso_soporte_id = self._acceso_de_soporte(
                persona, empresa_id, "lectura_escritura" if rol.endswith("escritura") else "lectura"
            )
        return ContextoC7(
            empresa_id=empresa_id,
            usuario_id=persona.usuario_id,
            rol=RolContexto(rol),
            sucursal_ids=() if rol == RolContexto.ENCARGADO_SUCURSAL else TODAS,
            acceso_soporte_id=acceso_soporte_id,
            es_plataforma=False,
            actor_tipo=ActorTipo(actor_tipo),
            solicitud_id="sol-prueba",
        )

    def _acceso_de_soporte(self, persona: Persona, empresa_id: UUID, alcance: str) -> UUID:
        from utiles_puerta import insertar_acceso_soporte  # aquí y no arriba: solo lo usan las pruebas de soporte

        administrador = self.valor(
            "SELECT usuario_id FROM abasto.membresia WHERE empresa_id = %(e)s AND rol = 'administrador' LIMIT 1", e=empresa_id
        )
        return insertar_acceso_soporte(
            self._admin, empresa_id, autorizado_por=administrador, solicitado_por=persona.usuario_id, alcance=alcance
        )


@pytest.fixture
def cuentas(
    base_desechable: UrlsBase,
    config_migrada: Configuracion,
    emisor_de_tokens: EmisorDeTokens,
    servidor_jwks: ServidorJwks,
    reloj_falso: RelojFalso,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Cuentas]:
    """La API hacia una base desechable, con el JWKS local, el buzón en `tmp_path` y los ayudantes de `Cuentas`."""
    buzon = tmp_path / "buzon"
    monkeypatch.setenv("ABASTO_BUZON_DIR", str(buzon))
    configuracion = config_hacia(config_migrada, base_desechable).model_copy(
        update={"web_origen": ORIGEN_PRUEBA, "web_jwks_url": servidor_jwks.url, "trabajador_en_proceso": False}
    )
    motores: Motores = crear_motores(configuracion, ClavesPlataforma.por_defecto())
    with ExitStack() as pila:
        admin, auth, migraciones = (
            pila.enter_context(psycopg.connect(url, autocommit=True))
            for url in (base_desechable.admin, base_desechable.auth, base_desechable.migraciones)
        )
        app = crear_aplicacion(configuracion, reloj=reloj_falso)
        cliente = pila.enter_context(cliente_de(app))
        try:
            yield Cuentas(
                base=base_desechable,
                config=configuracion,
                app=app,
                cliente=cliente,
                motor_api=motores.api,
                emisor=emisor_de_tokens,
                admin=admin,
                auth=auth,
                migraciones=migraciones,
                buzon=buzon,
            )
        finally:

            async def cerrar() -> None:
                await motores.api.dispose()
                await motores.trabajador.dispose()

            with contextlib.suppress(Exception), asyncio.Runner(loop_factory=adaptador.fabrica_de_bucle) as ejecutor:
                ejecutor.run(cerrar())
