"""Correos rebotados (06 RF-ARQ-010.CA5; docs/superpowers/specs/2026-11-27-cobro.md, §4).

El webhook firmado marca el envío una sola vez, lo audita, avisa en la app a los Administradores de esa empresa (y a nadie más) y
la dirección deja de recibir correos del ciclo: nunca se reintenta en bucle. Datos sintéticos (`@abasto.test`).
"""

import base64
import json
import time
from typing import Any
from uuid import UUID, uuid4

import pytest

from abasto_api.plataforma import rebotes

SECRETO = "whsec_" + base64.b64encode(b"secreto-de-prueba-del-webhook-32").decode("ascii")
RUTA = "/api/v1/correo/webhook"


def _evento(mensaje_id: str, tipo: str = "email.bounced") -> bytes:
    return json.dumps({"type": tipo, "created_at": "2026-11-27T12:00:00Z", "data": {"email_id": mensaje_id}}).encode()


def _cabeceras(cuerpo: bytes, *, secreto: str = SECRETO, instante: int | None = None) -> dict[str, str]:
    marca = str(instante if instante is not None else int(time.time()))
    evento_id = f"msg_{uuid4().hex}"
    return {
        "svix-id": evento_id,
        "svix-timestamp": marca,
        "svix-signature": rebotes.firma(secreto, evento_id, marca, cuerpo),
        "content-type": "application/json",
    }


def _enviado(cuentas: Any, empresa: UUID | None, destinatario: str, mensaje_id: str) -> UUID:
    envio = cuentas.valor(
        "INSERT INTO abasto.envio_correo (empresa_id, plantilla, destinatario, estado) "
        "VALUES (%(e)s, 'aviso', %(d)s, 'en_cola') RETURNING id",
        e=empresa,
        d=destinatario,
    )
    cuentas.ejecutar(
        "UPDATE abasto.envio_correo SET estado = 'enviado', proveedor_mensaje_id = %(m)s WHERE id = %(i)s", m=mensaje_id, i=envio
    )
    return UUID(str(envio))


def test_firma_svix() -> None:
    cuerpo = _evento("re_1")
    cab = _cabeceras(cuerpo)
    assert rebotes.firma_valida(SECRETO, cab["svix-id"], cab["svix-timestamp"], cab["svix-signature"], cuerpo)
    assert not rebotes.firma_valida(SECRETO, cab["svix-id"], cab["svix-timestamp"], cab["svix-signature"], cuerpo + b" ")
    viejo = _cabeceras(cuerpo, instante=int(time.time()) - 600)
    assert not rebotes.firma_valida(SECRETO, viejo["svix-id"], viejo["svix-timestamp"], viejo["svix-signature"], cuerpo)
    assert not rebotes.firma_valida(SECRETO, cab["svix-id"], cab["svix-timestamp"], None, cuerpo)
    assert rebotes.tipo_y_mensaje({"type": "email.delivered", "data": {"email_id": "x"}}) is None
    assert rebotes.tipo_y_mensaje({"type": "email.complained", "data": {"email_id": "re_9"}}) == ("queja", "re_9")


@pytest.mark.bd
def test_sin_secreto_el_webhook_no_existe(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ABASTO_CORREO_WEBHOOK_SECRETO", raising=False)
    cuerpo = _evento("re_1")
    assert cuentas.cliente.post(RUTA, content=cuerpo, headers=_cabeceras(cuerpo)).status_code == 404


@pytest.mark.bd
def test_el_rebote_se_registra_una_vez_y_avisa_solo_a_su_empresa(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ABASTO_CORREO_WEBHOOK_SECRETO", SECRETO)
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    a = cuentas.empresa(ana, "Ferretería Uno")
    beto = cuentas.persona("beto@abasto.test", "Beto")
    b = cuentas.empresa(beto, "Ferretería Dos")
    envio = _enviado(cuentas, a, "malo@abasto.test", "re_abc")
    cuerpo = _evento("re_abc")
    # Firma mala: 401 y nada cambia.
    r = cuentas.cliente.post(
        RUTA, content=cuerpo, headers=_cabeceras(cuerpo, secreto="whsec_" + base64.b64encode(b"x" * 32).decode())
    )
    assert r.status_code == 401
    assert cuentas.valor("SELECT estado FROM abasto.envio_correo WHERE id = %(i)s", i=envio) == "enviado"
    r = cuentas.cliente.post(RUTA, content=cuerpo, headers=_cabeceras(cuerpo))
    assert r.status_code == 200, r.text
    assert r.json() == {"marcados": 1}
    assert cuentas.fila(
        "SELECT estado, rebote_tipo, rebotado_en IS NOT NULL FROM abasto.envio_correo WHERE id = %(i)s", i=envio
    ) == (
        "rebotado",
        "rebote",
        True,
    )
    # El mismo evento otra vez no cambia nada; uno de otro tipo tampoco.
    assert cuentas.cliente.post(RUTA, content=cuerpo, headers=_cabeceras(cuerpo)).json() == {"marcados": 0}
    otro = _evento("re_abc", "email.delivered")
    assert cuentas.cliente.post(RUTA, content=otro, headers=_cabeceras(otro)).json() == {"marcados": 0}
    auditado = cuentas.valor(
        "SELECT count(*) FROM abasto.auditoria WHERE accion = 'envio_correo.rebotado' AND empresa_id = %(e)s "
        "AND entidad_id = %(i)s",
        e=a,
        i=envio,
    )
    assert auditado == 1
    # Aviso en la app: solo para los Administradores de A.
    avisos_a = cuentas.cliente.get("/api/v1/plan/avisos", headers=cuentas.cabeceras(ana, a, con_clave=False)).json()
    assert [c["destinatario"] for c in avisos_a["correos_rebotados"]] == ["malo@abasto.test"]
    avisos_b = cuentas.cliente.get("/api/v1/plan/avisos", headers=cuentas.cabeceras(beto, b, con_clave=False)).json()
    assert avisos_b["correos_rebotados"] == []


@pytest.mark.bd
def test_a_una_direccion_que_reboto_no_se_le_vuelve_a_escribir(cuentas: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from cuentas.test_cobro_mensual import _diario, _encender, _premium

    monkeypatch.setenv("ABASTO_CORREO_WEBHOOK_SECRETO", SECRETO)
    ana, a = _premium(cuentas)
    _enviado(cuentas, a, "ana@abasto.test", "re_ana")
    cuerpo = _evento("re_ana")
    assert cuentas.cliente.post(RUTA, content=cuerpo, headers=_cabeceras(cuerpo)).json() == {"marcados": 1}
    _encender(cuentas)
    _diario(cuentas)
    _diario(cuentas)
    assert not [c for c in cuentas.correos() if c["tipo"] == "cobro_emitido"]
    assert cuentas.filas(
        "SELECT estado, ultimo_error FROM abasto.envio_correo WHERE plantilla = 'cobro_emitido' AND empresa_id = %(e)s", e=a
    ) == [("fallido", "DESTINO_REBOTADO")]
