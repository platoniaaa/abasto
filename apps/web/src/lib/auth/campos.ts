// Campos adicionales de Better Auth (D15 y D29): `session.reautenticado_en` y los dos campos de términos de `user`. Opcionales en la
// base: las fija el código. Viven aquí y no en `esquema.ts` porque ese archivo crea su propio `betterAuth` con un `Pool` al
// importarse (decisión 14.23); `servidor.ts` y `esquema.ts` importan los mismos campos de este módulo.
export const CAMPOS_ADICIONALES = {
  user: {
    terminos_version: { type: "string", required: false, input: false },
    terminos_aceptados_en: { type: "date", required: false, input: false },
  },
  session: {
    reautenticado_en: { type: "date", required: false, input: false },
  },
} as const;
