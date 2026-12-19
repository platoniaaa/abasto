"""El catálogo de acciones auditadas es el de la especificación (07 RF-BD-021.CA2; 06 RF-SEG-023.CA6; 01 RF-PLAT-100.CA1)."""

import re

import pytest
from utiles_especificacion import (
    ACCIONES_EXCLUIDAS_C3,
    acciones_de_la_especificacion,
    acciones_de_seguridad_de_06,
)

from abasto_api.auditoria.acciones import ACCIONES_DE_SEGURIDAD, TEXTOS, Accion, texto_de
from infra.rutas import RUTA_01, RUTA_06, RUTA_07

# 04 §7.1 nombra en palabras lo que se audita de órdenes de compra y recepciones; los nombres siguen la forma de 07 RF-BD-021.CA2.
# TODO(definitiva): que 04 §7.1 los escriba con su código y salgan de la especificación como los demás.
ACCIONES_DE_04 = frozenset(
    {
        "orden_compra.creada",
        "orden_compra.linea_cambiada",
        "orden_compra.linea_quitada",
        "orden_compra.aprobacion_pedida",
        "orden_compra.retirada",
        "orden_compra.aprobada",
        "orden_compra.rechazada",
        "orden_compra.enviada",
        "orden_compra.cerrada_con_faltante",
        # Comprador digital (05 RF-ABA-140 a RF-ABA-145, decisión del fundador del 13-11-2026).
        "orden_compra.anulada",
        "orden_compra.seguimiento_enviado",
        "proveedor.correo_cambiado",
        "abastin.revision_hecha",
        "recepcion.registrada",
        # Pregunta diaria de recepción (04 RF-COM-035, decisión del fundador del 05-12-2026).
        "orden_compra.recepcion_respondida",
        # Aprobación por canal y precios visibles (05 §3.15.2 y 01 §6.4, decisiones del fundador del 18-11-2026).
        "abastin.aprobacion_configurada",
        "abastin.aprobacion_por_canal",
        # Abasto como compañero (05 RF-ABA-150 a 153, decisión del fundador del 05-12-2026).
        "empresa.encargado_compras_cambiado",
        "abastin.canal_preferido_cambiado",
        "orden_compra.pospuesta",
        "abastin.pregunta_respondida",
        "empresa.condiciones_cambiadas",
        "precios_planes.cambiados",
        # Canal de pedido y confirmación del proveedor (04 RF-COM-011, 05 RF-ABA-147, decisión del fundador del 18-11-2026).
        "proveedor.canal_cambiado",
        "orden_compra.confirmada_por_proveedor",
        "orden_compra.despachada_por_proveedor",
        "orden_compra.cargada_en_portal",
        # Traslados con aprobación, despacho y recepción (00 §6.2, decisión del fundador del 18-11-2026).
        "traslado.creado",
        "traslado.linea_cambiada",
        "traslado.aprobado",
        "traslado.preparado",
        "traslado.enviado",
        "traslado.recibido",
        "traslado.anulado",
        # Tope mensual de IA por plan desde /plataforma (00 §7.2, decisión del fundador del 18-11-2026).
        "plan.tope_ia_cambiado",
        # Entradas del motor (03 RF-MOT-076.CA4, RF-MOT-140.CA2; 02 RF-DAT-012), trabajo nocturno del 20-11-2026.
        "politica_asignada.creada",
        "politica_asignada.cambiada",
        "politica_asignada.borrada",
        "producto_equivalencia.creada",
        "producto_equivalencia.borrada",
        "configuracion_motor.version_creada",
        # Canal de cada persona para los avisos de Abasto (B10, revisión `c4e6a8b0d2f3`).
        "canal_persona.verificado",
        "canal_persona.quitado",
        # WhatsApp con un toque (B10, revisión `d2e4f6a8b0c3`).
        "canal_persona.invitacion_whatsapp",
        # Confirmar en la app el número que mandó el código (revisión `f6a8c0e2b4d5`).
        "canal_persona.pendiente",
        "canal_persona.rechazado",
        "plantilla_whatsapp.marcada",
        # Entrar con Google y Microsoft (decisión del fundador del 20-11-2026): disparador sobre better_auth.account.
        "usuario.proveedor_vinculado",
        # Agenda propia de la reunión de puesta en marcha (01 RF-PLAT-074, decisión del fundador del 20-11-2026).
        "reunion.agendada",
        "reunion.reprogramada",
        "reunion.cancelada",
        "agenda.configuracion_cambiada",
        # Ficha del proveedor y frecuencia óptima (confianza T3, decisión del fundador del 25-11-2026).
        "proveedor.cambiado",
        "proveedor.frecuencia_aceptada",
        "producto_proveedor.asociado",
        "producto_proveedor.cambiado",
        "producto_proveedor.quitado",
        # Marca de temporada del producto (bandera ESTACIONAL_CANDIDATO del motor, 27-11-2026).
        "producto.temporada_cambiada",
        # Crear y editar productos y proveedores desde la app (especificación del 27-11-2026).
        "producto.creado",
        "producto.cambiado",
        "proveedor.creado",
        # Cargas que resisten un reinicio (docs/superpowers/specs/2026-11-27-robustez.md §1.4).
        "carga.interrumpida",
        # Cobro mensual, cancelación y correos rebotados (docs/superpowers/specs/2026-11-27-cobro.md).
        "cobro.configuracion_cambiada",
        "cobro.creado",
        "cobro.pagado",
        "cobro.anulado",
        "plan.cancelado",
        "plan.cancelacion_deshecha",
        "envio_correo.rebotado",
        # Rebotes en la cola y en el correo de la OC (docs/superpowers/specs/2026-11-27-rebotes.md).
        "orden_compra.correo_rebotado",
        "orden_compra.correo_frenado",
        "empresa.correo_oc_pausado",
        # Temporadas y fechas especiales (decisión del fundador del 26-11-2026, spec 2026-11-27-temporadas).
        "empresa.fechas_especiales_cambiadas",
        # Quitar el ejemplo de la empresa (paquete «Ejemplo y datos», rama cliente/alta-ejemplo).
        "empresa.ejemplo_quitado",
        # Flexibilidad de compras (decisión del fundador del bloque 4, revisión `a7c9e1f3b5d8`).
        "no_reponer.marcado",
        "no_reponer.deshecho",
        "sugerencia.ajustada",
        "compra_calzada.creada",
        "compra_calzada.cambiada",
        "solicitud_sucursal.creada",
        "solicitud_sucursal.resuelta",
    }
)


@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-BD-021.CA2", "RF-SEG-023.CA6", "RF-PLAT-100.CA1")
def test_catalogo_igual_a_la_especificacion() -> None:
    valores = {a.value for a in Accion}
    assert valores == (acciones_de_la_especificacion(RUTA_01, RUTA_06, RUTA_07) - ACCIONES_EXCLUIDAS_C3) | ACCIONES_DE_04
    assert {"empresa.creada", "usuario.sesiones_revocadas", "mantencion.migracion_datos", "super_admin.inicio_sesion"} <= valores
    assert "sesiones.revocadas" not in valores and not valores & ACCIONES_EXCLUIDAS_C3


@pytest.mark.criterio("RF-BD-021.CA2")
def test_formato_y_nombre_de_cada_accion() -> None:
    for accion in Accion:
        assert re.fullmatch(r"[a-z][a-z0-9_]*\.[a-z0-9_]+", accion.value), accion.value
        assert accion.name == accion.value.upper().replace(".", "_")


@pytest.mark.cabeza_propia
@pytest.mark.criterio("RF-SEG-023.CA6")
def test_acciones_de_seguridad_son_las_de_06() -> None:
    assert {a.value for a in ACCIONES_DE_SEGURIDAD} == acciones_de_seguridad_de_06(RUTA_06) - ACCIONES_EXCLUIDAS_C3
    assert len(ACCIONES_DE_SEGURIDAD) == 18


def test_texto_de_cada_accion() -> None:
    assert set(TEXTOS) == set(Accion)
    assert texto_de("empresa.creada") == "Creó la empresa"
    assert texto_de("accion.desconocida") == "accion.desconocida"
