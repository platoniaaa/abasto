"""IP real del cliente detrás del proxy (B10): cabecera de confianza configurable y clave de la web."""

import pytest

from abasto_api.ip_cliente import OpcionesIp, ip_de_cabeceras


@pytest.mark.criterio("RF-SEG-017.CA1")
def test_sin_configuracion_vale_el_socket_aunque_traiga_cabeceras() -> None:
    cabeceras = {"x-forwarded-for": "203.0.113.9", "x-abasto-ip-cliente": "198.51.100.1"}
    assert ip_de_cabeceras(cabeceras, "10.0.0.5", OpcionesIp()) == "10.0.0.5"


@pytest.mark.criterio("RF-SEG-017.CA1")
def test_x_forwarded_for_toma_la_entrada_del_proxy_de_confianza() -> None:
    opciones = OpcionesIp("x-forwarded-for", 1)
    # El primer valor lo escribe quien llama (falsificable); Render agrega la IP real al final.
    assert ip_de_cabeceras({"x-forwarded-for": "1.1.1.1, 203.0.113.9"}, "10.0.0.5", opciones) == "203.0.113.9"
    dos = OpcionesIp("x-forwarded-for", 2)
    assert ip_de_cabeceras({"x-forwarded-for": "1.1.1.1, 203.0.113.9, 10.0.0.2"}, "10.0.0.5", dos) == "203.0.113.9"
    assert ip_de_cabeceras({"x-forwarded-for": "no-es-ip"}, "10.0.0.5", opciones) == "10.0.0.5"
    assert ip_de_cabeceras({}, "10.0.0.5", opciones) == "10.0.0.5"


@pytest.mark.criterio("RF-SEG-017.CA1")
def test_la_ip_de_la_web_solo_vale_con_su_clave() -> None:
    opciones = OpcionesIp("x-forwarded-for", 1, "clave-simulada-web")
    base = {"x-forwarded-for": "203.0.113.9", "x-abasto-ip-cliente": "198.51.100.7"}
    assert ip_de_cabeceras(base, "10.0.0.5", opciones) == "203.0.113.9"
    assert ip_de_cabeceras(base | {"x-abasto-clave-web": "otra"}, "10.0.0.5", opciones) == "203.0.113.9"
    assert ip_de_cabeceras(base | {"x-abasto-clave-web": "clave-simulada-web"}, "10.0.0.5", opciones) == "198.51.100.7"


@pytest.mark.criterio("RF-SEG-017.CA1")
def test_opciones_del_entorno() -> None:
    assert OpcionesIp.del_entorno({}) == OpcionesIp()
    assert OpcionesIp.del_entorno({"ABASTO_IP_CABECERA": "X-Forwarded-For", "ABASTO_IP_SALTOS": "2"}) == OpcionesIp(
        "x-forwarded-for", 2
    )
    with pytest.raises(ValueError, match="ABASTO_IP_SALTOS"):
        OpcionesIp.del_entorno({"ABASTO_IP_SALTOS": "0"})
