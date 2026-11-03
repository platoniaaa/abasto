// Solo para generar el DDL con `uv run python -m infra.local.ddl_better_auth` (07 RF-BD-026.CA1). Ninguna pantalla ni ruta importa
// este archivo: la configuración que corre es `servidor.ts` (Tarea 14). Los plugins y los campos adicionales de aquí y de allá deben
// ser los mismos; sin `twoFactor` por C3.
import { betterAuth } from "better-auth";
import { admin, jwt, organization } from "better-auth/plugins";
import { Pool } from "pg";

// Marca de posición: este archivo no firma ni cifra nada real. El secreto de verdad lo genera `infra.local.preparar_env`.
export const SECRETO_SOLO_PARA_GENERAR = "marca-de-posicion-solo-para-generar-el-ddl-sin-valor-real";

// D15 y D29: la columna `session.reautenticado_en` y los dos campos de términos de `user`. Opcionales en la base: las fija el código.
export const CAMPOS_ADICIONALES = {
  user: {
    terminos_version: { type: "string", required: false, input: false },
    terminos_aceptados_en: { type: "date", required: false, input: false },
  },
  session: {
    reautenticado_en: { type: "date", required: false, input: false },
  },
} as const;

export const auth = betterAuth({
  baseURL: "http://localhost:3000",
  secret: SECRETO_SOLO_PARA_GENERAR,
  database: new Pool({ connectionString: process.env.BD_GENERAR_URL }),
  emailAndPassword: { enabled: true },
  user: { additionalFields: CAMPOS_ADICIONALES.user },
  session: { additionalFields: CAMPOS_ADICIONALES.session },
  rateLimit: { storage: "database" },
  plugins: [organization(), admin(), jwt()],
});
