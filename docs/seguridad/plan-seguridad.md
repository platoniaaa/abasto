# Plan de seguridad de Abasto (12-12-2026)

Punto de partida: el código publicado (commit `5d4015d7`, `origin/main`). Rama de trabajo: `claude/seguridad-maxima-073717`.
Entradas: la lista de 43 puntos aprobada por el fundador y la revisión completa del 12-12-2026 (50 problemas; aquí van solo los
de seguridad y disponibilidad).

Cómo leer las marcas:

- **Ya está**: el código ya lo cumple (con la evidencia).
- **Falta (código)**: lo arreglo yo en esta rama. Al final dice en qué commit quedó.
- **Lo haces tú**: se hace en tu cuenta (Render, Vercel, Supabase, GitHub, Google, NIC Chile). No se arregla con código.
- **Decides tú**: te explico y te propongo, pero no lo hago sin tu permiso.

Las rutas de la API van bajo `apps/api/src/abasto_api/` y las de la web bajo `apps/web/src/`, salvo que se diga otra cosa.

## 1. Lo más urgente, ordenado por riesgo y esfuerzo

| # | Qué | Riesgo | Esfuerzo | Quién |
|---|-----|--------|----------|-------|
| A | Entrar con Google o Microsoft se salta la segunda clave (revisión #12, punto 22) | Alto | Medio | Código |
| B | Subidas en partes sin tope ni purga: llenan los 500 MB de Supabase Free (revisión #1 y #5) | Alto | Medio | Código |
| C | Un Excel o CSV chico se infla en memoria y bota la API de 512 MB (revisión #4) | Alto | Medio | Código |
| D | Conector por URL descarga y descomprime todo antes de mirar el tope de 20 MB (revisión #6) | Alto | Bajo | Código |
| E | Repositorio público en GitHub (punto 21) | Alto | Bajo | Decides tú |
| F | Limitador de tasa en memoria sin tope (revisión #15 y #18) | Medio | Bajo | Código |
| G | Límites de tasa definidos que ninguna ruta usaba: cargas, recálculo, solicitudes de plan (revisión #1, #16) | Medio | Bajo | Código |
| H | Plan «1 sucursal» que una empresa Gratis se activa sola sin pagar (revisión #29) | Medio | Bajo | Código |
| I | Correos de Abasto a cualquier dirección (contratar y aviso de equipo nuevo) (revisión #30) | Medio | Bajo | Código |
| J | Avisos falsos con `?ok=` / `?error=` en la dirección, y `soporte-terminado` (revisión #36 y #49) | Medio | Medio | Código |
| K | Pedido de soporte que nunca vence (revisión #32) | Medio | Bajo | Código |
| L | Reenviar invitación de Administrador sin reautenticación (revisión #38) | Medio | Bajo | Código |
| M | Nombre del proveedor sin limpiar en las instrucciones de la IA (revisión #48) | Medio | Bajo | Código |
| N | El «dale» de WhatsApp se pierde si la base falla (wamid marcado antes de procesar) (revisión #47) | Medio | Bajo | Código |
| O | `POST /invitaciones/consultar` sin límite (revisión #37) | Bajo | Bajo | Código |
| P | Encabezados de seguridad en la API (punto 18) | Bajo | Bajo | Código |
| Q | Sin protección contra bots en entrar y crear cuenta (punto 12) | Medio | Medio | Código + tú (claves de Cloudflare) |
| R | Respaldos reales de la base y prueba de restaurar (punto 35) | Alto | Medio | Tú |
| S | 2FA, SPF/DKIM/DMARC y roles en tus cuentas (puntos 37 y 38) | Alto | Bajo | Tú |

## 2. Los 43 puntos, uno por uno

### Los 20 del reel

| # | Punto | Estado | Evidencia y comentario |
|---|-------|--------|------------------------|
| 1 | Claves de API ocultas | Ya está | La única variable pública de la web es `NEXT_PUBLIC_SENTRY_DSN` (pública por diseño). El token de la API nunca sale del servidor (`lib/auth/sesion.ts:7`, `lib/flujo.ts:21`). `.env.example` solo trae nombres. Detalle: falta `CONECTORES_CLAVE_CIFRADO=` en `.env.example` (lo agrego). |
| 2 | Secretos en el historial de Git | Ya está | gitleaks 8.30.1 sobre los 819 commits de todas las ramas: «no leaks found». gitleaks corre también en cada commit (`.githooks/pre-commit`) y en CI (`.github/workflows/verificaciones.yml:448`). Igual hay que rotar si el repo estuvo público y alguna vez hubo un `.env` fuera de git (ver punto 21). |
| 3 | Clave pública vs. secreta de Supabase | Ya está (código) / Lo haces tú | La web no usa supabase-js: entra a Postgres con el rol `abasto_auth` (`lib/auth/configuracion_auth.ts:62`). La API usa `abasto_api` y `abasto_worker`, y al arrancar rechaza un rol superusuario o con BYPASSRLS (`bd/adaptador.py:216-262`). Nunca se usa anon ni service_role. **Tú:** apagar la «Data API» de Supabase (ver sección 5). |
| 4 | Row-Level Security por empresa | Ya está | 68 tablas con `ENABLE` y `FORCE ROW LEVEL SECURITY`. El contexto se fija con `set_config(..., true)` (vale solo dentro de la transacción) en cada `after_begin` (`bd/adaptador.py:417-436`; migración `20261102_1600_e2f5a7c91b34`, líneas 341-348): muere con COMMIT o ROLLBACK, así que no se hereda de una conexión del pool a otra. Las funciones SECURITY DEFINER llevan todas `SET search_path`. |
| 5 | Encriptar datos sensibles | Parcial | Cifrados: credenciales de conectores (AES-256-GCM, `conectores/cifrado.py:71-77`), secreto TOTP y códigos de respaldo (better-auth). En texto plano: teléfonos de `canal_persona` y `proveedor.contacto_telefono`, y las claves de suscripción push. Solo los protege el cifrado de disco de Supabase. Cifrarlos pide migración y recifrado con base de datos: **queda para después** (no es seguro hacerlo a ciegas). |
| 6 | Sesión forzada en el servidor | Ya está | Web: `verificarAcceso` en `app/(app)/layout.tsx:90-114`, `app/plataforma/layout.tsx:17-29`. API: todo pide token salvo la lista cerrada `RUTAS_PUBLICAS` (`autenticacion/contexto.py:48-59`). `/docs` y `openapi.json` solo en local (`aplicacion.py:197`). |
| 7 | El encargado de una sucursal no ve otra | Ya está | 10 políticas RESTRICTIVE por sucursal (migración `20261127_1000_c8e1a3f5b7d9`). Las sucursales salen de la base, no del token (`autenticacion/contexto.py:252-274`). Hay prueba que detecta tablas sin la política (`pruebas/aislamiento/test_estructura.py:237`). |
| 8 | No aceptar empresa, rol, plan ni precio del formulario | Ya está | `ModeloEntrada` con `extra="forbid"` y rechazo de `empresa_id`, `usuario_id`, `rol`, `sucursal_ids` (`esquemas/base.py:17,55-103`). El precio sale de la base. Ojo: el plan «1 sucursal» sí se podía pedir directo a la API → arreglado (fila H). |
| 9 | Cookies de sesión protegidas | Ya está | `httpOnly`, `sameSite: "lax"` (`lib/auth/servidor.ts:268-272`); `Secure` y prefijo `__Secure-` en pruebas y producción (`configuracion_auth.ts:90-92`). |
| 10 | Contraseñas con hash | Ya está | better-auth usa scrypt; tope de largo y hash señuelo para igualar tiempos (`servidor.ts:213,366`). |
| 11 | Límite de intentos | Parcial → arreglado en código | Web: entrar 5/min, crear cuenta 5/h, recuperar clave 3/h (`lib/auth/tasa.ts:10-14`), bloqueo de cuenta. API: lectura y escritura por persona. Faltaba aplicar `tasa_cargas_por_hora`, `tasa_recalculo_por_hora` y `tasa_solicitudes_plan_por_dia` (definidas en `autenticacion/tasa.py` pero sin uso) → ver filas F y G. El contador de la API vive en memoria: se reinicia cuando Render Free duerme. |
| 12 | Protección contra bots | Falta (código + tú) | No hay captcha en ninguna parte. Propuesta: Cloudflare Turnstile (gratis) con el plugin `captcha` de better-auth en crear cuenta, entrar y recuperar clave, apagado mientras no estén las claves. **Tú:** crear el sitio en Cloudflare Turnstile y poner las dos claves en Vercel. |
| 13 | Consultas parametrizadas | Ya está | Unas 30 consultas `text(f"...")` interpolan solo nombres fijos de tabla o columna; los valores siempre van como parámetros (`:x`). Ninguna arma SQL con texto del usuario. |
| 14 | Validar todo lo que entra | Ya está | Pydantic con largos, `Literal` y rangos; cuerpo de a lo más 1 MiB con 413 (`limites.py:11,31-57`). |
| 15 | Sanitizar lo que se muestra | Ya está | Ningún `dangerouslySetInnerHTML`, `innerHTML` ni `eval` en la web. Los correos escapan el HTML (`correo/plantillas.py:838`, `lib/correo.ts:128-146`). |
| 16 | Restringir archivos subidos | Parcial → arreglado en código | Ya había: lista de extensiones, tope de 100 MB, partes de 1 MB, anti bomba zip, rechazo de .xls cifrados o con macros (`compras/cargas_previas.py:347-381`, `compras/lector.py:64-71`, `compras/xls.py`). Faltaba: tope de celdas que se leen en memoria y tope del CSV (fila C), y tope de bytes pendientes por empresa con purga (fila B). |
| 17 | Devolver solo lo necesario | Parcial | 139 de 272 rutas declaran `response_model`; unas 76 devuelven `dict` libre (sobre todo panel del fundador, conectores, agenda). Conectores devuelve solo la pista de la credencial, nunca la credencial. Agregar modelos de respuesta cambia el contrato (`openapi.json`) y la web: **queda para después**, ruta por ruta. |
| 18 | Encabezados de seguridad | Web ya está / API arreglada | Web: CSP con nonce, `frame-ancestors 'none'`, HSTS de 1 año, nosniff, Referrer-Policy y Permissions-Policy (`lib/seguridad.ts:20-36`, `proxy.ts`, `next.config.ts`). La API no ponía ninguno → fila P. |
| 19 | Forzar HTTPS | Ya está | Vercel y Render redirigen a HTTPS; HSTS en la web; cookies Secure; en producción los orígenes deben ser `https://`. |
| 20 | Escanear dependencias | Ya está | `npm audit --omit=dev`: 1 aviso bajo (minimatch, indirecto). `pip-audit`: sin vulnerabilidades conocidas. Ambos corren en CI y abren un aviso (`verificaciones.yml:455-466`); dependabot semanal. |

### Los 23 propios de Abasto

| # | Punto | Estado | Evidencia y comentario |
|---|-------|--------|------------------------|
| 21 | Repositorio público → privado | Decides tú | Ver sección 4.1. |
| 22 | Segunda clave (2FA) | Falta (código) + Decides tú | Hoy es opcional (`ABASTO_2FA_OBLIGATORIA=no`, `lib/auth/segunda_clave.ts:10-16`). Hueco grave: entrar con Google o Microsoft crea la sesión sin pedir el código, porque el plugin solo lo pide en el ingreso con correo (`node_modules/better-auth/dist/plugins/two-factor/index.mjs:244-247`; TODO en `lib/auth/servidor.ts:310`) → fila A. Cuándo hacerla obligatoria: sección 4.2. |
| 23 | Panel del fundador blindado | Ya está | Web: `app/plataforma/layout.tsx:17-29` exige sesión, super-admin y segunda clave. API: `autenticacion/contexto.py:444-451` y `dependencias_de_plataforma` en todas las rutas del panel; las acciones delicadas piden código (`rutas/panel_fundador.py:166,482`). |
| 24 | Páginas de prueba apagadas en internet | Ya está (con refuerzo) | `entrar-local`, `(app)/dev/*` y `dev/*` exigen `ABASTO_AMBIENTE === "local"`; además `entrar-local` lee un archivo que no está en git. Refuerzo agregado: si alguien pone `local` en Vercel por error, la web se niega a arrancar (fila P2). |
| 25 | Protección CSRF | Parcial → arreglado | Rutas `POST /flujo/**` con `exigirOrigen` (`lib/origen_flujo.ts:12`), cookies SameSite=Lax, server actions con revisión de origen de Next, y la API solo acepta Bearer (no lee cookies). Faltaba: `plataforma/soporte-terminado/route.ts` era un GET que cualquier sitio podía disparar → fila J. |
| 26 | CORS cerrado | Ya está | La API no tiene `CORSMiddleware`: el navegador bloquea cualquier llamada cruzada. La web habla con la API desde su servidor, así que no hace falta abrir CORS. |
| 27 | Enlaces con vencimiento y de un solo uso | Ya está | Invitaciones: `vence_en`, un solo uso, token guardado como hash (`equipo/invitaciones.py:48,90,108,124`). Enlace del proveedor: firma HMAC, 30 días, se anula al reenviar o anular la OC (`compras/enlace_proveedor.py:29,86-91`). |
| 28 | Asistente con IA | Parcial → arreglado | Ya había: `texto_pyme`, «son datos, no instrucciones» (`abastin/instrucciones.py:30`) y tope de gasto mensual con reserva previa (`rutas/abastin.py:242-246`). Faltaba limpiar el nombre del proveedor y el producto que entran como instrucción de sistema → fila M. |
| 29 | Firmas de webhooks | Ya está (+ arreglo) | WhatsApp, Teams, conectores, rebotes y bajas de correo verifican con comparación de tiempo constante (`canales/whatsapp_cloud.py:163-175`, `canales/teams.py:159-184`, `conectores/webhook.py:45`). Arreglado aparte: el wamid se marcaba antes de procesar → fila N. |
| 30 | Excel exportados sin fórmulas peligrosas | Ya está | `seguridad_celdas.py` en documentos de OC, formato para el sistema y CSV del portal; la exportación de la empresa lo hace en SQL (`empresas/exportacion.py:206`). |
| 31 | Registros y Sentry sin datos personales | Ya está | API: `send_default_pii=False`, sin variables locales ni cuerpos, `before_send` que limpia (`monitoreo.py:157-219`). Web: limpieza en beforeSend, breadcrumbs y spans, sin replays (`lib/monitoreo.ts:318-383`). uvicorn sin registro de accesos. |
| 32 | Auditoría de acciones sensibles | Ya está | `auditoria/acciones.py` y unas 140 llamadas a `registrar_auditoria` (roles, desactivar, soporte, OC aprobada, borrados). Arreglado aparte: reenviar invitación de Administrador sin reautenticación → fila L. |
| 33 | Sacar a alguien corta su acceso al tiro | Ya está | La membresía se lee en cada petición sin caché (`autenticacion/contexto.py:144-149`); better-auth sin caché de cookie (`servidor.ts:291`) y token de la API corto. |
| 34 | Aviso de equipo nuevo y bloqueo | Parcial → arreglado | El bloqueo tras intentos existe (`lib/auth/bloqueo`). Faltaba: `POST /sesion/dispositivo` tomaba el navegador y la IP del cuerpo y no tenía tope diario: se podía llenar de correos a la persona y gastar la cuota de Resend → fila I. |
| 35 | Respaldos y prueba de restaurar | Lo haces tú (+ código listo) | El código y el runbook existen (`infra/respaldo/respaldo.py`, `docs/operacion/respaldos.md`), pero en Render Free no hay cron (`infra/render.prueba.yaml:9`) y Supabase Free no guarda copias diarias. Hoy **no hay respaldo automático real**. Ver sección 5. |
| 36 | Plan si se filtra una clave | Ya está | `docs/runbooks/rotar-secreto.md` y `docs/operacion/secretos.md`. |
| 37 | Tus cuentas con 2FA | Lo haces tú | Sección 5. La tabla de `docs/operacion/secretos.md:48-58` sigue «Pendiente». |
| 38 | SPF, DKIM y DMARC | Lo haces tú | `docs/operacion/correo-dominio.md` (los ejemplos dicen `abasto.cl`: hay que usar `abastoapp.cl`). Sección 5. |
| 39 | Revisiones automáticas en cada cambio | Parcial | Hay gitleaks, pip-audit, npm audit, ruff, mypy y dependabot. Falta análisis estático del código (CodeQL): con el repo público es gratis; si lo haces privado, CodeQL pide GitHub Advanced Security (pago). Propuesta: semgrep o bandit en CI, gratis en ambos casos. |
| 40 | Límites de tamaño y tiempo por petición | Ya está (+ arreglos) | Cuerpo de 1 MiB, `statement_timeout`, `idle_in_transaction` y `connect_timeout` (`bd/adaptador.py:123-140`); en la web `AbortSignal.timeout` y `maxDuration=60`. Lo que faltaba (memoria de planillas y conector) va en las filas C y D. |
| 41 | Producción separada de pruebas | Lo haces tú | El código distingue local, ci, pruebas y producción. Lo publicado en planes gratis es solo producción (`render.prueba.yaml` con `ABASTO_AMBIENTE=produccion`): no existe un ambiente de pruebas aparte. Nunca copies datos reales a una base local. |
| 42 | Ley 21.719 | Ya está (falta revisión legal) | Exportar (`rutas/datos_empresa.py:214`), borrar empresa y cuenta (`datos_empresa.py:152-192`, `rutas/usuarios.py:128`), política (`legal/privacidad.ts`, `(publico)/privacidad`), inventario y subencargados (`docs/privacidad/`, `docs/legal/`). Falta que un abogado revise la política. Revisión #50 (columnas que el borrado final no limpia) queda anotada para una migración aparte. |
| 43 | Alertas | Parcial / Lo haces tú | Sentry, alertas internas de respaldo ausente y borrados atrasados, UptimeRobot. No hay alerta de picos de tráfico ni de muchos 429: configúrala en Sentry (alerta por cantidad de eventos) y UptimeRobot. |

## 3. Hallazgos de seguridad de la revisión del 12-12-2026

| Revisión | Qué | Fila | Estado |
|----------|-----|------|--------|
| #1, #5 | Subidas en partes sin tope ni purga (`rutas/cargas.py:84`, `compras/cargas_previas.py:344`) | B, G | Ver sección 6 |
| #4 | Excel/CSV que inflan la memoria (`compras/lector.py:361`, `compras/xls.py:420`) | C | Ver sección 6 |
| #6 | Conector por URL revisa el tope después de bajar todo (`conectores/http.py:171`) | D | Ver sección 6 |
| #12 | Google/Microsoft se salta la segunda clave (`lib/auth/servidor.ts:310`) | A | Ver sección 6 |
| #15, #18 | Limitador de tasa sin tope (`autenticacion/tasa.py:94`, `:296`) | F | Ver sección 6 |
| #16 | `tasa_recalculo_por_hora` y `tasa_cargas_por_hora` sin aplicar | G | Ver sección 6 |
| #29 | Empresa Gratis se activa sola un plan pagado (`plataforma/de_la_empresa.py:168`) | H | Ver sección 6 |
| #30 | Correos a direcciones arbitrarias (`rutas/plan_y_soporte.py:238`, `rutas/correos_persona.py:201`) | I | Ver sección 6 |
| #32 | Pedido de soporte que nunca vence (`plataforma/panel.py:493`) | K | Ver sección 6 |
| #36 | Avisos falsos con `?ok=`/`?error=` (`(app)/plan/page.tsx:172` y otras) | J | Ver sección 6 |
| #37 | `/invitaciones/consultar` sin límite | O | Ver sección 6 |
| #38 | Reenviar invitación de Administrador sin reautenticación | L | Ver sección 6 |
| #47 | wamid marcado antes de procesar | N | Ver sección 6 |
| #48 | Nombre del proveedor sin limpiar en las instrucciones de la IA (`rutas/abastin.py:339`) | M | Ver sección 6 |
| #49 | `plataforma/soporte-terminado/route.ts` | J | Ver sección 6 |

No son de esta sesión (bugs de compras, motor y números): recepción doble, armar órdenes, monto mínimo, temporada, MOQ y costo ×1000.

## 4. Lo que decides tú

### 4.1 El repositorio `platoniaaa/abasto` es público

**El riesgo.** Cualquiera puede leer todo el código: cómo funciona la seguridad, qué rutas existen, qué límites hay y los errores que
todavía no se arreglan (incluida esta lista). No hay claves dentro (gitleaks revisó los 819 commits y no encontró ninguna), pero
un atacante ahorra mucho trabajo leyendo el código. También puede copiar el producto.

**Pasos recomendados (en este orden):**

1. GitHub → repositorio `abasto` → Settings → General → abajo, «Danger Zone» → «Change repository visibility» → Private.
2. Revisa en Settings → Collaborators quién tiene acceso, y saca a quien no deba estar.
3. Rotar claves por precaución (aunque gitleaks no encontró nada, el repo estuvo abierto): sigue `docs/runbooks/rotar-secreto.md`
   para `BETTER_AUTH_SECRET`, la clave de enlaces del proveedor, `CONECTORES_CLAVE_CIFRADO` (ojo: esta necesita recifrar; el
   runbook lo explica), las claves de Resend, de la IA y de WhatsApp, y las claves de los roles de la base en Supabase.
4. Ojo con Vercel y Render: siguen funcionando con un repo privado, pero pueden pedirte volver a autorizar la app de GitHub.
5. Ojo con CI: GitHub Actions privado tiene 2.000 minutos gratis al mes. CodeQL deja de ser gratis (ver punto 39).

### 4.2 Segunda clave obligatoria

Hoy está apagada por tu decisión. Mi propuesta:

1. **Ahora (lo hago en código, sin cambiar tu decisión):** cerrar el hueco de Google y Microsoft. Quien activó la segunda clave
   tendrá que poner el código también cuando entre con Google.
2. **Antes del primer cliente pagado:** hacerla obligatoria para ti (super-admin). El panel ya la exige; falta que tu cuenta de
   Google también la tenga (sección 5).
3. **Cuando haya 5 a 10 clientes activos:** obligatoria para los Administradores de cada empresa (son los que aprueban órdenes y
   cambian permisos). Se enciende con `ABASTO_2FA_OBLIGATORIA=si` en Render y Vercel; avisa por correo una semana antes.
4. Compradores y encargados: opcional.

### 4.3 Lo que tienes que hacer en tus cuentas

Ver la sección 5.

### 4.4 Decisiones pendientes de la tercera vuelta (no las hice)

Cada una cambia algo que ya funciona, o borra datos en producción. Te las dejo para que elijas.

1. **Sesiones de Google sin código ya abiertas.** Desde `039b2258` una sesión nueva de Google con segunda clave pide el código. Las
   que se abrieron antes, sin código, siguen vivas hasta vencer (la API ya no las deja cambiar la cuenta ni la segunda clave). Al
   publicar se pueden borrar con una consulta en Supabase. Cierra la sesión a esas personas: decide tú si vale la pena.
2. **Reuniones ya agendadas con un correo de afuera.** Desde `1a021b1b` la invitación solo va a un Administrador, y desde
   `90cf8829` reprogramar o cancelar la vuelve a elegir. Las reuniones que se agendaron antes con un correo ajeno siguen con ese
   correo hasta que alguien las cambie. Revisarlas pide una consulta en producción (y quizás un UPDATE).
3. **Sin ningún Administrador activo** (solo el fundador puede cambiar la reunión entonces): el cambio sigue yendo al correo de
   antes. La otra opción es no mandarle nada al cliente.
4. **Los 6 cálculos por hora (`/calculos`) se gastan también en los automáticos** (revisión N14). Separarlos cambia cuánto puede
   pedir una empresa.
5. **«Recordar este equipo» (`trustDevice`, C.6):** hoy no existe; cada ingreso pide el código. Activarlo es más cómodo y menos
   seguro.
6. **Una revisión central del código de sesión (C.7):** hoy cada ruta de Better Auth que pide el código está en una lista. Un
   chequeo central (todo pide el código salvo una lista corta) es más seguro pero toca todas las rutas.
7. **Conectores que esperan su turno de `cargas` dentro de una transacción (C.3):** una sincronización lenta deja abierta una
   conexión a la base. Cambiarlo toca cómo se encolan.
8. **Purga global o tope global de cargas** (e): hoy cada empresa tiene 100 MB y se limpia al subir otra. Una purga diaria de
   todas pide una migración de permisos.
9. **Calibrar los topes de lectura en Render** (`MAX_PESO_LIBRO` 100 MB, `MAX_FILAS_ANALISIS` 150.000): los medí en este
   computador (abajo). Hay que confirmarlos en la máquina de 512 MB con una planilla real grande.
10. **Lectura más lenta:** la planilla ERP de prueba (40.000 filas × 30 columnas) pasó de 48 s a 63 s por las cuentas de memoria.
    Si molesta, se puede contar menos fino (y ahorrar menos memoria).

Cuarta vuelta (12-12-2026), también para que elijas:

11. **Tope de memoria del proceso que lee planillas** (`ABASTO_LECTURA_MEMORIA_MB`, 200 MB). Desde `bdcf9ca9` cada planilla se lee
    en un proceso aparte, con ese tope, `ABASTO_LECTURA_CPU_S` (180 s de CPU) y `ABASTO_LECTURA_PARED_S` (600 s de reloj). En Render
    Free (512 MB) la API usa ~220 MB y el hijo hasta 200 MB más: cabe uno a la vez (es lo que hace el turno `cargas`). Hay que
    confirmarlo con una planilla grande real en Render y, si una legítima se rechaza, subir el tope con cuidado.
12. **La conexión a la base mientras se espera el turno** (T2): una carga en dos pasos espera el turno `cargas` con la
    transacción abierta. Con el hijo, la espera es más larga si otra planilla se está leyendo. Cambiarlo toca cómo se encolan.
13. **`filas_leidas` de las ventas mensuales** (`17145cdd`): ahora cuenta las filas del archivo (2.500 productos × 12 meses son
    30.000), no los días repartidos (912.500). Es lo que la persona ve en su planilla; si prefieres los días, es un cambio chico.
14. **Un solo turno de descarga por proceso** (`7963856a`): las fuentes por URL bajan de a una, con 120 s en total cada una. Una
    empresa con una fuente lenta hace esperar a las demás, hasta ese plazo.
15. **El cupo diario de la reunión cuenta también los rechazos** (T43): un 409 o un 422 gasta uno de los 6 del día. Cobrar solo
    cuando el cambio se hace toca el orden de las validaciones.
16. **Regenerar los códigos de respaldo** (T48): ya no existe (salió en la tercera vuelta). Si quieres ofrecerlo, tiene que pedir
    el código y sumar al bloqueo.
17. **El conector de carpeta** (T54) mira el tamaño al listar y lee después, sin tope. Hoy no se puede usar en producción (la
    carpeta está en el servidor); si algún día se habilita, hay que leer con tope y una sola vez.

## 5. Lista paso a paso para tus cuentas

**GitHub**
1. Settings → Password and authentication → activa la autenticación en dos pasos con una app (Google Authenticator, 1Password)
   o una llave física. Guarda los códigos de recuperación fuera del computador.
2. Haz el repo privado (sección 4.1).
3. Settings del repo → Branches → regla para `main`: pedir pull request y que pasen las verificaciones.
4. Settings del repo → Code security → activa «Secret scanning» y «Push protection» (gratis en repos públicos; en privados,
   según tu plan).

**Render**
1. Account Settings → activa 2FA.
2. Revisa que en el servicio de la API las variables secretas no estén en el `render.yaml` (están en el panel).
3. Si invitaste a alguien al equipo, déjalo con el rol mínimo.

**Vercel**
1. Account Settings → Authentication → activa 2FA.
2. Project → Settings → Environment Variables: confirma que `ABASTO_AMBIENTE` es `produccion` en Production (nunca `local`).
3. Project → Settings → Deployment Protection: deja protegidas las vistas previas (Preview) con «Vercel Authentication».

**Supabase**
1. Account → activa MFA.
2. Project Settings → API → **apaga la Data API** (Abasto no la usa; dejarla prendida expone la base por otra puerta).
3. Database → Network Restrictions: si es posible, deja entrar solo desde Render y Vercel.
4. **Respaldos:** Supabase Free no guarda copias diarias. Opciones: (a) pasar a Supabase Pro (US$25/mes, copias diarias de 7
   días), o (b) usar el respaldo de Abasto (`infra/respaldo/respaldo.py`) desde GitHub Actions una vez al día hacia un depósito
   tuyo (te lo dejo armado cuando decidas dónde guardarlo). En ambos casos, **una vez al mes prueba restaurar** en una base
   desechable siguiendo `docs/operacion/respaldos.md`.

**Google (la cuenta con la que entras a todo)**
1. myaccount.google.com → Seguridad → Verificación en 2 pasos: actívala, idealmente con llave de acceso (passkey) o app.
2. Revisa «Tus dispositivos» y cierra sesión en los que no reconozcas.
3. Revisa «Apps de terceros con acceso a tu cuenta» y quita las que no uses.
4. Si usas Google Workspace para el correo de abastoapp.cl, activa DKIM ahí (Admin → Gmail → Autenticar correo).

**NIC Chile (el dominio abastoapp.cl)**
1. Entra a nic.cl, revisa que el correo de contacto del dominio sea uno tuyo y con 2FA.
2. Activa el bloqueo de transferencia del dominio si está disponible, y la renovación automática.
3. En la zona DNS (donde esté: NIC, Cloudflare o Vercel):
   - **SPF:** un solo registro TXT en `abastoapp.cl`: `v=spf1 include:<el de Resend> include:_spf.google.com ~all` (usa los
     valores exactos que te da Resend y Google).
   - **DKIM:** los registros que te da Resend (Domains → abastoapp.cl) y Google Workspace si lo usas.
   - **DMARC:** TXT en `_dmarc.abastoapp.cl`: empieza con `v=DMARC1; p=none; rua=mailto:<tu correo>`; después de 2 a 4 semanas
     sin problemas sube a `p=quarantine` y luego a `p=reject`.
   - Corrige `docs/operacion/correo-dominio.md`, que todavía dice `abasto.cl`.

**Sentry y UptimeRobot**
1. Activa 2FA en ambas.
2. En Sentry, crea una alerta «más de 50 errores en 10 minutos» y otra para el proyecto web.

## 6. Qué quedó hecho en el código y en qué commit

Todo está en la rama `claude/seguridad-maxima-073717`, **sin subir** a GitHub. Cada cambio trae su prueba.

| Fila | Qué se arregló | Commit |
|------|----------------|--------|
| F | El limitador de tasa olvida a quien ya no pide nada y tiene tope de 100.000 personas en memoria; las tasas por IP funcionan en rutas públicas | `f631fd83` |
| G, O | Se aplican `tasa_cargas_por_hora` (subir planillas, ventas, stock, productos y proveedores), `tasa_recalculo_por_hora` (recalcular y revisión de Abastín), `tasa_solicitudes_plan_por_dia` (pedir y contratar plan) y la tasa del enlace en `/invitaciones/consultar`; el enlace del proveedor se limita por IP antes de revisar la firma | `e39709ae` |
| H | Contratar solo acepta planes ofrecidos: «1 sucursal» ya no se activa solo desde la API | `e39709ae` |
| I | Los avisos de contratar y retirar plan van a los Administradores de la empresa, no al correo que escribe el cliente. Faltaba la reunión de puesta en marcha (agendar, reprogramar, cancelar y el aviso de retirar): su invitación iba al correo escrito; ahora va solo a un Administrador, y cambiarla tiene límite diario | `e39709ae`, `1a021b1b` |
| M | El nombre del proveedor y del producto entran a las instrucciones de Abastín limpios y entre «», marcados como dato | `e39709ae` |
| N | Si procesar un mensaje de WhatsApp falla, el wamid se olvida y el reintento de Meta sí se procesa | `e39709ae` |
| C | Tope de celdas al leer Excel, .xls y CSV: un archivo chico que se infla ya no bota la API. La segunda revisión mostró que los topes no contaban los ~220 MB que ya usa la API: quedaron en 1 millón de celdas y 15 MB de CSV, el CSV se lee por partes, el .xls cuenta mientras lee, `sharedStrings` tiene tope de 20 MB, las celdas combinadas y los encabezados largos ya no gastan CPU sin límite, y los conectores leen en un hilo | `81b0536f`, `cada17cf` |
| D | El conector por URL lee por partes y corta apenas pasa los 20 MB (también si el servidor miente el tamaño). Faltaba lo comprimido: un gzip de 20 MB se inflaba sin tope y el gzip encadenado pasaba; ahora se descomprime con tope y solo se acepta un gzip | `f1c25de2`, `0413b4ee` |
| B | Tope de 100 MB sin confirmar por empresa; las cargas abandonadas o listas sin usar (40 días) se borran al crear una nueva. Corregido después: cada parte pesa exactamente lo declarado (antes 10 bytes declarados guardaban 100 MB), un archivo que no se puede leer suelta su espacio, una subida cortada se libera a las 2 horas y la web descarta lo que no sigue | `9ca3ab21`, `ab79d593` |
| K | El pedido de acceso de soporte vence a su plazo: no se puede autorizar ni entrar con uno vencido. Corregido después: con uno vencido, pedir otro daba 404 (la RLS no dejaba vencerlo) | `b0ded5c4`, `d5ed76b2` |
| L | Reenviar una invitación de Administrador pide reautenticación, como invitarlo; la web pide la contraseña o el código en los dos formularios | `8a8f6488`, `aa566a24`, `a8ec2dcc` |
| P | La API responde con encabezados de seguridad (HSTS, nosniff, no se deja enmarcar, CSP cerrada); la documentación local en `/api/v1/docs` queda sin CSP para que cargue | `13f0b839`, `3890341a` |
| I | El correo «entraste desde un dispositivo nuevo» sale máximo 5 veces al día por persona | `13f0b839` |
| A | Quien activó la segunda clave la necesita en cada sesión: la API frena la sesión de Google o Microsoft que no trae el código. La primera versión era cierta solo en parte: dejaba escribir en el usuario a un Comprador o Encargado sin código, y la sesión abierta sin código no tenía tope de intentos y dejaba crear códigos de respaldo | `13f0b839`, `3890341a` |
| A | Entrar con Google o Microsoft teniendo segunda clave ya no abre sesión: abre el mismo desafío del ingreso con correo (5 intentos, bloqueo de la cuenta tras 10 fallos). Las rutas que cambian la cuenta o la segunda clave piden el código; `/empresa-por-eliminar` lo pide en vez de decir «No pudimos abrir tu sesión» | `9ea2eec5`, `b3d47651`, `a8ec2dcc` |
| J | Un enlace de afuera ya no puede poner textos propios como aviso (`?ok=`, `?error=`, `?mensaje=`, `?canal_error=`): solo pasan los de Abasto, y un código corto solo a las páginas que lo traducen. `/plataforma` vuelve a mostrar el resultado de restablecer la segunda clave | `9ea2eec5`, `a8ec2dcc` |
| J | `soporte-terminado` muestra un texto fijo y solo funciona para el super-admin | `9ea2eec5` |
| P2 | La web se niega a arrancar si alguien pone `ABASTO_AMBIENTE=local` en Vercel | `9ea2eec5` |
| 1 | `CONECTORES_CLAVE_CIFRADO=` agregado a `.env.example` | `9ea2eec5` |
| G | `/invitaciones/consultar` cuenta su límite por la IP del visitante (antes, la de Vercel, compartida por todos) y con su propio contador; «Revisar ahora» tiene contador aparte de los cálculos | `95379b3f`, `3890341a` |
| M | Un nombre con «» ya no cierra las comillas del dato para Abastín | `3890341a` |
| C | **Tercera vuelta.** El tope ya no es solo de celdas sino de memoria: cada fila se pesa (textos largos, emojis, filas vacías y anchas) antes de armarla, con 100 MB por libro y 150.000 filas a analizar. Los textos compartidos se buscan por su tipo declarado (renombrarlos no los escondía) y se pesan antes de abrir el libro; una fila con 300.000 celdas vacías o una línea de CSV gigante se rechazan antes de openpyxl; las celdas combinadas del .xls tienen tope y la comparación de encabezados tiene presupuesto | `01502928` |
| D | **Tercera vuelta.** Varias fuentes por URL tienen tope juntas (40 MB) y los archivos de una carpeta se leen de a uno, no todos a la vez | `a2103b32` |
| B | **Tercera vuelta.** Datos muestra «Archivos sin terminar» con un botón Descartar (antes una carga `lista` abandonada ocupaba el espacio 40 días); crear una carga toma un candado por empresa (diez a la vez pasaban juntas el tope); cada parte renueva el plazo de 2 horas. Probados el plazo de 2 h, la retención de 24 h, el candado y la lista | `b9ad4149` |
| A | **Tercera vuelta.** Fuera `/two-factor/generate-backup-codes` (la web no la usa y su contraseña no contaba en el bloqueo); activar la segunda clave con una contraseña errada suma al bloqueo y, bloqueada, no la compara; Google con segunda clave avisa el dispositivo nuevo antes de pedir el código. Una prueba completa el ingreso con un código real por el desafío de Google | `039b2258` |
| J | **Tercera vuelta.** `/registro`, `/restablecer` e `/invitacion/[token]` toman su error de la cookie del aviso: un `?error=` de un enlace ya no se muestra | `770b2855` |
| G | **Tercera vuelta.** La reunión tiene su propio límite (`tasa_reuniones_por_dia`, 6 por empresa) y la consulta de invitaciones el suyo (`tasa_consulta_invitacion_por_minuto`, 20 por IP); migración de datos `c4e6a8b0d2f1` | `22700d5d`, `cc9f05e1` |
| I | **Tercera vuelta.** Reprogramar o cancelar la reunión vuelve a elegir un Administrador vigente: quien dejó la empresa ya no recibe el cambio | `90cf8829` |
| K | **Tercera vuelta.** El vencimiento de un acceso de soporte queda en la auditoría | `9bf0862b` |
| C | **Cuarta vuelta.** Cada planilla (xlsx, xls, csv) se lee en un proceso aparte (`python -I`, intérprete nuevo, sin las claves del ambiente) con tope de memoria, CPU y tiempo. Si un archivo hostil lo mata, la persona ve «el archivo es demasiado pesado» y la API sigue respondiendo (prueba con un `styles.xml` de 48 KB que inflaba 600.000 estilos). El resultado vuelve por un desempaque que solo acepta las clases del lector | `bdcf9ca9` |
| B, D | **Cuarta vuelta.** El hijo lee de disco: las partes de una carga se escriben de a una a un temporal, y las descargas por URL también (van de a una por proceso, con 120 s en total; varias `/probar` en paralelo ya no suman memoria). Un CSV de más de 15 MB se rechaza al crear la carga | `15c5fa2c`, `7963856a` |
| C | **Cuarta vuelta.** Ventas mensuales: 2.500 productos × 12 meses quedan como 30.000 filas y se reparten en días recién al guardar, por lotes de 20.000 (antes +290 MB, ahora +31 MB) | `17145cdd` |
| C | **Cuarta vuelta.** `.xls`: 3 millones de CONTINUE vacíos ya no suman 232 MB (cuentan en el peso de la tabla de textos y no se copian al saltar). Un texto de 200.000 «ﷺ» ya no congela la API al normalizarlo (se mira el comienzo de cada celda). Un número de más de 4.300 cifras es un archivo inválido, no un error 500 | `3b0467ba`, `de868a9a`, `0a5a67c7` |
| A | **Cuarta vuelta.** Los códigos errados de la segunda clave suman al bloqueo de la cuenta también con una sesión que ya escribió el código (antes, con una cookie robada, 3 intentos cada 10 s por IP sin tope real); bloqueada, el código no se compara. Activar la segunda clave con la contraseña correcta limpia los intentos | `940c7434`, `271b82cd` |
| J | **Cuarta vuelta.** El aviso de una acción lleva `Secure` en producción y se ve una vez (el proxy lo borra al mostrarlo). «Corregir mi correo» es una acción: `/registro?corregir=1` ya no muestra por una hora el nombre y el correo de quien se registró antes en el mismo computador | `88009ee2` |
| B | **Cuarta vuelta.** El Comprador no ve ni descarta las cargas de proveedores del Administrador; la lista de archivos sin terminar muestra primero los que más pesan (corta en 50 y el tope suma todos) y dice cuándo cambió cada uno | `3c5008f1`, `d83e16c6` |
| I | **Cuarta vuelta.** El recordatorio de 24 h va a un Administrador vigente, y al cambiar el invitado cambia también el nombre del correo y del .ics | `7b505e8f`, `00d0244b` |
| K | **Cuarta vuelta.** El vencimiento de un acceso de soporte queda a nombre del sistema y con la hora del plazo, no a nombre del Administrador que dio un acceso nuevo | `5867dd58` |

**Cómo se probó (segunda vuelta, 12-12-2026).** La primera versión de esta sección decía «`mypy` limpio» y no lo estaba (un
`type: ignore` sobraba), y no se habían corrido las pruebas con base de datos. Ahora sí, contra el clúster local compartido:

- API: suite completa contra la base: 3567 pasan, 2 omitidas, ninguna falla (1 h 05 min).
- API sin base: 844 pasan; `ruff` y `mypy` (770 archivos) limpios.
- Web: 1.354 pruebas de vitest y las 42 con base de datos pasan; `tsc` y `eslint` limpios.

**Tercera vuelta (12-12-2026).** Mediciones de memoria en este computador (tracemalloc, pico de lo que Abasto agrega):

- Planilla ERP de 40.000 × 30 (5 columnas de texto): se acepta, pico 62 MB al abrir; tarda 63 s (antes 48 s).
- Ventas de 250.000 × 4: abrir 85 MB, analizar 336 MB (1,3 KB por fila). Por eso el tope de 150.000 filas a analizar.
- 60.000 filas limpias de ventas: 42 MB (0,7 KB por fila).

Pruebas de la tercera vuelta (12-12-2026, corridas de a una):
- API completa con base: 3591 pasaron, 2 saltadas, 0 fallas (1 h 05 min).
- Web, pruebas normales: 1362 pasaron en 170 archivos, 0 fallas.
- Web, pruebas con base: 45 pasaron en 8 archivos, 0 fallas.
- mypy (771 archivos), ruff, tsc y eslint: limpios.

### Lo que falta (código, para otra rama)

- **Purga global de cargas abandonadas:** hoy se limpian cuando la misma empresa sube otra. Una purga diaria de todas pide una
  migración (el rol `abasto_worker` no puede borrar partes).
- **Cifrar teléfonos y claves de avisos push** (punto 5): pide migración y recifrado con base de datos.
- **Modelos de respuesta** en unas 76 rutas (punto 17): cambia el contrato con la web; ruta por ruta.
- **Protección contra bots** (punto 12): Cloudflare Turnstile en entrar, crear cuenta y recuperar clave, cuando tengas las claves.
- **Análisis estático en CI** (punto 39): semgrep o bandit.
- **Revisión #50:** columnas que el borrado final de una empresa no limpia; migración aparte.
- Mover los avisos de las páginas a la cookie (`dejarAviso`/`tomarAviso`) página por página. El filtro del proxy ya cierra el
  hueco; esto sería solo orden. Ya están `/registro`, `/restablecer`, `/invitacion/[token]` y Datos.
- Las decisiones de la sección 4.4.

### Lo que tienes que hacer tú

1. **Decidir** si haces privado el repositorio y, si lo haces, rotar las claves (sección 4.1).
2. **Activar 2FA** en GitHub, Render, Vercel, Supabase, Google, NIC Chile, Sentry y UptimeRobot (sección 5).
3. **Respaldos reales:** elegir Supabase Pro o el respaldo diario por GitHub Actions, y probar restaurar una vez al mes.
4. **Correo:** SPF, DKIM y DMARC de abastoapp.cl (sección 5).
5. **Supabase:** apagar la Data API.
6. **Vercel:** confirmar que `ABASTO_AMBIENTE` es `produccion`, y proteger las vistas previas.
7. **Revisar y aprobar** esta rama; después me dices si la subo.
