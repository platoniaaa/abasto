"""El único escritor de `abasto.auditoria` (07 RF-BD-021; 06 RF-SEG-023; 01 RF-PLAT-100).

`registrar_auditoria` escribe en la transacción de quien la llama: no abre una propia ni un punto de guardado, así que si la
acción se revierte la fila también, y si la fila no se puede escribir la acción se revierte (06 RF-SEG-023.CA2). No recibe actor
ni traza: los lee de la transacción, en el mismo `INSERT` (`app.usuario_actual()`, `app.acceso_soporte_actual()`,
`app.empresa_actual()` y las variables `app.actor_tipo` y `app.solicitud_id` que el adaptador fija al abrir la transacción):
ningún llamador escribe otro actor.

Regla de contenido (06 RF-SEG-023.CA4: «con ids en vez de correos o nombres»). La función rechaza una clave de `antes`,
`despues` o `detalle` que tenga como palabra (separada por `_`) `contrasena`, `password`, `token` o `secreto`, a cualquier
profundidad, y todo texto que contenga un correo. El nombre de una persona no se puede detectar: quien audita y quien revisa
cada tarea que audita cuida de poner ids y no nombres. El RUT y el nombre de una empresa o de una sucursal sí se auditan
(01 RF-PLAT-011).
"""

import json
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Final
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.auditoria.acciones import ACCIONES_DE_SEGURIDAD, Accion
from abasto_api.bd.adaptador import ActorTipo, ErrorContexto, contexto_vigente
from abasto_api.esquemas.tipos import ZONA_SANTIAGO
from abasto_api.privacidad import contiene_correo

PALABRAS_PROHIBIDAS: Final = frozenset({"contrasena", "password", "token", "secreto"})
"""Palabras que una clave de `antes`, `despues` o `detalle` no puede traer (separadas por `_`)."""

_ENTIDAD = re.compile(r"[a-z][a-z0-9_]*")

_INSERTAR = text(
    """
    INSERT INTO abasto.auditoria (id, empresa_id, actor_usuario_id, actor_tipo, acceso_soporte_id, accion, entidad, entidad_id,
                                  antes, despues, detalle, traza_id, canal)
    SELECT CAST(:id AS uuid),
           CASE WHEN CAST(:sin_empresa AS boolean) THEN NULL ELSE app.empresa_actual() END,
           CASE WHEN c.actor_tipo = 'sistema' THEN NULL ELSE app.usuario_actual() END,
           c.actor_tipo,
           app.acceso_soporte_actual(),
           :accion,
           :entidad,
           CAST(:entidad_id AS uuid),
           CAST(:antes AS jsonb),
           CAST(:despues AS jsonb),
           CAST(:detalle AS jsonb),
           nullif(current_setting('app.solicitud_id', true), ''),
           CASE current_user WHEN 'abasto_api' THEN 'web' WHEN 'abasto_worker' THEN 'trabajador' ELSE 'script' END
      FROM (SELECT nullif(current_setting('app.actor_tipo', true), '') AS actor_tipo) c
    """
)
_ULTIMA_ACTIVIDAD = text(
    """
    UPDATE abasto.empresa SET ultima_actividad_en = now()
     WHERE id = app.empresa_actual()
       AND current_setting('app.actor_tipo', true) = 'usuario'
       AND (ultima_actividad_en IS NULL
            OR ultima_actividad_en < now()
               - make_interval(mins => (app.configuracion_vigente('actividad_resolucion_minutos') #>> '{}')::int))
    """
)
"""La última actividad de la empresa la fijan las acciones de sus personas (actor `usuario`), a lo más una vez por la resolución
de `actividad_resolucion_minutos` (01 RF-PLAT-013.CA1 y CA2). No sube la revisión de la empresa (disparador
`app.marcar_actualizacion_empresa`). Sin empresa en el contexto no actualiza nada."""


def _actua_una_persona(sesion: AsyncSession) -> bool:
    """`True` si la transacción es de una persona (`actor_tipo` = `usuario`). Los trabajadores no tienen permiso de `UPDATE` sobre
    `empresa`, así que ni lo intentan; la sentencia vuelve a comprobar el actor en la base."""
    try:
        return contexto_vigente(sesion).actor_tipo is ActorTipo.USUARIO
    except ErrorContexto:
        return False


class DatoProhibidoEnAuditoria(ValueError):  # noqa: N818 -- el nombre lo fija la interfaz de la Tarea 4 de B1
    """La auditoría no guarda este dato: una contraseña, un token, un secreto o un correo. Nombra la clave, nunca el valor."""


def a_json(valor: object) -> object:
    """El valor listo para `jsonb`: UUID como texto, `datetime` en ISO de America/Santiago sin fracción, `date` en ISO, `Decimal`
    como número, `Enum` como su valor; recorre mapas y secuencias."""
    if valor is None or isinstance(valor, bool | int | float | str):
        return valor
    if isinstance(valor, UUID):
        return str(valor)
    if isinstance(valor, datetime):
        return valor.astimezone(ZONA_SANTIAGO).isoformat(timespec="seconds")
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return int(valor) if valor == valor.to_integral_value() else float(valor)
    if isinstance(valor, Enum):
        return a_json(valor.value)
    if isinstance(valor, Mapping):
        return {str(clave): a_json(v) for clave, v in valor.items()}
    if isinstance(valor, Sequence | set | frozenset):
        return [a_json(v) for v in valor]
    raise TypeError(f"La auditoría no sabe guardar un {type(valor).__name__}")


def validar_sin_datos_prohibidos(valor: object) -> None:
    """Lanza `DatoProhibidoEnAuditoria` si una clave tiene una palabra de `PALABRAS_PROHIBIDAS` o un texto contiene un correo."""
    if isinstance(valor, Mapping):
        for clave, hijo in valor.items():
            if PALABRAS_PROHIBIDAS & set(str(clave).lower().split("_")):
                raise DatoProhibidoEnAuditoria(f"La auditoría no guarda «{clave}»")
            validar_sin_datos_prohibidos(hijo)
    elif isinstance(valor, str):
        if contiene_correo(valor):
            raise DatoProhibidoEnAuditoria("La auditoría no guarda correos: usa el id de la persona")
    elif isinstance(valor, Sequence | set | frozenset):
        for hijo in valor:
            validar_sin_datos_prohibidos(hijo)


def _como_mapa(valor: Mapping[str, object]) -> dict[str, object]:
    convertido = a_json(valor)
    assert isinstance(convertido, dict)
    return convertido


def campos_cambiados(
    antes: Mapping[str, object] | None, despues: Mapping[str, object] | None, entidad_id: UUID | None
) -> tuple[dict[str, object] | None, dict[str, object] | None]:
    """Solo las claves cuyo valor difiere entre `antes` y `despues` (todas, si uno de los lados es `None`), más el `id`.

    Todo pasa por `a_json`. Agrega `"id": str(entidad_id)` a cada lado presente cuando hay `entidad_id` (07 RF-BD-021.CA3).
    """
    if antes is None and despues is None:
        return None, None
    a = None if antes is None else _como_mapa(antes)
    d = None if despues is None else _como_mapa(despues)
    if a is not None and d is not None:
        sin_valor = object()
        distintas = {k for k in a.keys() | d.keys() if a.get(k, sin_valor) != d.get(k, sin_valor)}
        a = {k: v for k, v in a.items() if k in distintas}
        d = {k: v for k, v in d.items() if k in distintas}
    if entidad_id is not None:
        a = None if a is None else {"id": str(entidad_id), **a}
        d = None if d is None else {"id": str(entidad_id), **d}
    return a, d


def _json(valor: object) -> str | None:
    return None if valor is None else json.dumps(valor, ensure_ascii=False)


async def registrar_auditoria(
    sesion: AsyncSession,
    accion: Accion,
    entidad: str,
    entidad_id: UUID | None,
    antes: Mapping[str, object] | None = None,
    despues: Mapping[str, object] | None = None,
    detalle: Mapping[str, object] | None = None,
    *,
    sin_empresa: bool = False,
    ip_origen: str | None = None,
) -> UUID:
    """Escribe una fila de `auditoria` en la transacción de `sesion` y devuelve su id (07 RF-BD-021).

    El actor, el acceso de soporte, la empresa, la traza y el canal salen de la transacción, no de parámetros. `sin_empresa`
    deja `empresa_id` nulo (acciones de cuenta, 01 RF-PLAT-100.CA4). `ip_origen` va en `detalle.ip_origen` y solo en las
    acciones de `ACCIONES_DE_SEGURIDAD`. `antes` y `despues` se reducen a lo que cambió más el `id`. No abre transacción
    ni punto de guardado.

    Regla de contenido (06 RF-SEG-023.CA4): ids y no correos ni nombres de personas. Se rechaza una clave con `contrasena`,
    `password`, `token` o `secreto` y todo texto con un correo; el nombre de una persona no se puede detectar, así que cada
    llamador y cada revisión lo cuidan. El nombre o el RUT de una empresa o sucursal sí se auditan (01 RF-PLAT-011).
    """
    if not isinstance(accion, Accion):
        raise TypeError("accion debe ser un miembro de Accion")
    if not _ENTIDAD.fullmatch(entidad):
        raise ValueError("entidad debe ser el nombre de una tabla en snake_case")
    if ip_origen is not None and accion not in ACCIONES_DE_SEGURIDAD:
        raise ValueError("ip_origen solo va en las acciones de seguridad")
    if detalle is not None and "ip_origen" in detalle:
        raise ValueError("ip_origen va en el parámetro ip_origen, no en detalle")
    for dato in (antes, despues, detalle):
        validar_sin_datos_prohibidos(dato)
    cambio_antes, cambio_despues = campos_cambiados(antes, despues, entidad_id)
    datos_detalle = None if detalle is None else _como_mapa(detalle)
    if ip_origen is not None:
        datos_detalle = {**(datos_detalle or {}), "ip_origen": ip_origen}
    # El id se genera aquí y no con `RETURNING`: la fila de una acción de cuenta (sin empresa) la deja insertar
    # `auditoria_cuenta`, pero solo la lee la plataforma, y `INSERT ... RETURNING` exige ver la fila recién insertada (42501).
    id_ = uuid4()
    await sesion.execute(
        _INSERTAR,
        {
            "id": id_,
            "sin_empresa": sin_empresa,
            "accion": accion.value,
            "entidad": entidad,
            "entidad_id": entidad_id,
            "antes": _json(cambio_antes),
            "despues": _json(cambio_despues),
            "detalle": _json(datos_detalle),
        },
    )
    if _actua_una_persona(sesion):
        await sesion.execute(_ULTIMA_ACTIVIDAD)
    return id_
