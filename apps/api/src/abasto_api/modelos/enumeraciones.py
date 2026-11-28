"""Enumeraciones de las tablas de equipo, plan y soporte (07 §3.4.1, 00 §5.1 y §6). Cada una es igual a su CHECK."""

from enum import StrEnum


class RolSucursal(StrEnum):
    SUCURSAL = "sucursal"
    BODEGA_CENTRAL = "bodega_central"


class RolMembresia(StrEnum):
    ADMINISTRADOR = "administrador"
    COMPRADOR = "comprador"
    ENCARGADO_SUCURSAL = "encargado_sucursal"


class EstadoMembresia(StrEnum):
    ACTIVA = "activa"
    DESACTIVADA = "desactivada"


class EstadoInvitacion(StrEnum):
    PENDIENTE = "pendiente"
    ACEPTADA = "aceptada"
    VENCIDA = "vencida"
    REVOCADA = "revocada"


class FormaCobro(StrEnum):
    TRANSFERENCIA = "transferencia"
    FACTURA = "factura"
    EN_LINEA = "en_linea"


class EstadoSolicitudPlanPago(StrEnum):
    SOLICITADA = "solicitada"
    LLAMADA_AGENDADA = "llamada_agendada"
    INTEGRANDO = "integrando"
    ACTIVO = "activo"
    DESCARTADA = "descartada"
    CANCELADA = "cancelada"


class OrigenSolicitudPlanPago(StrEnum):
    DESDE_ABASTO = "desde_abasto"
    CONTACTO_DIRECTO = "contacto_directo"


class MotivoDescarte(StrEnum):
    NO_RESPONDE = "no_responde"
    NO_CALIFICA = "no_califica"
    PRECIO = "precio"
    PREFIERE_GRATIS = "prefiere_gratis"
    RETIRADA_POR_CLIENTE = "retirada_por_cliente"
    OTRO = "otro"


class EstadoAccesoSoporte(StrEnum):
    SOLICITADO = "solicitado"
    AUTORIZADO = "autorizado"
    RECHAZADO = "rechazado"
    VENCIDO = "vencido"
    REVOCADO = "revocado"


class AlcanceSoporte(StrEnum):
    LECTURA = "lectura"
    LECTURA_ESCRITURA = "lectura_escritura"


class TipoAlerta(StrEnum):
    """Los 13 tipos de 07 §3.4.1 más `correo_oc_pausado` (00 §5.1; decisión 3e del plan B1)."""

    SIN_CARGA = "sin_carga"
    CORRIDA_FALLIDA = "corrida_fallida"
    TOPE_IA = "tope_ia"
    LIMITE_ALCANZADO = "limite_alcanzado"
    BORRADO_SOLICITADO = "borrado_solicitado"
    BORRADO_FALLIDO = "borrado_fallido"
    FERIADOS_FALTANTES = "feriados_faltantes"
    PRECIO_IA_FALTANTE = "precio_ia_faltante"
    COLA_ATRASADA = "cola_atrasada"
    RESPALDO_FALLIDO = "respaldo_fallido"
    DISCO_ALTO = "disco_alto"
    IA_SIN_SALDO = "ia_sin_saldo"
    GASTO_IA_ALTO = "gasto_ia_alto"
    CORREO_OC_PAUSADO = "correo_oc_pausado"
    CONECTOR_FALLANDO = "conector_fallando"
    """Un conector falló `conector_fallas_seguidas_alerta` veces seguidas (02 RF-DAT-204.CA2)."""
    TAREA_DETENIDA = "tarea_detenida"
    """Una tarea automática no corrió, quedó colgada o se interrumpió (06 RF-OPS-003.CA5, RF-ARQ-007.CA7; 27-11-2026)."""


class EstadoAlerta(StrEnum):
    ABIERTA = "abierta"
    ATENDIDA = "atendida"


class EstadoCambioCorreo(StrEnum):
    PENDIENTE = "pendiente"
    APLICADO = "aplicado"
    CANCELADO = "cancelado"


class CausaCancelacionCambioCorreo(StrEnum):
    NO_FUI_YO = "no_fui_yo"
    RECHAZADO_ADMINISTRADOR = "rechazado_administrador"
    ENLACE_VENCIDO = "enlace_vencido"
    CANCELADO_SUPER_ADMIN = "cancelado_super_admin"


class EstadoEnvioCorreo(StrEnum):
    EN_COLA = "en_cola"
    ENVIADO = "enviado"
    REBOTADO = "rebotado"
    FALLIDO = "fallido"
    SUPRIMIDO_EN_PRUEBAS = "suprimido_en_pruebas"


class EstadoClaveIdempotencia(StrEnum):
    EN_CURSO = "en_curso"
    COMPLETADA = "completada"


CLAVES_LIMITES_PROPIOS: tuple[str, ...] = (
    "limite_sucursales",
    "limite_usuarios",
    "limite_productos",
    "ia_tope_mensual_usd",
    "limite_proveedores",
    "limite_cargas_mes",
    "limite_mensajes_abastin_mes",
    "historial_meses",
)
"""Las únicas claves que admite `plan_asignado.limites_propios` (07 RF-BD-010.CA7)."""


def en_lista(columna: str, enumeracion: type[StrEnum]) -> str:
    """El texto de un CHECK de enumeración: `columna IN ('a', 'b')`, con los valores de `enumeracion` en su orden."""
    return f"{columna} IN ({', '.join(repr(valor.value) for valor in enumeracion)})"
