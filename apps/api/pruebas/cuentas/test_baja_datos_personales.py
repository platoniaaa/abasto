"""Lo que se borra de la persona al eliminar su cuenta o dejar una empresa, y la versión 2 de los términos. Datos sintéticos."""

from typing import Any
from uuid import UUID

import pytest


def _canales(cuentas: Any, empresa: UUID, persona: Any) -> None:
    cuentas.ejecutar(
        "INSERT INTO abasto.canal_persona (empresa_id, usuario_id, canal) "
        "VALUES (%(e)s, %(u)s, 'whatsapp'), (%(e)s, %(u)s, 'teams')",
        e=empresa,
        u=persona.usuario_id,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.suscripcion_push (empresa_id, usuario_id, endpoint, clave_p256dh, clave_auth) "
        "VALUES (%(e)s, %(u)s, 'https://push.invalid/' || %(u)s, %(p)s, %(a)s)",
        e=empresa,
        u=persona.usuario_id,
        p="B" + "x" * 86,
        a="a" * 22,
    )


def _cuantos(cuentas: Any, empresa: UUID, persona: Any) -> tuple[int, int]:
    def contar(tabla: str) -> int:
        return int(
            cuentas.valor(
                f"SELECT count(*) FROM abasto.{tabla} WHERE empresa_id = %(e)s AND usuario_id = %(u)s",  # noqa: S608
                e=empresa,
                u=persona.usuario_id,
            )
        )

    return contar("canal_persona"), contar("suscripcion_push")


def _conversacion(cuentas: Any, empresa: UUID, persona: Any) -> UUID:
    conversacion: UUID = cuentas.valor(
        "INSERT INTO abasto.conversacion (empresa_id, usuario_id, titulo, contexto_pagina, instrucciones_version, "
        "herramientas_version) VALUES (%(e)s, %(u)s, 'Título privado', '{\"ruta\": \"/inicio\"}', '1', '1') RETURNING id",
        e=empresa,
        u=persona.usuario_id,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.mensaje (empresa_id, conversacion_id, rol, contenido, datos) "
        "VALUES (%(e)s, %(c)s, 'usuario', 'Pregunta privada', NULL), (%(e)s, %(c)s, 'abastin', 'Respuesta', '{\"a\": 1}')",
        e=empresa,
        c=conversacion,
    )
    return conversacion


def _eliminar(cuentas: Any, persona: Any, empresa: UUID | None = None) -> Any:
    return cuentas.cliente.post("/api/v1/usuarios/yo/eliminar", headers=cuentas.cabeceras(persona, empresa))


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA1", "RF-ABA-101.CA6")
def test_la_baja_borra_canales_push_y_contenido_de_conversaciones_en_todas_sus_empresas(cuentas: Any) -> None:
    carla, ana = cuentas.persona("carla@abasto.test", "Carla Prueba"), cuentas.persona("ana@abasto.test", "Ana Prueba")
    dora = cuentas.persona("dora@abasto.test", "Dora Prueba")
    uno, dos = cuentas.empresa(carla, "Comercial Baja Uno SpA"), cuentas.empresa(dora, "Comercial Baja Dos SpA")
    cuentas.miembro(uno, ana, "comprador")
    cuentas.miembro(dos, ana, "comprador", estado="desactivada")  # también lo que dejó en una empresa donde ya no está
    for empresa in (uno, dos):
        _canales(cuentas, empresa, ana)
    _canales(cuentas, uno, carla)
    de_ana = [_conversacion(cuentas, e, ana) for e in (uno, dos)]
    de_carla = _conversacion(cuentas, uno, carla)
    auditoria_antes = cuentas.valor("SELECT count(*) FROM abasto.auditoria")

    assert _eliminar(cuentas, ana, uno).status_code == 202

    for empresa in (uno, dos):
        assert _cuantos(cuentas, empresa, ana) == (0, 0)
    assert _cuantos(cuentas, uno, carla) == (2, 1)
    for conversacion in de_ana:
        fila = cuentas.fila("SELECT titulo, contexto_pagina, tipo FROM abasto.conversacion WHERE id = %(c)s", c=conversacion)
        assert fila == (None, None, "asesor")
        mensajes = cuentas.filas(
            "SELECT contenido, datos, contenido_borrado_en IS NOT NULL FROM abasto.mensaje WHERE conversacion_id = %(c)s",
            c=conversacion,
        )
        assert mensajes == [(None, None, True)] * 2
    assert cuentas.valor("SELECT titulo FROM abasto.conversacion WHERE id = %(c)s", c=de_carla) == "Título privado"
    assert cuentas.valor("SELECT count(*) FROM abasto.auditoria") > auditoria_antes  # de solo inserción: solo crece


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA2")
def test_una_baja_rechazada_no_borra_nada(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    empresa = cuentas.empresa(ana, "Comercial Baja Tres SpA")
    _canales(cuentas, empresa, ana)
    conversacion = _conversacion(cuentas, empresa, ana)
    assert _eliminar(cuentas, ana, empresa).status_code == 409
    assert _cuantos(cuentas, empresa, ana) == (2, 1)
    assert cuentas.valor("SELECT titulo FROM abasto.conversacion WHERE id = %(c)s", c=conversacion) == "Título privado"


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA1", "RF-ABA-101.CA5")
def test_desactivar_una_membresia_borra_solo_los_canales_de_esa_empresa(cuentas: Any) -> None:
    carla, ana = cuentas.persona("carla@abasto.test", "Carla Prueba"), cuentas.persona("ana@abasto.test", "Ana Prueba")
    dora = cuentas.persona("dora@abasto.test", "Dora Prueba")
    uno, dos = cuentas.empresa(carla, "Comercial Baja Cuatro SpA"), cuentas.empresa(dora, "Comercial Baja Cinco SpA")
    membresia = cuentas.miembro(uno, ana, "comprador")
    cuentas.miembro(dos, ana, "comprador")
    for empresa in (uno, dos):
        _canales(cuentas, empresa, ana)
    _canales(cuentas, uno, carla)
    conversacion = _conversacion(cuentas, uno, ana)

    r = cuentas.cliente.post(
        f"/api/v1/membresias/{membresia}/desactivar", headers={**cuentas.cabeceras(carla, uno), "If-Match": '"1"'}
    )
    assert r.status_code == 200, r.text
    assert _cuantos(cuentas, uno, ana) == (0, 0)
    assert _cuantos(cuentas, dos, ana) == (2, 1)
    assert _cuantos(cuentas, uno, carla) == (2, 1)
    assert cuentas.valor("SELECT titulo FROM abasto.conversacion WHERE id = %(c)s", c=conversacion) == "Título privado"


@pytest.mark.bd
@pytest.mark.criterio("RF-SEG-023.CA4")
def test_cambiar_el_nombre_queda_auditado_sin_el_nombre(cuentas: Any) -> None:
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba")
    empresa = cuentas.empresa(ana, "Comercial Baja Seis SpA")
    r = cuentas.cliente.patch(
        "/api/v1/usuarios/yo", json={"nombre": "Ana María"}, headers={**cuentas.cabeceras(ana, empresa), "If-Match": '"1"'}
    )
    assert r.status_code == 200, r.text
    [fila] = [f for f in cuentas.auditoria(empresa) if f.accion == "usuario.nombre_cambiado"]
    assert (fila.entidad_id, fila.antes, fila.despues) == (
        ana.usuario_id,
        None,
        {"id": str(ana.usuario_id), "campos": ["nombre"]},
    )


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-007.CA3", "RF-PLAT-008.CA1")
def test_quien_acepto_la_version_1_debe_aceptar_la_2_y_puede_eliminar_su_cuenta_sin_aceptarla(cuentas: Any) -> None:
    cuentas.fijar_configuracion("terminos_version_vigente", "2")  # lo que hace `abasto-admin activar-terminos 2`
    ana = cuentas.persona("ana@abasto.test", "Ana Prueba", terminos_version="1")
    r = cuentas.cliente.get("/api/v1/usuarios/yo/correos_opcionales", headers=cuentas.cabeceras(ana))
    assert (r.status_code, r.json()["error"]["codigo"], r.json()["error"]["detalle"]) == (
        403,
        "TERMINOS_PENDIENTES",
        {"terminos_version_vigente": "2"},
    )
    beto = cuentas.persona("beto@abasto.test", "Beto Prueba", terminos_version="1")
    for version, estado in (("1", 422), ("2", 200)):
        r = cuentas.cliente.post(
            "/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": version}, headers=cuentas.cabeceras(beto)
        )
        assert r.status_code == estado, r.text
    assert cuentas.valor("SELECT terminos_version FROM abasto.usuario WHERE id = %(u)s", u=beto.usuario_id) == "2"
    # Sin empresa activa y con los términos pendientes, la baja funciona igual.
    assert _eliminar(cuentas, ana).status_code == 202


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-007.CA3", "RF-ARQ-012.CA3")
def test_antes_de_activar_la_2_siguen_entrando_quien_acepto_la_1_y_quien_acepto_la_2(cuentas: Any) -> None:
    for correo, version in (("ana@abasto.test", "1"), ("beto@abasto.test", "2")):
        persona = cuentas.persona(correo, "Persona Prueba", terminos_version=version)
        r = cuentas.cliente.get("/api/v1/usuarios/yo/correos_opcionales", headers=cuentas.cabeceras(persona))
        assert r.status_code == 200, r.text
    r = cuentas.cliente.post(
        "/api/v1/usuarios/yo/aceptar_terminos", json={"terminos_version": "1"}, headers=cuentas.cabeceras(persona)
    )
    assert r.status_code == 200
    assert cuentas.valor("SELECT terminos_version FROM abasto.usuario WHERE id = %(u)s", u=persona.usuario_id) == "2"


def _del_companero(cuentas: Any, empresa: UUID, persona: Any) -> None:
    """Un canal elegido y una pregunta respondida «Ahora no» con texto libre, de `persona` en `empresa`."""
    cuentas.ejecutar(
        "INSERT INTO abasto.canal_preferido (empresa_id, usuario_id, canal) VALUES (%(e)s, %(u)s, 'whatsapp')",
        e=empresa,
        u=persona.usuario_id,
    )
    proveedor = cuentas.valor(
        "INSERT INTO abasto.proveedor (empresa_id, codigo, nombre, plazo_declarado_dias_corridos) "
        "VALUES (%(e)s, left(%(u)s::text, 8), 'Proveedor Baja', 5) RETURNING id",
        e=empresa,
        u=persona.usuario_id,
    )
    orden = cuentas.valor(
        "INSERT INTO abasto.orden_compra (empresa_id, numero, proveedor_id, sucursal_destino_id, estado, origen, "
        "monto_total_clp) VALUES (%(e)s, "
        "(SELECT coalesce(max(numero), 0) + 1 FROM abasto.orden_compra WHERE empresa_id = %(e)s), %(p)s, "
        "(SELECT id FROM abasto.sucursal WHERE empresa_id = %(e)s LIMIT 1), 'borrador', 'abasto', 3000) RETURNING id",
        e=empresa,
        p=proveedor,
    )
    cuentas.ejecutar(
        "INSERT INTO abasto.pregunta_compra (empresa_id, orden_compra_id, usuario_id, dia, monto_clp, productos, canal, "
        "respuesta, motivo, motivo_texto, respondida_en) "
        "VALUES (%(e)s, %(o)s, %(u)s, current_date, 3000, 1, 'app', 'ahora_no', 'otro', 'Mi mamá está enferma', now())",
        e=empresa,
        o=orden,
        u=persona.usuario_id,
    )


def _restos_del_companero(cuentas: Any, empresa: UUID, persona: Any) -> tuple[int, int]:
    canales = cuentas.valor(
        "SELECT count(*) FROM abasto.canal_preferido WHERE empresa_id = %(e)s AND usuario_id = %(u)s",
        e=empresa,
        u=persona.usuario_id,
    )
    textos = cuentas.valor(
        "SELECT count(*) FROM abasto.pregunta_compra "
        "WHERE empresa_id = %(e)s AND usuario_id = %(u)s AND motivo_texto IS NOT NULL",
        e=empresa,
        u=persona.usuario_id,
    )
    return int(canales), int(textos)


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-008.CA1", "RF-ABA-151.CA1")
def test_la_baja_borra_el_canal_elegido_y_el_texto_libre_del_motivo(cuentas: Any) -> None:
    carla, ana = cuentas.persona("carla@abasto.test", "Carla Prueba"), cuentas.persona("ana@abasto.test", "Ana Prueba")
    uno = cuentas.empresa(carla, "Comercial Baja Siete SpA")
    cuentas.miembro(uno, ana, "comprador")
    _del_companero(cuentas, uno, ana)
    _del_companero(cuentas, uno, carla)
    assert _restos_del_companero(cuentas, uno, ana) == (1, 1)

    assert _eliminar(cuentas, ana, uno).status_code == 202

    assert _restos_del_companero(cuentas, uno, ana) == (0, 0)
    assert _restos_del_companero(cuentas, uno, carla) == (1, 1)
    # La pregunta y su respuesta quedan (el historial de compras no se pierde); solo se va el texto libre.
    assert cuentas.valor("SELECT count(*) FROM abasto.pregunta_compra WHERE usuario_id = %(u)s", u=ana.usuario_id) == 1


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-034.CA1", "RF-ABA-151.CA1")
def test_desactivar_una_membresia_borra_el_canal_elegido_y_el_texto_libre_de_esa_empresa(cuentas: Any) -> None:
    carla, ana = cuentas.persona("carla@abasto.test", "Carla Prueba"), cuentas.persona("ana@abasto.test", "Ana Prueba")
    dora = cuentas.persona("dora@abasto.test", "Dora Prueba")
    uno, dos = cuentas.empresa(carla, "Comercial Baja Ocho SpA"), cuentas.empresa(dora, "Comercial Baja Nueve SpA")
    membresia = cuentas.miembro(uno, ana, "comprador")
    cuentas.miembro(dos, ana, "comprador")
    _del_companero(cuentas, uno, ana)
    _del_companero(cuentas, dos, ana)

    r = cuentas.cliente.post(
        f"/api/v1/membresias/{membresia}/desactivar", headers={**cuentas.cabeceras(carla, uno), "If-Match": '"1"'}
    )
    assert r.status_code == 200, r.text
    assert _restos_del_companero(cuentas, uno, ana) == (0, 0)
    assert _restos_del_companero(cuentas, dos, ana) == (1, 1)
