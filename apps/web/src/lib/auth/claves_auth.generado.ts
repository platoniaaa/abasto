// Generado por `uv run python -m infra.local.claves_auth --escribir`. No editar a mano.
export const CLAVES_AUTH = {
  contrasena_largo_min: 10,
  jwt_api_vigencia_minutos: 5,
  login_bloqueo_intentos: 10,
  login_bloqueo_minutos: 15,
  reautenticacion_vigencia_minutos: 10,
  recuperacion_contrasena_vigencia_minutos: 60,
  sesion_super_admin_vigencia_horas: 12,
  sesion_vigencia_dias_corridos: 7,
  tasa_correo_cuenta_por_destinatario_hora: 3,
  terminos_version_vigente: "2",
  verificacion_correo_vigencia_horas: 24,
} as const;
