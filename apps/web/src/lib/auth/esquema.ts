// Solo para generar el DDL con `uv run python -m infra.local.ddl_better_auth` (07 RF-BD-026.CA1). Ninguna pantalla ni ruta importa
// este archivo: la configuración que corre es `servidor.ts` (Tarea 14). Los plugins y los campos adicionales de aquí y de allá deben
// ser los mismos, con `twoFactor` desde B10 (revisión `b3d5f7a9c1e4`). Los campos adicionales viven en `campos.ts` (decisión 14.23).
import { betterAuth } from "better-auth";
import { admin, jwt, organization, twoFactor } from "better-auth/plugins";
import { Pool } from "pg";
import { CAMPOS_ADICIONALES } from "./campos";

// Marca de posición: este archivo no firma ni cifra nada real. El secreto de verdad lo genera `infra.local.preparar_env`.
export const SECRETO_SOLO_PARA_GENERAR = "marca-de-posicion-solo-para-generar-el-ddl-sin-valor-real";

export const auth = betterAuth({
  baseURL: "http://localhost:3000",
  secret: SECRETO_SOLO_PARA_GENERAR,
  database: new Pool({ connectionString: process.env.BD_GENERAR_URL }),
  emailAndPassword: { enabled: true },
  user: { additionalFields: CAMPOS_ADICIONALES.user },
  session: { additionalFields: CAMPOS_ADICIONALES.session },
  rateLimit: { storage: "database" },
  plugins: [organization(), admin(), jwt(), twoFactor()],
});
