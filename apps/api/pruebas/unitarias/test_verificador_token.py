"""Verificador del token que la web emite para la API (Tarea 8 de B1; 06 RF-ARQ-005, 07 RF-API-002.CA1).

No usa base: el JWKS lo sirve `ServidorJwks` (un servidor local) y el tiempo lo da `RelojFalso`.
"""

import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest
from utiles_auth import KID_INICIAL, ahora, solicitud_con

from abasto_api.autenticacion.token import (
    JWKS_EN_MEMORIA_MAX_SEGUNDOS,
    JWKS_REFRESCO_MIN_SEGUNDOS,
    token_de_la_solicitud,
)
from abasto_api.errores import CodigoError, ErrorAbasto

# Marca el módulo para anyio al coleccionar: el marcador que `infra.pruebas_comunes` agrega después reemplazaría la
# parametrización de `test_token_rechazado`.
pytestmark = pytest.mark.anyio

SUB, SID = "ba-usuario-1", "ba-sesion-1"


@pytest.mark.criterio("RF-ARQ-005.CA3")
async def test_token_valido(verificador, emisor_de_tokens) -> None:
    empresa, instante = uuid4(), ahora() - timedelta(minutes=2)
    claims = await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=empresa, reauth_en=instante))
    assert (claims.sub, claims.sid, claims.emp, claims.sa, claims.reauth_en) == (SUB, SID, empresa, False, instante)


@pytest.mark.criterio("RF-ARQ-005.CA3", "RF-ARQ-005.CA4", "RF-API-002.CA1")
@pytest.mark.parametrize(
    "cambio",
    [
        {"iss": "https://otra.example"},
        {"aud": "otra-api"},
        {"vigencia": timedelta(seconds=-31)},
        {"quitar": ("sid",)},
        {"quitar": ("emp",)},
        {"quitar": ("kid",)},
        {"firmar_con_otra_clave": True},
        {"alg": "HS256"},
        {"alg": "none"},
    ],
)
async def test_token_rechazado(verificador, emisor_de_tokens, cambio) -> None:
    with pytest.raises(ErrorAbasto) as error:
        await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, **cambio))
    assert (error.value.codigo, error.value.detalle, error.value.texto("")) == (
        CodigoError.SESION_INVALIDA,
        {},
        "Tu sesión terminó. Vuelve a entrar.",
    )


@pytest.mark.criterio("RF-ARQ-005.CA3")
async def test_tolerancia_de_reloj_de_30_segundos(verificador, emisor_de_tokens) -> None:
    claims = await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, vigencia=timedelta(seconds=-29)))
    assert claims.sid == SID


@pytest.mark.criterio("RF-ARQ-005.CA3")
async def test_jwks_en_memoria_hasta_10_minutos(verificador, emisor_de_tokens, servidor_jwks, reloj_falso) -> None:
    token = emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None)
    await verificador.verificar(token)
    await verificador.verificar(token)
    assert servidor_jwks.pedidos == 1
    reloj_falso.avanzar(599)
    await verificador.verificar(token)
    assert servidor_jwks.pedidos == 1
    reloj_falso.avanzar(1)
    await verificador.verificar(token)
    assert servidor_jwks.pedidos == 2


@pytest.mark.criterio("RF-ARQ-005.CA3")
async def test_peticiones_concurrentes_comparten_el_pedido_del_jwks(
    verificador, emisor_de_tokens, servidor_jwks, reloj_falso
) -> None:
    """Con el JWKS en vuelo, las demás peticiones válidas esperan el mismo pedido y no reciben 401 (al arrancar ni al vencer)."""
    servidor_jwks.demora = 0.05
    token = emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None)
    for esperado in (1, 2):
        resultados = await asyncio.gather(*(verificador.verificar(token) for _ in range(4)))
        assert [r.sid for r in resultados] == [SID] * 4
        assert servidor_jwks.pedidos == esperado
        reloj_falso.avanzar(JWKS_EN_MEMORIA_MAX_SEGUNDOS)


@pytest.mark.criterio("RF-ARQ-005.CA6")
async def test_rotacion_acepta_las_dos_claves(verificador, emisor_de_tokens, reloj_falso) -> None:
    viejo = emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None)  # kid prueba-1
    await verificador.verificar(viejo)
    assert emisor_de_tokens.rotar() == "prueba-2"  # prueba-1 sigue publicada
    reloj_falso.avanzar(JWKS_REFRESCO_MIN_SEGUNDOS)
    nuevo = emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None)  # kid prueba-2
    assert (await verificador.verificar(nuevo)).sid == SID
    assert (await verificador.verificar(viejo)).sid == SID


@pytest.mark.criterio("RF-ARQ-005.CA6")
async def test_clave_retirada_deja_de_valer_al_refrescar(verificador, emisor_de_tokens, reloj_falso) -> None:
    viejo = emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None)
    await verificador.verificar(viejo)
    emisor_de_tokens.rotar()
    emisor_de_tokens.retirar(KID_INICIAL)
    reloj_falso.avanzar(JWKS_EN_MEMORIA_MAX_SEGUNDOS)
    with pytest.raises(ErrorAbasto) as error:
        await verificador.verificar(viejo)
    assert error.value.codigo is CodigoError.SESION_INVALIDA


@pytest.mark.criterio("RF-ARQ-005.CA6")
async def test_kid_desconocido_refresca_a_lo_mas_cada_30_segundos(
    verificador, emisor_de_tokens, servidor_jwks, reloj_falso
) -> None:
    await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None))
    for _ in range(2):
        with pytest.raises(ErrorAbasto):
            await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, kid="inventado"))
    assert servidor_jwks.pedidos == 1  # el último pedido tiene 0 s: no se repite
    reloj_falso.avanzar(29)
    with pytest.raises(ErrorAbasto):
        await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, kid="inventado"))
    assert servidor_jwks.pedidos == 1
    reloj_falso.avanzar(1)
    with pytest.raises(ErrorAbasto):
        await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None, kid="inventado"))
    assert servidor_jwks.pedidos == 2


@pytest.mark.criterio("RF-ARQ-005.CA4")
async def test_jwks_inalcanzable_es_sesion_invalida(verificador, emisor_de_tokens, servidor_jwks) -> None:
    servidor_jwks.caido = True
    with pytest.raises(ErrorAbasto) as error:
        await verificador.verificar(emisor_de_tokens.emitir(sub=SUB, sid=SID, emp=None))
    assert (error.value.codigo, error.value.detalle) == (CodigoError.SESION_INVALIDA, {})


@pytest.mark.criterio("RF-API-002.CA1")
@pytest.mark.parametrize(
    "cabeceras",
    [{}, {"Authorization": "Basic dXNlcjpjbGF2ZQ=="}, {"Authorization": "Bearer "}, {"Cookie": "better-auth.session_token=abc"}],
)
def test_cabecera_sin_token_es_no_autenticado(cabeceras) -> None:
    with pytest.raises(ErrorAbasto) as error:
        token_de_la_solicitud(solicitud_con(cabeceras))
    assert (error.value.codigo, error.value.texto("")) == (CodigoError.NO_AUTENTICADO, "Entra a Abasto para seguir.")
