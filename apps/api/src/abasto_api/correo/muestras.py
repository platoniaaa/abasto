"""Muestras HTML de cada correo, con datos sintéticos, para que el fundador los vea (proto/correos).

`python -m abasto_api.correo.muestras` escribe `docs/operacion/muestras-correos/<plantilla>.html` y un `index.html` con la lista,
el asunto y la vista previa. Ningún dato es real: empresas, personas, montos y cuentas son de ejemplo.
"""

import html
import sys
from collections.abc import Mapping
from pathlib import Path

from abasto_api.correo.plantillas import CATEGORIA_OPCIONAL, PLANTILLAS, renderizar
from abasto_api.piloto import detalle_de_solicitud, titulo_de_solicitud
from abasto_api.ubicaciones import RAIZ_REPO

RUTA_MUESTRAS = RAIZ_REPO / "docs" / "operacion" / "muestras-correos"

_WEB = "http://localhost:3040"
_BAJA = f"{_WEB}/correo/baja?token=EJEMPLO"
_EMPRESA = "Ferretería Los Aromos SpA"

DATOS_DE_MUESTRA: Mapping[str, Mapping[str, str]] = {
    "invitacion": {
        "invitador": "Carolina Muñoz",
        "empresa": _EMPRESA,
        "rol": "Comprador",
        "enlace": f"{_WEB}/invitacion/EJEMPLO",
        "vence": "27-11-2026 10:00",
    },
    "aviso": {
        "texto": "La carga de ventas de octubre quedó en cuarentena: revisa las filas marcadas.",
        "empresa": _EMPRESA,
        "enlace": f"{_WEB}/avisos",
        "enlace_preferencias": f"{_WEB}/perfil/avisos",
    },
    "aviso_obligatorio": {
        "texto": "Cambió el plan de tu empresa a Crecimiento.",
        "empresa": _EMPRESA,
        "enlace": f"{_WEB}/avisos",
    },
    "verificacion": {"nombre": "Ana", "enlace": f"{_WEB}/verificar-correo?token=EJEMPLO", "vigencia": "24 horas"},
    "recuperacion": {"nombre": "Ana", "enlace": f"{_WEB}/recuperar-contrasena?token=EJEMPLO", "vigencia": "1 hora"},
    "crea_tu_contrasena": {"nombre": "Ana", "enlace": f"{_WEB}/recuperar-contrasena?token=EJEMPLO", "vigencia": "1 hora"},
    "ya_tienes_cuenta": {"enlace_entrar": f"{_WEB}/entrar", "enlace_recuperar": f"{_WEB}/recuperar-contrasena"},
    "contrasena_cambiada": {"nombre": "Ana", "enlace_recuperar": f"{_WEB}/recuperar-contrasena"},
    "cuenta_eliminada": {"nombre": "Ana"},
    "borrado_programado": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "fecha": "08-12-2026 10:00",
        "dias_respaldo": "30",
        "enlace": f"{_WEB}/empresa-por-eliminar",
    },
    "borrado_recordatorio": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "fecha": "08-12-2026 10:00",
        "dias_respaldo": "30",
        "enlace": f"{_WEB}/empresa-por-eliminar",
    },
    "borrado_cancelado": {"nombre": "Ana", "empresa": _EMPRESA, "enlace": f"{_WEB}/inicio"},
    "empresa_eliminada": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "fecha": "08-12-2026 10:00",
        "cuenta": "Tu cuenta de Abasto también se eliminará, porque solo pertenece a esta empresa.",
        "dias_respaldo": "30",
    },
    "bloqueo_por_intentos": {"minutos": "15", "enlace_recuperar": f"{_WEB}/recuperar-contrasena"},
    "oc_proveedor": {
        "proveedor": "Distribuidora Andes Ltda.",
        "numero": "1042",
        "empresa": _EMPRESA,
        "sucursal": "Sucursal Ñuñoa",
        "total": "$1.250.000",
        "firmante": "Carolina Muñoz",
        "correo_firmante": "compras@aromos.example",
    },
    "oc_proveedor_con_enlace": {
        "proveedor": "Distribuidora Andes Ltda.",
        "numero": "1043",
        "empresa": _EMPRESA,
        "sucursal": "Sucursal Ñuñoa",
        "total": "$830.400",
        "firmante": "Carolina Muñoz",
        "correo_firmante": "compras@aromos.example",
        "enlace": f"{_WEB}/proveedor/EJEMPLO",
    },
    "oc_seguimiento": {
        "proveedor": "Distribuidora Andes Ltda.",
        "numero": "1042",
        "empresa": _EMPRESA,
        "fecha_envio": "10-11-2026",
        "fecha_esperada": "17-11-2026",
        "pendiente": "3 de 12 productos",
        "nota": "Gracias por tu ayuda.",
        "firmante": "Carolina Muñoz",
        "correo_firmante": "compras@aromos.example",
    },
    "oc_anulada": {
        "proveedor": "Distribuidora Andes Ltda.",
        "numero": "1042",
        "empresa": _EMPRESA,
        "sucursal": "Casa matriz",
        "firmante": "Carolina Muñoz",
        "correo_firmante": "compras@aromos.example",
    },
    "contratacion": {
        "titulo": titulo_de_solicitud("Crecimiento"),
        "empresa": _EMPRESA,
        "detalle": detalle_de_solicitud("Anual, 20 UF/año + IVA."),
    },
    "reunion_puesta_en_marcha": {
        "titulo": "Tu reunión de puesta en marcha quedó agendada",
        "empresa": _EMPRESA,
        "cuando": "25-11-2026 a las 10:00 (hora de Chile)",
        "persona": "Ana Pérez",
        "detalle": "Videollamada: https://meet.example/abasto-ejemplo",
    },
    "bienvenida_gratis": {"nombre": "Ana", "empresa": _EMPRESA, "enlace": f"{_WEB}/inicio"},
    "bienvenida_prueba": {"nombre": "Ana", "empresa": _EMPRESA, "vence": "20-12-2026", "enlace": f"{_WEB}/inicio"},
    "prueba_por_vencer": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "dias": "7 días",
        "vence": "20-12-2026",
        "enlace_planes": f"{_WEB}/planes",
    },
    "prueba_vencida": {"nombre": "Ana", "empresa": _EMPRESA, "enlace_planes": f"{_WEB}/planes"},
    "datos_transferencia": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "plan": "Crecimiento",
        "monto": "$80.000 + IVA al mes",
        "datos_cuenta": "Banco: Banco de Ejemplo · Titular: Abasto SpA (ejemplo) · RUT: 11.111.111-1 · "
        "Cuenta corriente: 000-00000-00",
        "correo_comprobante": "pagos@abasto.example",
        "referencia": "AB-2026-0042",
        "vence": "27-11-2026",
    },
    "transferencia_corregida": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "plan": "Crecimiento",
        "monto": "$75.000 + IVA al mes",
        "referencia": "AB-2026-0042",
        "vence": "27-11-2026",
        "enlace": f"{_WEB}/plan",
    },
    "recordatorio_pago": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "plan": "Crecimiento",
        "monto": "$80.000 + IVA al mes",
        "referencia": "AB-2026-0042",
        "vence": "27-11-2026",
        "correo_comprobante": "pagos@abasto.example",
        "enlace": f"{_WEB}/administracion/plan",
    },
    "cobro_emitido": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "plan": "Premium",
        "mes": "diciembre de 2026",
        "monto": "$45.000 + IVA",
        "referencia": "AB-1A2B3C4D",
        "vence": "11-12-2026",
        "correo_comprobante": "pagos@abasto.example",
        "enlace": f"{_WEB}/plan",
    },
    "cobro_atrasado": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "mes": "diciembre de 2026",
        "monto": "$45.000 + IVA",
        "referencia": "AB-1A2B3C4D",
        "vence": "11-12-2026",
        "dias_atraso": "3 días",
        "correo_comprobante": "pagos@abasto.example",
        "enlace": f"{_WEB}/plan",
    },
    "pago_recibido": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "plan": "Crecimiento",
        "monto": "$80.000 + IVA al mes",
        "fecha_pago": "21-11-2026",
        "vigencia": "Tu plan está vigente hasta el 21-12-2026.",
    },
    "renovacion_proxima": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "plan": "Crecimiento",
        "fecha_renovacion": "20-12-2026",
        "monto": "$1.142.400 IVA incluido",
        "enlace": f"{_WEB}/administracion/plan",
        "enlace_baja": _BAJA,
    },
    "resumen_matutino": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "fecha": "20-11-2026",
        "por_aprobar": "2",
        "quiebres": "5",
        "entregas_hoy": "1",
        "enlace": f"{_WEB}/inicio",
        "enlace_baja": _BAJA,
    },
    "datos_sin_actualizar": {
        "nombre": "Ana",
        "empresa": _EMPRESA,
        "dias": "4 días",
        "ultima_actualizacion": "16-11-2026",
        "enlace": f"{_WEB}/datos",
        "enlace_baja": _BAJA,
    },
    "canal_vinculado": {
        "nombre": "Ana",
        "canal": "WhatsApp",
        "destino": "+56 9 **** 1234",
        "fecha": "20-11-2026 09:14",
        "enlace_seguridad": f"{_WEB}/perfil/seguridad",
    },
    "canal_rechazado": {
        "nombre": "Ana",
        "destino": "+56 9 **** 1234",
        "fecha": "21-11-2026 09:14",
        "enlace_seguridad": f"{_WEB}/abastin",
    },
    "nuevo_dispositivo": {
        "nombre": "Ana",
        "navegador": "Edge en Windows",
        "lugar": "Santiago, Chile",
        "fecha": "20-11-2026 09:14",
        "enlace_seguridad": f"{_WEB}/perfil/seguridad",
    },
    "resumen_fundador": {
        "fecha": "20-11-2026",
        "contrataciones": "1",
        "empresas_en_limite": "3",
        "pagos_pendientes": "2",
        "alertas_abiertas": "0",
        "reuniones": "2 (10:00 Ferretería Los Aromos SpA; 15:30 Bodega Central Ltda.)",
        "enlace": f"{_WEB}/plataforma",
    },
}


def escribir_muestras(destino: Path = RUTA_MUESTRAS) -> list[Path]:
    """Escribe una muestra por plantilla y el índice. Devuelve las rutas escritas."""
    destino.mkdir(parents=True, exist_ok=True)
    escritas: list[Path] = []
    filas: list[str] = []
    for codigo in sorted(PLANTILLAS):
        asunto, texto, cuerpo = renderizar(codigo, DATOS_DE_MUESTRA[codigo])
        ruta = destino / f"{codigo}.html"
        ruta.write_text(cuerpo, encoding="utf-8", newline="\n")
        (destino / f"{codigo}.txt").write_text(f"Asunto: {asunto}\n\n{texto}", encoding="utf-8", newline="\n")
        escritas.append(ruta)
        tipo = "opcional" if codigo in CATEGORIA_OPCIONAL else "siempre llega"
        filas.append(
            f'<tr><td><a href="{codigo}.html">{codigo}</a></td><td>{html.escape(asunto)}</td><td>{tipo}</td>'
            f'<td><a href="{codigo}.txt">texto</a></td></tr>'
        )
    indice = destino / "index.html"
    indice.write_text(
        '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Muestras de correos de Abasto</title>'
        '<meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        '<body style="font-family:Arial,sans-serif;color:#12262E;background:#F7F3EA;padding:16px">'
        '<h1>Correos de Abasto (datos de ejemplo)</h1><table cellpadding="6" border="1" style="border-collapse:collapse;'
        'background:#fff"><tr><th>Plantilla</th><th>Asunto</th><th>Tipo</th><th>Texto plano</th></tr>'
        + "".join(filas)
        + "</table></body></html>\n",
        encoding="utf-8",
        newline="\n",
    )
    escritas.append(indice)
    return escritas


if __name__ == "__main__":
    for ruta in escribir_muestras():
        print(f"Escrito {ruta}")
    sys.exit(0)
