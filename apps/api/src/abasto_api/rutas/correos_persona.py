"""Los correos de la persona: correos opcionales del perfil, baja con el token y dispositivos conocidos (proto/correos, parte 2).

- `GET`/`POST /usuarios/yo/correos_opcionales`: las casillas de las categorías opcionales (`CATEGORIAS`). Rutas "U": las llama
  cualquier persona con sesión y corren con el contexto de usuario sin empresa; escriben `preferencia_aviso` con su RLS.
- `POST /correo/baja/consultar` y `POST /correo/baja`: públicas (token), en `registrar_ruta_publica_con_token`. El token firmado
  va en el cuerpo y es el único control; la transacción fija `app.usuario_actual` al usuario del token y nada más (la RLS de
  `preferencia_aviso` no se relaja). Solo apaga una categoría opcional: nunca un correo esencial.
- `POST /sesion/dispositivo`: la web lo llama al entrar con el navegador y la IP de la persona. Se guarda solo el HMAC con clave
  (`huella_de_dispositivo`), se purgan los vistos hace más de `DIAS_DISPOSITIVO` días y, si es nuevo, se encola el correo.
"""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from abasto_api.autenticacion.contexto import (
    ContextoSolicitud,
    abrir_transaccion,
    contexto_de_usuario,
    registrar_ruta_publica_con_token,
)
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa
from abasto_api.correo.baja import ErrorTokenBaja, clave_de_baja, evento_de_preferencia, leer_baja
from abasto_api.correo.plantillas import CATEGORIAS
from abasto_api.correo.programacion import clave_de_dispositivo, es_dispositivo_nuevo, huella_de_dispositivo, navegador_legible
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.solicitud import solicitud_o_nueva
from abasto_api.trabajos.correos_ciclo import avisar_evento

enrutador = APIRouter(tags=["correos"])

RUTA_BAJA = "/api/v1/correo/baja"
RUTA_BAJA_CONSULTAR = "/api/v1/correo/baja/consultar"
for _ruta in (RUTA_BAJA_CONSULTAR, RUTA_BAJA):
    registrar_ruta_publica_con_token("POST", _ruta)

DIAS_DISPOSITIVO = 180
"""Un navegador que no se usa en 180 días se olvida (minimización): volver con él avisa de nuevo."""
_NO_SIRVE = "Este enlace ya no sirve. Puedes elegir tus correos en tu perfil de Abasto."


class CategoriaCorreo(BaseModel):
    codigo: str
    nombre: str
    activo: bool


class CorreosOpcionales(BaseModel):
    categorias: list[CategoriaCorreo]


class CambiarCorreosOpcionales(ModeloEntrada):
    categorias: dict[Annotated[str, Field(max_length=40)], bool] = Field(max_length=len(CATEGORIAS))


class TokenBaja(ModeloEntrada):
    token: Annotated[str, Field(min_length=20, max_length=300, pattern=r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")]


class BajaConsultada(BaseModel):
    categoria: str
    nombre: str
    mensaje: str


class Dispositivo(ModeloEntrada):
    agente: Annotated[str, Field(max_length=512)] = ""
    ip: Annotated[str, Field(max_length=64)] = ""


_PREFERENCIAS = text("SELECT evento, por_correo FROM abasto.preferencia_aviso WHERE usuario_id = app.usuario_actual()")
_GUARDAR = text(
    "INSERT INTO abasto.preferencia_aviso (usuario_id, evento, por_correo) VALUES (app.usuario_actual(), :evento, :activo) "
    "ON CONFLICT (usuario_id, evento) DO UPDATE SET por_correo = EXCLUDED.por_correo "
    "WHERE abasto.preferencia_aviso.por_correo IS DISTINCT FROM EXCLUDED.por_correo"
)


async def _leer(sesion: object) -> CorreosOpcionales:
    filas = {str(f.evento): bool(f.por_correo) for f in await sesion.execute(_PREFERENCIAS)}  # type: ignore[attr-defined]
    return CorreosOpcionales(
        categorias=[
            CategoriaCorreo(codigo=c, nombre=n, activo=filas.get(evento_de_preferencia(c), True)) for c, n in CATEGORIAS.items()
        ]
    )


@enrutador.get("/usuarios/yo/correos_opcionales", response_model=CorreosOpcionales)
async def ver_correos_opcionales(
    solicitud: Request, identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario)]
) -> CorreosOpcionales:
    """Las categorías opcionales y si la persona las recibe (sin fila, sí). Los esenciales no aparecen: siempre llegan."""
    async with abrir_transaccion(solicitud, identidad) as sesion:
        return await _leer(sesion)


@enrutador.post("/usuarios/yo/correos_opcionales", response_model=CorreosOpcionales)
async def cambiar_correos_opcionales(
    solicitud: Request, identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario)], datos: CambiarCorreosOpcionales
) -> CorreosOpcionales:
    """Prende o apaga categorías opcionales. Una categoría que no existe es 422."""
    desconocidas = sorted(set(datos.categorias) - set(CATEGORIAS))
    if desconocidas:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Esa categoría de correo no existe.")
    async with abrir_transaccion(solicitud, identidad) as sesion:
        for categoria, activo in datos.categorias.items():
            await sesion.execute(_GUARDAR, {"evento": evento_de_preferencia(categoria), "activo": activo})
        return await _leer(sesion)


def _contexto_del_token(usuario_id: UUID) -> ContextoC7:
    """El contexto de la persona del token, sin empresa: solo alcanza su propia `preferencia_aviso`."""
    return ContextoC7(
        empresa_id=None,
        usuario_id=usuario_id,
        rol=RolContexto.USUARIO,
        sucursal_ids=TODAS,
        acceso_soporte_id=None,
        es_plataforma=False,
        actor_tipo=ActorTipo.USUARIO,
        solicitud_id=solicitud_o_nueva(),
    )


def _leer_token(solicitud: Request, token: str) -> tuple[UUID, str]:
    try:
        pedido = leer_baja(clave_de_baja(solicitud.app.state.config.cursor_clave_hmac), token, datetime.now(UTC))
    except ErrorTokenBaja:
        raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=_NO_SIRVE) from None
    return pedido.usuario_id, pedido.categoria


@enrutador.post(RUTA_BAJA_CONSULTAR.removeprefix("/api/v1"), response_model=BajaConsultada)
async def consultar_baja(solicitud: Request, datos: TokenBaja) -> BajaConsultada:
    """Qué categoría apaga el enlace, para la página de confirmación. No escribe nada."""
    _usuario, categoria = _leer_token(solicitud, datos.token)
    nombre = CATEGORIAS[categoria]
    return BajaConsultada(categoria=categoria, nombre=nombre, mensaje=f"Dejarás de recibir: {nombre}.")


@enrutador.post(RUTA_BAJA.removeprefix("/api/v1"), response_model=BajaConsultada)
async def aplicar_baja(solicitud: Request, datos: TokenBaja) -> BajaConsultada:
    """Apaga la categoría del token para su persona (RFC 8058: lo llama también el «un clic» del cliente de correo). Repetible."""
    usuario_id, categoria = _leer_token(solicitud, datos.token)
    async with sesion_de_empresa(solicitud.app.state.motores.api, _contexto_del_token(usuario_id)) as sesion:
        existe = (await sesion.execute(text("SELECT 1 FROM abasto.usuario WHERE id = app.usuario_actual()"))).first()
        if existe is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=_NO_SIRVE)
        await sesion.execute(_GUARDAR, {"evento": evento_de_preferencia(categoria), "activo": False})
    nombre = CATEGORIAS[categoria]
    return BajaConsultada(categoria=categoria, nombre=nombre, mensaje=f"Listo: ya no te mandaremos «{nombre}».")


_PURGAR = text(
    "DELETE FROM abasto.dispositivo_conocido WHERE usuario_id = app.usuario_actual() "
    "AND visto_en < now() - make_interval(days => :dias)"
)
_CONOCIDAS = text("SELECT huella FROM abasto.dispositivo_conocido WHERE usuario_id = app.usuario_actual()")
_ANOTAR = text(
    "INSERT INTO abasto.dispositivo_conocido (usuario_id, huella) VALUES (app.usuario_actual(), :huella) "
    "ON CONFLICT (usuario_id, huella) DO UPDATE SET visto_en = now()"
)


@enrutador.post("/sesion/dispositivo", status_code=204)
async def anotar_dispositivo(
    solicitud: Request, identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario)], datos: Dispositivo
) -> None:
    """Anota el navegador con que entró la persona (solo su HMAC) y, si es nuevo, encola el aviso por correo."""
    clave = clave_de_dispositivo(solicitud.app.state.config.cursor_clave_hmac)
    huella = huella_de_dispositivo(clave, identidad.usuario_id, datos.agente, datos.ip)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        await sesion.execute(_PURGAR, {"dias": DIAS_DISPOSITIVO})
        conocidas = {str(h) for h in (await sesion.execute(_CONOCIDAS)).scalars()}
        await sesion.execute(_ANOTAR, {"huella": huella})
    # TODO(definitiva): el super-admin no tiene empresa; su aviso de dispositivo nuevo saldrá con los correos de plataforma.
    if es_dispositivo_nuevo(huella, conocidas) and identidad.emp is not None and not identidad.sa:
        await avisar_evento(
            getattr(solicitud.app.state, "cola", None),
            "nuevo_dispositivo",
            empresa_id=identidad.emp,
            referencia_id=identidad.usuario_id,
            usuario_id=identidad.usuario_id,
            navegador=navegador_legible(datos.agente),
            huella=huella,
        )
