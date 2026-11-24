"""Los textos con datos de invitaciones y membresías (los fijos van en `MENSAJE_POR_DEFECTO`; Tarea 12 de B1).

Todos hablan de tú, sin tecnicismos y sin culpar a la persona. Los que llevan un correo lo muestran solo a quien ya puede verlo
(un Administrador de la empresa, o la persona invitada con su token); nunca van a la auditoría (T12-13).
"""

from typing import Final

YA_ES_MIEMBRO_ACTIVA: Final = "{correo} ya es parte de {empresa}."
YA_ES_MIEMBRO_DESACTIVADA: Final = (
    "{correo} ya es parte de {empresa}, pero su acceso está desactivado. Puedes reactivarlo en la lista de usuarios."
)
INVITACION_PENDIENTE: Final = "Ya hay una invitación pendiente para {correo}. Puedes reenviarla."
INVITACION_NO_VIGENTE: Final = "Esta invitación ya no sirve. Pídele a un Administrador de la empresa que te invite de nuevo."
CORREO_NO_COINCIDE: Final = "Esta invitación no es para esta cuenta. Entra con el correo al que te llegó."
EMPRESA_NO_DISPONIBLE: Final = "Por ahora no puedes unirte a {empresa}. Habla con quien te invitó."
SUCURSALES_INACTIVAS: Final = "Las sucursales de tu invitación ya no están activas. Pide una invitación nueva."
SUPER_ADMIN_SIN_MEMBRESIAS: Final = "Esta cuenta administra la plataforma. Usa otro correo para entrar a una empresa."
PROPIO_ROL: Final = "No puedes cambiar tu propio rol. Pídeselo a otro Administrador."
DESACTIVARSE: Final = "No puedes desactivarte a ti mismo. Pídeselo a otro Administrador."
CUENTA_ELIMINADA: Final = "Esta persona eliminó su cuenta, así que no se puede reactivar."
TRANSICION_INVITACION: Final = "Esta invitación ya está {estado}."
TRANSICION_MEMBRESIA: Final = "Esta membresía ya está {estado}."
SOLO_UN_ENCARGADO_LLEVA_SUCURSALES: Final = "Solo un Encargado lleva sucursales."
SOLO_SUCURSALES_ACTIVAS: Final = "Elige solo sucursales activas de tu empresa."
