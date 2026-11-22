# Poner Abasto en internet, paso a paso

Para el fundador. No hace falta saber programar: cada paso dice qué abrir, qué botón apretar, qué copiar y dónde pegarlo.
Los nombres de botones van en inglés porque así aparecen en cada sitio (pueden cambiar un poco con el tiempo).

**Cómo queda armado**

| Pieza | Dónde vive | Dirección |
| --- | --- | --- |
| La web (lo que ve la gente) | Vercel | `https://abasto-app.com` (y `www.abasto-app.com` redirige ahí) |
| La API y el trabajador (cálculos, correos, Abastín) | Render | `https://api.abasto-app.com` |
| La base de datos | Supabase (Virginia, EE. UU.) | — |
| Correos | Resend, desde `envios.abasto-app.com` | — |
| Dominio y DNS | Cloudflare | `abasto-app.com`; `abasto-app.cl` redirige a `abasto-app.com` |

Todo queda en Virginia (EE. UU. este): es la región de Render más cercana a Chile (Render no tiene Sudamérica) y poner la base
en el mismo lugar evita viajes largos en cada consulta. Supabase sí tiene São Paulo, pero la API quedaría lejos de su base.

**Lo que pegas tú, nunca un agente.** Cada vez que veas [SECRETO] el valor es secreto: lo copias de tu archivo de secretos o del sitio
y lo pegas tú mismo en el panel. No lo mandes por chat ni correo, y no lo guardes en OneDrive.

**Costo aproximado mensual** (precios de noviembre de 2026; revísalos en cada sitio antes de pagar):

| Servicio | Plan | USD/mes |
| --- | --- | --- |
| Supabase | Pro | 25 |
| Render | API Starter 7 + trabajador Starter 7 + cron de respaldo (~1) | ~15 |
| Vercel | Pro (el plan Hobby no permite uso comercial) | 20 |
| Resend | Free (3.000 correos/mes, 100/día); Pro 20 cuando crezca | 0 |
| Cloudflare | DNS gratis; `.com` ~10,5 USD al **año**; R2 para respaldos gratis hasta 10 GB | ~1 |
| NIC Chile | `abasto-app.cl` ~CLP 10.000 al **año** | ~1 |
| Sentry | Developer (gratis) | 0 |
| UptimeRobot | Free | 0 |
| Anthropic (Abastín) | Por uso; pon un tope (paso 9) | 5–30 |
| **Total** |  | **~65–90** |

---

## 0. Antes de empezar (10 minutos)

1. Ten a mano tu **gestor de contraseñas** (1Password, Bitwarden o el de tu navegador). Cada cuenta nueva: contraseña larga y
   **segunda clave (2FA) activada**. Anota la fecha en `docs/operacion/secretos.md` (solo la fecha, nunca la clave).
2. Ten una tarjeta de crédito para Supabase, Render y Vercel.
3. **Genera los secretos.** En tu PC, abre PowerShell en la carpeta de Abasto y corre:

   ```
   uv run python -m infra.produccion.secretos --carpeta $HOME\Documents\abasto-secretos
   ```

   Quedan dos archivos en `Documentos\abasto-secretos`:
   - `secretos-produccion.txt` [SECRETO]: todos los valores, agrupados por dónde se pegan.
   - `roles-supabase.sql`: lo pegas en Supabase en el paso 3 (no trae claves, solo sus huellas).

   Córrelo **una sola vez**. Si lo corres de nuevo salen valores distintos y tendrías que repegar todo.

---

## 1. Cloudflare: cuenta y dominio (20 minutos + espera)

1. Entra a <https://dash.cloudflare.com/sign-up>, crea la cuenta y activa la 2FA (*My Profile → Authentication*).
2. **Comprar `abasto-app.com`:** en el menú izquierdo *Domain Registration → Register Domains* → escribe `abasto-app.com` →
   *Purchase*. Repite si quieres `abastoapp.com` (opcional, ~10,5 USD/año).
3. **`abasto-app.cl`** se compra en <https://www.nic.cl> (Cloudflare no vende `.cl`). Después, en Cloudflare: *Add a domain* →
   `abasto-app.cl` → plan **Free** → Cloudflare te muestra dos *nameservers* (algo como `ana.ns.cloudflare.com`). En NIC Chile,
   en tu dominio → *Servidores de nombre (DNS)* → reemplaza los que hay por esos dos → guardar. Tarda de minutos a 24 horas.
4. **Redirigir `.cl` (y `abastoapp.com`) a `abasto-app.com`:** en Cloudflare abre `abasto-app.cl` → *DNS → Records → Add
   record*: tipo `A`, nombre `@`, IPv4 `192.0.2.1`, nube **naranja** (Proxied) → *Save*; otro igual con nombre `www`. Luego
   *Rules → Redirect Rules → Create rule* → plantilla *Redirect from root to …* o a mano: *All incoming requests* → *Dynamic*
   `concat("https://abasto-app.com", http.request.uri.path)`, código `301`, marca *Preserve query string* → *Deploy*.
5. Los registros de `abasto-app.com` los agregas en los pasos 5, 6 y 7 (Render, Vercel, Resend). **Importante:** los registros que
   apuntan a Vercel y Render van con la nube **gris** (*DNS only*), para que ellos emitan su certificado y vean la IP real.

---

## 2. Sentry: avisos de errores (10 minutos)

La API se niega a arrancar en producción sin Sentry.

1. <https://sentry.io/signup/> → plan **Developer** (gratis) → 2FA.
2. *Projects → Create Project* → plataforma **FastAPI** → nombre `abasto-api` → copia el **DSN** [SECRETO] (empieza con `https://`).
3. Otra vez *Create Project* → **Next.js** → `abasto-web` → copia su DSN.
4. *Settings → Alerts*: deja la alerta por defecto («a new issue») que te manda un correo.

---

## 3. Supabase: la base de datos (30 minutos)

1. <https://supabase.com/dashboard/sign-up> → crea la cuenta → 2FA (*Account → Security*).
2. *New organization* → plan **Pro** (25 USD/mes; trae respaldo diario de 7 días y no se pausa).
3. *New project*: nombre `abasto-produccion`, **Region: East US (North Virginia)**, contraseña de base: aprieta *Generate a
   password* y guárdala [SECRETO] en tu gestor (es la de `postgres`; Abasto no la usa, pero te sirve para emergencias). *Create*.
4. Cuando termine de crearse:
   - *Project Settings → General*: copia el **Reference ID** (algo como `abcdxyzabcdxyzabcd`). Es tu `<REF>`.
   - Arriba aprieta **Connect** → pestaña *Session pooler*: mira el servidor (algo como `aws-0-us-east-1.pooler.supabase.com`).
     La parte del medio (`us-east-1`) es tu `<REGION>`. Si dice `aws-1-...`, cambia también eso en las URL.
5. **Crear los roles de Abasto:** menú izquierdo *SQL Editor* → *New query* → abre `roles-supabase.sql` con el Bloc de notas,
   copia **todo**, pégalo y aprieta **Run**. Debe decir *Success. No rows returned*. Si dice «superusuario» o «CREATE», para
   y avisa a quien te ayuda con el código.
6. **Seguridad del proyecto:**
   - *Project Settings → Data API*: **apaga** *Enable Data API* (Abasto no la usa; así nadie entra por ahí). *Save*.
   - *Project Settings → Database → SSL Configuration*: activa **Enforce SSL on incoming connections**.
   - En esa misma sección aprieta **Download certificate**. Guarda el archivo (`prod-ca-2021.crt` o parecido) en
     `Documentos\abasto-secretos`. No es secreto, pero lo vas a pegar en Render y Vercel.
   - *Project Settings → Database → Connection pooling*: deja *Pool Size* en el valor por defecto. **No uses** el puerto 6543
     (modo transacción): Abasto usa el **modo sesión, puerto 5432**, porque el trabajador escucha avisos de la base
     (`LISTEN/NOTIFY`) y la API fija la empresa activa en cada conexión.
7. **Completar las URL:** abre `secretos-produccion.txt` y reemplaza en **todas** las líneas `<REF>` por tu Reference ID y
   `<REGION>` por tu región (Bloc de notas → *Editar → Reemplazar*). Guarda.

---

## 4. Respaldo propio en Cloudflare R2 (20 minutos)

Supabase guarda 7 días. Además Abasto hace cada noche una copia **cifrada** fuera de Supabase (detalle técnico en
`docs/operacion/respaldos.md`).

1. Cloudflare → *R2 Object Storage* → *Purchase R2* (gratis hasta 10 GB; pide tarjeta) → *Create bucket* → nombre
   `abasto-respaldos`, ubicación *Eastern North America* → *Create*.
2. En el bucket → *Settings*:
   - *Bucket lock rules → Add rule*: prefijo `bd/`, retener **30 días** (nadie puede borrar ni pisar un respaldo antes).
   - *Object lifecycle rules → Add rule*: borrar objetos de más de **35 días**.
3. *R2 → Manage API tokens → Create API token*: permiso **Object Read & Write**, solo el bucket `abasto-respaldos` → copia
   *Access Key ID* [SECRETO], *Secret Access Key* [SECRETO] y el *endpoint* (`https://<cuenta>.r2.cloudflarestorage.com`).
   Nota: R2 no ofrece una credencial que **solo escriba** (lo que pide RF-OPS-007.CA4); el bloqueo de 30 días cubre el
   borrado. Si quieres cumplirlo al pie de la letra, usa AWS S3 como dice `respaldos.md` (~1 USD/mes).
4. La pareja de claves del cifrado: en PowerShell, en la carpeta de Abasto,
   `powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo generar-claves`.
   `RESPALDO_CLAVE_PUBLICA` va a Render (paso 5). `RESPALDO_CLAVE_PRIVADA` [SECRETO] va **solo** a tu gestor y a un pendrive
   guardado: sin ella no se restaura nada, y **nunca** va a Render.

---

## 5. Render: la API y el trabajador (40 minutos)

1. <https://dashboard.render.com/register> → entra con tu cuenta de GitHub → 2FA (*Account Settings → Security*). Plan del
   espacio de trabajo: **Hobby** basta (pagas solo los servicios).
2. *New → Blueprint* → conecta el repositorio de Abasto → rama `main` → **Blueprint file path**: `infra/render.produccion.yaml`
   → *Apply*. Render crea tres cosas: `abasto-api`, `abasto-trabajador` y `abasto-respaldo`, en **Virginia**, plan **Starter**.
   Te va a pedir los valores marcados *sync: false*; puedes dejarlos vacíos y completarlos en el punto 4.
3. **Certificado de Supabase** (en `abasto-api`, en `abasto-trabajador` y en `abasto-respaldo`): abre el servicio →
   *Environment → Secret Files → Add Secret File* → nombre **exacto** `supabase-ca.crt` → contenido: abre el `.crt` del paso 3.6
   con el Bloc de notas y pega todo (desde `-----BEGIN CERTIFICATE-----` hasta `-----END CERTIFICATE-----`) → *Save*.
4. **Variables** [SECRETO]. *Env Groups → abasto-produccion-comun → Edit*. Pega cada una desde la sección «RENDER > grupo» de tu
   archivo (incluye `ABASTO_ENLACES_CLAVE`, que firma los enlaces del proveedor y es distinta de `CURSOR_CLAVE_HMAC`: la API no
   arranca en producción sin ella o si son iguales), más estas:

   | Variable | Qué pegar |
   | --- | --- |
   | `SENTRY_DSN_API` | DSN de `abasto-api` (paso 2) |
   | `ABASTO_WEB_URL` | `https://abasto-app.com` |
   | `ABASTO_CORREO_REMITENTE` | `Abasto <no-responder@envios.abasto-app.com>` |
   | `CORREO_CLAVE_TRABAJADOR` | Clave de Resend del paso 7 («trabajador») |
   | `ANTHROPIC_API_KEY` | Clave del paso 9 |
   | `ABASTO_CANALES_PROVEEDOR`, `WHATSAPP_*`, `TEAMS_*` | **Vacías** por ahora (ver `activar-whatsapp.md`) |

   En el servicio `abasto-api` → *Environment*: las de «RENDER > abasto-api», más `ABASTO_WEB_ORIGEN` =
   `https://abasto-app.com` y `ABASTO_WEB_JWKS_URL` = `https://abasto-app.com/api/auth/jwks`.

   En `abasto-respaldo` → *Environment*: las de «RENDER > abasto-respaldo», `RESPALDO_CLAVE_PUBLICA` (paso 4.4),
   `RESPALDO_DESTINO` = `s3://abasto-respaldos/bd`, `RESPALDO_S3_ENDPOINT` = endpoint de R2, `AWS_ACCESS_KEY_ID` y
   `AWS_SECRET_ACCESS_KEY` de R2, y cambia `AWS_DEFAULT_REGION` a `auto`.

   **Nunca agregues** `ABASTO_OAUTH_SIMULADO`, `ABASTO_ABASTIN_SIMULADO`, `ABASTO_BUZON_DIR` ni `BD_ADMIN_URL`: son solo para tu
   PC. El código se niega a usarlos en producción.
5. **Primer despliegue:** en `abasto-api` → *Manual Deploy → Deploy latest commit*. Antes de publicar, Render corre las
   migraciones (crea las tablas). Si fallan, la versión no se publica. Después despliega `abasto-trabajador` igual. Los
   despliegues son siempre manuales (así nada sale a producción sin que lo decidas).
6. **Dominio de la API:** `abasto-api` → *Settings → Custom Domains → Add* → `api.abasto-app.com`. Render muestra un
   registro `CNAME` (algo como `abasto-api.onrender.com`). En Cloudflare → `abasto-app.com` → *DNS → Add record*: tipo `CNAME`,
   nombre `api`, destino ese valor, nube **gris** → *Save*. Vuelve a Render y aprieta *Verify*.
7. Prueba: abre `https://api.abasto-app.com/api/v1/salud` en el navegador; debe abrir sin error (código 200). Y
   `https://api.abasto-app.com/api/v1/salud/lista` dice si la base está al día.
8. Avisos de Render: *Account Settings → Notifications* → marca *Deploy failed* y *Service unhealthy* por correo.

---

## 6. Vercel: la web (30 minutos)

1. <https://vercel.com/signup> → entra con GitHub → 2FA → plan **Pro** (20 USD/mes).
2. *Add New → Project* → importa el repositorio de Abasto:
   - **Root Directory**: `apps/web` (aprieta *Edit* y elige la carpeta).
   - **Framework Preset**: Next.js. Build e Install: deja los que propone.
   - Antes de *Deploy*, abre *Environment Variables* y pega (ambiente **Production**) [SECRETO]:

   | Variable | Qué pegar |
   | --- | --- |
   | `ABASTO_AMBIENTE` | `produccion` |
   | `BETTER_AUTH_URL` | `https://abasto-app.com` |
   | `BETTER_AUTH_SECRET`, `BD_WEB_URL`, `ABASTO_IP_CLAVE_WEB` | Sección «VERCEL» de tu archivo (la `ABASTO_IP_CLAVE_WEB` es la misma de Render) |
   | `BD_WEB_CA` | El contenido completo del `.crt` de Supabase |
   | `API_URL` | `https://api.abasto-app.com` |
   | `ABASTO_CORREO_PROVEEDOR` | `resend` |
   | `CORREO_CLAVE_WEB` | Clave de Resend «web» (paso 7; distinta de la del trabajador) |
   | `ABASTO_CORREO_REMITENTE` | `Abasto <no-responder@envios.abasto-app.com>` |
   | `ABASTO_WEB_IP_CABECERA` | `x-forwarded-for` (Vercel la pisa con la IP del visitante; `ip_proxy.ts` exige un solo valor) |
   | `NEXT_PUBLIC_SENTRY_DSN` | DSN de `abasto-web` |
   | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Del paso 8 |

   **No pongas** `ABASTO_VERSION` (la fija cada despliegue), `ABASTO_2FA_OBLIGATORIA` (vacía = segunda clave obligatoria para
   administradores) ni `ABASTO_OAUTH_SIMULADO` (la web no arranca si la ve fuera de tu PC).
3. *Project Settings → Functions → Function Region*: **Washington, D.C. (iad1)** (ya viene en `apps/web/vercel.json`).
4. El repositorio tiene los despliegues automáticos apagados (`apps/web/vercel.json`). Para publicar: *Deployments → Create
   Deployment* → rama `main` → *Create*.
5. **Dominio:** *Project Settings → Domains → Add* → `abasto-app.com`; agrega también `www.abasto-app.com` y elige
   *Redirect to abasto-app.com*. Vercel muestra los registros: en Cloudflare agrega tipo `A`, nombre `@`, valor la IP que diga
   Vercel (hoy `76.76.21.21`), y `CNAME` `www` → `cname.vercel-dns.com`; ambos con nube **gris**.

---

## 7. Resend: correos (20 minutos + espera)

Detalle en `docs/operacion/correo-dominio.md`; aquí con los nombres de producción.

1. <https://resend.com/signup> → 2FA → plan **Free**.
2. *Domains → Add Domain* → `envios.abasto-app.com` → región **North Virginia (us-east-1)**.
3. Resend muestra 3 o 4 registros (TXT de SPF, TXT de DKIM `resend._domainkey…`, MX). En Cloudflare → `abasto-app.com` → *DNS →
   Add record*, copia cada uno **tal cual** (nube gris; en Cloudflare el *Name* va sin `.abasto-app.com` al final).
4. Agrega además el DMARC: tipo `TXT`, nombre `_dmarc`, valor `v=DMARC1; p=none; rua=mailto:<tu correo>`.
5. En Resend aprieta *Verify DNS Records* hasta que diga **Verified**.
6. *API Keys → Create API Key* dos veces, permiso **Sending access**, dominio `envios.abasto-app.com`:
   - `abasto-web` [SECRETO] → va en Vercel como `CORREO_CLAVE_WEB`.
   - `abasto-trabajador` [SECRETO] → va en Render como `CORREO_CLAVE_TRABAJADOR`.

---

## 8. Google Cloud: «Entrar con Google» (20 minutos)

Detalle en `docs/operacion/entrar-con-google-y-microsoft.md`.

1. <https://console.cloud.google.com> → crea el proyecto `abasto` → *APIs & Services → OAuth consent screen* → *External* →
   nombre «Abasto», correo de soporte, dominio autorizado `abasto-app.com`, enlaces a privacidad y términos.
2. *Credentials → Create Credentials → OAuth client ID* → *Web application*:
   - *Authorized JavaScript origins*: `https://abasto-app.com`
   - *Authorized redirect URIs*: `https://abasto-app.com/api/auth/callback/google`
3. Copia *Client ID* y *Client secret* [SECRETO] → Vercel (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`) → vuelve a desplegar la web.
4. *OAuth consent screen → Publish app* para salir del modo de prueba.

Microsoft (opcional, más adelante): redirección `https://abasto-app.com/api/auth/callback/microsoft`, mismo documento.

---

## 9. Anthropic: Abastín (10 minutos)

1. <https://console.anthropic.com> → entra → 2FA.
2. *Settings → Billing*: agrega créditos y en *Spend limits* pon un **tope mensual** (por ejemplo 30 USD). Abasto además
   tiene su propio tope por empresa.
3. *API Keys → Create Key* → nombre `abasto-produccion` [SECRETO] → pégala en Render, grupo `abasto-produccion-comun`, como
   `ANTHROPIC_API_KEY` → vuelve a desplegar API y trabajador.

---

## 10. Monitoreo gratis (10 minutos)

1. <https://uptimerobot.com> → cuenta **Free** → *Add New Monitor*:
   - HTTP(s), `https://api.abasto-app.com/api/v1/salud`, cada 5 minutos.
   - HTTP(s), `https://api.abasto-app.com/api/v1/salud/trabajador` (avisa si el trabajador se cae).
   - HTTP(s), `https://abasto-app.com`.
   - *Alert contacts*: tu correo (y la app de UptimeRobot en el teléfono, gratis).
2. Render ya reinicia la API si `/api/v1/salud` deja de responder y te avisa (paso 5.8). Sentry te avisa de errores.

---

## 11. Lista de verificación final

Marca cada una. Si alguna falla, no invites pilotos todavía.

- [ ] `https://abasto-app.com` abre con candado y `https://abasto-app.cl` te lleva ahí.
- [ ] `https://api.abasto-app.com/api/v1/salud` y `/api/v1/salud/lista` responden bien.
- [ ] Creas una cuenta con tu correo real y **llega el correo** de confirmación (revisa *Mostrar original*: SPF, DKIM y DMARC = PASS).
- [ ] Entras con **Google** con una cuenta real.
- [ ] Activas tu **segunda clave** (la pide el panel de administrador).
- [ ] Le preguntas algo a **Abastín** y responde (en Anthropic → *Usage* aparece el consumo).
- [ ] En Render → `abasto-respaldo` → **Trigger Run**: termina bien y en R2 aparecen los archivos del día. Al día siguiente
      revisa que corrió solo.
- [ ] En Supabase → *Database → Backups* aparece la copia diaria.
- [ ] UptimeRobot muestra los tres monitores en verde.
- [ ] Haces el primer **simulacro de restauración** (`respaldos.md`) antes del primer piloto.
- [ ] Anotaste en `docs/operacion/secretos.md` la fecha de 2FA de cada cuenta y **borraste** `secretos-produccion.txt` (ya
      está en tu gestor).

---

## Para quien ayuda con el código

- Configuración: `infra/render.produccion.yaml` (Blueprint), `apps/web/vercel.json` (región `iad1`, despliegue manual),
  `infra/docker/*.Dockerfile` (alternativa fuera de Render/Vercel).
- `infra/produccion/secretos.py` genera los secretos y `roles-supabase.sql` (equivalente a `infra/sql/roles.sql`, que exige psql;
  `test_produccion.py` comprueba que la tabla de roles es la misma). Incluye además `ALTER ROLE abasto_auth SET search_path =
  better_auth`, por si Supavisor no reenvía la opción de arranque `-c search_path` que usa la web.
- `infra/produccion/revisar_entorno.py {api|trabajador|web} archivo.env` revisa un juego de variables sin mostrar valores.
- TLS: la API, el trabajador y el respaldo usan `sslmode=verify-full` con `PGSSLROOTCERT=/etc/secrets/supabase-ca.crt` (Secret
  File de Render). La web usa `BD_WEB_CA` (texto PEM) en `apps/web/src/lib/auth/ssl_bd.ts`, porque en Vercel no hay archivos.
- Conexiones: pooler de Supabase en **modo sesión (5432)** para todo. Procrastinate necesita `LISTEN/NOTIFY` y la API usa ajustes
  de sesión, así que el modo transacción (6543) no sirve. Alternativa: conexión directa `db.<REF>.supabase.co`, que es solo IPv6
  salvo con el complemento IPv4 de Supabase (~4 USD/mes); Render no sale por IPv6.
- Extensiones: las migraciones no crean ninguna; basta el Postgres de Supabase tal cual. RLS y las funciones `SECURITY DEFINER`
  (dueño `abasto_puerta`) no necesitan superusuario; lo prueba `infra/local/pruebas/test_migrar_como_supabase.py` en un clúster
  local con un administrador sin SUPERUSER, como el `postgres` de Supabase.
- IP real: Render agrega la del visitante al final de `X-Forwarded-For` (`ABASTO_IP_SALTOS=1`); Vercel escribe
  `x-forwarded-for`. La web firma la IP hacia la API con `ABASTO_IP_CLAVE_WEB`.
- Cookies: la web queda en un solo host (`abasto-app.com`); Better Auth usa cookies `Secure` con prefijo `__Secure-` bajo
  https y no hace falta compartirlas con `api.`: la API valida el JWT con `ABASTO_WEB_JWKS_URL` y solo acepta `ABASTO_WEB_ORIGEN`.
- Pendientes que solo se cierran con cuentas: filas `pendiente_cuentas` de `verificaciones-arranque.md` (`V-SUPA-LISTEN`,
  `V-SUPA-VERIFY-FULL`, Blueprint, CLI de Vercel).
