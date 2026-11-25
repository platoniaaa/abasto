# Acuerdos de tratamiento de datos con los subencargados

Registro de 06 RF-SEG-027.CA3. Abasto no atiende a clientes reales mientras falte la aceptación, por el fundador, del acuerdo de
tratamiento de datos de un proveedor en uso. La página pública es `/subencargados`.

| Proveedor | En uso en el piloto | Acuerdo aceptado (fecha) |
| --- | --- | --- |
| Supabase | Sí | Pendiente |
| Render | Sí | Pendiente |
| Vercel | Sí | Pendiente |
| Resend | Sí | Pendiente |
| Cloudflare | Sí | Pendiente |
| Sentry | Sí | Pendiente |
| Anthropic | Solo si se conecta | Pendiente |
| Google (Gemini) | Solo si se conecta; en su nivel gratuito, solo con datos simulados | Pendiente |
| AWS (respaldo) | Solo si se activa | Pendiente |

## Antes de publicar la versión 2

La versión 2 de los textos todavía no se publica. Al unir `cliente/datos-empresa` (pantallas para descargar los datos y borrar la
empresa) hay que actualizarla antes de publicar, porque hoy dice que el borrado se pide por correo y que no hay un botón:

1. Cambiar `terminos.ts` (baja), `privacidad.ts` (derechos) y `subencargados.ts` (aviso de cambios) en `apps/web/src/legal`.
2. `ABASTO_GUARDAR_VERSION_LEGAL=si npx vitest run src/legal/legales.test.tsx` dos veces desde `apps/web`, y copiar la huella nueva que muestra
   la prueba a `versiones/index.ts`.
3. Poner en `FECHA_VIGENCIA` la fecha en que se va a activar y repetir el paso 2.
4. Publicar la API y la web (ninguna migración activa la versión).
5. Con las dos publicadas, correr una vez `abasto-admin activar-terminos 2` (con `BD_MIGRACIONES_URL`, lo corre el fundador).
   Desde ahí, quien aceptó la versión 1 acepta la 2 en su siguiente petición.

Una versión ya publicada no se edita: se publica otra.
