"""Conversación con Gemini por REST (`generateContent`) con httpx: traduce su formato al de `abastin/ia.py`, que lleva el bucle.

La clave la pasa `adaptadores/ia.py` (`GEMINI_API_KEY`), viaja solo en la cabecera `x-goog-api-key` y nunca se escribe.
Se usa `generateContent` y no la Interactions API porque esta guarda la conversación en Google salvo `store=false`, y
`generateContent` no lleva estado; Google lo llama «legacy» y «fully supported».

Documentación oficial consultada el 24-11-2026 (ai.google.dev redirige a aistudio.google.com):
- modelo estable: https://aistudio.google.com/docs/models/gemini-3.8-flash
- funciones: https://aistudio.google.com/docs/function-calling.md?generate-content=true
- firmas de razonamiento: https://aistudio.google.com/docs/thought-signatures.md?generate-content=true
- razonamiento y tope de salida: https://aistudio.google.com/docs/thinking.md?generate-content=true
- respuesta, motivos de término y uso: https://aistudio.google.com/api-reference/generate-content.md
"""

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Final

import httpx

from abasto_api.abastin.ia import (
    CON_DEMANDA,
    FALLO,
    NO_DISPONIBLE,
    SIN_CONEXION,
    Charla,
    IANoDisponibleError,
    Llamada,
    Pedido,
    Turno,
)

MODELO: Final = "gemini-3.8-flash"
MODELOS: Final = frozenset({MODELO, "gemini-3.6-flash", "gemini-3.5-flash-lite"})
"""Los estables con precio en `abastin/precios.py`; otro modelo se rechaza."""
MAX_TOKENS: Final = 8192
"""El tope de salida de Gemini incluye el razonamiento, por eso es mayor que el de Claude."""
SEGUNDOS_ESPERA: Final = 45
"""Por vuelta, sin datos del proveedor. El plazo de toda la pregunta es `ia.PLAZO_SEGUNDOS`."""
URL: Final = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"

_SIN_ENVIAR: Final = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout, httpx.UnsupportedProtocol)
"""Fallas anteriores a enviar la petición: no se cobran. Cualquier otra (esperando la respuesta, cortada) pudo cobrarse."""
_BLOQUEOS: Final = frozenset({"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION", "LANGUAGE"})
_TIPOS: Final[Mapping[str, tuple[type, ...]]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
}


def _declaracion(herramienta: Mapping[str, Any]) -> dict[str, Any]:
    """La misma definición que usa Claude. `additionalProperties` no está en lo documentado: lo exige `_entrada`, no Google."""
    esquema = {k: v for k, v in herramienta["input_schema"].items() if k != "additionalProperties"}
    declaracion: dict[str, Any] = {"name": herramienta["name"], "description": herramienta["description"]}
    if esquema.get("properties"):
        declaracion["parameters"] = esquema
    return declaracion


def _entrada(nombre: str, argumentos: Any, esquemas: Mapping[str, Mapping[str, Any]]) -> tuple[dict[str, Any], str | None]:
    """Los argumentos revisados contra el esquema, o un error para el modelo que no repite lo que mandó."""
    esquema = esquemas.get(nombre)
    if esquema is None:
        return {}, "Esa herramienta no existe."
    argumentos = {} if argumentos is None else argumentos
    if not isinstance(argumentos, dict):
        return {}, "Los argumentos deben ser un objeto."
    propiedades = esquema.get("properties", {})
    if not set(argumentos) <= set(propiedades):
        return {}, "Hay argumentos que la herramienta no admite."
    for requerido in esquema.get("required", []):
        if requerido not in argumentos:
            return {}, f"Falta el argumento {requerido}."
    limpios: dict[str, Any] = {}
    for clave, valor in argumentos.items():
        tipo = propiedades[clave].get("type")
        if tipo == "integer" and isinstance(valor, float) and valor.is_integer():
            valor = int(valor)
        if not isinstance(valor, _TIPOS.get(tipo, ())) or (isinstance(valor, bool) and tipo != "boolean"):
            return {}, f"El argumento {clave} no tiene el tipo esperado."
        limpios[clave] = valor
    return limpios, None


def _entero(valor: Any) -> int:
    return valor if isinstance(valor, int) and not isinstance(valor, bool) and valor > 0 else 0


def _maxima(modelo: str, bytes_enviados: int, termino: str | None = None) -> Llamada:
    return Llamada(modelo, bytes_enviados, MAX_TOKENS, 0, 0, termino, None)


def _modelo_de(version: Any, pedido: str) -> str:
    """El modelo que respondió. Una versión numerada del pedido (`-001`) tiene su mismo precio; cualquier otra variante conserva
    su nombre y, si no tiene precio, se cuenta al conservador."""
    if not isinstance(version, str) or not version:
        return pedido
    nombre = version.removeprefix("models/")
    return pedido if re.fullmatch(re.escape(pedido) + r"-\d{3}", nombre) else nombre


def _llamada(datos: Mapping[str, Any], modelo: str, termino: str | None, bytes_enviados: int) -> Llamada:
    """El uso informado. `promptTokenCount` ya incluye la caché; se cobran como salida candidatos y razonamiento. Sin uso de
    entrada se cuenta un máximo (un token por byte enviado y toda la salida permitida); sin uso de salida, toda la permitida."""
    uso = datos.get("usageMetadata")
    uso = uso if isinstance(uso, dict) else {}
    solicitud = datos.get("responseId")
    total_entrada = _entero(uso.get("promptTokenCount")) + _entero(uso.get("toolUsePromptTokenCount"))
    if total_entrada == 0:
        entrada, cache, salida = bytes_enviados, 0, MAX_TOKENS
    else:
        cache = min(_entero(uso.get("cachedContentTokenCount")), total_entrada)
        entrada = total_entrada - cache
        informada = _entero(uso.get("candidatesTokenCount")) + _entero(uso.get("thoughtsTokenCount"))
        salida = max(informada, _entero(uso.get("totalTokenCount")) - total_entrada) or MAX_TOKENS
    return Llamada(
        modelo=_modelo_de(datos.get("modelVersion"), modelo),
        tokens_entrada=entrada,
        tokens_salida=salida,
        tokens_cache_lectura=cache,
        tokens_cache_escritura=0,
        stop_reason=termino,
        id_solicitud=solicitud if isinstance(solicitud, str) else None,
    )


class _CharlaGemini:
    def __init__(
        self,
        clave: str,
        modelo: str,
        transporte: httpx.AsyncBaseTransport | None,
        sistema: str,
        herramientas: list[dict[str, Any]],
        mensajes: list[dict[str, Any]],
    ) -> None:
        self._clave = clave
        self._modelo = modelo
        self._transporte = transporte
        self._esquemas = {h["name"]: h["input_schema"] for h in herramientas}
        self._contenidos: list[dict[str, Any]] = [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in mensajes
        ]
        self._cuerpo: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": sistema}]},
            "generationConfig": {"maxOutputTokens": MAX_TOKENS},
        }
        if herramientas:
            self._cuerpo["tools"] = [{"functionDeclarations": [_declaracion(h) for h in herramientas]}]

    def _contenido(self) -> bytes:
        return json.dumps({**self._cuerpo, "contents": self._contenidos}, ensure_ascii=False).encode()

    def maxima(self) -> Llamada:
        return _maxima(self._modelo, len(self._contenido()))

    async def _publicar(self, contenido: bytes) -> httpx.Response | bool:
        """La respuesta o, si falló, si la petición pudo alcanzar a salir. El error de httpx (lleva la petición con la clave en
        sus cabeceras) muere aquí: no queda ni como contexto del que ve quien llama."""
        try:
            async with httpx.AsyncClient(transport=self._transporte, timeout=SEGUNDOS_ESPERA) as cliente:
                return await cliente.post(
                    URL.format(modelo=self._modelo),
                    content=contenido,
                    headers={"x-goog-api-key": self._clave, "Content-Type": "application/json"},
                )
        except httpx.HTTPError as error:
            return not isinstance(error, _SIN_ENVIAR)

    async def _enviar(self) -> tuple[dict[str, Any], int]:
        contenido = self._contenido()
        respuesta = await self._publicar(contenido)
        if isinstance(respuesta, bool):
            cobrada = _maxima(self._modelo, len(contenido)) if respuesta else None
            raise IANoDisponibleError(SIN_CONEXION, cobrada, reintentable=True)
        if respuesta.status_code in (401, 403):
            raise IANoDisponibleError(NO_DISPONIBLE)
        if respuesta.status_code == 429:
            raise IANoDisponibleError(CON_DEMANDA, reintentable=True)
        if respuesta.status_code != 200:
            raise IANoDisponibleError(FALLO, reintentable=respuesta.status_code == 503)
        try:
            datos = respuesta.json()
        except ValueError:
            datos = None
        # Un 200 ilegible pudo cobrarse: sigue como respuesta vacía y cuenta al máximo.
        return (datos if isinstance(datos, dict) else {}), len(contenido)

    async def pedir(self) -> Turno:
        datos, enviados = await self._enviar()
        candidatos = datos.get("candidates")
        candidato = candidatos[0] if isinstance(candidatos, list) and candidatos and isinstance(candidatos[0], dict) else {}
        termino = candidato.get("finishReason")
        revision = datos.get("promptFeedback")
        bloqueo = revision.get("blockReason") if isinstance(revision, dict) else None
        detalle = bloqueo or termino
        detalle = detalle if isinstance(detalle, str) and re.fullmatch(r"[A-Z_]{1,60}", detalle) else None
        llamada = _llamada(datos, self._modelo, detalle, enviados)
        if bloqueo or detalle in _BLOQUEOS:
            return Turno("bloqueada", llamada)
        contenido = candidato.get("content")
        originales = contenido.get("parts") if isinstance(contenido, dict) else None
        partes = [p for p in originales if isinstance(p, dict)] if isinstance(originales, list) else []
        llamados = [p["functionCall"] for p in partes if "functionCall" in p]
        if llamados:
            if termino != "STOP":
                return Turno("vacia", llamada)  # cortada a medias: sus argumentos no son de fiar
            # El contenido vuelve completo y sin cambios: lleva las firmas de razonamiento que Gemini 3 exige.
            self._contenidos.append({"role": "model", "parts": originales})
            return Turno("herramientas", llamada, pedidos=tuple(self._pedido(f) for f in llamados))
        texto = "".join(p["text"] for p in partes if isinstance(p.get("text"), str) and not p.get("thought")).strip()
        if not texto or termino not in ("STOP", "MAX_TOKENS"):
            return Turno("vacia", llamada)
        return Turno("final", llamada, texto=texto)

    def _pedido(self, funcion: Any) -> Pedido:
        funcion = funcion if isinstance(funcion, dict) else {}
        nombre, identificador = funcion.get("name"), funcion.get("id")
        nombre = nombre if isinstance(nombre, str) else ""
        entrada, error = _entrada(nombre, funcion.get("args"), self._esquemas)
        return Pedido(identificador if isinstance(identificador, str) else None, nombre, entrada, error)

    def entregar(self, resultados: Sequence[tuple[Pedido, str]]) -> None:
        partes: list[dict[str, Any]] = []
        for pedido, contenido in resultados:
            respuesta: dict[str, Any] = {"name": pedido.nombre, "response": {"result": json.loads(contenido)}}
            if pedido.id is not None:
                respuesta["id"] = pedido.id
            partes.append({"functionResponse": respuesta})
        self._contenidos.append({"role": "user", "parts": partes})


class ProveedorGemini:
    """Sin `repr` propio: el de `object` no muestra la clave."""

    def __init__(self, clave: str, modelo: str = MODELO, transporte: httpx.AsyncBaseTransport | None = None) -> None:
        self._clave = clave
        self._modelo = modelo
        self._transporte = transporte

    def abrir(self, sistema: str, herramientas: list[dict[str, Any]], mensajes: list[dict[str, Any]]) -> Charla:
        return _CharlaGemini(self._clave, self._modelo, self._transporte, sistema, herramientas, mensajes)
