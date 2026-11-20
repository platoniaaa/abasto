# Despliegue en la nube (B10): qué está listo y qué variables poner

Para el fundador. Complementa `plan-salida-nube.md` (qué cuentas y cuánto cuestan). Aquí está lo que el código ya trae y lo que
hay que escribir en cada panel cuando existan las cuentas. Ningún valor secreto va en el repositorio.

## Piezas listas en el repositorio

| Pieza | Archivo | Qué hace |
| --- | --- | --- |
| Blueprint de producción | `infra/render.produccion.yaml` | API y trabajador aparte (Starter, Virginia), migraciones antes de publicar, cron de respaldo |
| Migraciones al desplegar | `apps/api/migraciones/desplegar.py` | `preDeployCommand`: candado de sesión, una transacción por migración; si falla, no se publica |
| Imágenes Docker | `infra/docker/api.Dockerfile` (objetivos `api` y `trabajador`), `web.Dockerfile`, `respaldo.Dockerfile` | Para correr fuera de Render/Vercel o probar en local |
| Chequeo de salud | `GET /api/v1/salud` (proceso) y `/api/v1/salud/lista` (base al día) | Render y Docker miran el primero |
| Correo real | `apps/api/src/abasto_api/correo/resend.py`, `apps/web/src/lib/correo.ts` | Resend con `ABASTO_CORREO_PROVEEDOR=resend` |
| WhatsApp y Teams | `canales/whatsapp_cloud.py`, `canales/teams.py`, `rutas/canales_webhook.py` | Envío real y webhooks firmados con `ABASTO_CANALES_PROVEEDOR=real` |
| Tope de IA con varias copias | revisión `a7c9e1b3d5f0` (`reserva_ia`) | La reserva vive en la base |
| IP real detrás del proxy | `apps/api/src/abasto_api/ip_cliente.py`, `apps/web/src/lib/ip_cliente.ts` | Límites de tasa por la IP del visitante |
| Respaldos | `infra/respaldo/respaldo.py`, `docs/operacion/respaldos.md` | Respaldo cifrado nocturno y simulacro |
| Segunda clave (2FA) | revisión `b3d5f7a9c1e4`, `/segunda-clave`, `/entrar/segunda-clave` | Obligatoria para Administradores y /plataforma |
| Borradores legales | `/borradores/terminos`, `/borradores/privacidad`, `/borradores/tratamiento-de-datos` | Para revisar con abogado; no están vigentes |

## Variables por servicio

### Render: API (`abasto-api`) y trabajador (`abasto-trabajador`)

| Variable | Valor | Quién lo obtiene |
| --- | --- | --- |
| `ABASTO_AMBIENTE` | `produccion` (ya en el blueprint) | — |
| `BD_API_URL`, `BD_TRABAJADOR_URL`, `BD_MIGRACIONES_URL` (solo API) | URL de cada rol en Supabase, con `sslmode=verify-full` | Supabase Pro: crear las claves de los roles con `infra/sql/roles.sql` |
| `CURSOR_CLAVE_HMAC` | 32+ caracteres al azar (`openssl rand -base64 48`) | Tú |
| `SENTRY_DSN_API` | DSN del proyecto de la API | Sentry |
| `ABASTO_WEB_URL` | `https://app.<dominio>` | Dominio |
| `ABASTO_WEB_ORIGEN`, `ABASTO_WEB_JWKS_URL` (solo API) | `https://app.<dominio>` y `https://app.<dominio>/api/auth/jwks` | Dominio |
| `ABASTO_CORREO_PROVEEDOR` | `resend` (ya en el blueprint) | — |
| `CORREO_CLAVE_TRABAJADOR` | Clave de API de Resend solo para envío (`re_...`) | Resend |
| `ABASTO_CORREO_REMITENTE` | `Abasto <no-responder@<dominio>>` | Dominio verificado en Resend |
| `ANTHROPIC_API_KEY` | Clave de Anthropic | Anthropic |
| `ABASTO_IP_CABECERA`, `ABASTO_IP_SALTOS` | `x-forwarded-for` y `1` (ya en el blueprint) | — |
| `ABASTO_IP_CLAVE_WEB` (solo API) | 32+ caracteres al azar, el mismo en Vercel | Tú |
| `ABASTO_CANALES_PROVEEDOR` | `real` cuando WhatsApp o Teams estén aprobados; vacío antes | — |
| `WHATSAPP_TOKEN`, `WHATSAPP_NUMERO_ID`, `WHATSAPP_PLANTILLA`, `WHATSAPP_IDIOMA` | Token permanente del usuario de sistema, `phone_number_id`, nombre de la plantilla aprobada (cuerpo con `{{1}}`), `es` | Meta Business / WhatsApp Manager |
| `WHATSAPP_SECRETO_APP`, `WHATSAPP_TOKEN_VERIFICACION` (solo API) | Secreto de la app de Meta; un texto que eliges y pegas al suscribir el webhook `https://api.<dominio>/api/v1/canales/whatsapp/webhook` | Meta |
| `TEAMS_APP_ID`, `TEAMS_APP_SECRETO`, `TEAMS_TENANT` | App ID y secreto del recurso Azure Bot; inquilino o vacío. Mensajería: `https://api.<dominio>/api/v1/canales/teams/mensajes` | Azure (Entra ID) |

### Render: cron de respaldo (`abasto-respaldo`)

`BD_RESPALDO_URL`, `RESPALDO_CLAVE_PUBLICA`, `RESPALDO_DESTINO`, `RESPALDO_S3_ENDPOINT` (solo R2), `AWS_ACCESS_KEY_ID`,
`AWS_SECRET_ACCESS_KEY`. Ver `respaldos.md`. La clave **privada** nunca va a Render.

### Vercel: web

| Variable | Valor |
| --- | --- |
| `ABASTO_AMBIENTE` | `produccion` |
| `BETTER_AUTH_URL` | `https://app.<dominio>` |
| `BETTER_AUTH_SECRET` | 32+ caracteres al azar (también cifra los secretos de la 2FA: no se cambia sin plan) |
| `BD_WEB_URL` | URL del rol `abasto_auth`, con `sslmode=verify-full` |
| `API_URL` | `https://api.<dominio>` |
| `ABASTO_CORREO_PROVEEDOR` | `resend` |
| `CORREO_CLAVE_WEB` | Otra clave de Resend, distinta de la del trabajador |
| `ABASTO_CORREO_REMITENTE` | Igual que en la API |
| `ABASTO_WEB_IP_CABECERA` | `x-forwarded-for` (Vercel la escribe con la IP del visitante) |
| `ABASTO_IP_CLAVE_WEB` | La misma de la API |
| `ABASTO_2FA_OBLIGATORIA` | Vacía (= `si` en producción) |
| `NEXT_PUBLIC_SENTRY_DSN` | DSN del proyecto de la web |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Solo si se activa «Entrar con Google» |

## Orden sugerido

1. Supabase Pro (Virginia) → roles con `infra/sql/roles.sql` y sus claves.
2. Render → Blueprint `infra/render.produccion.yaml` → variables de arriba. El primer despliegue corre las migraciones solo.
3. Vercel Pro → variables → dominio `app.<dominio>`; Render → dominio `api.<dominio>`.
4. Resend → dominio y registros SPF/DKIM/DMARC → claves.
5. Entra con la cuenta del fundador y activa tu segunda clave (el panel la exige).
6. Respaldos (`respaldos.md`) y primer simulacro antes del primer piloto.
7. WhatsApp y Teams cuando Meta y Microsoft aprueben (etapa 3).

## Lo que falta (necesita decisión o una migración)

- Número de WhatsApp verificado y conversación de Teams **por persona** (migración de `usuario` o `membresia`): sin eso, los avisos
  de Abastín a una persona no salen por el canal real (sí al proveedor, que tiene su número). Y conectar el webhook entrante con
  `aprobacion.responder` («dale»/«no»).
- La API no exige todavía la 2FA por sí misma: la exige la web (que es la única que emite el token). Llevar `mfa` al token y
  pedirlo en las rutas de dueño es la defensa en profundidad pendiente; también la «reautenticación con código» de las acciones
  delicadas y la recuperación asistida si alguien pierde el celular y los códigos.
- `respaldo_ejecucion` y la alerta `respaldo_fallido` (RF-OPS-007.CA6 y CA7).
- Fijar las imágenes Docker por su digest.
