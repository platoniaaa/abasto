"""Abasto calcula, Abastín conversa: una cifra del modelo sin respaldo en las herramientas o en la persona no le llega."""

from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from abasto_api.abastin import herramientas
from abasto_api.adaptadores.claude.conversacion import RESPUESTA_SEGURA, cifras_sin_respaldo, conversar
from abasto_api.compras import proveedores as fichas

DATOS: list[Any] = [
    {"mostradas": [{"codigo": "A1", "cantidad_a_comprar": 24.0, "valor_clp_sin_iva": 12500.0, "dias_para_agotar": 3.4}]}
]


def test_cifras_del_motor_pasan_en_formato_chileno() -> None:
    texto = "Conviene comprar 24 unidades de A1 por $12.500; quedan para 3,4 días."
    assert cifras_sin_respaldo(texto, DATOS, []) == []


def test_una_cifra_inventada_se_detecta() -> None:
    assert cifras_sin_respaldo("Te ahorras $48.000 al mes.", DATOS, []) == ["48.000"]


def test_las_cifras_de_la_persona_y_los_conteos_chicos_pasan() -> None:
    mensajes = [{"role": "user", "content": "¿Qué pasa con la OC 1234?"}]
    assert cifras_sin_respaldo("La OC 1234 tiene 2 líneas.", [], mensajes) == []


class _Modelo:
    def __init__(self, texto: str) -> None:
        self.vueltas = 0
        self.texto = texto

    async def create(self, **_: Any) -> Any:
        self.vueltas += 1
        if self.vueltas == 1:
            bloque = SimpleNamespace(type="tool_use", name="ver_sugerencias", input={}, id="t1")
            return SimpleNamespace(stop_reason="tool_use", content=[bloque])
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=self.texto)])


async def _ejecutar(_nombre: str, _entrada: dict[str, Any]) -> Any:
    return DATOS[0]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Compra 24 unidades por $12.500.", "Compra 24 unidades por $12.500."),
        ("Compra 30 unidades por $15.000.", RESPUESTA_SEGURA),
    ],
)
async def test_conversar_reemplaza_el_texto_con_cifras_sin_respaldo(texto: str, esperado: str) -> None:
    cliente = SimpleNamespace(messages=_Modelo(texto))
    respuesta = await conversar(cliente, "s", [], [{"role": "user", "content": "¿qué compro?"}], _ejecutar)
    assert respuesta.texto == esperado


@pytest.mark.anyio
async def test_los_id_de_ver_proveedores_no_respaldan_cifras_inventadas(monkeypatch: pytest.MonkeyPatch) -> None:
    """RF-ABA-002: los tramos de dígitos de 30 `proveedor_id` no cuentan como cifras de Abasto."""
    lista = [
        {
            "id": uuid4(), "revision": 1, "codigo": "PV", "nombre": "Proveedor sin número", "canal_pedido": "correo",
            "correo_pedidos": "x@proveedor.example", "whatsapp_pedidos": None, "portal_url": None, "contacto_nombre": None,
            "contacto_telefono": None, "plazo_declarado_dias_corridos": None, "dias_pedido": None, "dias_despacho": None,
            "cada_dias_habiles": None, "monto_minimo_clp": None, "moq_defecto": None, "multiplo_defecto": None,
            "forma_envio": None, "costo_flete_clp": None, "es_importado": False, "monto_minimo_respondido": False,
        }
        for _ in range(herramientas.MAX_FILAS)
    ]  # fmt: skip

    async def da(valor: Any) -> Any:
        return valor

    monkeypatch.setattr(fichas, "todos", lambda _: da(lista))
    monkeypatch.setattr(fichas, "optimizados", lambda _: da(None))
    datos = [await herramientas.ejecutar(cast(AsyncSession, _Sesion()), "ver_proveedores", {})]
    permitidas = {t for t in (str(n) for n in range(11, 10000)) if not cifras_sin_respaldo(f"Pide {t} unidades", datos, [])}
    assert permitidas <= {str(n) for n in _cifras_legitimas(datos[0])}
    assert cifras_sin_respaldo("Pide 45 unidades.", datos, []) == ["45"]
    assert cifras_sin_respaldo("Pide 45 unidades.", [{"orden_id": str(uuid4()), "texto": f"id {uuid4()}"}], []) == ["45"]
    citado = str(uuid4())
    assert cifras_sin_respaldo(f"El id es {citado}.", [{"proveedor_id": citado}], []) == []


def _cifras_legitimas(salida: dict[str, Any]) -> list[int]:
    """Las cifras reales de la salida: el total, los porcentajes de ficha y los conteos de cada proveedor."""
    numeros = [salida["total"], len(salida["proveedores"])]
    for p in salida["proveedores"]:
        numeros += [p["completo_pct"], p["faltan_necesarios"], len(p)]
    return numeros


class _Sesion:
    async def execute(self, *_: Any, **__: Any) -> None:
        return None
