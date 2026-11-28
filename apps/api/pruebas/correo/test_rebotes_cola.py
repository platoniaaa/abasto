"""La cola `correo.enviar` no le escribe a una dirección que rebotó (spec 2026-11-27-rebotes, §1).

Sin reintentos en bucle: el trabajo termina sin error, el envío queda `fallido` con `DESTINO_REBOTADO` y el proveedor no se
llama. Un rebote de otra empresa no se cruza. Datos sintéticos (`@abasto.test`).
"""

from typing import Any
from uuid import uuid4

import pytest
from utiles_correo import AdaptadorFalso, ejecutar_sql, fila, filas, sembrar_invitacion

from abasto_api.trabajos.correo import ArgumentosCorreo, enviar_correo
from abasto_api.trabajos.correo import ResultadoTrabajoCorreo as R


def _args(empresa: Any, tipo: Any, referencia: Any) -> ArgumentosCorreo:
    return ArgumentosCorreo(v=1, empresa_id=empresa.id, tipo=tipo, referencia_id=referencia, traza_id=str(uuid4()))


async def _ejecutar(esc: Any, argumentos: ArgumentosCorreo, adaptador: AdaptadorFalso) -> R:
    return await enviar_correo(
        esc.motores.trabajador, adaptador, esc.opciones, argumentos, trabajo_id=str(uuid4()), es_ultimo_intento=False
    )


def _rebotado(esc: Any, empresa: Any, destinatario: str, hace: str = "1 day") -> None:
    """Un correo de la empresa a `destinatario` que el proveedor informó como rebotado hace `hace` (`en_cola → enviado →
    rebotado`, como lo deja el webhook)."""
    [envio] = fila(
        esc.admin,
        "INSERT INTO abasto.envio_correo (empresa_id, plantilla, destinatario, estado) VALUES (%s, 'aviso', %s, 'en_cola') "
        "RETURNING id",
        empresa.id,
        destinatario,
    )
    ejecutar_sql(esc.admin, "UPDATE abasto.envio_correo SET estado = 'enviado' WHERE id = %s", envio)
    ejecutar_sql(
        esc.admin,
        "UPDATE abasto.envio_correo SET estado = 'rebotado', rebote_tipo = 'rebote', rebotado_en = now() - %s::interval "
        "WHERE id = %s",
        hace,
        envio,
    )


@pytest.mark.bd
async def test_invitacion_a_una_direccion_rebotada_no_sale_ni_se_reintenta(escenario: Any) -> None:
    a, falso = escenario.a, AdaptadorFalso()
    _rebotado(escenario, a, a.correo_invitado)
    for _ in range(2):  # pedirlo otra vez tampoco la manda
        assert await _ejecutar(escenario, _args(a, "invitacion", a.invitacion), falso) == R.OMITIDO_DESTINO_REBOTADO
    assert falso.mensajes == []
    assert (
        filas(escenario.admin, "SELECT estado, ultimo_error FROM abasto.envio_correo WHERE entidad_id = %s", a.invitacion)
        == [("fallido", "DESTINO_REBOTADO")] * 2
    )
    assert fila(escenario.admin, "SELECT correo_enviado_en, correo_error FROM abasto.invitacion WHERE id = %s", a.invitacion) == (
        None,
        "DESTINO_REBOTADO",
    )


@pytest.mark.bd
async def test_aviso_a_una_direccion_rebotada_queda_en_la_bandeja(escenario: Any) -> None:
    a, falso = escenario.a, AdaptadorFalso()
    _rebotado(escenario, a, a.correo_comprador)
    assert await _ejecutar(escenario, _args(a, "notificacion", a.notificacion), falso) == R.OMITIDO_DESTINO_REBOTADO
    assert falso.mensajes == []
    assert fila(escenario.admin, "SELECT enviada_por_correo_en FROM abasto.notificacion WHERE id = %s", a.notificacion) == (None,)
    assert fila(
        escenario.admin, "SELECT estado, ultimo_error FROM abasto.envio_correo WHERE entidad_id = %s", a.notificacion
    ) == ("fallido", "DESTINO_REBOTADO")


@pytest.mark.bd
async def test_el_rebote_de_otra_empresa_no_frena_el_correo(escenario: Any) -> None:
    a, b, falso = escenario.a, escenario.b, AdaptadorFalso()
    _rebotado(escenario, b, a.correo_comprador)  # la misma persona es compradora de las dos empresas
    viejo = "viejo.rebote@abasto.test"
    _rebotado(escenario, a, viejo, "31 days")
    invitacion = sembrar_invitacion(escenario.admin, a, viejo)  # rebotó hace más de 30 días: se vuelve a intentar
    assert await _ejecutar(escenario, _args(a, "notificacion", a.notificacion), falso) == R.ENVIADO
    assert await _ejecutar(escenario, _args(a, "invitacion", invitacion), falso) == R.ENVIADO
    assert [m.destinatario for m in falso.mensajes] == [a.correo_comprador, viejo]
