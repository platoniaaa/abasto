"""Paginación por cursor firmado, filtros, rangos, orden y búsqueda (07 RF-API-004) sobre una tabla real."""

import secrets
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg
import pytest
from sqlalchemy import Column, DateTime, MetaData, Table, Text, Uuid, select
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from abasto_api.claves import ClavesPlataforma
from abasto_api.errores import CodigoError, ErrorAbasto
from abasto_api.esquemas.base import ModeloSalida
from abasto_api.esquemas.tipos import Instante
from abasto_api.paginacion import (
    EspecificacionLista,
    RespuestaLista,
    aplicar,
    armar_pagina,
    consulta_total,
    filas_de_la_pagina,
    leer_parametros,
)
from abasto_api.url_conexion import url_sqlalchemy

CLAVES = ClavesPlataforma.por_defecto()
CLAVE_HMAC = secrets.token_bytes(32)

DEMO = Table(
    "demo_lista",
    MetaData(schema="abasto"),
    Column("id", Uuid, primary_key=True),
    Column("nombre", Text, nullable=False),
    Column("creado_en", DateTime(timezone=True), nullable=False),
)
NOMBRES = ["Ana", "Beto", "Carla", "Diego", "Elena", "Hugo", "Juan"]
POSICION_DE_INSERCION = (3, 0, 5, 1, 6, 2, 4)
"""Orden en que se insertan los nombres: distinto del alfabético y del de los instantes, para que cada orden se note."""


class Fila(ModeloSalida):
    id: UUID
    nombre: str
    creado_en: Instante


def _especificacion(total_nulo: bool = False) -> EspecificacionLista:
    return EspecificacionLista(
        campos_orden={"nombre": DEMO.c.nombre, "creado_en": DEMO.c.creado_en},
        orden_defecto="nombre",
        filtros={"nombre": DEMO.c.nombre, "id": DEMO.c.id},
        rangos={"creado_en": DEMO.c.creado_en},
        campos_q=[DEMO.c.nombre],
        columna_id=DEMO.c.id,
        total_nulo=total_nulo,
    )


@dataclass
class Lista:
    motor: AsyncEngine
    admin: str
    especificacion: EspecificacionLista
    ids_originales: list[UUID] = field(default_factory=list)
    nombres: list[str] = field(default_factory=list)
    instantes: list[datetime] = field(default_factory=list)

    def insertar_ahora(self, nombre: str, creado_en: datetime) -> UUID:
        id_nuevo = uuid.uuid4()
        with psycopg.connect(self.admin, autocommit=True) as conexion:
            conexion.execute(
                "INSERT INTO abasto.demo_lista (id, nombre, creado_en) VALUES (%s, %s, %s)", (id_nuevo, nombre, creado_en)
            )
        return id_nuevo

    async def insertar(self, antes_de: Fila | None = None, nombre: str = "Abel") -> UUID:
        """Agrega una fila; con `antes_de`, el nombre `nombre` debe caer antes de esa fila en el orden por nombre."""
        assert antes_de is None or nombre < antes_de.nombre
        return self.insertar_ahora(nombre, self.instantes[0])


@pytest.fixture
async def lista(base_desechable, conexion_desechable) -> Any:
    """`abasto.demo_lista` con 7 filas en `base_desechable`, leída con el rol de la API."""
    conexion_desechable.execute(
        "CREATE TABLE abasto.demo_lista (id uuid PRIMARY KEY, nombre text NOT NULL, creado_en timestamptz NOT NULL)"
    )
    conexion_desechable.execute("GRANT SELECT ON abasto.demo_lista TO abasto_api")
    instantes = [datetime(2026, 7, 1, 12, 0, tzinfo=UTC) + timedelta(hours=i) for i in range(7)]
    resultado = Lista(
        motor=create_async_engine(url_sqlalchemy(base_desechable.api)),
        admin=base_desechable.admin,
        especificacion=_especificacion(),
        nombres=list(NOMBRES),
        instantes=instantes,
    )
    for posicion in POSICION_DE_INSERCION:
        resultado.ids_originales.append(resultado.insertar_ahora(NOMBRES[posicion], instantes[posicion]))
    try:
        yield resultado
    finally:
        await resultado.motor.dispose()


@pytest.fixture
def especificacion() -> EspecificacionLista:
    return _especificacion()


def _texto(valor: Any) -> str:
    return valor.isoformat() if isinstance(valor, datetime) else str(valor)


def _consulta(limite: int | None, orden: str | None, cursor: str | None, filtros: dict[str, Any]) -> dict[str, str]:
    consulta = {nombre: _texto(valor) for nombre, valor in filtros.items()}
    for nombre, valor in (("limite", limite), ("orden", orden), ("cursor", cursor)):
        if valor is not None:
            consulta[nombre] = str(valor)
    return consulta


async def pagina(
    lista: Lista, limite: int | None = None, orden: str | None = None, cursor: str | None = None, **filtros: Any
) -> RespuestaLista[Fila]:
    """Una página de la lista: lee los parámetros, consulta, cuenta y arma la respuesta."""
    especificacion = lista.especificacion
    parametros = leer_parametros(_consulta(limite, orden, cursor, filtros), especificacion, CLAVES)
    base = select(DEMO.c.id, DEMO.c.nombre, DEMO.c.creado_en)
    async with lista.motor.connect() as conexion:
        filas = (await conexion.execute(aplicar(base, parametros, especificacion, CLAVE_HMAC))).all()
        total = None
        if not especificacion.total_nulo:
            total = (await conexion.execute(consulta_total(base, parametros, especificacion))).scalar_one()
    resumen = armar_pagina(filas, parametros, especificacion, CLAVE_HMAC, total)
    datos = [Fila.model_validate(fila, from_attributes=True) for fila in filas_de_la_pagina(filas, parametros)]
    return RespuestaLista[Fila](datos=datos, pagina=resumen)


async def recorrer(lista: Lista, limite: int, desde: str | None = None, **filtros: Any) -> list[RespuestaLista[Fila]]:
    """Todas las páginas, una tras otra, desde `desde` (o desde la primera)."""
    paginas: list[RespuestaLista[Fila]] = []
    cursor = desde
    while True:
        actual = await pagina(lista, limite=limite, cursor=cursor, **filtros)
        paginas.append(actual)
        cursor = actual.pagina.siguiente_cursor
        if cursor is None:
            return paginas


def aplicar_desde(lista: Lista, consulta: dict[str, str]) -> Any:
    parametros = leer_parametros(consulta, lista.especificacion, CLAVES)
    return aplicar(select(DEMO.c.id, DEMO.c.nombre), parametros, lista.especificacion, CLAVE_HMAC)


def nombres(respuesta: RespuestaLista[Fila]) -> list[str]:
    return [fila.nombre for fila in respuesta.datos]


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA1", "RF-API-004.CA2")
async def test_paginas_sin_saltos_ni_repetidos(lista) -> None:
    assert leer_parametros({}, lista.especificacion, CLAVES).limite == 50
    paginas = await recorrer(lista, limite=3)
    assert [len(p.datos) for p in paginas] == [3, 3, 1] and paginas[-1].pagina.siguiente_cursor is None
    assert paginas[0].pagina.total == 7
    assert [n for p in paginas for n in nombres(p)] == NOMBRES


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA1")
async def test_fila_nueva_entre_paginas_no_repite(lista) -> None:
    primera = await pagina(lista, limite=3)
    await lista.insertar(antes_de=primera.datos[-1])
    ids = [d.id for d in primera.datos] + [
        d.id for p in await recorrer(lista, limite=3, desde=primera.pagina.siguiente_cursor) for d in p.datos
    ]
    assert len(ids) == len(set(ids)) and set(lista.ids_originales) <= set(ids)


@pytest.mark.criterio("RF-API-004.CA3")
@pytest.mark.parametrize(
    ("consulta", "campo", "codigo"),
    [
        ({"limite": "501"}, "limite", "FUERA_DE_RANGO"),
        ({"limite": "0"}, "limite", "FUERA_DE_RANGO"),
        ({"orden": "color"}, "orden", "VALOR_NO_PERMITIDO"),
        ({"color": "rojo"}, "color", "CAMPO_NO_PERMITIDO"),
        ({"q": "a"}, "q", "FUERA_DE_RANGO"),
        ({"nombre": ",".join(["x"] * 101)}, "nombre", "FUERA_DE_RANGO"),
        ({"orden": "-"}, "orden", "VALOR_NO_PERMITIDO"),
        ({"limite": "tres"}, "limite", "FORMATO_INVALIDO"),
        ({"id": "no-es-un-uuid"}, "id", "FORMATO_INVALIDO"),
        ({"creado_en_desde": "ayer"}, "creado_en_desde", "FORMATO_INVALIDO"),
        ({"creado_en_hasta": "2026-07-01T12:00:00"}, "creado_en_hasta", "FORMATO_INVALIDO"),
        ({"nombre": ""}, "nombre", "FORMATO_INVALIDO"),
        ({"q": "a\x00b"}, "q", "FORMATO_INVALIDO"),
        ({"nombre": "a\x00b"}, "nombre", "FORMATO_INVALIDO"),
    ],
)
def test_parametros_invalidos(especificacion, consulta, campo, codigo) -> None:
    with pytest.raises(ErrorAbasto) as error:
        leer_parametros(consulta, especificacion, CLAVES)
    assert (error.value.codigo, error.value.campos[0].campo, error.value.campos[0].codigo.value) == (
        CodigoError.VALIDACION,
        campo,
        codigo,
    )


@pytest.mark.criterio("RF-API-004.CA3")
def test_se_informan_todos_los_parametros_invalidos(especificacion) -> None:
    with pytest.raises(ErrorAbasto) as error:
        leer_parametros({"limite": "0", "color": "rojo"}, especificacion, CLAVES)
    assert {c.campo for c in error.value.campos} == {"limite", "color"}


@pytest.mark.criterio("RF-API-004.CA1", "RF-API-004.CA3")
def test_el_limite_sale_de_las_claves(especificacion) -> None:
    claves = CLAVES.con_valores({"api_pagina_max": 10, "api_pagina_defecto": 5})
    assert leer_parametros({}, especificacion, claves).limite == 5
    assert leer_parametros({"limite": "10"}, especificacion, claves).limite == 10
    with pytest.raises(ErrorAbasto):
        leer_parametros({"limite": "11"}, especificacion, claves)


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA4")
async def test_cursor_alterado_o_de_otra_consulta(lista) -> None:
    cursor = (await pagina(lista, limite=3)).pagina.siguiente_cursor
    assert cursor is not None
    consultas = (
        {"cursor": cursor[:-2] + "xx"},
        {"cursor": cursor, "nombre": "a"},
        {"cursor": cursor, "orden": "-nombre"},
        {"cursor": "esto-no-es-un-cursor"},
        {"cursor": ""},
        {"cursor": cursor + "."},
    )
    for consulta in consultas:
        with pytest.raises(ErrorAbasto) as error:
            aplicar_desde(lista, consulta)
        assert error.value.codigo is CodigoError.CURSOR_INVALIDO


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA4")
async def test_cursor_firmado_con_otra_clave_se_rechaza(lista) -> None:
    cursor = (await pagina(lista, limite=3)).pagina.siguiente_cursor
    assert cursor is not None
    parametros = leer_parametros({"cursor": cursor}, lista.especificacion, CLAVES)
    with pytest.raises(ErrorAbasto) as error:
        aplicar(select(DEMO.c.id), parametros, lista.especificacion, secrets.token_bytes(32))
    assert error.value.codigo is CodigoError.CURSOR_INVALIDO


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA1")
async def test_el_limite_puede_cambiar_entre_paginas(lista) -> None:
    primera = await pagina(lista, limite=2)
    segunda = await pagina(lista, limite=4, cursor=primera.pagina.siguiente_cursor)
    assert nombres(primera) + nombres(segunda) == NOMBRES[:6]


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA5", "RF-API-004.CA6")
async def test_orden_filtros_rangos_y_busqueda(lista) -> None:
    assert nombres(await pagina(lista, orden="-nombre")) == sorted(lista.nombres, reverse=True)  # empates por id
    assert set(nombres(await pagina(lista, nombre="Ana,Beto"))) == {"Ana", "Beto"}
    assert len((await pagina(lista, creado_en_desde=lista.instantes[1], creado_en_hasta=lista.instantes[3])).datos) == 3
    assert nombres(await pagina(lista, q="AN")) == ["Ana", "Juan"]


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA5")
async def test_orden_por_otro_campo_recorre_sin_saltos(lista) -> None:
    por_instante = [NOMBRES[posicion] for posicion in range(7)]  # el nombre i se insertó con el instante i
    asc = [n for p in await recorrer(lista, limite=2, orden="creado_en") for n in nombres(p)]
    desc = [n for p in await recorrer(lista, limite=2, orden="-creado_en") for n in nombres(p)]
    assert (asc, desc) == (por_instante, por_instante[::-1])


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA5")
async def test_empates_se_desempatan_por_id(lista) -> None:
    for _ in range(3):
        await lista.insertar(nombre="Abel")
    for orden, descendente in (("nombre", False), ("-nombre", True)):
        filas = [(f.nombre, f.id) for p in await recorrer(lista, limite=2, orden=orden) for f in p.datos]
        assert len(filas) == len(set(filas)) == 10
        assert filas == sorted(filas, reverse=descendente)


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA6")
async def test_la_busqueda_escapa_los_comodines(lista) -> None:
    await lista.insertar(nombre="100% lana")
    await lista.insertar(nombre="Pedro_Pablo")
    assert nombres(await pagina(lista, q="0%")) == ["100% lana"]
    assert nombres(await pagina(lista, q="o_P")) == ["Pedro_Pablo"]
    assert (await pagina(lista, q="n\\")).datos == []


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA2", "RF-API-004.CA6")
async def test_el_conteo_usa_los_mismos_filtros(lista) -> None:
    resultado = await pagina(lista, id=",".join(str(i) for i in lista.ids_originales[:2]), limite=1)
    assert resultado.pagina.total == 2 and resultado.pagina.siguiente_cursor is not None
    assert (await pagina(lista, q="AN")).pagina.total == 2


@pytest.mark.bd
@pytest.mark.criterio("RF-API-004.CA2")
async def test_total_nulo_cuando_la_lista_no_lo_cuenta(lista) -> None:
    lista.especificacion = _especificacion(total_nulo=True)
    resultado = await pagina(lista, limite=3)
    assert resultado.pagina.total is None and len(resultado.datos) == 3
    assert resultado.pagina.siguiente_cursor is not None


@pytest.mark.criterio("RF-API-004.CA1")
def test_pagina_vacia_no_tiene_cursor(especificacion) -> None:
    parametros = leer_parametros({}, especificacion, CLAVES)
    resumen = armar_pagina([], parametros, especificacion, CLAVE_HMAC, 0)
    assert (resumen.limite, resumen.siguiente_cursor, resumen.total) == (50, None, 0)
