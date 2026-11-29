# Poner Abasto en internet, paso a paso

Para el fundador. No hace falta saber programar: cada paso dice qué abrir, qué botón apretar, qué copiar y dónde pegarlo.
Los nombres de botones van en inglés porque así aparecen en cada sitio (pueden cambiar un poco con el tiempo).

**Cómo queda armado**

| Pieza | Dónde vive | Dirección |
| --- | --- | --- |
| La web (lo que ve la gente) | Vercel | `https://abastoapp.cl` (y `www.abastoapp.cl` redirige ahí) |
| La API y el trabajador (cálculos, correos, Abastín) | Render | `https://api.abastoapp.cl` |
| La base de datos | Supabase (Virginia, EE. UU.) | — |
| Correos | Resend con el dominio `abastoapp.cl`: `avisos@` (cuenta), `abastin@` (Abastín), `pedidos@` (OC, «<Empresa> vía Abasto»), `facturacion@`; responder a `soporte@` | — |
| Dominio y DNS | NIC Chile (registro) + Cloudflare (DNS) | `abastoapp.cl` |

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
| Cloudflare | DNS gratis; R2 para respaldos gratis hasta 10 GB | ~1 |
| NIC Chile | `abastoapp.cl` ~CLP 10.000 al **año** | ~1 |
| Sentry | Developer (gratis) | 0 |
| UptimeRobot | Free | 0 |
| Anthropic (Abastín) | Por uso; pon un tope (paso 9) | 5–30 |
| **Total** |  | **~65–90** |

**Primero, gratis.** La primera salida a internet usa planes gratis (Render Free, Vercel Hobby, Supabase Free): costo 0 salvo
el dominio y Abastín. Ver «Prueba con planes gratis» al final; los pasos 1, 2, 3, 7, 8, 9 y 10 son los mismos.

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
2. **El dominio `abastoapp.cl` ya está comprado** en NIC Chile y **ya está delegado a Cloudflare** (nameservers
   `armfazh.ns.cloudflare.com` y `brenna.ns.cloudflare.com`). En Cloudflare debe aparecer `abastoapp.cl` como *Active*
   (plan **Free**); si dice *Pending*, espera (hasta 24 horas). No hay que comprar nada más.
3. Más adelante, si quieres, puedes comprar `abastoapp.com` (en Cloudflare, *Domain Registration → Register Domains*,
   ~10,5 USD/año) y redirigirlo a `https://abastoapp.cl` con una *Redirect Rule* `301`.
4. Los registros de `abastoapp.cl` los agregas en los pasos 5, 6 y 7 (Render, Vercel, Resend). **Importante:** los registros que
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
   - Arriba aprieta **Connect** → pestaña *Session pooler*: mira el servidor (algo como `aws-1-us-east-1.pooler.supabase.com`).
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
   | `ABASTO_WEB_URL` | `https://abastoapp.cl` |
   | `ABASTO_CORREO_REMITENTE` | `Abasto <avisos@abastoapp.cl>` |
   | `ABASTO_CORREO_RESPONDER_A`, `ABASTO_CORREO_REMITENTE_ABASTIN`, `ABASTO_CORREO_REMITENTE_FACTURACION`, `ABASTO_CORREO_PEDIDOS` | Ya vienen en el blueprint: `soporte@abastoapp.cl`, `Abastín de Abasto <abastin@abastoapp.cl>`, `Abasto <facturacion@abastoapp.cl>`, `pedidos@abastoapp.cl` (la OC sale como «<Empresa> vía Abasto <pedidos@…>» y responde al comprador) |
   | `CORREO_CLAVE_TRABAJADOR` | Clave de Resend del paso 7 («trabajador») |
   | `ANTHROPIC_API_KEY` | Clave del paso 9 (solo si Abastín usa Claude) |
   | `ABASTO_IA_PROVEEDOR`, `ABASTO_IA_MODELO`, `GEMINI_API_KEY`, `ABASTO_GEMINI_MODO`, `ABASTO_GEMINI_EMPRESAS_SIMULADAS` | Vacías = Claude; para Gemini, paso 9 bis |
   | `ABASTO_CANALES_PROVEEDOR`, `WHATSAPP_*`, `TEAMS_*` | **Vacías** por ahora (ver `activar-whatsapp.md`) |

   En el servicio `abasto-api` → *Environment*: las de «RENDER > abasto-api», más `ABASTO_WEB_ORIGEN` =
   `https://abastoapp.cl` y `ABASTO_WEB_JWKS_URL` = `https://abastoapp.cl/api/auth/jwks`.

   En `abasto-respaldo` → *Environment*: las de «RENDER > abasto-respaldo», `RESPALDO_CLAVE_PUBLICA` (paso 4.4),
   `RESPALDO_DESTINO` = `s3://abasto-respaldos/bd`, `RESPALDO_S3_ENDPOINT` = endpoint de R2, `AWS_ACCESS_KEY_ID` y
   `AWS_SECRET_ACCESS_KEY` de R2, y cambia `AWS_DEFAULT_REGION` a `auto`.

   **Nunca agregues** `ABASTO_OAUTH_SIMULADO`, `ABASTO_ABASTIN_SIMULADO`, `ABASTO_BUZON_DIR` ni `BD_ADMIN_URL`: son solo para tu
   PC. El código se niega a usarlos en producción.
5. **Primer despliegue:** en `abasto-api` → *Manual Deploy → Deploy latest commit*. Antes de publicar, Render corre las
   migraciones (crea las tablas). Si fallan, la versión no se publica. Después despliega `abasto-trabajador` igual. Los
   despliegues son siempre manuales (así nada sale a producción sin que lo decidas).
6. **Dominio de la API:** `abasto-api` → *Settings → Custom Domains → Add* → `api.abastoapp.cl`. Render muestra un
   registro `CNAME` (algo como `abasto-api.onrender.com`). En Cloudflare → `abastoapp.cl` → *DNS → Add record*: tipo `CNAME`,
   nombre `api`, destino ese valor, nube **gris** → *Save*. Vuelve a Render y aprieta *Verify*.
7. Prueba: abre `https://api.abastoapp.cl/api/v1/salud` en el navegador; debe abrir sin error (código 200). Y
   `https://api.abastoapp.cl/api/v1/salud/lista` dice si la base está al día.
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
   | `BETTER_AUTH_URL` | `https://abastoapp.cl` |
   | `BETTER_AUTH_SECRET`, `BD_WEB_URL`, `ABASTO_IP_CLAVE_WEB` | Sección «VERCEL» de tu archivo (la `ABASTO_IP_CLAVE_WEB` es la misma de Render) |
   | `BD_WEB_CA` | El contenido completo del `.crt` de Supabase |
   | `API_URL` | `https://api.abastoapp.cl` |
   | `ABASTO_CORREO_PROVEEDOR` | `resend` |
   | `CORREO_CLAVE_WEB` | Clave de Resend «web» (paso 7; distinta de la del trabajador) |
   | `ABASTO_CORREO_REMITENTE` | `Abasto <avisos@abastoapp.cl>` |
   | `ABASTO_CORREO_RESPONDER_A` | `soporte@abastoapp.cl` (el «responder a» de los correos de cuenta; vacía usa el mismo) |
   | `ABASTO_WEB_IP_CABECERA` | `x-forwarded-for` (Vercel la pisa con la IP del visitante; `ip_proxy.ts` exige un solo valor) |
   | `NEXT_PUBLIC_SENTRY_DSN` | DSN de `abasto-web` (qué hace y cómo comprobarlo: [sentry-web.md](sentry-web.md)) |
   | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Del paso 8 |
   | `ABASTO_WHATSAPP_AYUDA` | El WhatsApp de ayuda, solo dígitos con código de país (por ejemplo `56912345678`). Pon un número que alguien atienda: queda a la vista en el enlace «¿Necesitas ayuda? Escríbenos por WhatsApp». Si la dejas vacía, esa ayuda no aparece (el revisor lo avisa) |

   Agrega también `ABASTO_2FA_OBLIGATORIA` = `no`: desde el 28-11-2026 la segunda clave es **voluntaria** (decisión del
   fundador: obligarla frenaba el alta de los Administradores nuevos, que se quedaban en esa pantalla antes de ver qué comprar).
   Cada persona la activa cuando quiere en *Mi perfil → Segunda clave (opcional)*. Va con el **mismo valor** en Vercel y en
   Render (ya viene escrita en `infra/render.prueba.yaml`, `infra/render.yaml` e `infra/render.produccion.yaml`): la web y la
   API la leen las dos, y si una dice `si` y la otra `no`, la API rechaza lo que la web dejó pasar. Vacía también vale `no`, y
   `infra/produccion/revisar_entorno.py` acepta `si`, `no` o vacía.

   **No pongas** `ABASTO_VERSION` (la fija cada despliegue) ni `ABASTO_OAUTH_SIMULADO` (la web no arranca si la ve fuera de tu PC).
3. *Project Settings → Functions → Function Region*: **Washington, D.C. (iad1)** (ya viene en `apps/web/vercel.json`).
4. El repositorio tiene los despliegues automáticos apagados (`apps/web/vercel.json`). Para publicar: *Deployments → Create
   Deployment* → rama `main` → *Create*.
5. **Dominio:** *Project Settings → Domains → Add* → `abastoapp.cl`; agrega también `www.abastoapp.cl` y elige
   *Redirect to abastoapp.cl*. Vercel muestra los registros: en Cloudflare agrega tipo `A`, nombre `@`, valor la IP que diga
   Vercel (hoy `76.76.21.21`), y `CNAME` `www` → `cname.vercel-dns.com`; ambos con nube **gris**.

---

## 7. Resend: correos (20 minutos + espera)

Detalle en `docs/operacion/correo-dominio.md`; aquí con los nombres de producción.

1. <https://resend.com/signup> → 2FA → plan **Free**.
2. *Domains → Add Domain* → `abastoapp.cl` (la raíz) → región **North Virginia (us-east-1)**.
3. En Cloudflare → `abastoapp.cl` → *DNS → Add record*, copia **tal cual** los registros que muestra Resend, todos con nube
   **gris** (*DNS only*; en Cloudflare el *Name* va sin `.abastoapp.cl` al final):
   - `TXT` `resend._domainkey` (DKIM).
   - `CNAME` `rsend` y `CNAME` `send` (seguimiento y rebotes/SPF de Resend; si Resend muestra para `send` un `MX` y un `TXT`
     en vez del `CNAME`, copia esos).
   - **No agregues** un `MX` en la raíz (`@`) para Resend: la raíz queda para Cloudflare Email Routing.
   - Cloudflare → `abastoapp.cl` → *Email → Email Routing*: activa y crea las reglas `contacto@abastoapp.cl`,
     `soporte@abastoapp.cl` e `ignacio.calderon@abastoapp.cl` → Gmail del fundador (Cloudflare agrega sus propios MX y SPF
     en la raíz). `avisos@`, `abastin@`, `pedidos@` y `facturacion@` solo envían.
4. Agrega además el DMARC: tipo `TXT`, nombre `_dmarc`, valor `v=DMARC1; p=none; rua=mailto:soporte@abastoapp.cl`.
5. En Resend aprieta *Verify DNS Records* hasta que diga **Verified**.
6. *API Keys → Create API Key* dos veces, permiso **Sending access**, dominio `abastoapp.cl`:
   - `abasto-web` [SECRETO] → va en Vercel como `CORREO_CLAVE_WEB`.
   - `abasto-trabajador` [SECRETO] → va en Render como `CORREO_CLAVE_TRABAJADOR`.

---

## 8. Google Cloud: «Entrar con Google» (20 minutos)

Detalle en `docs/operacion/entrar-con-google-y-microsoft.md`.

1. <https://console.cloud.google.com> → crea el proyecto `abasto` → *APIs & Services → OAuth consent screen* → *External* →
   nombre «Abasto», correo de soporte, dominio autorizado `abastoapp.cl`, enlaces a privacidad y términos.
2. *Credentials → Create Credentials → OAuth client ID* → *Web application*:
   - *Authorized JavaScript origins*: `https://abastoapp.cl`
   - *Authorized redirect URIs*: `https://abastoapp.cl/api/auth/callback/google`
3. Copia *Client ID* y *Client secret* [SECRETO] → Vercel (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`) → vuelve a desplegar la web.
4. *OAuth consent screen → Publish app* para salir del modo de prueba.

Microsoft (opcional, más adelante): redirección `https://abastoapp.cl/api/auth/callback/microsoft`, mismo documento.

---

## 9. Anthropic: Abastín (10 minutos)

1. <https://console.anthropic.com> → entra → 2FA.
2. *Settings → Billing*: agrega créditos y en *Spend limits* pon un **tope mensual** (por ejemplo 30 USD). Abasto además
   tiene su propio tope por empresa.
3. *API Keys → Create Key* → nombre `abasto-produccion` [SECRETO] → pégala en Render, grupo `abasto-produccion-comun`, como
   `ANTHROPIC_API_KEY` → vuelve a desplegar API y trabajador.

---

## 9 bis. Gemini en vez de Claude (opcional)

Abastín usa la IA que digan estas variables. **Vacías = Claude**, como siempre. Las mismas en la API y el trabajador:

| Variable | Valor |
|---|---|
| `ABASTO_IA_PROVEEDOR` | `claude` (o vacía) o `gemini` |
| `ABASTO_IA_MODELO` | vacía = `claude-sonnet-5-5` o `gemini-3.8-flash`. También: `claude-opus-5-5`, `gemini-3.6-flash`, `gemini-3.5-flash-lite` |
| `ANTHROPIC_API_KEY` | Solo si el proveedor es Claude (paso 9) |
| `GEMINI_API_KEY` | Solo si el proveedor es Gemini [SECRETO] |
| `ABASTO_GEMINI_MODO` | Obligatoria con Gemini: `pagado` (confirmas que el proyecto de la clave tiene facturación activa; todas las empresas) o `solo_simulados` (cuota gratis; solo las empresas de la lista) |
| `ABASTO_GEMINI_EMPRESAS_SIMULADAS` | Solo con `solo_simulados`: los ids de las empresas de prueba, separados por comas |

- Un proveedor o modelo que no está en la lista, o la clave que falta: la API arranca igual y Abastín dice que no está disponible
  por ahora; el registro nombra la variable con el problema, nunca su valor. Otro modelo no se acepta hasta anotar su precio en
  `apps/api/src/abasto_api/abastin/precios.py`: sin precio no hay tope.
- Antes de pegar las variables: `uv run python -m infra.produccion.revisar_entorno api <archivo>` exige la clave del elegido.
- Para volver a Claude: `ABASTO_IA_PROVEEDOR=claude`, `ABASTO_IA_MODELO` vacía, y vuelve a desplegar.
- Antes de cambiar, corre el examen en tu equipo con tu clave (cuesta plata, nunca corre en CI):
  `powershell -File infra/local/py.ps1 -m infra.examen_ia.examen --confirmo-gasto --tope-usd 1` (con cuota gratis,
  `--pausa-segundos 15`). Cambiar de modelo exige pasar la evaluación (05 RF-ABA-121); este examen es la base, no la reemplaza.

**Precios** (USD por millón de tokens; entrada / salida con razonamiento / lectura de caché), página oficial, 24-11-2026:

| Modelo | Hasta 31-12-2026 | Desde 01-01-2027 |
|---|---|---|
| `gemini-3.8-flash` y `gemini-3.6-flash` | 0,75 / 3,75 / 0,075 | 1,50 / 7,50 / 0,15 |
| `gemini-3.5-flash-lite` | 0,30 / 2,50 / 0,03 | igual |

Antes de cada llamada Abastín aparta del tope lo más que puede costar (un token por byte enviado y toda la salida permitida, al
precio de un modelo sin precio conocido, por si responde otra versión) y si no cabe no llama: una conversación nueva aparta cerca de
0,13 USD con Claude y 0,23 con `gemini-3.8-flash`, que vuelven al terminar salvo lo usado. Si ni una nueva cabe, el tope del mes se
alcanzó: avisa a los Administradores y bloquea. Si cabría sin otra pregunta en curso, o en una conversación nueva, solo lo dice. Un
tope del plan menor que eso deja a Abastín sin responder. Una llamada enviada sin respuesta se cuenta al máximo y no se repite; una
que no se cobró (sin conexión, 429, Claude 5xx, Gemini 503) se reintenta hasta 2 veces. Cada pregunta tiene 180 segundos en total.

El tope por empresa cuenta estos precios aunque la clave sea gratis. `gemini-2.5-flash` no se ofrece: Google lo da por obsoleto.

### Probar en producción con la cuota gratis y datos inventados

Con `ABASTO_GEMINI_MODO=solo_simulados` solo las empresas de la lista usan Gemini. A cualquier otra Abastín le responde que no está
disponible antes de leer su conversación y sin enviar nada; vale la empresa de la sesión, no lo que pida el navegador. Sin modo, con
otro valor, o con la lista vacía o con algo que no es un id, ninguna empresa usa Gemini y la API arranca igual. La lista dice qué
empresa puede usarlo, no qué datos tiene: no cargues datos reales en ella ni invites a clientes.

1. Crea en Abasto una empresa solo para la prueba y carga datos inventados.
2. Copia su id (UUID): en el editor SQL de Supabase, `SELECT id, nombre_fantasia FROM abasto.empresa ORDER BY nombre_fantasia;`.
3. Render → grupo `abasto-produccion-comun` (con `render.prueba.yaml`, el servicio `abasto-api`) → *Environment*:
   `ABASTO_IA_PROVEEDOR` = `gemini`, `ABASTO_IA_MODELO` vacía, `GEMINI_API_KEY` = tu clave [SECRETO], `ABASTO_GEMINI_MODO` =
   `solo_simulados`, `ABASTO_GEMINI_EMPRESAS_SIMULADAS` = el id del paso 2 (varios: separados por comas, sin comillas ni una coma al
   final).
4. *Save, rebuild, and deploy* y espera a que `/api/v1/salud` responda.
5. Entra con esa empresa y pregúntale algo a Abastín. Después entra con otra empresa: debe decir que no está disponible. Si la de la
   lista tampoco responde, el registro de la API nombra la variable con el problema.
6. Para terminar, borra la empresa de la lista, o vuelve a Claude. Pasa a `pagado` solo tras completar la lista de privacidad que
   sigue: desde ese momento todas las empresas mandan sus datos a Google.

### Privacidad: revisar antes de usar datos reales

Con la cuota **gratis** solo se usan datos inventados. Según los términos de Google (vigentes desde el 23-03-2026), lo que se envía
sin pagar sirve para mejorar sus productos, lo pueden leer personas, y Google pide no mandar información sensible, confidencial ni
personal. En el plan de pago no se usa para mejorar productos y rige su acuerdo de tratamiento de datos.

- [ ] La clave es de un proyecto de Google Cloud **con facturación activa** (es lo que Google considera servicio pagado) y solo se
      usa para esto, con un tope de gasto en Google. Confirma en AI Studio que el proyecto aparece como pagado y recién
      entonces pon `ABASTO_GEMINI_MODO=pagado`.
- [ ] Registros: en proyectos creados desde el 26-10-2026, Google guarda las llamadas de `generateContent` por defecto, hasta 55
      días. Apágalos en AI Studio → *Logs* o baja el plazo a 7 días, y no compartas *datasets* ni entres al *Contributor Tier*.
- [ ] Google puede guardar de forma transitoria en cualquier país donde tenga instalaciones: revisar con 06 (EE.UU.) y la Ley 21.719.
- [ ] Aceptar el acuerdo de tratamiento de datos de Google y guardar copia.
- [ ] Agregar a Google en `apps/web/src/legal/subencargados.ts` y en la política de privacidad (hoy solo está Anthropic), avisar a
      los clientes con el plazo que prometen esas páginas y revisarlo con el abogado.
- [ ] Servir a personas en el EEE, Suiza o el Reino Unido exige el plan de pago.

Fuentes (24-11-2026; `ai.google.dev` redirige a `aistudio.google.com`): <https://ai.google.dev/gemini-api/docs/models>,
<https://aistudio.google.com/docs/models/gemini-3.8-flash>, <https://ai.google.dev/gemini-api/docs/pricing>,
<https://ai.google.dev/gemini-api/terms>, <https://aistudio.google.com/docs/logs-policy.md>,
<https://aistudio.google.com/docs/function-calling.md?generate-content=true>,
<https://aistudio.google.com/docs/thought-signatures.md?generate-content=true>,
<https://aistudio.google.com/docs/thinking.md?generate-content=true>,
<https://aistudio.google.com/api-reference/generate-content.md>, <https://aistudio.google.com/docs/interactions>.
Sin confirmar con una llamada real: que `modelVersion` venga igual al nombre pedido (si no, se cobra al precio más caro, 5 / 25),
los límites de la cuota gratis y la zona horaria del alza de precios.

---

## 10. Monitoreo gratis (10 minutos)

1. <https://uptimerobot.com> → cuenta **Free** → *Add New Monitor*:
   - HTTP(s), `https://api.abastoapp.cl/api/v1/salud`, cada 5 minutos.
   - HTTP(s), `https://api.abastoapp.cl/api/v1/salud/trabajador` (avisa si el trabajador se cae).
   - HTTP(s), `https://abastoapp.cl`.
   - *Alert contacts*: tu correo (y la app de UptimeRobot en el teléfono, gratis).
2. Render ya reinicia la API si `/api/v1/salud` deja de responder y te avisa (paso 5.8). Sentry te avisa de errores.

---

## 11. Lista de verificación final

Marca cada una. Si alguna falla, no invites pilotos todavía.

- [ ] `https://abastoapp.cl` abre con candado y `https://www.abastoapp.cl` te lleva ahí.
- [ ] `https://api.abastoapp.cl/api/v1/salud` y `/api/v1/salud/lista` responden bien.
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

## Prueba con planes gratis (Render Free + Vercel Hobby + Supabase Free)

Antes de pagar, Abasto se prueba en `abastoapp.cl` con planes gratis. La seguridad es la misma de producción
(`ABASTO_AMBIENTE=produccion`: solo `https://`, `sslmode=verify-full` con el certificado de Supabase, un rol de base por pieza,
claves largas y distintas, correo real por Resend y nada simulado). Lo que cambia es dónde corre cada cosa.

### Qué cambia respecto de los pasos 3 a 6

| Pieza | Producción pagada | Prueba gratis |
| --- | --- | --- |
| Supabase (paso 3) | Pro | **Free**: igual que el paso 3 (roles con `roles-supabase.sql`, pooler **modo sesión** puerto `5432`, servidor `aws-1-us-east-1.pooler.supabase.com`, `?sslmode=verify-full`) |
| Respaldo R2 (paso 4) | cron `abasto-respaldo` | **No hay** (Render Free no tiene cron). Sáltate el paso 4 |
| Render (paso 5) | `infra/render.produccion.yaml`: API, trabajador y respaldo, Starter | `infra/render.prueba.yaml`: **un solo** web service `abasto-api`, plan **Free**, Virginia |
| Trabajador | servicio `abasto-trabajador` aparte | dentro de la API (`TRABAJADOR_EN_PROCESO=si`), con su propio rol `abasto_worker` y su URL `BD_TRABAJADOR_URL` |
| Migraciones | `preDeployCommand` | al iniciar: `apps/api/migraciones/arrancar_gratis.py` migra con `abasto_migraciones` (con candado: dos arranques a la vez no migran dos veces) y después arranca la API **sin** `BD_MIGRACIONES_URL` en su entorno. Si la migración falla, la versión nueva no arranca y la anterior sigue atendiendo |
| Vercel (paso 6) | Pro | **Hobby**: las mismas variables y el mismo dominio |

### Render, paso a paso

1. *New → Blueprint* → repositorio de Abasto → rama `main` → **Blueprint file path**: `infra/render.prueba.yaml` → *Apply*.
2. *Secret File* `supabase-ca.crt` en `abasto-api` (igual que el paso 5.3).
3. *Environment* de `abasto-api` (aquí no hay grupo: todo va en el servicio) [SECRETO]:

   | Variable | Qué pegar |
   | --- | --- |
   | `BD_API_URL`, `BD_TRABAJADOR_URL`, `BD_MIGRACIONES_URL` | Las de tu archivo de secretos, con tu `<REF>` y la región `us-east-1` (roles `abasto_api`, `abasto_worker` y `abasto_migraciones`; las tres terminan en `:5432/postgres?sslmode=verify-full`) |
   | `CURSOR_CLAVE_HMAC`, `ABASTO_ENLACES_CLAVE` | De tu archivo (son distintas) |
   | `CONECTORES_CLAVE_CIFRADO`, `ABASTO_VAPID_PUBLICA`, `ABASTO_VAPID_PRIVADA`, `ABASTO_VAPID_CONTACTO` | De tu archivo |
   | `ABASTO_IP_CLAVE_WEB` | De tu archivo (la misma que en Vercel) |
   | `SENTRY_DSN_API` | DSN de `abasto-api` (paso 2; Sentry gratis basta) |
   | `ABASTO_WEB_URL`, `ABASTO_WEB_ORIGEN` | `https://abastoapp.cl` |
   | `ABASTO_WEB_JWKS_URL` | `https://abastoapp.cl/api/auth/jwks` |
   | `ABASTO_CORREO_REMITENTE` | `Abasto <avisos@abastoapp.cl>` |
   | `CORREO_CLAVE_TRABAJADOR` | Clave de Resend «trabajador» (paso 7) |
   | `ANTHROPIC_API_KEY` | Clave del paso 9 (solo si Abastín usa Claude) |
   | `ABASTO_IA_PROVEEDOR`, `ABASTO_IA_MODELO`, `GEMINI_API_KEY`, `ABASTO_GEMINI_MODO`, `ABASTO_GEMINI_EMPRESAS_SIMULADAS` | Vacías = Claude; para Gemini, paso 9 bis |
   | `ABASTO_CANALES_PROVEEDOR`, `WHATSAPP_*`, `TEAMS_*` | **Vacías** por ahora |

   Ya vienen escritas en el Blueprint: `ABASTO_AMBIENTE=produccion`, `TRABAJADOR_EN_PROCESO=si`, `ABASTO_CORREO_PROVEEDOR=resend`,
   las direcciones `@abastoapp.cl`, `ABASTO_IP_CABECERA=x-forwarded-for`, `ABASTO_IP_SALTOS=1` y `PGSSLROOTCERT`.
4. Antes de pegar, revísalas todas juntas (no muestra valores):
   `uv run python -m infra.produccion.revisar_entorno api-gratis C:/ruta/api.env`. Exige lo mismo que la API de producción y
   solo **avisa** de lo que el plan gratis no permite.
5. *Manual Deploy → Deploy latest commit*. En el registro verás «Migraciones al día: … Arranca la API.». Dominio
   `api.abastoapp.cl` igual que el paso 5.6; prueba `https://api.abastoapp.cl/api/v1/salud` y `/api/v1/salud/lista`.

### Vercel Hobby

Igual que el paso 6 (mismas variables, `iad1`, dominio `abastoapp.cl` y `www` redirigido), pero eligiendo el plan **Hobby**:
`ABASTO_AMBIENTE=produccion`, `BETTER_AUTH_URL=https://abastoapp.cl`, `BETTER_AUTH_SECRET`, `BD_WEB_URL` (rol `abasto_auth`,
`verify-full`), `BD_WEB_CA`, `API_URL=https://api.abastoapp.cl`, `ABASTO_CORREO_PROVEEDOR=resend`, `CORREO_CLAVE_WEB`,
`ABASTO_CORREO_REMITENTE`, `ABASTO_CORREO_RESPONDER_A`, `ABASTO_WEB_IP_CABECERA=x-forwarded-for`, `NEXT_PUBLIC_SENTRY_DSN`,
`ABASTO_IP_CLAVE_WEB` (la misma de Render) y, si ya está el paso 8, `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`.
Revisa con `uv run python -m infra.produccion.revisar_entorno web C:/ruta/web.env`.

### Limitaciones (sabidas y aceptadas para la prueba)

- **La API se duerme** tras 15 minutos sin visitas; la primera visita después tarda ~1 minuto en despertar. Mientras duerme,
  el trabajador tampoco corre: correos pendientes, avisos, revisión diaria y matutino de Abastín y recordatorios esperan a que
  despierte (al despertar, las pasadas periódicas retoman lo pendiente). Para que no se duerma, crea un monitor gratis
  (UptimeRobot o cron-job.org) que abra `https://api.abastoapp.cl/api/v1/salud` cada 10 minutos. Un servicio despierto todo el
  mes cabe en las 750 horas gratis de Render.
- **Sin respaldo nocturno** y Supabase Free no guarda copias diarias: la alerta `respaldo_fallido` quedará abierta (es un aviso
  verdadero, no un error). Antes de cargar datos reales, saca un respaldo a mano (`respaldos.md`) y repítelo seguido.
- **Supabase Free** pausa el proyecto tras 7 días sin actividad (el monitor de arriba lo evita) y tiene 500 MB de base.
- **Una sola copia** de la API, 512 MB de memoria y CPU compartida: alcanza para pilotos chicos, no para la prueba de escala.
- **Vercel Hobby** no permite uso comercial: sirve para probar, no para cobrar.
- Despliegue con migración al iniciar: una migración larga demora el arranque (Render espera hasta que `/api/v1/salud` responda).

### Cómo pasar a pagado

1. Supabase → **Pro** (copias diarias). Vercel → **Pro**. Las variables y los dominios no cambian.
2. Render: *New → Blueprint* con `infra/render.produccion.yaml` (crea `abasto-api`, `abasto-trabajador` y `abasto-respaldo` en
   Starter). Como el servicio gratis ya se llama `abasto-api`, antes bórralo o cámbiale el nombre en Render, y mueve el dominio
   `api.abastoapp.cl` al servicio nuevo.
3. Copia las variables del servicio gratis al grupo `abasto-produccion-comun` y a cada servicio (paso 5.4); en el grupo queda
   `TRABAJADOR_EN_PROCESO=no`. El inicio vuelve a ser `.venv/bin/abasto-api` y las migraciones pasan al `preDeployCommand`.
4. Haz el paso 4 (respaldo en R2) y verifica que la alerta `respaldo_fallido` se cierre tras el primer respaldo.
5. Revisa con `revisar_entorno api`, `trabajador` y `web` (sin avisos) y quita el monitor que mantenía despierta la API.

---

## Para quien ayuda con el código

- Configuración: `infra/render.produccion.yaml` (Blueprint), `apps/web/vercel.json` (región `iad1`, despliegue manual),
  `infra/docker/*.Dockerfile` (alternativa fuera de Render/Vercel).
- Orden al publicar la carga con elección de reemplazo de ventas (26-11-2026): **primero la API (Render) y después la web
  (Vercel)**. La web nueva envía el campo `elige_reemplazo` en los cuatro tipos de carga y una API anterior rechaza campos
  desconocidos: todas las subidas fallarían con 422. La API nueva con la web anterior sí funciona. Para revertir, al revés:
  primero la web y después la API. Los dos despliegues son manuales.
- Lo mismo vale para la pregunta por la fecha del stock (26-11-2026): la web nueva envía además `elige_fecha_stock` (y
  `fecha_stock`), así que va **primero la API y después la web**. Con la API nueva y la web anterior se puede seguir subiendo
  stock: sin Fecha en el archivo queda con la de hoy, como antes.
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
- Cookies: la web queda en un solo host (`abastoapp.cl`); Better Auth usa cookies `Secure` con prefijo `__Secure-` bajo
  https y no hace falta compartirlas con `api.`: la API valida el JWT con `ABASTO_WEB_JWKS_URL` y solo acepta `ABASTO_WEB_ORIGEN`.
- Pendientes que solo se cierran con cuentas: filas `pendiente_cuentas` de `verificaciones-arranque.md` (`V-SUPA-LISTEN`,
  `V-SUPA-VERIFY-FULL`, Blueprint, CLI de Vercel).
