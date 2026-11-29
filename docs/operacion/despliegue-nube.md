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
| Segunda clave (2FA) | revisión `b3d5f7a9c1e4`, `/segunda-clave`, `/entrar/segunda-clave` | Voluntaria desde el 28-11-2026 (`ABASTO_2FA_OBLIGATORIA=no`); con `si`, obligatoria para Administradores y /plataforma |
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
| `ANTHROPIC_API_KEY` | Clave de Anthropic (si `ABASTO_IA_PROVEEDOR` es `claude` o vacía) | Anthropic |
| `ABASTO_IA_PROVEEDOR`, `ABASTO_IA_MODELO`, `GEMINI_API_KEY`, `ABASTO_GEMINI_MODO`, `ABASTO_GEMINI_EMPRESAS_SIMULADAS` | Solo para usar Gemini (`puesta-en-linea.md` §9 bis) | Google AI Studio |
| `ABASTO_IP_CABECERA`, `ABASTO_IP_SALTOS` | `x-forwarded-for` y `1` (ya en el blueprint) | — |
| `ABASTO_IP_CLAVE_WEB` (solo API) | 32+ caracteres al azar, el mismo en Vercel | Tú |
| `ABASTO_CANALES_PROVEEDOR` | `real` cuando WhatsApp o Teams estén aprobados; vacío antes | — |
| `WHATSAPP_TOKEN`, `WHATSAPP_NUMERO_ID`, `WHATSAPP_NUMERO_PUBLICO`, `WHATSAPP_IDIOMA` | Token permanente del usuario de sistema, `phone_number_id`, el número de Abastín en dígitos (para el enlace wa.me de «Conectar mi WhatsApp»), `es`. Las plantillas son las de `infra/whatsapp/plantillas.json` con su nombre exacto (ver `activar-whatsapp.md`) | Meta Business / WhatsApp Manager |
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
| `ABASTO_2FA_OBLIGATORIA` | `no` desde el 28-11-2026 (segunda clave voluntaria; el mismo valor en la API). Vacía = `no` en todos los ambientes |
| `NEXT_PUBLIC_SENTRY_DSN` | DSN del proyecto de la web |
| `ABASTO_WHATSAPP_AYUDA` | Opcional. El WhatsApp de ayuda, solo dígitos con código de país (`569...`), de un número que alguien atienda. Vacía = no aparece la ayuda en «Revisa tu correo» ni en el Inicio vacío (`revisar_entorno` avisa) |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Solo si se activa «Entrar con Google» |

## Orden sugerido

1. Supabase Pro (Virginia) → roles con `infra/sql/roles.sql` y sus claves.
2. Render → Blueprint `infra/render.produccion.yaml` → variables de arriba. El primer despliegue corre las migraciones solo.
3. Vercel Pro → variables → dominio `app.<dominio>`; Render → dominio `api.<dominio>`.
4. Resend → dominio y registros SPF/DKIM/DMARC → claves.
5. Entra con la cuenta del fundador y activa tu segunda clave (el panel la exige).
6. Respaldos (`respaldos.md`) y primer simulacro antes del primer piloto.
7. WhatsApp y Teams cuando Meta y Microsoft aprueben (etapa 3).

## Imágenes por digest

Los `FROM` de `infra/docker/*.Dockerfile` van por etiqueta exacta (`python:3.14.10-slim-bookworm`, `node:24.11.1-bookworm-slim`,
`ghcr.io/astral-sh/uv:0.13.6`). Fijarlos por digest pide red: `docker buildx imagetools inspect <imagen>` y escribir
`FROM <imagen>@sha256:<digest>`. Queda como TODO en cada Dockerfile.

## Listo en B10 sin cuentas (rama `proto/nube`)

- WhatsApp y Teams **por persona** (`canal_persona`, revisión `c4e6a8b0d2f3`): en `/abastin`, «Dónde te llegan los avisos de
  Abastín». WhatsApp se verifica con un código que llega por WhatsApp; Teams, con un código que la persona le escribe al bot. Los
  avisos de Abastín salen al destino verificado; sin él, la propuesta queda en la bandeja.
- WhatsApp con un toque (revisión `d2e4f6a8b0c3`): «Conectar mi WhatsApp» abre `wa.me/<número de Abastín>` con un código de un
  solo uso (5 minutos) ya escrito; al llegar por el webhook firmado, el número que lo mandó queda verificado. «salir» lo
  desconecta. Paso a paso para el fundador: `activar-whatsapp.md`.
- Webhook entrante → aprobación: el botón «Dale»/«No» de la plantilla `abastin_aprobacion_oc` (con la referencia de un
  solo uso) o «dale»/«no» escrito si hay un solo aviso pendiente. Exige número o conversación verificados de un aprobador de esa
  empresa, el monto máximo y el canal vigente; un reenvío o un reintento de Meta no aprueba dos veces (`aviso_canal`).
- 2FA también en la API (revisión `d5f7b9c1e3a4`): `mfa` y `mfa_en` en el token; `SEGUNDO_FACTOR_REQUERIDO` en las rutas de
  Administradores y `/plataforma` con `ABASTO_2FA_OBLIGATORIA`; el código de la app reautentica las acciones delicadas (canales,
  monto máximo, integración, precios). El fundador restablece la 2FA de quien perdió el celular en `/plataforma` (correo exacto,
  motivo y su propio código), auditado como `usuario.2fa_restablecida`.
- `respaldo_ejecucion` y `respaldo_fallido` (revisión `e6a8c0d2f4b5`) y la copia cifrada de los archivos: ver `respaldos.md`.
- Topes del enlace del proveedor en `tasa_enlace_proveedor_por_minuto` y `tasa_enlace_proveedor_token_por_minuto` (revisión
  `f7b9d1e3a5c6`).

Variables nuevas: `WHATSAPP_NUMERO_PUBLICO` (API; reemplaza a `WHATSAPP_PLANTILLA` y `WHATSAPP_PLANTILLA_BOTONES`, que ya no se usan), `BD_RESPALDO_REGISTRO_URL` (cron de respaldo: URL de
`abasto_worker`), `RESPALDO_ARCHIVOS_ORIGEN` y `ALMACENAMIENTO_S3_ENDPOINT` (cron, cuando exista el almacenamiento).

## Lo que falta

- La plantilla de WhatsApp con botones aprobada por Meta y el bot de Teams publicado en el inquilino (cuentas reales).
- Avisar a los Administradores de cada empresa y escribir su auditoría cuando se restablece una 2FA (01 RF-ADM-043.CA5) y el
  correo de seguridad.
- Fijar las imágenes Docker por su digest (necesita red).
