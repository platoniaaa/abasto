"""Los conectores en la base: crear, configurar, probar, sincronizar, recibir envíos y la bitácora (02 RF-DAT-200 a RF-DAT-204).

Todo corre en la transacción de empresa de quien llama (la persona, el fundador con acceso de soporte o el trabajador con rol
`sistema`): la RLS deja ver solo los conectores de esa empresa. Las credenciales se cifran con `ClaveCifrado` y nunca salen de
aquí descifradas, salvo hacia el conector que las usa.

La sincronización:

1. Bloquea la fila del conector, exige la función del plan y registra la ejecución `en_curso` con su clave de idempotencia
   (`ON CONFLICT DO NOTHING`): el mismo turno programado o el mismo envío del receptor no se procesa dos veces. Confirma.
2. Sin transacción abierta, pide cada tipo de dato en orden (proveedores y productos a lo más una vez al día; stock siempre;
   ventas desde el último día completo, que se vuelve a pedir: `compras.servicio` reemplaza las ventas del rango, así que
   repetir no duplica). La base corta una transacción inactiva a los 60 s y un catálogo grande toma minutos.
3. En otra transacción lo lleva por `conectores.normalizar` al camino de la carga de Excel.
4. Exitosa: limpia las fallas y programa la siguiente según `frecuencia_minutos`. Fallida (por el sistema del cliente o por
   Abasto): se deshace lo de esa transacción, suma una falla, reintenta antes (15, 30, 60… minutos, sin pasar la frecuencia)
   y, desde `conector_fallas_seguidas_alerta`, pide la alerta `conector_fallando` para el fundador (RF-DAT-204.CA2).

TODO(definitiva): el aviso al Administrador por la bandeja (evento nuevo en 00 §10.3).
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from typing import Any, Final
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from sqlalchemy import RowMapping, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import Accion
from abasto_api.auditoria.registro import registrar_auditoria
from abasto_api.bd.adaptador import contexto_vigente, punto_de_guardado
from abasto_api.compras.planillas import TipoPlanilla, normalizar
from abasto_api.compras.servicio import hoy as hoy_de_santiago
from abasto_api.conectores import normalizar as norm
from abasto_api.conectores import registro, webhook
from abasto_api.conectores.archivo import ArchivoRecibido, ConectorArchivo
from abasto_api.conectores.base import TIPOS_DATO, TIPOS_QUE_SE_CARGAN, ErrorConector
from abasto_api.conectores.cifrado import ClaveCifrado, CredencialesIlegibles, pista
from abasto_api.conectores.http import ClienteHttp, Dormir
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.monitoreo import capturar_excepcion
from abasto_api.planes import ClaveFuncion, funcion_habilitada
from abasto_api.registros import obtener_registrador

_REGISTRO = obtener_registrador("api")
CLAVE_UMBRAL_ALERTA: Final = "conector_fallas_seguidas_alerta"
MAX_EJECUCIONES_VISIBLES: Final = 20
MAX_HUELLAS: Final = 500
HORAS_ENTRE_MAESTROS: Final = 20
"""Proveedores y productos se piden a lo más cada 20 horas (cambian poco y cuestan muchas llamadas); una sincronización
manual los pide siempre."""
DIAS_HISTORIA_MAX: Final = 730
REINTENTO_MINIMO_MINUTOS: Final = 15
SIMILITUD_SUCURSAL: Final = 0.6
EN_CURSO_VENCE_MINUTOS: Final = 30
"""Una sincronización `en_curso` más vieja que esto se dio por interrumpida (el proceso se cayó a mitad): se cierra como fallida
y cuenta como falla, para que el turno avance."""
MENSAJE_INTERRUMPIDA: Final = "La sincronización anterior se interrumpió antes de terminar."
MENSAJE_SIN_PLAN: Final = "El plan de la empresa ya no incluye integraciones: el conector quedó pausado."
ERROR_FORMATO: Final = "El sistema respondió con un formato que Abasto no esperaba; revisa que la cuenta sea la correcta."
ERROR_INTERNO: Final = "La sincronización falló por un error interno de Abasto; el equipo ya fue avisado."

_COLUMNAS: Final = (
    "id, tipo, nombre, activo, credenciales_pista, (credenciales_cifradas IS NOT NULL) AS con_credenciales, configuracion, "
    "mapeo_sucursales, avance, frecuencia_minutos, proxima_ejecucion_en, ultima_ejecucion_en, ultima_exitosa_en, "
    "conexion_probada_en, fallas_seguidas, ultimo_error, creado_en, revision"
)
_EJECUCIONES: Final = text(
    "SELECT id, disparo, resultado, intentos, iniciada_en, terminada_en, detalle, mensaje_error "
    "FROM abasto.conector_ejecucion WHERE conector_id = :c ORDER BY iniciada_en DESC LIMIT :n"
)


def _no_encontrado() -> ErrorAbasto:
    return ErrorAbasto(CodigoError.NO_ENCONTRADO, mensaje="No encontramos ese conector.")


def _publico(fila: RowMapping | Mapping[str, Any]) -> dict[str, Any]:
    """La fila sin nada secreto: sin credenciales y con `avance` sin las huellas de archivos (solo su cantidad)."""
    datos = {k: v for k, v in fila.items() if k not in ("credenciales_cifradas", "empresa_id")}
    avance = dict(datos.get("avance") or {})
    huellas = avance.pop("archivos", [])
    avance["archivos_tomados"] = len(huellas)
    datos["avance"] = avance
    datos["ficha"] = registro.ficha_publica(registro.FICHAS[datos["tipo"]])
    if datos["tipo"] == "webhook":
        ruta = f"/api/v1/integraciones/entrada/{webhook.receptor(fila['empresa_id'], datos['id'])}/{{tipo}}"
        datos["receptor"] = {"ruta": ruta}
    return datos


async def _fila(sesion: AsyncSession, conector_id: UUID, *, bloquear: bool = False) -> RowMapping:
    sql = f"SELECT empresa_id, credenciales_cifradas, {_COLUMNAS} FROM abasto.conector WHERE id = :c"  # noqa: S608
    fila = (await sesion.execute(text(sql + (" FOR UPDATE" if bloquear else "")), {"c": conector_id})).mappings().first()
    if fila is None:
        raise _no_encontrado()
    return fila


async def listar(sesion: AsyncSession) -> list[dict[str, Any]]:
    filas = (
        await sesion.execute(text(f"SELECT empresa_id, {_COLUMNAS} FROM abasto.conector ORDER BY creado_en"))  # noqa: S608
    ).mappings()
    return [_publico(f) for f in filas]


async def ver(sesion: AsyncSession, conector_id: UUID) -> dict[str, Any]:
    fila = await _fila(sesion, conector_id)
    datos = _publico(fila)
    ejecuciones = await sesion.execute(_EJECUCIONES, {"c": conector_id, "n": MAX_EJECUCIONES_VISIBLES})
    datos["ejecuciones"] = [dict(e) for e in ejecuciones.mappings()]
    datos["sucursales_abasto"] = [
        dict(s)
        for s in (
            await sesion.execute(
                text("SELECT codigo, nombre FROM abasto.sucursal WHERE activa AND eliminado_en IS NULL ORDER BY codigo")
            )
        ).mappings()
    ]
    return datos


def catalogo() -> list[dict[str, Any]]:
    return [registro.ficha_publica(f) for f in registro.FICHAS.values()]


# --- Crear, credenciales y configuración --------------------------------------------------------------------------------------


def _validar_credenciales(tipo: registro.TipoConector, credenciales: Mapping[str, str]) -> dict[str, str]:
    ficha = registro.FICHAS[tipo]
    permitidos = {c.nombre for c in ficha.credenciales}
    extra = set(credenciales) - permitidos
    if extra:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"{sorted(extra)[0]} no es un dato de {ficha.nombre}.")
    limpias = {k: v.strip() for k, v in credenciales.items() if v and v.strip()}
    faltan = [c.etiqueta for c in ficha.credenciales if c.obligatorio and c.nombre not in limpias]
    if faltan:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"Falta: {', '.join(faltan)}.")
    return limpias


def _pista_de(tipo: registro.TipoConector, credenciales: Mapping[str, str]) -> str | None:
    principal = {"bsale": "access_token", "defontana": "contrasena", "archivo": "autorizacion"}.get(tipo)
    valor = credenciales.get(principal or "", "")
    return pista(valor) if valor else None


def _validar_configuracion(tipo: str, configuracion: Mapping[str, Any]) -> dict[str, Any]:
    datos = dict(configuracion)
    dias = datos.get("dias_historia_inicial")
    if dias is not None and not (isinstance(dias, int) and 1 <= dias <= DIAS_HISTORIA_MAX):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"Los días de historia van de 1 a {DIAS_HISTORIA_MAX}.")
    tipos = datos.get("tipos_dato")
    if tipos is not None and (not isinstance(tipos, list) or set(tipos) - set(TIPOS_DATO)):
        raise ErrorAbasto(
            CodigoError.VALIDACION, mensaje="Los tipos de dato son proveedores, productos, stock, ventas o compras."
        )
    if tipo == "archivo" and datos.get("fuentes"):
        from abasto_api.conectores.archivo import validar_fuentes  # noqa: PLC0415

        try:
            datos["fuentes"] = validar_fuentes(datos["fuentes"])
        except ErrorConector as error:
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje=error.mensaje) from None
    return datos


async def _auditar(sesion: AsyncSession, conector_id: UUID, que: str, **detalle: object) -> None:
    # TODO(definitiva): acción propia `conector.cambiado` en 01 §7.1; hasta entonces, datos de la empresa (como el panel).
    await registrar_auditoria(
        sesion, Accion.EMPRESA_DATOS_ACTUALIZADOS, "conector", conector_id, detalle={"cambio": que, **detalle}
    )


async def crear(
    sesion: AsyncSession,
    clave: ClaveCifrado,
    tipo: registro.TipoConector,
    nombre: str | None,
    credenciales: Mapping[str, str],
    configuracion: Mapping[str, Any],
) -> tuple[dict[str, Any], str | None]:
    """El conector nuevo y, solo para el receptor, su secreto de firma (se muestra esta única vez)."""
    ficha = registro.FICHAS[tipo]
    existe = (await sesion.execute(text("SELECT 1 FROM abasto.conector WHERE tipo = :t"), {"t": tipo})).first()
    if existe is not None:
        raise ErrorAbasto(CodigoError.CONFLICTO_UNICIDAD, mensaje=f"La empresa ya tiene un conector {ficha.nombre}.")
    limpias = _validar_credenciales(tipo, credenciales)
    secreto = None
    if tipo == "webhook":
        secreto = webhook.nuevo_secreto()
        limpias = {"secreto_firma": secreto}
    conf = _validar_configuracion(tipo, {**ficha.configuracion, **configuracion})
    conector_id = uuid4()
    empresa_id = contexto_vigente(sesion).empresa_id
    assert empresa_id is not None
    cifradas = clave.cifrar(empresa_id, conector_id, limpias) if limpias else None
    await sesion.execute(
        text(
            "INSERT INTO abasto.conector (id, tipo, nombre, credenciales_cifradas, credenciales_pista, configuracion) "
            "VALUES (:id, :t, :n, :c, :p, CAST(:conf AS jsonb))"
        ),
        {
            "id": conector_id,
            "t": tipo,
            "n": (nombre or ficha.nombre)[:80],
            "c": cifradas,
            "p": None if tipo == "webhook" else _pista_de(tipo, limpias),
            "conf": json.dumps(conf, ensure_ascii=False),
        },
    )
    await _auditar(sesion, conector_id, "creado", tipo=tipo)
    return await ver(sesion, conector_id), secreto


async def guardar_credenciales(
    sesion: AsyncSession, clave: ClaveCifrado, conector_id: UUID, credenciales: Mapping[str, str]
) -> dict[str, Any]:
    """Reemplaza las credenciales (nunca se muestran: la web solo ve la pista). Para el receptor, rota el secreto."""
    fila = await _fila(sesion, conector_id, bloquear=True)
    tipo: registro.TipoConector = fila["tipo"]
    if tipo == "webhook":
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El secreto del receptor se cambia con «Rotar secreto».")
    limpias = _validar_credenciales(tipo, credenciales)
    await sesion.execute(
        text(
            "UPDATE abasto.conector SET credenciales_cifradas = :c, credenciales_pista = :p, fallas_seguidas = 0, "
            "ultimo_error = NULL, conexion_probada_en = NULL WHERE id = :id"
        ),
        {"c": clave.cifrar(fila["empresa_id"], conector_id, limpias), "p": _pista_de(tipo, limpias), "id": conector_id},
    )
    await _auditar(sesion, conector_id, "credenciales")
    return await ver(sesion, conector_id)


async def rotar_secreto(sesion: AsyncSession, clave: ClaveCifrado, conector_id: UUID) -> tuple[dict[str, Any], str]:
    fila = await _fila(sesion, conector_id, bloquear=True)
    if fila["tipo"] != "webhook":
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="Solo el receptor tiene secreto de firma.")
    secreto = webhook.nuevo_secreto()
    await sesion.execute(
        text("UPDATE abasto.conector SET credenciales_cifradas = :c WHERE id = :id"),
        {"c": clave.cifrar(fila["empresa_id"], conector_id, {"secreto_firma": secreto}), "id": conector_id},
    )
    await _auditar(sesion, conector_id, "secreto_rotado")
    return await ver(sesion, conector_id), secreto


async def _codigos_de_sucursal(sesion: AsyncSession) -> dict[str, str]:
    filas = await sesion.execute(text("SELECT codigo FROM abasto.sucursal WHERE activa AND eliminado_en IS NULL"))
    return {f.codigo: f.codigo for f in filas}


def _origenes(configuracion: Mapping[str, Any]) -> set[tuple[str, str | None, int | None]]:
    """Esquema, host y puerto de cada fuente con URL: a quién se le manda la credencial."""
    partes = [urlsplit(str(f["url"])) for f in configuracion.get("fuentes") or [] if f.get("url")]
    return {(u.scheme.lower(), u.hostname, u.port or 443) for u in partes}


async def actualizar(sesion: AsyncSession, conector_id: UUID, revision: int, cambios: Mapping[str, Any]) -> dict[str, Any]:
    """Nombre, activo, frecuencia, mapeo de sucursales y configuración. Activar programa la primera sincronización ya."""
    from abasto_api.revision_fila import comprobar_revision  # noqa: PLC0415

    fila = await _fila(sesion, conector_id, bloquear=True)
    comprobar_revision(fila["revision"], revision)
    valores: dict[str, Any] = {}
    if "nombre" in cambios:
        valores["nombre"] = str(cambios["nombre"])[:80]
    if "frecuencia_minutos" in cambios:
        valores["frecuencia_minutos"] = int(cambios["frecuencia_minutos"])
    if "mapeo_sucursales" in cambios:
        validas = await _codigos_de_sucursal(sesion)
        mapeo = {str(k): v for k, v in dict(cambios["mapeo_sucursales"]).items() if v}
        malas = [v for v in mapeo.values() if v not in validas]
        if malas:
            raise ErrorAbasto(CodigoError.VALIDACION, mensaje=f"La sucursal {malas[0]} no existe o no está activa en Abasto.")
        valores["mapeo_sucursales"] = json.dumps(mapeo, ensure_ascii=False)
    if "configuracion" in cambios:
        conf = {**dict(fila["configuracion"]), **dict(cambios["configuracion"])}
        nueva = _validar_configuracion(fila["tipo"], conf)
        valores["configuracion"] = json.dumps(nueva, ensure_ascii=False)
        # La credencial guardada se pegó para los sitios de antes: a uno nuevo no se le manda. Hay que pegarla otra vez, con su
        # reautenticación; si no, quien puede editar el conector la haría llegar a un servidor suyo (revisión del 16-12-2026).
        if fila["credenciales_cifradas"] is not None and _origenes(nueva) - _origenes(fila["configuracion"]):
            valores |= {"credenciales_cifradas": None, "credenciales_pista": None, "conexion_probada_en": None}
    if "activo" in cambios:
        valores["activo"] = bool(cambios["activo"])
    if not valores:
        return await ver(sesion, conector_id)
    asignaciones = ", ".join(
        f"{k} = CAST(:{k} AS jsonb)" if k in ("mapeo_sucursales", "configuracion") else f"{k} = :{k}" for k in valores
    )
    programar = ", proxima_ejecucion_en = coalesce(proxima_ejecucion_en, now())" if valores.get("activo") else ""
    await sesion.execute(
        text(f"UPDATE abasto.conector SET {asignaciones}{programar} WHERE id = :id"),  # noqa: S608
        {**valores, "id": conector_id},
    )
    await _auditar(sesion, conector_id, "configuracion", campos=sorted(valores))
    return await ver(sesion, conector_id)


async def borrar(sesion: AsyncSession, conector_id: UUID, revision: int) -> None:
    from abasto_api.revision_fila import comprobar_revision  # noqa: PLC0415

    fila = await _fila(sesion, conector_id, bloquear=True)
    comprobar_revision(fila["revision"], revision)
    await sesion.execute(text("DELETE FROM abasto.conector WHERE id = :id"), {"id": conector_id})
    await _auditar(sesion, conector_id, "eliminado", tipo=fila["tipo"])


# --- Probar y sincronizar --------------------------------------------------------------------------------------------------


def _credenciales(clave: ClaveCifrado, fila: RowMapping) -> dict[str, Any]:
    if fila["credenciales_cifradas"] is None:
        return {}
    try:
        return clave.descifrar(fila["empresa_id"], fila["id"], bytes(fila["credenciales_cifradas"]))
    except CredencialesIlegibles:
        raise ErrorConector("No pudimos leer las credenciales guardadas: pégalas de nuevo.", credenciales=True) from None


def _construir(clave: ClaveCifrado, fila: RowMapping, http: ClienteHttp, dormir: Dormir | None) -> Any:
    return registro.construir(fila["tipo"], http, fila["empresa_id"], _credenciales(clave, fila), fila["configuracion"], dormir)


def proponer_mapeo(externas: Sequence[Any], abasto: Sequence[Mapping[str, Any]], actual: Mapping[str, Any]) -> dict[str, str]:
    """Por cada sucursal externa, la de Abasto más parecida por nombre (o código); lo ya mapeado se respeta."""
    propuesta: dict[str, str] = {}
    for externa in externas:
        if actual.get(externa.id):
            propuesta[externa.id] = str(actual[externa.id])
            continue
        puntajes = sorted(
            (
                max(
                    SequenceMatcher(None, normalizar(externa.nombre), normalizar(s["nombre"])).ratio(),
                    1.0 if normalizar(externa.id) == normalizar(s["codigo"]) else 0.0,
                ),
                s["codigo"],
            )
            for s in abasto
        )
        if puntajes and puntajes[-1][0] >= SIMILITUD_SUCURSAL:
            propuesta[externa.id] = puntajes[-1][1]
    if len(externas) == 1 and len(abasto) == 1 and not propuesta:
        propuesta[externas[0].id] = abasto[0]["codigo"]
    return propuesta


async def _registrar_ejecucion(
    sesion: AsyncSession, conector_id: UUID, disparo: str, clave_idempotencia: str | None
) -> UUID | None:
    fila = (
        await sesion.execute(
            text(
                "INSERT INTO abasto.conector_ejecucion (conector_id, disparo, clave_idempotencia) VALUES (:c, :d, :k) "
                "ON CONFLICT (conector_id, clave_idempotencia) DO NOTHING RETURNING id"
            ),
            {"c": conector_id, "d": disparo, "k": clave_idempotencia},
        )
    ).first()
    return None if fila is None else fila.id


async def _cerrar_ejecucion(
    sesion: AsyncSession, ejecucion_id: UUID, resultado: str, detalle: Mapping[str, Any], mensaje: str | None
) -> dict[str, Any]:
    fila = (
        (
            await sesion.execute(
                text(
                    "UPDATE abasto.conector_ejecucion SET resultado = :r, detalle = CAST(:d AS jsonb), mensaje_error = :m, "
                    "terminada_en = now() WHERE id = :id "
                    "RETURNING id, disparo, resultado, intentos, iniciada_en, terminada_en, detalle, mensaje_error"
                ),
                {
                    "r": resultado,
                    "d": json.dumps(detalle, ensure_ascii=False, default=str),
                    "m": None if mensaje is None else mensaje[:500],
                    "id": ejecucion_id,
                },
            )
        )
        .mappings()
        .one()
    )
    return dict(fila)


async def _ejecucion_existente(sesion: AsyncSession, conector_id: UUID, clave_idempotencia: str) -> dict[str, Any]:
    fila = (
        (
            await sesion.execute(
                text(
                    "SELECT id, disparo, resultado, intentos, iniciada_en, terminada_en, detalle, mensaje_error "
                    "FROM abasto.conector_ejecucion WHERE conector_id = :c AND clave_idempotencia = :k"
                ),
                {"c": conector_id, "k": clave_idempotencia},
            )
        )
        .mappings()
        .one()
    )
    return {**dict(fila), "repetida": True}


async def _umbral_alerta(sesion: AsyncSession) -> int:
    valor = (await sesion.execute(text("SELECT (app.configuracion_vigente(:c))::int"), {"c": CLAVE_UMBRAL_ALERTA})).scalar()
    return int(valor or 2)


async def _anotar_falla(sesion: AsyncSession, conector_id: UUID, mensaje: str) -> None:
    """Suma una falla, adelanta el reintento y, desde el umbral, pide la alerta (una sola abierta por empresa y tipo: si el
    fundador la cierra y el conector sigue fallando, se vuelve a abrir en la falla siguiente)."""
    fila = await _fila(sesion, conector_id, bloquear=True)
    fallas = int(fila["fallas_seguidas"]) + 1
    espera = min(int(fila["frecuencia_minutos"]), REINTENTO_MINIMO_MINUTOS * 2 ** (fallas - 1))
    await sesion.execute(
        text(
            "UPDATE abasto.conector SET fallas_seguidas = :f, ultimo_error = :m, ultima_ejecucion_en = now(), "
            "proxima_ejecucion_en = now() + make_interval(mins => :e) WHERE id = :id"
        ),
        {"f": fallas, "m": mensaje[:500], "e": espera, "id": fila["id"]},
    )
    if fallas >= await _umbral_alerta(sesion):
        detalle = {"conector_id": str(fila["id"]), "tipo": fila["tipo"], "fallas_seguidas": fallas, "error": mensaje[:300]}
        try:
            async with punto_de_guardado(sesion):
                await sesion.execute(
                    text("INSERT INTO abasto.alerta_plataforma (tipo, detalle) VALUES ('conector_fallando', CAST(:d AS jsonb))"),
                    {"d": json.dumps(detalle, ensure_ascii=False)},
                )
        except IntegrityError:
            pass  # ya hay una alerta abierta de este tipo para la empresa (`uq_alerta_plataforma_abierta`)
        _REGISTRO.warning("conector con fallas seguidas", extra={"conector_id": str(fila["id"]), "fallas": fallas})


_EN_CURSO: Final = text(
    "SELECT id, disparo, resultado, intentos, iniciada_en, terminada_en, detalle, mensaje_error "
    "FROM abasto.conector_ejecucion WHERE conector_id = :c AND resultado = 'en_curso' AND disparo IN ('programada', 'manual') "
    "ORDER BY iniciada_en DESC LIMIT 1"
)
_INTERRUMPIDAS: Final = text(
    "UPDATE abasto.conector_ejecucion SET resultado = 'fallida', terminada_en = now(), "
    "mensaje_error = 'La sincronización se interrumpió antes de terminar.' "
    "WHERE conector_id = :c AND resultado = 'en_curso' AND disparo IN ('programada', 'manual') "
    "AND iniciada_en < now() - make_interval(mins => :v) RETURNING id"
)


def _mensaje_de_falla(sesion: AsyncSession, error: Exception) -> str:
    """El texto para la bitácora. Lo del sistema del cliente va en sus palabras; un formato inesperado de su respuesta se dice
    así; lo demás es un error de Abasto: va al monitoreo y la bitácora dice solo que falló."""
    if isinstance(error, ErrorConector):
        return error.mensaje
    if isinstance(error, ErrorAbasto) and error.codigo is not CodigoError.ERROR_INTERNO and error.mensaje:
        return error.mensaje[:500]
    if isinstance(error, (KeyError, TypeError, ValueError, ArithmeticError, AttributeError, IndexError)):
        _REGISTRO.warning("respuesta del sistema con formato inesperado", extra={"error": type(error).__name__})
        return ERROR_FORMATO
    capturar_excepcion(error, contexto_vigente(sesion).solicitud_id)
    return ERROR_INTERNO


async def _fallar(sesion: AsyncSession, conector_id: UUID, ejecucion: UUID, mensaje: str) -> dict[str, Any]:
    """En la transacción en curso (nueva, sin lo que se deshizo): suma la falla y cierra la ejecución como fallida."""
    await _anotar_falla(sesion, conector_id, mensaje)
    return await _cerrar_ejecucion(sesion, ejecucion, "fallida", {}, mensaje)


async def _pausar_sin_plan(sesion: AsyncSession, conector_id: UUID) -> dict[str, Any]:
    """El plan ya no trae `conectores` (bajó de plan o venció la prueba): el conector se pausa y no se llama al sistema. Al
    volver a un plan con la función, el Administrador lo reactiva desde el asistente."""
    await sesion.execute(
        text("UPDATE abasto.conector SET activo = false, proxima_ejecucion_en = NULL, ultimo_error = :m WHERE id = :id"),
        {"m": MENSAJE_SIN_PLAN, "id": conector_id},
    )
    _REGISTRO.info("conector pausado: el plan no incluye conectores", extra={"conector_id": str(conector_id)})
    return {"resultado": "pausada", "mensaje_error": MENSAJE_SIN_PLAN, "repetida": False}


def _tipos_pedidos(conector: Any, fila: RowMapping) -> list[str]:
    pedidos = fila["configuracion"].get("tipos_dato") or list(TIPOS_DATO)
    return [t for t in TIPOS_DATO if t in conector.tipos and t in pedidos]


def _maestro_al_dia(avance: Mapping[str, Any], tipo: str, ahora: datetime) -> bool:
    previo = avance.get(f"{tipo}_en")
    return previo is not None and ahora - datetime.fromisoformat(previo) < timedelta(hours=HORAS_ENTRE_MAESTROS)


@dataclass
class _Corrida:
    resumenes: list[norm.ResumenTipo]
    avance: dict[str, Any]


@dataclass
class _Traido:
    """Lo que respondió el sistema del cliente para un tipo de dato, antes de tocar la base."""

    tipo: str
    datos: list[Any]
    desde: date | None = None


def _desde(fila: RowMapping, avance: Mapping[str, Any], tipo: str, hoy: date) -> date:
    dias = int(fila["configuracion"].get("dias_historia_inicial") or 90)
    desde = hoy - timedelta(days=dias)
    if avance.get(f"{tipo}_hasta"):
        desde = max(desde, date.fromisoformat(avance[f"{tipo}_hasta"]) - timedelta(days=1))
    return desde


async def _traer_api(conector: Any, fila: RowMapping, disparo: str, hoy: date, ahora: datetime) -> list[_Traido]:
    """Solo HTTP: corre sin transacción abierta (un catálogo grande toma minutos y la base corta a los 60 s sin actividad)."""
    avance = dict(fila["avance"] or {})
    traidos = []
    for tipo in _tipos_pedidos(conector, fila):
        if tipo in ("proveedores", "productos") and disparo == "programada" and _maestro_al_dia(avance, tipo, ahora):
            continue
        if tipo == "proveedores":
            traidos.append(_Traido(tipo, list(await conector.proveedores())))
        elif tipo == "productos":
            traidos.append(_Traido(tipo, list(await conector.productos())))
        elif tipo == "stock":
            traidos.append(_Traido(tipo, list(await conector.stock(hoy))))
        else:
            desde = _desde(fila, avance, tipo, hoy)
            pedir = conector.compras if tipo == "compras" else conector.ventas
            traidos.append(_Traido(tipo, list(await pedir(desde, hoy)), desde))
    return traidos


def _ventas_hasta(resumen: norm.ResumenTipo, desde: date, hoy: date) -> date:
    """Hasta dónde quedaron completas las ventas. Si se omitieron filas (producto que aún no está en Abasto, sucursal sin
    mapear), el cursor no pasa la fecha más antigua omitida: la próxima sincronización vuelve a pedir desde ahí y esas ventas
    entran cuando se complete lo que faltaba."""
    if not resumen.omitidas and not resumen.errores:
        return hoy
    if resumen.primera_omitida is not None and not resumen.omitidas_sin_fecha:
        return min(resumen.primera_omitida, hoy)
    return min(desde + timedelta(days=1), hoy)


async def _guardar_api(
    sesion: AsyncSession, traidos: Sequence[_Traido], fila: RowMapping, hoy: date, ahora: datetime
) -> _Corrida:
    avance = dict(fila["avance"] or {})
    mapeo = dict(fila["mapeo_sucursales"] or {})
    resumenes = []
    for traido in traidos:
        tipo = traido.tipo
        resumen = norm.ResumenTipo(tipo)
        if tipo == "proveedores":
            filas = await norm.filas_de_proveedores(sesion, traido.datos, resumen)
        elif tipo == "productos":
            filas = await norm.filas_de_productos(sesion, traido.datos, resumen)
        elif tipo == "stock":
            filas = norm.filas_de_stock(traido.datos, mapeo, resumen)
        elif tipo == "compras":
            resumen.leidas = len(traido.datos)
            resumen.avisos.append("Las compras se leen y se cuentan; Abasto aún no las guarda como OC externas.")
            resumenes.append(resumen)
            continue
        else:
            assert traido.desde is not None
            filas = norm.filas_de_ventas(traido.datos, mapeo, resumen)
            resumen.avisos.append(f"Ventas del {traido.desde.strftime('%d-%m-%Y')} al {hoy.strftime('%d-%m-%Y')}.")
        if tipo in TIPOS_QUE_SE_CARGAN:
            tipo_planilla: TipoPlanilla = tipo  # type: ignore[assignment]
            # De lo que se carga, solo ventas trae `desde`. El período pedido se reemplaza solo si la sincronización anterior de
            # ventas quedó completa. La primera, y lo que se vuelve a pedir por filas omitidas, reemplaza solo lo que llega:
            # no se borra lo subido por otra vía de productos que el sistema no envía (7.1).
            periodo = (traido.desde, hoy) if traido.desde is not None and avance.get("ventas_completas") else None
            await norm.cargar_registros(sesion, tipo_planilla, filas, resumen, hoy, periodo)
        avance[f"{tipo}_en"] = ahora.isoformat()
        if tipo == "ventas":
            assert traido.desde is not None
            hasta = _ventas_hasta(resumen, traido.desde, hoy)
            avance["ventas_hasta"] = hasta.isoformat()
            avance["ventas_completas"] = not (resumen.omitidas or resumen.errores)
            if hasta < hoy:
                resumen.avisos.append(
                    f"Las ventas desde el {hasta.strftime('%d-%m-%Y')} se vuelven a pedir en la próxima sincronización, "
                    "para que entren las omitidas cuando estén sus productos o sucursales."
                )
        resumenes.append(resumen)
    return _Corrida(resumenes, avance)


def _clave_de_archivo(recibido: ArchivoRecibido, hoy: date) -> str:
    """La clave con que un archivo se toma una sola vez: su huella y, en stock, además el día."""
    return f"{recibido.huella}:{hoy.isoformat()}" if recibido.tipo == "stock" else recibido.huella


def _tomado_otro_dia(vistas: Sequence[str], huella: str) -> bool:
    """El mismo contenido de stock quedó anotado con la fecha de algún día (`huella:aaaa-mm-dd`)."""
    largo = len(huella) + len(":aaaa-mm-dd")
    return any(len(v) == largo and v.startswith(f"{huella}:") for v in vistas)


async def _guardar_archivos(sesion: AsyncSession, archivos: Sequence[ArchivoRecibido], fila: RowMapping, hoy: date) -> _Corrida:
    """Toma los archivos nuevos. Un stock sin Fecha idéntico a uno ya tomado no vuelve a ser la foto de hoy: su fecha envejece
    (especificación del 26-11-2026, 7.6). Con Fecha, el mismo archivo se vuelve a tomar otro día."""
    avance = dict(fila["avance"] or {})
    vistas: list[str] = list(avance.get("archivos") or [])
    resumenes = []
    for recibido in archivos:
        clave = _clave_de_archivo(recibido, hoy)
        sin_guardar = f"{clave}:sin_guardar"  # stock sin fecha del que no entró ninguna fila: se reintenta otro día
        stock = recibido.tipo == "stock"
        if stock and recibido.huella in vistas:  # ya tomado sin fecha: pasa al final para que no se caiga de la lista
            vistas.remove(recibido.huella)
            vistas.append(recibido.huella)
            continue
        if clave in vistas or sin_guardar in vistas:
            continue
        resumen = norm.ResumenTipo(recibido.tipo)
        resumen.avisos.append(f"Archivo {recibido.nombre}.")
        tipo_planilla: TipoPlanilla = recibido.tipo  # type: ignore[assignment]
        ya_tomado = stock and _tomado_otro_dia(vistas, recibido.huella)
        await norm.cargar_archivo(sesion, tipo_planilla, recibido.leer(), recibido.nombre, resumen, hoy, ya_tomado=ya_tomado)
        if resumen.repetido:  # anotado antes de este cambio: desde ahora queda como tomado sin fecha
            vistas.append(recibido.huella)
            continue
        if not resumen.esperando_mapeo:  # un archivo sin mapeo se vuelve a intentar cuando la empresa lo enseñe
            if not resumen.sin_fecha:
                vistas.append(clave)
            else:
                vistas.append(recibido.huella if resumen.guardadas else sin_guardar)
        resumenes.append(resumen)
    avance["archivos"] = vistas[-MAX_HUELLAS:]
    return _Corrida(resumenes, avance)


def _resultado(resumenes: Sequence[norm.ResumenTipo]) -> str:
    if resumenes and all(r.esperando_mapeo for r in resumenes):
        return "esperando_mapeo"
    return "parcial" if any(r.con_problemas for r in resumenes) else "exitosa"


async def probar(
    sesion: AsyncSession, clave: ClaveCifrado, conector_id: UUID, http: ClienteHttp, dormir: Dormir | None = None
) -> dict[str, Any]:
    """Prueba las credenciales con un pedido liviano y, si el sistema tiene sucursales, propone cómo mapearlas."""
    fila = await _fila(sesion, conector_id, bloquear=True)
    ejecucion = await _registrar_ejecucion(sesion, conector_id, "prueba", None)
    assert ejecucion is not None
    abasto = (await ver(sesion, conector_id))["sucursales_abasto"]
    await sesion.commit()  # la prueba queda en la bitácora y lo que sigue es HTTP, sin transacción abierta
    try:
        conector = _construir(clave, fila, http, dormir)
        mensaje = await conector.probar()
        externas = await conector.sucursales() if hasattr(conector, "sucursales") else []
    except Exception as error:  # noqa: BLE001 -- cualquier falla de la prueba queda en la bitácora
        texto = _mensaje_de_falla(sesion, error)
        await sesion.execute(text("UPDATE abasto.conector SET ultimo_error = :m WHERE id = :id"), {"m": texto, "id": conector_id})
        await _cerrar_ejecucion(sesion, ejecucion, "fallida", {}, texto)
        return {"ok": False, "mensaje": texto, "sucursales_externas": [], "mapeo_propuesto": {}}
    propuesta = proponer_mapeo(externas, abasto, fila["mapeo_sucursales"] or {})
    await sesion.execute(
        text("UPDATE abasto.conector SET conexion_probada_en = now(), ultimo_error = NULL WHERE id = :id"), {"id": conector_id}
    )
    await _cerrar_ejecucion(sesion, ejecucion, "exitosa", {"mensaje": mensaje}, None)
    return {
        "ok": True,
        "mensaje": mensaje,
        "sucursales_externas": [{"id": s.id, "nombre": s.nombre} for s in externas],
        "mapeo_propuesto": propuesta,
    }


async def sincronizar(
    sesion: AsyncSession,
    clave: ClaveCifrado,
    conector_id: UUID,
    disparo: str,
    http: ClienteHttp,
    *,
    clave_idempotencia: str | None = None,
    dormir: Dormir | None = None,
    hoy: date | None = None,
) -> dict[str, Any]:
    """Una sincronización completa, con su fila en la bitácora. Una clave ya usada devuelve esa ejecución (`repetida`).

    Tres transacciones: (1) bloquea el conector, exige la función del plan y deja la ejecución `en_curso`; (2) sin transacción,
    pide todo al sistema del cliente; (3) bloquea de nuevo, guarda por el camino de la carga de Excel y cierra la ejecución.
    Mientras hay una `en_curso` reciente, otra sincronización del mismo conector devuelve esa (`repetida`). Cualquier falla
    (del sistema del cliente o de Abasto) queda como `fallida` en la bitácora, suma una falla y adelanta el reintento: el turno
    programado avanza siempre y un conector roto no tapa a los demás.
    """
    fila = await _fila(sesion, conector_id, bloquear=True)
    if fila["tipo"] == "webhook":
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El receptor no se sincroniza: espera los envíos del sistema.")
    if not await funcion_habilitada(sesion, ClaveFuncion.CONECTORES):
        return await _pausar_sin_plan(sesion, conector_id)
    interrumpidas = (await sesion.execute(_INTERRUMPIDAS, {"c": conector_id, "v": EN_CURSO_VENCE_MINUTOS})).all()
    if interrumpidas:
        await _anotar_falla(sesion, conector_id, MENSAJE_INTERRUMPIDA)
    else:
        en_curso = (await sesion.execute(_EN_CURSO, {"c": conector_id})).mappings().first()
        if en_curso is not None:
            return {**dict(en_curso), "repetida": True}
    ejecucion = await _registrar_ejecucion(sesion, conector_id, disparo, clave_idempotencia)
    if ejecucion is None:
        assert clave_idempotencia is not None
        return await _ejecucion_existente(sesion, conector_id, clave_idempotencia)
    dia = hoy or hoy_de_santiago()
    ahora = (await sesion.execute(text("SELECT now()"))).scalar_one()
    await sesion.commit()  # (1) la ejecución queda en la bitácora y se suelta el bloqueo antes del HTTP

    try:
        conector = _construir(clave, fila, http, dormir)
        if isinstance(conector, ConectorArchivo):
            archivos = await conector.archivos()
        else:
            traidos = await _traer_api(conector, fila, disparo, dia, ahora)
    except Exception as error:  # noqa: BLE001 -- (2) toda falla queda en la bitácora; CancelledError no es Exception
        return await _fallar(sesion, conector_id, ejecucion, _mensaje_de_falla(sesion, error))

    try:
        fila = await _fila(sesion, conector_id, bloquear=True)
        if isinstance(conector, ConectorArchivo):
            corrida = await _guardar_archivos(sesion, archivos, fila, dia)
        else:
            corrida = await _guardar_api(sesion, traidos, fila, dia, ahora)
        return await _terminar(sesion, conector_id, ejecucion, corrida)
    except Exception as error:  # noqa: BLE001 -- (3) lo guardado se deshace entero y la falla queda en la bitácora
        texto = _mensaje_de_falla(sesion, error)
        await sesion.rollback()
        return await _fallar(sesion, conector_id, ejecucion, texto)


async def _terminar(sesion: AsyncSession, conector_id: UUID, ejecucion: UUID, corrida: _Corrida) -> dict[str, Any]:
    resultado = _resultado(corrida.resumenes)
    aviso = None
    if resultado != "exitosa":
        aviso = "Algunas filas no se guardaron: revisa el detalle de la sincronización."
        if resultado == "esperando_mapeo":
            aviso = "Llegaron archivos con columnas que Abasto no conoce: súbelos una vez a mano en Datos."
    await sesion.execute(
        text(
            "UPDATE abasto.conector SET fallas_seguidas = 0, ultimo_error = :m, ultima_ejecucion_en = now(), "
            "ultima_exitosa_en = now(), avance = CAST(:a AS jsonb), "
            "proxima_ejecucion_en = CASE WHEN activo THEN now() + make_interval(mins => frecuencia_minutos) END "
            "WHERE id = :id"
        ),
        {"m": aviso, "a": json.dumps(corrida.avance, ensure_ascii=False), "id": conector_id},
    )
    detalle = {"tipos": [r.a_json() for r in corrida.resumenes]}
    return await _cerrar_ejecucion(sesion, ejecucion, resultado, detalle, aviso)


# --- Receptor (webhook) ----------------------------------------------------------------------------------------------------


async def secreto_del_receptor(sesion: AsyncSession, clave: ClaveCifrado, conector_id: UUID) -> str | None:
    """El secreto de firma del receptor activo, o `None` si no existe (en esta empresa), no es receptor, está pausado o la
    empresa no está activa (suspendida o eliminada: como las rutas de empresa y el trabajador, el receptor no la atiende)."""
    fila = (
        (
            await sesion.execute(
                text(
                    "SELECT c.id, c.empresa_id, c.tipo, c.activo, c.credenciales_cifradas, e.estado "
                    "FROM abasto.conector c JOIN abasto.empresa e ON e.id = c.empresa_id WHERE c.id = :c"
                ),
                {"c": conector_id},
            )
        )
        .mappings()
        .first()
    )
    if fila is None or fila["estado"] != "activa":
        return None
    if fila["tipo"] != "webhook" or not fila["activo"] or fila["credenciales_cifradas"] is None:
        return None
    try:
        secreto = clave.descifrar(fila["empresa_id"], fila["id"], bytes(fila["credenciales_cifradas"])).get("secreto_firma")
    except CredencialesIlegibles:
        return None
    return str(secreto) if secreto else None


def _registros_json(contenido: bytes) -> list[dict[str, Any]]:
    try:
        datos = json.loads(contenido)
    except ValueError:
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El cuerpo no es JSON válido.") from None
    filas = datos.get("filas") if isinstance(datos, dict) else None
    if not isinstance(filas, list) or not all(isinstance(f, dict) for f in filas):
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje='El JSON debe ser {"filas": [{...}, ...]}.')
    return filas


async def recibir(
    sesion: AsyncSession,
    conector_id: UUID,
    tipo: TipoPlanilla,
    contenido: bytes,
    tipo_contenido: str,
    clave_idempotencia: str | None,
    hoy: date | None = None,
) -> dict[str, Any]:
    """Un envío ya verificado: JSON con filas canónicas o un archivo CSV/Excel. El mismo envío se procesa una sola vez.

    Bloquea el conector: dos envíos de ventas de la misma sucursal con rangos que se cruzan no se intercalan (cada uno borra
    el rango y lo vuelve a insertar). Sin `Idempotency-Key` la clave es la huella del cuerpo, y en stock además el día: la
    misma foto sin fecha que llegó ayer hoy vale como la de hoy. Un envío que falla queda `fallida` en la bitácora y su clave
    se libera para que se pueda reenviar corregido.
    """
    await _fila(sesion, conector_id, bloquear=True)
    dia = hoy or hoy_de_santiago()
    clave = (clave_idempotencia or "").strip()[:150]
    if not clave:
        clave = hashlib.sha256(contenido).hexdigest() + (f":{dia.isoformat()}" if tipo == "stock" else "")
    ejecucion = await _registrar_ejecucion(sesion, conector_id, "webhook", f"webhook:{tipo}:{clave}")
    if ejecucion is None:
        return await _ejecucion_existente(sesion, conector_id, f"webhook:{tipo}:{clave}")
    resumen = norm.ResumenTipo(tipo)
    try:
        async with punto_de_guardado(sesion):
            if tipo_contenido.startswith("application/json"):
                filas = _registros_json(contenido)
                conocidos = [{k: v for k, v in f.items() if isinstance(k, str)} for f in filas]
                await norm.cargar_registros(sesion, tipo, _con_texto(conocidos), resumen, dia)
            else:
                nombre = "envio.xlsx" if "spreadsheetml" in tipo_contenido else "envio.csv"
                await norm.cargar_archivo(sesion, tipo, contenido, nombre, resumen, dia)
    except ErrorAbasto as error:
        texto = error.mensaje or "El envío no se pudo leer."
        await _cerrar_ejecucion(sesion, ejecucion, "fallida", {}, texto)
        await sesion.execute(
            text("UPDATE abasto.conector_ejecucion SET clave_idempotencia = NULL WHERE id = :id"), {"id": ejecucion}
        )
        await sesion.execute(
            text("UPDATE abasto.conector SET ultima_ejecucion_en = now(), ultimo_error = :m WHERE id = :id"),
            {"m": texto[:500], "id": conector_id},
        )
        await sesion.commit()  # la falla queda en la bitácora (RF-DAT-204.CA1) aunque la ruta responda el error
        raise
    resultado = _resultado([resumen])
    await sesion.execute(
        text("UPDATE abasto.conector SET ultima_ejecucion_en = now(), ultima_exitosa_en = now() WHERE id = :id"),
        {"id": conector_id},
    )
    return await _cerrar_ejecucion(sesion, ejecucion, resultado, {"tipos": [resumen.a_json()]}, None)


def _con_texto(filas: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Los valores del JSON como vienen: números y textos los leen las mismas funciones de las planillas."""
    return [{k: (None if v == "" else v) for k, v in f.items()} for f in filas]


# --- Para el trabajador y el panel del fundador (contexto de plataforma, solo lectura) -----------------------------------------


_PENDIENTES: Final = text(
    """
    SELECT c.empresa_id, c.id, c.proxima_ejecucion_en FROM abasto.conector c JOIN abasto.empresa e ON e.id = c.empresa_id
     WHERE c.activo AND c.tipo IN ('bsale', 'defontana', 'archivo') AND c.proxima_ejecucion_en <= now()
       AND e.estado = 'activa'
     ORDER BY c.proxima_ejecucion_en LIMIT :n
    """
)


async def pendientes(sesion: AsyncSession, limite: int = 50) -> list[tuple[UUID, UUID, datetime]]:
    return [(f.empresa_id, f.id, f.proxima_ejecucion_en) for f in await sesion.execute(_PENDIENTES, {"n": limite})]


async def de_la_empresa(sesion: AsyncSession, empresa_id: UUID) -> list[dict[str, Any]]:
    """Para el panel: el estado técnico de cada conector de la empresa, sin credenciales, configuración ni datos comerciales."""
    filas = await sesion.execute(
        text(
            "SELECT id, tipo, nombre, activo, (credenciales_cifradas IS NOT NULL) AS con_credenciales, conexion_probada_en, "
            "ultima_ejecucion_en, ultima_exitosa_en, proxima_ejecucion_en, fallas_seguidas, ultimo_error, "
            "(SELECT count(*) FROM jsonb_object_keys(mapeo_sucursales)) AS sucursales_mapeadas "
            "FROM abasto.conector WHERE empresa_id = :e ORDER BY creado_en"
        ),
        {"e": empresa_id},
    )
    return [dict(f) for f in filas.mappings()]
