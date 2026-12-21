"""Los correos de la persona: correos opcionales del perfil, baja con el token y dispositivos conocidos (proto/correos, parte 2).

- `GET`/`POST /usuarios/yo/correos_opcionales`: las casillas de las categorías opcionales (`CATEGORIAS`). Rutas "U": las llama
  cualquier persona con sesión y corren con el contexto de usuario sin empresa; escriben `preferencia_aviso` con su RLS.
- `POST /correo/baja/consultar` y `POST /correo/baja`: públicas (token), en `registrar_ruta_publica_con_token`. El token firmado
  va en el cuerpo y es el único control; la transacción fija `app.usuario_actual` al usuario del token y nada más (la RLS de
  `preferencia_aviso` no se relaja). Solo apaga una categoría opcional: nunca un correo esencial.
- `POST /sesion/dispositivo`: lo llama el servidor de la web desde el gancho `after` de Better Auth, en toda sesión nueva (entrar
  con correo, con Google, al verificar el correo), con el user agent y la IP de la petición que tomó ese servidor (una IP solo si
  viene de un proxy de confianza). Se guarda solo el HMAC con clave (`huella_de_dispositivo`) y, si es nuevo, se encola el correo,
  que es de la cuenta y no de una empresa: sale también a quien no tiene empresa, entra con una invitación pendiente o es
  super-admin. Se olvidan los navegadores vistos hace más de `DIAS_DISPOSITIVO` días, salvo el más reciente: así una cuenta
  dormida que vuelve a entrar avisa. El trabajo `correo.diario` hace la misma purga para quien no vuelve a entrar.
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
from abasto_api.autenticacion.tasa import LimitadorTasa, LimiteTasa
from abasto_api.bd.adaptador import TODAS, ActorTipo, ContextoC7, RolContexto, sesion_de_empresa
from abasto_api.correo.baja import ErrorTokenBaja, clave_de_baja, evento_de_preferencia, leer_baja
from abasto_api.correo.plantillas import CATEGORIAS
from abasto_api.correo.programacion import (
    DIAS_DISPOSITIVO,
    clave_de_dispositivo,
    es_dispositivo_nuevo,
    huella_de_dispositivo,
    navegador_legible,
)
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloEntrada
from abasto_api.solicitud import solicitud_o_nueva
from abasto_api.trabajos.correos_ciclo import avisar_evento

enrutador = APIRouter(tags=["correos"])

RUTA_BAJA = "/api/v1/correo/baja"
RUTA_BAJA_CONSULTAR = "/api/v1/correo/baja/consultar"
for _ruta in (RUTA_BAJA_CONSULTAR, RUTA_BAJA):
    registrar_ruta_publica_con_token("POST", _ruta)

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
    activo: bool = True
    """Si la persona todavía recibe esta categoría. La página de baja dice «Listo» por esto, nunca por un parámetro de la URL."""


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


_EXISTE = text("SELECT 1 FROM abasto.usuario WHERE id = app.usuario_actual()")
_RECIBE = text("SELECT por_correo FROM abasto.preferencia_aviso WHERE usuario_id = app.usuario_actual() AND evento = :evento")


@enrutador.post(RUTA_BAJA_CONSULTAR.removeprefix("/api/v1"), response_model=BajaConsultada)
async def consultar_baja(solicitud: Request, datos: TokenBaja) -> BajaConsultada:
    """Qué categoría apaga el enlace y si la persona todavía la recibe, para la página de confirmación. No escribe nada."""
    usuario_id, categoria = _leer_token(solicitud, datos.token)
    async with sesion_de_empresa(solicitud.app.state.motores.api, _contexto_del_token(usuario_id)) as sesion:
        if (await sesion.execute(_EXISTE)).first() is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=_NO_SIRVE)
        recibe = (await sesion.execute(_RECIBE, {"evento": evento_de_preferencia(categoria)})).scalar()
    nombre = CATEGORIAS[categoria]
    return BajaConsultada(
        categoria=categoria, nombre=nombre, mensaje=f"Dejarás de recibir: {nombre}.", activo=recibe is None or bool(recibe)
    )


@enrutador.post(RUTA_BAJA.removeprefix("/api/v1"), response_model=BajaConsultada)
async def aplicar_baja(solicitud: Request, datos: TokenBaja) -> BajaConsultada:
    """Apaga la categoría del token para su persona (RFC 8058: lo llama también el «un clic» del cliente de correo). Repetible."""
    usuario_id, categoria = _leer_token(solicitud, datos.token)
    async with sesion_de_empresa(solicitud.app.state.motores.api, _contexto_del_token(usuario_id)) as sesion:
        if (await sesion.execute(_EXISTE)).first() is None:
            raise ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje=_NO_SIRVE)
        await sesion.execute(_GUARDAR, {"evento": evento_de_preferencia(categoria), "activo": False})
    nombre = CATEGORIAS[categoria]
    return BajaConsultada(categoria=categoria, nombre=nombre, mensaje=f"Listo: ya no te mandaremos «{nombre}».", activo=False)


_HUELLAS = text(
    "SELECT huella, visto_en >= now() - make_interval(days => :dias) AS vigente "
    "FROM abasto.dispositivo_conocido WHERE usuario_id = app.usuario_actual()"
)
_ANOTAR = text(
    "INSERT INTO abasto.dispositivo_conocido (usuario_id, huella) VALUES (app.usuario_actual(), :huella) "
    "ON CONFLICT (usuario_id, huella) DO UPDATE SET visto_en = now()"
)
_PURGAR = text(
    "DELETE FROM abasto.dispositivo_conocido d WHERE d.usuario_id = app.usuario_actual() "
    "AND d.visto_en < now() - make_interval(days => :dias) AND d.huella <> :huella"
)


AVISOS_DISPOSITIVO_POR_DIA = LimiteTasa(clave="aviso_nuevo_dispositivo_por_dia", limite=5, ventana_segundos=86400)
"""Lo más que se avisa a una persona de «entraste desde un dispositivo nuevo» en 24 horas (revisión 12-12-2026 #30). El navegador
lo manda la web en el cuerpo; quien llama a la API directo con su token podía inventar uno distinto en cada llamada y gastar la
cuota diaria de correos de toda la plataforma. Pasado el tope, la huella se anota igual y el aviso se omite."""


def aviso_de_dispositivo_cabe(limitador: LimitadorTasa, usuario_id: object) -> bool:
    try:
        limitador.consumir(AVISOS_DISPOSITIVO_POR_DIA, str(usuario_id))
    except ErrorAbasto:
        return False
    return True


@enrutador.post("/sesion/dispositivo", status_code=204)
async def anotar_dispositivo(
    solicitud: Request, identidad: Annotated[ContextoSolicitud, Depends(contexto_de_usuario)], datos: Dispositivo
) -> None:
    """Anota el navegador con que entró la persona (solo su HMAC) y, si es nuevo, encola el aviso por correo.

    Las huellas se leen antes de purgar: una cuenta cuyas huellas vencieron todas no es una «primera entrada».
    """
    clave = clave_de_dispositivo(solicitud.app.state.config.cursor_clave_hmac)
    huella = huella_de_dispositivo(clave, identidad.usuario_id, datos.agente, datos.ip)
    async with abrir_transaccion(solicitud, identidad) as sesion:
        huellas = {str(f.huella): bool(f.vigente) for f in await sesion.execute(_HUELLAS, {"dias": DIAS_DISPOSITIVO})}
        await sesion.execute(_ANOTAR, {"huella": huella})
        # La huella de ahora queda como la más reciente: es la marca de que la cuenta ya tuvo dispositivos.
        await sesion.execute(_PURGAR, {"dias": DIAS_DISPOSITIVO, "huella": huella})
    vigentes = {h for h, vigente in huellas.items() if vigente}
    if es_dispositivo_nuevo(huella, vigentes, cuenta_con_historial=bool(huellas)) and aviso_de_dispositivo_cabe(
        solicitud.app.state.limitador, identidad.usuario_id
    ):
        await avisar_evento(
            getattr(solicitud.app.state, "cola", None),
            "nuevo_dispositivo",
            empresa_id=None,
            referencia_id=identidad.usuario_id,
            usuario_id=identidad.usuario_id,
            navegador=navegador_legible(datos.agente),
            huella=huella,
        )
