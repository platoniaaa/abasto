"""C6 por HTTP: el 409 del límite con su detalle y el cambio de límites que rige en la petición siguiente (01 RF-PLAT-063,
RNF-PLAT-001)."""

from datetime import timedelta
from uuid import uuid4

import pytest
from utiles_planes import ClienteC6, EntornoC6, agregar_membresia, ahora, cabeceras_de, crear_empresa_c6, nueva_version_de_plan


@pytest.mark.bd
@pytest.mark.criterio("RF-PLAT-063.CA1")
def test_limite_excedido_responde_409_con_detalle(cliente_c6: ClienteC6, entorno_c6: EntornoC6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    agregar_membresia(entorno_c6.base, empresa)  # uso 2 = límite 2
    cabeceras = cabeceras_de(cliente_c6.emisor, empresa.administradores[0], empresa.id)
    r = cliente_c6.post(
        "/api/v1/pruebas_c6/invitaciones",
        json={"correo": "tercero@abasto.test"},
        headers={**cabeceras, "Idempotency-Key": str(uuid4())},
    )
    assert r.status_code == 409
    assert r.json()["error"] | {"traza_id": None} == {
        "codigo": "LIMITE_PLAN_EXCEDIDO",
        "mensaje": "Tu plan permite hasta 2 usuarios y ya tienes 2, contando las invitaciones pendientes.",
        "detalle": {"clave": "limite_usuarios", "limite": 2, "uso": 2},
        "campos": [],
        "traza_id": None,
    }


@pytest.mark.bd
@pytest.mark.criterio("RNF-PLAT-001.CA1", "RF-PLAT-061.CA8")
def test_subir_el_limite_de_gratis_rige_en_la_peticion_siguiente(cliente_c6: ClienteC6, entorno_c6: EntornoC6) -> None:
    empresa = crear_empresa_c6(entorno_c6.base)
    agregar_membresia(entorno_c6.base, empresa)  # Gratis sin límite propio, uso 2
    cab = cabeceras_de(cliente_c6.emisor, empresa.administradores[0], empresa.id)
    cuerpo = {"correo": "tercero@abasto.test"}
    assert (
        cliente_c6.post(
            "/api/v1/pruebas_c6/invitaciones", json=cuerpo, headers={**cab, "Idempotency-Key": str(uuid4())}
        ).status_code
        == 409
    )
    # lo que hace el panel (B2)
    nueva_version_de_plan(entorno_c6.base, "gratis", vigente_desde=ahora() - timedelta(seconds=1), limite_usuarios=3)
    assert cliente_c6.get("/api/v1/pruebas_c6/estado", headers=cab).json()["limites"]["limite_usuarios"] == 3
    assert (
        cliente_c6.post(
            "/api/v1/pruebas_c6/invitaciones", json=cuerpo, headers={**cab, "Idempotency-Key": str(uuid4())}
        ).status_code
        == 201
    )
