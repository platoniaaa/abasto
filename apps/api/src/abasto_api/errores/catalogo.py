"""Catálogo de códigos de error de la API: el único lugar donde viven (07 RF-API-003.CA8).

Los códigos y sus estados HTTP son los de la tabla "Catálogo de códigos de error de la API (normativo)" de 07; una prueba de
calidad los compara con ese documento. Los dos códigos de la 2FA se crean en B10 (C3, decisión 17 del plan).
"""

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType


class CodigoError(StrEnum):
    """Código estable que la web usa para decidir qué mostrar. Nombre y valor son el mismo texto."""

    NO_AUTENTICADO = "NO_AUTENTICADO"
    SESION_INVALIDA = "SESION_INVALIDA"
    CREDENCIALES_INVALIDAS = "CREDENCIALES_INVALIDAS"
    CORREO_NO_VERIFICADO = "CORREO_NO_VERIFICADO"
    TERMINOS_PENDIENTES = "TERMINOS_PENDIENTES"
    REAUTENTICACION_REQUERIDA = "REAUTENTICACION_REQUERIDA"
    SEGUNDO_FACTOR_REQUERIDO = "SEGUNDO_FACTOR_REQUERIDO"
    CODIGO_2FA_INVALIDO = "CODIGO_2FA_INVALIDO"
    SIN_EMPRESA_ACTIVA = "SIN_EMPRESA_ACTIVA"
    MEMBRESIA_DESACTIVADA = "MEMBRESIA_DESACTIVADA"
    ACCESO_SOPORTE_INVALIDO = "ACCESO_SOPORTE_INVALIDO"
    ACCESO_SOPORTE_TERMINADO = "ACCESO_SOPORTE_TERMINADO"
    EMPRESA_SUSPENDIDA = "EMPRESA_SUSPENDIDA"
    EMPRESA_POR_ELIMINAR = "EMPRESA_POR_ELIMINAR"
    FUNCION_NO_HABILITADA = "FUNCION_NO_HABILITADA"
    PRUEBA_VENCIDA = "PRUEBA_VENCIDA"
    SIN_PERMISO = "SIN_PERMISO"
    SUCURSAL_NO_PERMITIDA = "SUCURSAL_NO_PERMITIDA"
    SOPORTE_SOLO_LECTURA = "SOPORTE_SOLO_LECTURA"
    CORREO_NO_COINCIDE = "CORREO_NO_COINCIDE"
    NO_ENCONTRADO = "NO_ENCONTRADO"
    RESULTADOS_PURGADOS = "RESULTADOS_PURGADOS"
    ARCHIVO_PURGADO = "ARCHIVO_PURGADO"
    FUNCION_RETIRADA = "FUNCION_RETIRADA"
    IDEMPOTENCIA_REQUERIDA = "IDEMPOTENCIA_REQUERIDA"
    REVISION_REQUERIDA = "REVISION_REQUERIDA"
    REVISION_DESACTUALIZADA = "REVISION_DESACTUALIZADA"
    VALIDACION = "VALIDACION"
    REFERENCIA_INVALIDA = "REFERENCIA_INVALIDA"
    CURSOR_INVALIDO = "CURSOR_INVALIDO"
    IDEMPOTENCIA_CONFLICTO = "IDEMPOTENCIA_CONFLICTO"
    RUT_INVALIDO = "RUT_INVALIDO"
    DURACION_FUERA_DE_RANGO = "DURACION_FUERA_DE_RANGO"
    NOMBRE_NO_COINCIDE = "NOMBRE_NO_COINCIDE"
    ENCARGADO_SIN_SUCURSAL = "ENCARGADO_SIN_SUCURSAL"
    TRANSICION_NO_PERMITIDA = "TRANSICION_NO_PERMITIDA"
    CONFLICTO_UNICIDAD = "CONFLICTO_UNICIDAD"
    LIMITE_PLAN_EXCEDIDO = "LIMITE_PLAN_EXCEDIDO"
    TOPE_IA_ALCANZADO = "TOPE_IA_ALCANZADO"
    IDEMPOTENCIA_EN_CURSO = "IDEMPOTENCIA_EN_CURSO"
    ARCHIVO_NO_SUBIDO = "ARCHIVO_NO_SUBIDO"
    PROPUESTA_VENCIDA = "PROPUESTA_VENCIDA"
    CONFIRMACION_REQUERIDA = "CONFIRMACION_REQUERIDA"
    VISTA_PREVIA_REQUERIDA = "VISTA_PREVIA_REQUERIDA"
    YA_TIENE_EMPRESA = "YA_TIENE_EMPRESA"
    YA_ES_MIEMBRO = "YA_ES_MIEMBRO"
    INVITACION_PENDIENTE_EXISTE = "INVITACION_PENDIENTE_EXISTE"
    INVITACION_NO_VIGENTE = "INVITACION_NO_VIGENTE"
    ULTIMO_ADMINISTRADOR = "ULTIMO_ADMINISTRADOR"
    ACCION_SOBRE_SI_MISMO = "ACCION_SOBRE_SI_MISMO"
    SUCURSAL_UNICA = "SUCURSAL_UNICA"
    SUCURSAL_CON_PENDIENTES = "SUCURSAL_CON_PENDIENTES"
    SUCURSAL_CON_DATOS = "SUCURSAL_CON_DATOS"
    EJEMPLO_EN_USO = "EJEMPLO_EN_USO"
    BODEGA_CENTRAL_EXISTE = "BODEGA_CENTRAL_EXISTE"
    SOLICITUD_ABIERTA = "SOLICITUD_ABIERTA"
    HORARIO_NO_DISPONIBLE = "HORARIO_NO_DISPONIBLE"
    CAMBIO_FUERA_DE_PLAZO = "CAMBIO_FUERA_DE_PLAZO"
    LIMITE_DE_CAMBIOS = "LIMITE_DE_CAMBIOS"
    OPERACION_DE_RECUPERACION_RECIENTE = "OPERACION_DE_RECUPERACION_RECIENTE"
    ACCESO_SOPORTE_VIGENTE = "ACCESO_SOPORTE_VIGENTE"
    ARCHIVO_DEMASIADO_GRANDE = "ARCHIVO_DEMASIADO_GRANDE"
    FORMATO_NO_SOPORTADO = "FORMATO_NO_SOPORTADO"
    DEMASIADAS_SOLICITUDES = "DEMASIADAS_SOLICITUDES"
    ERROR_INTERNO = "ERROR_INTERNO"
    SERVICIO_NO_DISPONIBLE = "SERVICIO_NO_DISPONIBLE"
    EN_MANTENCION = "EN_MANTENCION"


EXCLUIDOS_C3: frozenset[str] = frozenset()
"""Códigos de 07 fuera del catálogo: ninguno desde B10."""

ESTADO_HTTP: Mapping[CodigoError, int] = MappingProxyType(
    {
        CodigoError.NO_AUTENTICADO: 401,
        CodigoError.SESION_INVALIDA: 401,
        CodigoError.CREDENCIALES_INVALIDAS: 401,
        CodigoError.CORREO_NO_VERIFICADO: 403,
        CodigoError.TERMINOS_PENDIENTES: 403,
        CodigoError.REAUTENTICACION_REQUERIDA: 403,
        CodigoError.SEGUNDO_FACTOR_REQUERIDO: 403,
        CodigoError.SIN_EMPRESA_ACTIVA: 403,
        CodigoError.MEMBRESIA_DESACTIVADA: 403,
        CodigoError.ACCESO_SOPORTE_INVALIDO: 403,
        CodigoError.ACCESO_SOPORTE_TERMINADO: 403,
        CodigoError.EMPRESA_SUSPENDIDA: 403,
        CodigoError.EMPRESA_POR_ELIMINAR: 403,
        CodigoError.FUNCION_NO_HABILITADA: 403,
        CodigoError.PRUEBA_VENCIDA: 403,
        CodigoError.SIN_PERMISO: 403,
        CodigoError.SUCURSAL_NO_PERMITIDA: 403,
        CodigoError.SOPORTE_SOLO_LECTURA: 403,
        CodigoError.CORREO_NO_COINCIDE: 403,
        CodigoError.NO_ENCONTRADO: 404,
        CodigoError.RESULTADOS_PURGADOS: 410,
        CodigoError.ARCHIVO_PURGADO: 410,
        CodigoError.FUNCION_RETIRADA: 410,
        CodigoError.IDEMPOTENCIA_REQUERIDA: 428,
        CodigoError.REVISION_REQUERIDA: 428,
        CodigoError.REVISION_DESACTUALIZADA: 412,
        CodigoError.VALIDACION: 422,
        CodigoError.REFERENCIA_INVALIDA: 422,
        CodigoError.CURSOR_INVALIDO: 422,
        CodigoError.IDEMPOTENCIA_CONFLICTO: 422,
        CodigoError.RUT_INVALIDO: 422,
        CodigoError.DURACION_FUERA_DE_RANGO: 422,
        CodigoError.NOMBRE_NO_COINCIDE: 422,
        CodigoError.ENCARGADO_SIN_SUCURSAL: 422,
        CodigoError.CODIGO_2FA_INVALIDO: 422,
        CodigoError.TRANSICION_NO_PERMITIDA: 409,
        CodigoError.CONFLICTO_UNICIDAD: 409,
        CodigoError.LIMITE_PLAN_EXCEDIDO: 409,
        CodigoError.TOPE_IA_ALCANZADO: 409,
        CodigoError.IDEMPOTENCIA_EN_CURSO: 409,
        CodigoError.ARCHIVO_NO_SUBIDO: 409,
        CodigoError.PROPUESTA_VENCIDA: 409,
        CodigoError.CONFIRMACION_REQUERIDA: 409,
        CodigoError.VISTA_PREVIA_REQUERIDA: 409,
        CodigoError.YA_TIENE_EMPRESA: 409,
        CodigoError.YA_ES_MIEMBRO: 409,
        CodigoError.INVITACION_PENDIENTE_EXISTE: 409,
        CodigoError.INVITACION_NO_VIGENTE: 409,
        CodigoError.ULTIMO_ADMINISTRADOR: 409,
        CodigoError.ACCION_SOBRE_SI_MISMO: 409,
        CodigoError.SUCURSAL_UNICA: 409,
        CodigoError.SUCURSAL_CON_PENDIENTES: 409,
        CodigoError.SUCURSAL_CON_DATOS: 409,
        CodigoError.EJEMPLO_EN_USO: 409,
        CodigoError.BODEGA_CENTRAL_EXISTE: 409,
        CodigoError.SOLICITUD_ABIERTA: 409,
        CodigoError.HORARIO_NO_DISPONIBLE: 409,
        CodigoError.CAMBIO_FUERA_DE_PLAZO: 409,
        CodigoError.LIMITE_DE_CAMBIOS: 409,
        CodigoError.OPERACION_DE_RECUPERACION_RECIENTE: 409,
        CodigoError.ACCESO_SOPORTE_VIGENTE: 409,
        CodigoError.ARCHIVO_DEMASIADO_GRANDE: 413,
        CodigoError.FORMATO_NO_SOPORTADO: 415,
        CodigoError.DEMASIADAS_SOLICITUDES: 429,
        CodigoError.ERROR_INTERNO: 500,
        CodigoError.SERVICIO_NO_DISPONIBLE: 503,
        CodigoError.EN_MANTENCION: 503,
    }
)

MENSAJE_POR_DEFECTO: Mapping[CodigoError, str] = MappingProxyType(
    {
        CodigoError.VALIDACION: "Revisa los datos marcados.",
        CodigoError.NO_ENCONTRADO: "No encontramos lo que buscas.",
        CodigoError.ERROR_INTERNO: "Algo falló de nuestro lado. Código de referencia: {solicitud_id}.",
        CodigoError.SERVICIO_NO_DISPONIBLE: (
            "El servicio no está disponible en este momento. Vuelve a intentarlo en unos segundos."
        ),
        CodigoError.ARCHIVO_DEMASIADO_GRANDE: "La solicitud supera el máximo de {maximo_mb} MB.",
        CodigoError.CURSOR_INVALIDO: "Esa página ya no es válida. Vuelve a la primera página.",
        CodigoError.NO_AUTENTICADO: "Entra a Abasto para seguir.",
        CodigoError.SESION_INVALIDA: "Tu sesión terminó. Vuelve a entrar.",
        CodigoError.TERMINOS_PENDIENTES: "Actualizamos nuestros términos. Acéptalos para seguir.",
        CodigoError.SIN_EMPRESA_ACTIVA: "No tienes acceso a esta empresa. Elige otra o crea la tuya.",
        CodigoError.MEMBRESIA_DESACTIVADA: (
            "Tu acceso a esta empresa está desactivado. Pídeselo a un Administrador de tu empresa."
        ),
        CodigoError.REAUTENTICACION_REQUERIDA: "Vuelve a escribir tu contraseña para confirmar esta acción.",
        CodigoError.SEGUNDO_FACTOR_REQUERIDO: "Escribe el código de tu app de segunda clave para seguir.",
        CodigoError.CODIGO_2FA_INVALIDO: "El código no es correcto o ya cambió. Prueba con el que muestra ahora tu app.",
        CodigoError.EMPRESA_SUSPENDIDA: "La cuenta de esta empresa en Abasto está suspendida.",
        CodigoError.EMPRESA_POR_ELIMINAR: "Esta empresa está programada para eliminarse.",
        CodigoError.IDEMPOTENCIA_REQUERIDA: "Falta la clave de la solicitud. Vuelve a intentarlo desde la pantalla.",
        CodigoError.IDEMPOTENCIA_EN_CURSO: (
            "Tu solicitud anterior todavía se está procesando. Espera unos segundos y vuelve a intentarlo."
        ),
        CodigoError.IDEMPOTENCIA_CONFLICTO: (
            "Esta solicitud no coincide con la anterior. Vuelve a cargar la pantalla e inténtalo de nuevo."
        ),
        CodigoError.REVISION_REQUERIDA: "Falta la versión de lo que estás editando. Vuelve a cargar la pantalla.",
        CodigoError.REVISION_DESACTUALIZADA: "Alguien cambió esto mientras lo editabas. Vuelve a cargarlo para ver los cambios.",
        CodigoError.FUNCION_NO_HABILITADA: "Tu plan no incluye esta función.",
        CodigoError.FUNCION_RETIRADA: "Esta función ya no existe.",
        CodigoError.PRUEBA_VENCIDA: (
            "Tu prueba de Abasto terminó. Puedes ver todo, pero para seguir cambiando datos elige un plan en Plan y soporte."
        ),
        CodigoError.YA_TIENE_EMPRESA: "Ya eres parte de una empresa en Abasto, así que no puedes crear otra.",
        CodigoError.ULTIMO_ADMINISTRADOR: "Tu empresa necesita al menos un Administrador activo.",
        CodigoError.ENCARGADO_SIN_SUCURSAL: "Elige al menos una sucursal para este Encargado.",
    }
)
"""Texto para la persona de los códigos que emiten B0, la autenticación de B1 (Tarea 8) y C6, la idempotencia y la revisión
(Tarea 9) y el equipo (Tarea 12). Puede traer `{solicitud_id}` o claves
de `detalle`; los demás códigos exigen un mensaje al lanzarlos."""


class CodigoCampo(StrEnum):
    """Qué falla en un campo de una solicitud no válida (07 RF-API-003.CA3)."""

    REQUERIDO = "REQUERIDO"
    FORMATO_INVALIDO = "FORMATO_INVALIDO"
    DEBE_SER_POSITIVO = "DEBE_SER_POSITIVO"
    FUERA_DE_RANGO = "FUERA_DE_RANGO"
    VALOR_NO_PERMITIDO = "VALOR_NO_PERMITIDO"
    CAMPO_NO_PERMITIDO = "CAMPO_NO_PERMITIDO"


MENSAJE_POR_CAMPO: Mapping[CodigoCampo, str] = MappingProxyType(
    {
        CodigoCampo.REQUERIDO: "Este dato es obligatorio.",
        CodigoCampo.FORMATO_INVALIDO: "Este dato no tiene un formato válido.",
        CodigoCampo.DEBE_SER_POSITIVO: "Este dato debe ser mayor que cero.",
        CodigoCampo.FUERA_DE_RANGO: "Este dato está fuera del rango permitido.",
        CodigoCampo.VALOR_NO_PERMITIDO: "Este valor no está permitido.",
        CodigoCampo.CAMPO_NO_PERMITIDO: "Este dato no se puede enviar.",
    }
)

SERVICIOS_NO_DISPONIBLES: frozenset[str] = frozenset({"base", "almacenamiento", "ia", "correo"})
"""Valores de `detalle.servicio` de un 503 `SERVICIO_NO_DISPONIBLE` (07 RF-API-003.CA7)."""
