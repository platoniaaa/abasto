"""Los conectores en la base: crear, configurar, probar, sincronizar, recibir envíos y la bitácora (02 RF-DAT-200 a RF-DAT-204).

Todo corre en la transacción de empresa de quien llama (la persona, el fundador con acceso de soporte o el trabajador con rol
`sistema`): la RLS deja ver solo los conectores de esa empresa. Las credenciales se cifran con `ClaveCifrado` y nunca salen de
aquí descifradas, salvo hacia el conector que las usa.

La sincronización:

1. Bloquea la fila del conector y registra la ejecución con su clave de idempotencia (`ON CONFLICT DO NOTHING`): el mismo
   turno programado o el mismo envío del receptor no se procesa dos veces.
2. Pide cada tipo de dato en orden (proveedores y productos a lo más una vez al día; stock siempre; ventas desde el último día
   traído, que se vuelve a pedir completo: `compras.servicio` reemplaza las ventas del rango, así que repetir no duplica).
3. Lo lleva por `conectores.normalizar` al camino de la carga de Excel.
4. Exitosa: limpia las fallas y programa la siguiente según `frecuencia_minutos`. Fallida: suma una falla, reintenta antes
   (15, 30, 60… minutos, sin pasar la frecuencia) y, al llegar a `conector_fallas_seguidas_alerta`, abre la alerta
   `conector_fallando` para el fundador (RF-DAT-204.CA2). Lo ya guardado de los tipos anteriores se conserva.

TODO(definitiva): el aviso al Administrador por la bandeja (evento nuevo en 00 §10.3); las llamadas HTTP fuera de la
transacción de la base (hoy van dentro: un sistema lento alarga la transacción).
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from typing import Any, Final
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
from abasto_api.conectores.archivo import ConectorArchivo
from abasto_api.conectores.base import TIPOS_DATO, TIPOS_QUE_SE_CARGAN, ErrorConector
from abasto_api.conectores.cifrado import ClaveCifrado, CredencialesIlegibles, pista
from abasto_api.conectores.http import ClienteHttp, Dormir
from abasto_api.errores import CodigoError, ErrorAbasto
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
        valores["configuracion"] = json.dumps(_validar_configuracion(fila["tipo"], conf), ensure_ascii=False)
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


async def _anotar_falla(sesion: AsyncSession, fila: RowMapping, mensaje: str) -> None:
    fallas = int(fila["fallas_seguidas"]) + 1
    espera = min(int(fila["frecuencia_minutos"]), REINTENTO_MINIMO_MINUTOS * 2 ** (fallas - 1))
    await sesion.execute(
        text(
            "UPDATE abasto.conector SET fallas_seguidas = :f, ultimo_error = :m, ultima_ejecucion_en = now(), "
            "proxima_ejecucion_en = now() + make_interval(mins => :e) WHERE id = :id"
        ),
        {"f": fallas, "m": mensaje[:500], "e": espera, "id": fila["id"]},
    )
    if fallas == await _umbral_alerta(sesion):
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


async def _correr_api(
    sesion: AsyncSession, conector: Any, fila: RowMapping, disparo: str, hoy: date, ahora: datetime
) -> _Corrida:
    avance = dict(fila["avance"] or {})
    mapeo = dict(fila["mapeo_sucursales"] or {})
    resumenes = []
    for tipo in _tipos_pedidos(conector, fila):
        resumen = norm.ResumenTipo(tipo)
        if tipo in ("proveedores", "productos") and disparo == "programada" and _maestro_al_dia(avance, tipo, ahora):
            continue
        if tipo == "proveedores":
            filas = await norm.filas_de_proveedores(sesion, await conector.proveedores(), resumen)
        elif tipo == "productos":
            filas = await norm.filas_de_productos(sesion, await conector.productos(), resumen)
        elif tipo == "stock":
            filas = norm.filas_de_stock(await conector.stock(hoy), mapeo, resumen)
        else:
            dias = int(fila["configuracion"].get("dias_historia_inicial") or 90)
            desde = hoy - timedelta(days=dias)
            if avance.get(f"{tipo}_hasta"):
                desde = max(desde, date.fromisoformat(avance[f"{tipo}_hasta"]) - timedelta(days=1))
            if tipo == "compras":
                compras = await conector.compras(desde, hoy)
                resumen.leidas = len(compras)
                resumen.avisos.append("Las compras se leen y se cuentan; Abasto aún no las guarda como OC externas.")
                resumenes.append(resumen)
                continue
            filas = norm.filas_de_ventas(await conector.ventas(desde, hoy), mapeo, resumen)
            resumen.avisos.append(f"Ventas del {desde.strftime('%d-%m-%Y')} al {hoy.strftime('%d-%m-%Y')}.")
        if tipo in TIPOS_QUE_SE_CARGAN:
            tipo_planilla: TipoPlanilla = tipo  # type: ignore[assignment]
            await norm.cargar_registros(sesion, tipo_planilla, filas, resumen, hoy)
        avance[f"{tipo}_en"] = ahora.isoformat()
        if tipo == "ventas":
            avance["ventas_hasta"] = hoy.isoformat()
        resumenes.append(resumen)
    return _Corrida(resumenes, avance)


async def _correr_archivos(sesion: AsyncSession, conector: ConectorArchivo, fila: RowMapping, hoy: date) -> _Corrida:
    avance = dict(fila["avance"] or {})
    vistas: list[str] = list(avance.get("archivos") or [])
    resumenes = []
    for recibido in await conector.archivos():
        if recibido.huella in vistas:
            continue
        resumen = norm.ResumenTipo(recibido.tipo)
        resumen.avisos.append(f"Archivo {recibido.nombre}.")
        tipo_planilla: TipoPlanilla = recibido.tipo  # type: ignore[assignment]
        await norm.cargar_archivo(sesion, tipo_planilla, recibido.contenido, recibido.nombre, resumen, hoy)
        if not resumen.esperando_mapeo:
            vistas.append(recibido.huella)  # un archivo sin mapeo se vuelve a intentar cuando la empresa lo enseñe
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
    try:
        conector = _construir(clave, fila, http, dormir)
        mensaje = await conector.probar()
        externas = await conector.sucursales() if hasattr(conector, "sucursales") else []
    except ErrorConector as error:
        await sesion.execute(
            text("UPDATE abasto.conector SET ultimo_error = :m WHERE id = :id"), {"m": error.mensaje, "id": conector_id}
        )
        await _cerrar_ejecucion(sesion, ejecucion, "fallida", {}, error.mensaje)
        return {"ok": False, "mensaje": error.mensaje, "sucursales_externas": [], "mapeo_propuesto": {}}
    abasto = (await ver(sesion, conector_id))["sucursales_abasto"]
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
    """Una sincronización completa, con su fila en la bitácora. Una clave ya usada devuelve esa ejecución (`repetida`)."""
    fila = await _fila(sesion, conector_id, bloquear=True)
    if fila["tipo"] == "webhook":
        raise ErrorAbasto(CodigoError.VALIDACION, mensaje="El receptor no se sincroniza: espera los envíos del sistema.")
    ejecucion = await _registrar_ejecucion(sesion, conector_id, disparo, clave_idempotencia)
    if ejecucion is None:
        assert clave_idempotencia is not None
        return await _ejecucion_existente(sesion, conector_id, clave_idempotencia)
    dia = hoy or hoy_de_santiago()
    ahora = (await sesion.execute(text("SELECT now()"))).scalar_one()
    try:
        conector = _construir(clave, fila, http, dormir)
        if isinstance(conector, ConectorArchivo):
            corrida = await _correr_archivos(sesion, conector, fila, dia)
        else:
            corrida = await _correr_api(sesion, conector, fila, disparo, dia, ahora)
    except ErrorConector as error:
        await _anotar_falla(sesion, fila, error.mensaje)
        return await _cerrar_ejecucion(sesion, ejecucion, "fallida", {}, error.mensaje)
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
    """El secreto de firma del receptor activo, o `None` si no existe (en esta empresa), no es receptor o está pausado."""
    fila = (
        (
            await sesion.execute(
                text("SELECT id, empresa_id, tipo, activo, credenciales_cifradas FROM abasto.conector WHERE id = :c"),
                {"c": conector_id},
            )
        )
        .mappings()
        .first()
    )
    if fila is None or fila["tipo"] != "webhook" or not fila["activo"] or fila["credenciales_cifradas"] is None:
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
    """Un envío ya verificado: JSON con filas canónicas o un archivo CSV/Excel. El mismo envío se procesa una sola vez."""
    clave = (clave_idempotencia or "").strip()[:150] or hashlib.sha256(contenido).hexdigest()
    ejecucion = await _registrar_ejecucion(sesion, conector_id, "webhook", f"webhook:{tipo}:{clave}")
    if ejecucion is None:
        return await _ejecucion_existente(sesion, conector_id, f"webhook:{tipo}:{clave}")
    resumen = norm.ResumenTipo(tipo)
    dia = hoy or hoy_de_santiago()
    if tipo_contenido.startswith("application/json"):
        filas = _registros_json(contenido)
        conocidos = [{k: v for k, v in f.items() if isinstance(k, str)} for f in filas]
        await norm.cargar_registros(sesion, tipo, _con_texto(conocidos), resumen, dia)
    else:
        nombre = "envio.xlsx" if "spreadsheetml" in tipo_contenido else "envio.csv"
        await norm.cargar_archivo(sesion, tipo, contenido, nombre, resumen, dia)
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
