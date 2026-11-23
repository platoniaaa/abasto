"""Rutas de los conectores (02 RF-DAT-200 a RF-DAT-204), solo con la función `conectores` del plan (Premium y Corporativo).

De empresa (el Administrador, o el fundador con acceso de soporte de lectura y escritura durante la puesta en marcha):

- `GET /conectores/catalogo`: qué sistemas se pueden conectar y qué datos pide cada uno.
- `GET /conectores`, `GET /conectores/{id}`: estado, última sincronización, error en palabras y bitácora (RF-DAT-204.CA1).
- `POST /conectores`: crea uno (con sus credenciales, que se cifran y no vuelven a mostrarse). El receptor devuelve su
  secreto de firma esta única vez.
- `PATCH /conectores/{id}` (`If-Match`): nombre, frecuencia, mapeo de sucursales, configuración, activar o pausar.
- `DELETE /conectores/{id}` (`If-Match`).
- `POST /conectores/{id}/credenciales`, `/rotar_secreto`, `/probar` y `/sincronizar`.

Pública con firma: `POST /integraciones/entrada/{receptor}/{tipo}` (el receptor genérico;
`receptor` lo da el conector). Su único control es
la firma HMAC con el secreto del conector (`conectores.webhook`): sin firma válida responde 401 y no cambia nada.

Del panel: `GET /plataforma/empresas/{empresa_id}/conectores`, el estado técnico para el fundador, sin credenciales.

En `local` y `ci` el cliente HTTP es simulado (respuestas sintéticas de `conectores/simulaciones`): probar la conexión y
sincronizar funcionan sin internet ni cuentas.
"""

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request
from fastapi.responses import JSONResponse
from pydantic import Field, SecretStr

from abasto_api.autenticacion.contexto import ContextoSolicitud, abrir_transaccion, registrar_ruta_publica_con_token
from abasto_api.autenticacion.reautenticacion import segunda_clave_obligatoria, verificar_reautenticacion_con_codigo
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa
from abasto_api.conectores import servicio, webhook
from abasto_api.conectores.cifrado import ClaveCifrado
from abasto_api.conectores.http import ClienteHttp, cliente_para_ambiente
from abasto_api.conectores.registro import TipoConector
from abasto_api.controles import dependencias_de_empresa, dependencias_de_plataforma
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.ip_cliente import ip_del_cliente
from abasto_api.permisos import Accion
from abasto_api.planes import ClaveFuncion, exigir_funcion, funcion_habilitada
from abasto_api.revision_fila import RespuestaEditable, exigir_if_match
from abasto_api.solicitud import solicitud_o_nueva

enrutador = APIRouter(tags=["conectores"])
enrutador_plataforma = APIRouter(prefix="/plataforma", tags=["plataforma"])

_VER = dependencias_de_empresa(Accion.EMPRESA_VER)
_EDITAR = dependencias_de_empresa(Accion.EMPRESA_EDITAR)
_EDITAR_CREDENCIALES = dependencias_de_empresa(Accion.EMPRESA_EDITAR, reautenticar=True)
"""Cambiar credenciales o el secreto del receptor es delicado: pide la reautenticación con código (B10; 06 RF-SEG-012)."""

RUTA_ENTRADA = "/api/v1/integraciones/entrada/{receptor}/{tipo}"
registrar_ruta_publica_con_token("POST", RUTA_ENTRADA)

Credencial = Annotated[SecretStr, Field(max_length=2000)]
NombreCampo = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[a-z_]+$")]


class ConectorNuevo(ModeloEntrada):
    tipo: TipoConector
    nombre: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    credenciales: Annotated[dict[NombreCampo, Credencial], Field(max_length=10)] = Field(default_factory=dict)
    configuracion: Annotated[dict[str, Any], Field(max_length=20)] = Field(default_factory=dict)


class Credenciales(ModeloEntrada):
    credenciales: Annotated[dict[NombreCampo, Credencial], Field(min_length=1, max_length=10)]


class CambiosConector(ModeloEntrada):
    nombre: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    activo: bool | None = None
    frecuencia_minutos: Annotated[int, Field(ge=15, le=1440)] | None = None
    mapeo_sucursales: Annotated[dict[Annotated[str, Field(max_length=80)], Annotated[str, Field(max_length=40)] | None],
                                Field(max_length=200)] | None = None  # fmt: skip
    configuracion: Annotated[dict[str, Any], Field(max_length=20)] | None = None


def _identidad(solicitud: Request) -> ContextoSolicitud:
    identidad: ContextoSolicitud = solicitud.state.contexto_solicitud
    return identidad


def clave_de(solicitud: Request) -> ClaveCifrado:
    estado = solicitud.app.state
    if getattr(estado, "clave_conectores", None) is None:
        estado.clave_conectores = ClaveCifrado.desde_config(estado.config)
    clave: ClaveCifrado = estado.clave_conectores
    return clave


def http_de(solicitud: Request) -> ClienteHttp:
    """El cliente HTTP de los conectores; las pruebas lo reemplazan en `app.state.http_conectores`."""
    estado = solicitud.app.state
    if getattr(estado, "http_conectores", None) is None:
        estado.http_conectores = cliente_para_ambiente(estado.config.ambiente)
    http: ClienteHttp = estado.http_conectores
    return http


def _texto(credenciales: dict[str, SecretStr]) -> dict[str, str]:
    return {k: v.get_secret_value() for k, v in credenciales.items()}


@enrutador.get("/conectores/catalogo", dependencies=_VER)
async def catalogo(solicitud: Request) -> list[dict[str, Any]]:
    """Los sistemas que se pueden conectar, con los pasos y los datos que pide cada uno (sin valores)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
    return servicio.catalogo()


@enrutador.get("/conectores", dependencies=_VER)
async def listar(solicitud: Request) -> dict[str, Any]:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
        return {"datos": await servicio.listar(sesion)}


@enrutador.post("/conectores", status_code=201, dependencies=_EDITAR)
async def crear(solicitud: Request, cuerpo: ConectorNuevo) -> JSONResponse:
    """Crea el conector. Las credenciales se guardan cifradas; el receptor trae `secreto_firma` solo en esta respuesta.

    Con credenciales, o si es el receptor (que nace con su secreto de firma), pide la reautenticación con código (B10).
    """
    if cuerpo.credenciales or cuerpo.tipo == "webhook":
        claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
        verificar_reautenticacion_con_codigo(
            _identidad(solicitud), claves.reautenticacion_vigencia_minutos, segunda_clave_obligatoria(solicitud)
        )
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
        conector, secreto = await servicio.crear(
            sesion, clave_de(solicitud), cuerpo.tipo, cuerpo.nombre, _texto(cuerpo.credenciales), cuerpo.configuracion
        )
    contenido = {"conector": conector, "secreto_firma": secreto}
    respuesta = RespuestaEditable(jsonable(contenido), status_code=201)
    respuesta.headers["Location"] = f"/api/v1/conectores/{conector['id']}"
    return respuesta


def jsonable(valor: Any) -> Any:
    from fastapi.encoders import jsonable_encoder  # noqa: PLC0415

    return jsonable_encoder(valor)


@enrutador.get("/conectores/{conector_id}", dependencies=_VER, response_class=RespuestaEditable, status_code=200)
async def ver(solicitud: Request, conector_id: UUID) -> Any:
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
        return RespuestaEditable(jsonable(await servicio.ver(sesion, conector_id)))


@enrutador.patch("/conectores/{conector_id}", dependencies=_EDITAR, response_class=RespuestaEditable, status_code=200)
async def actualizar(
    solicitud: Request, conector_id: UUID, revision: Annotated[int, Depends(exigir_if_match)], cuerpo: CambiosConector
) -> Any:
    """Mapeo de sucursales, frecuencia, configuración y activar o pausar. Activar programa la primera sincronización ya."""
    cambios = cuerpo.model_dump(exclude_unset=True)
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
        return RespuestaEditable(jsonable(await servicio.actualizar(sesion, conector_id, revision, cambios)))


@enrutador.delete("/conectores/{conector_id}", status_code=204, dependencies=_EDITAR)
async def borrar(solicitud: Request, conector_id: UUID, revision: Annotated[int, Depends(exigir_if_match)]) -> None:
    """Borra el conector, sus credenciales y su bitácora. Los datos que ya trajo quedan."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
        await servicio.borrar(sesion, conector_id, revision)


@enrutador.post("/conectores/{conector_id}/credenciales", dependencies=_EDITAR_CREDENCIALES)
async def credenciales(solicitud: Request, conector_id: UUID, cuerpo: Credenciales) -> Any:
    """Reemplaza las credenciales. La respuesta trae solo su pista (los últimos 4 caracteres)."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
        return jsonable(
            await servicio.guardar_credenciales(sesion, clave_de(solicitud), conector_id, _texto(cuerpo.credenciales))
        )


@enrutador.post("/conectores/{conector_id}/rotar_secreto", dependencies=_EDITAR_CREDENCIALES)
async def rotar_secreto(solicitud: Request, conector_id: UUID) -> Any:
    """El receptor recibe un secreto de firma nuevo (se muestra esta única vez); el anterior deja de servir."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
        conector, secreto = await servicio.rotar_secreto(sesion, clave_de(solicitud), conector_id)
    return jsonable({"conector": conector, "secreto_firma": secreto})


@enrutador.post("/conectores/{conector_id}/probar", dependencies=_EDITAR)
async def probar(solicitud: Request, conector_id: UUID) -> Any:
    """Prueba la conexión y propone el mapeo de sucursales. En local la respuesta del sistema es simulada."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
        return jsonable(await servicio.probar(sesion, clave_de(solicitud), conector_id, http_de(solicitud), _dormir(solicitud)))


@enrutador.post("/conectores/{conector_id}/sincronizar", dependencies=_EDITAR)
async def sincronizar(solicitud: Request, conector_id: UUID) -> Any:
    """Sincroniza ahora (también productos y proveedores) y devuelve la fila de la bitácora."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        await exigir_funcion(sesion, ClaveFuncion.CONECTORES)
        return jsonable(
            await servicio.sincronizar(
                sesion, clave_de(solicitud), conector_id, "manual", http_de(solicitud), dormir=_dormir(solicitud)
            )
        )


async def _rechazar_sin_firma(solicitud: Request) -> ErrorAbasto:
    """Cuenta el envío sin firma válida contra la IP del cliente (429 si se pasó) y devuelve el 401 del receptor."""
    claves = await solicitud.app.state.claves_solicitud.vigentes(solicitud.app.state.motores.api)
    solicitud.app.state.limitador.consumir(claves.limite("tasa_webhooks_por_minuto"), ip_del_cliente(solicitud))
    return ErrorAbasto(CodigoError.NO_AUTENTICADO, mensaje="Firma inválida o receptor inexistente.")


@enrutador.post(RUTA_ENTRADA.removeprefix("/api/v1"))
async def entrada(
    solicitud: Request,
    receptor: Annotated[str, Path(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]+$")],
    tipo: Literal["proveedores", "productos", "stock", "ventas"],
) -> Any:
    """El receptor genérico: un CSV, un Excel o `{"filas": [...]}` firmado con HMAC (`X-Abasto-Firma`). 401 si la firma no sirve.

    `Idempotency-Key` (opcional) identifica el envío; sin ella, la huella del cuerpo. El mismo envío se procesa una sola vez.
    Solo los envíos sin firma válida cuentan contra la IP real (`tasa_webhooks_por_minuto`): detrás del proxy de la nube todos
    los integradores comparten la IP, y la basura de uno no debe cortar los receptores de las demás empresas.
    """
    cuerpo = await solicitud.body()
    abierto = webhook.abrir_receptor(receptor)
    if abierto is None:
        raise await _rechazar_sin_firma(solicitud)
    empresa_id, conector_id = abierto
    contexto = ContextoC7(
        empresa_id=empresa_id,
        usuario_id=None,
        rol=RolContexto.SISTEMA,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.SISTEMA,
        solicitud_id=solicitud_o_nueva(),
    )
    async with sesion_de_empresa(solicitud.app.state.motores.api, contexto) as sesion:
        secreto = await servicio.secreto_del_receptor(sesion, clave_de(solicitud), conector_id)
        firma = solicitud.headers.get(webhook.CABECERA_FIRMA)
        valida = secreto is not None and webhook.firma_valida(secreto, cuerpo, firma)
    if not valida:
        raise await _rechazar_sin_firma(solicitud)
    async with sesion_de_empresa(solicitud.app.state.motores.api, contexto) as sesion:
        if not await funcion_habilitada(sesion, ClaveFuncion.CONECTORES):
            raise ErrorAbasto(CodigoError.FUNCION_NO_HABILITADA, detalle={"funcion": ClaveFuncion.CONECTORES.value})
        if not cuerpo:
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El envío llegó vacío.")
        ejecucion = await servicio.recibir(
            sesion, conector_id, tipo, cuerpo, solicitud.headers.get("content-type", "text/csv").lower(),
            solicitud.headers.get("Idempotency-Key"),
        )  # fmt: skip
    return jsonable({k: ejecucion[k] for k in ("id", "resultado", "detalle", "mensaje_error") if k in ejecucion}
                    | {"repetida": bool(ejecucion.get("repetida"))})  # fmt: skip


@enrutador_plataforma.get(
    "/empresas/{empresa_id}/conectores", dependencies=dependencias_de_plataforma(Accion.PLATAFORMA_EMPRESAS_VER)
)
async def conectores_de_la_empresa(solicitud: Request, empresa_id: UUID) -> Any:
    """Para el fundador: tipo, si tiene credenciales, última sincronización, fallas y error. Nunca credenciales ni datos."""
    async with abrir_transaccion(solicitud, _identidad(solicitud)) as sesion:
        return jsonable({"datos": await servicio.de_la_empresa(sesion, empresa_id)})


def _dormir(solicitud: Request) -> Any:
    """La espera entre reintentos; las pruebas la reemplazan en `app.state.dormir_conectores` para no esperar de verdad."""
    return getattr(solicitud.app.state, "dormir_conectores", None)
