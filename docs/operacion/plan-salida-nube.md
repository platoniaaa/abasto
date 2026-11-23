# Plan para sacar Abasto a internet

Este documento es para el fundador. Explica, sin jerga, qué falta para que Abasto pase del computador a internet: primero
con 3 empresas piloto y después con 200 a 300 empresas. Se apoya en la regla de costo cero de la versión 1 (bloques B0 a B9),
en el bloque B10 "Paso a clientes reales" de `docs/requerimientos/08-etapas-y-construccion.md`, en
`docs/operacion/pendientes-definitiva.md` y en `infra/render.yaml`.

> **Los precios cambian.** Todos los montos de este documento son aproximados (noviembre 2026, en dólares, sin IVA) y
> se deben confirmar en la página de precios de cada servicio antes de pagar. Ningún gasto se hace sin la aprobación
> escrita del fundador, anotada en `docs/operacion/costos.md`.

En cada paso, **"Tú"** es el fundador y **"Yo"** es Claude (el agente que programa). Yo nunca creo cuentas, nunca pago,
nunca acepto términos y nunca escribo contraseñas: eso lo haces tú. Yo preparo el código, la configuración y las
instrucciones paso a paso.

---

## 1. Las tres fases

| Fase | Para quién | Costo base aproximado al mes | Qué cambia |
| --- | --- | --- | --- |
| **A. Pruebas (hoy)** | Solo tú, datos inventados | 0 USD | Planes gratis: Supabase Free, Vercel Hobby, Render free, Resend Free, Sentry Developer, GitHub Free |
| **B. Pilotos (3 empresas)** | 3 pymes reales, datos reales | 60 a 110 USD + Claude | Bloque B10: dominio, planes pagados mínimos, 2FA, respaldos, términos legales |
| **C. Crecimiento (200 a 300)** | Clientes que pagan | 250 a 600 USD + Claude | Más capacidad, respaldo externo, soporte, cobro en línea y factura (etapa 4), WhatsApp y Teams (etapa 3) |

**Por qué no se puede salir a pilotos con los planes gratis:** con datos reales de clientes no basta. Supabase Free se
pausa tras una semana sin uso y no tiene respaldos diarios; Render free se "duerme" a los 15 minutos (la primera visita
tarda casi un minuto) y no tiene trabajador aparte; Vercel Hobby prohíbe el uso comercial. Por eso B10 trae los planes
pagados.

---

## 2. Dónde alojar

Abasto tiene tres piezas: la **web** (Next.js), la **API con el trabajador** (FastAPI + Procrastinate) y la **base de
datos** (Postgres 17 con RLS). Hoy están pensadas para Vercel, Render y Supabase, y conviene seguir ahí: cambiar de
proveedor obliga a rehacer configuración ya probada.

### Opciones reales

| Pieza | Gratis (hoy) y su límite | Pilotos (recomendado) | Para 200 a 300 empresas |
| --- | --- | --- | --- |
| Base de datos | **Supabase Free**: 500 MB, se pausa sin uso, sin respaldos diarios | **Supabase Pro**: unos 25 USD/mes, 8 GB, respaldos diarios de 7 días, no se pausa | Pro + subir tamaño de máquina (unos 50 a 110 USD/mes) y, si se quiere, restauración a un punto exacto (unos 100 USD/mes extra) |
| API y trabajador | **Render free**: se duerme, 512 MB, sin trabajador separado | **Render Starter**: unos 7 USD/mes por servicio; API + trabajador aparte ≈ 14 USD/mes | Render Standard (unos 25 USD/mes por servicio), 2 copias de la API ≈ 75 a 100 USD/mes |
| Web | **Vercel Hobby**: no permite uso comercial | **Vercel Pro**: unos 20 USD/mes por persona del equipo | Vercel Pro (mismo precio, con más uso incluido) |
| Errores y avisos técnicos | **Sentry Developer**: 1 persona, 5.000 errores/mes | Sigue gratis | Sentry Team, unos 26 USD/mes |
| Código | **GitHub Free** | **GitHub Team**: unos 4 USD/mes por persona (protege la rama principal) | Igual |

**Alternativas más baratas, por si el costo aprieta:**

- **Railway** (unos 5 USD/mes de base más uso) o **Fly.io** (pago por uso) para la API: más baratas que Render, pero hay
  que mover la configuración de `infra/render.yaml`. Yo puedo hacerlo en 1 a 2 días.
- **Neon** (Postgres, plan gratis de 0,5 GB; pagado desde unos 19 USD/mes) en lugar de Supabase: pero Abasto usa el
  almacenamiento de archivos de Supabase, así que el cambio no conviene ahora.
- **Un servidor propio** (Hetzner, unos 5 a 10 USD/mes) es lo más barato, pero tú tendrías que mantenerlo (parches,
  caídas). No lo recomiendo sin alguien técnico.

**Región:** Estados Unidos costa este (Virginia), como ya está fijado. Desde Chile responde bien y es la región más
barata. Mover datos personales fuera de Chile está permitido, pero hay que decirlo en la política de privacidad (ver §8).

**Demora:** tú creas o cambias de plan las cuentas (1 a 2 horas en total). Yo preparo el ambiente de producción separado
del de pruebas, la puerta de publicación y la prueba de que todo responde (3 a 5 días de trabajo).

---

## 3. Dominio

- **Qué es:** la dirección propia, por ejemplo `abasto.cl` o `app.abasto.cl`. Sin dominio no hay correo confiable.
- **Dónde:** los `.cl` se compran en **NIC Chile** (nic.cl), unos 10.000 a 15.000 CLP al año. Un `.com` cuesta unos 10 a
  15 USD al año en Cloudflare o Namecheap.
- **Recomendación:** comprar el `.cl` (da confianza a pymes chilenas) y, si está libre, también el `.com` para que nadie lo
  tome. Manejar los registros DNS en **Cloudflare** (gratis), que además protege contra ataques.
- **Tú:** revisar que el nombre esté libre, comprarlo a tu nombre (o de la SpA cuando exista), activar 2FA en NIC Chile.
- **Yo:** te digo qué registros DNS copiar (web, API, correo) y conecto Vercel y Render al dominio.
- **Demora:** compra en 15 minutos; el dominio funciona en 1 a 24 horas.

---

## 4. Correo transaccional

Son los correos que manda la app: confirmar cuenta, invitaciones, recuperar contraseña, avisos.

- **Servicio:** **Resend**, que ya está previsto. Gratis: 3.000 correos al mes y 100 al día, 1 dominio. Pagado (Pro): unos
  20 USD/mes por 50.000 correos. Con 3 pilotos alcanza el gratis; con 200 a 300 empresas conviene el Pro.
- **Registros SPF, DKIM y DMARC:** son "firmas" en el DNS que prueban que el correo es tuyo y evitan que caiga en spam.
  Son obligatorios para enviar a Gmail y Outlook.
- **Correo de contacto** (para que los clientes te escriban, ej. `hola@abasto.cl`): Cloudflare Email Routing lo reenvía
  gratis a tu correo actual. Un buzón real (Google Workspace) cuesta unos 7 USD/mes por persona.
- **Tú:** crear la cuenta de Resend con el correo exclusivo de Abasto y pegar los registros DNS que te dé.
- **Yo:** conecto el envío real, quito las ayudas locales (el enlace en pantalla y el buzón local que nombra
  `pendientes-definitiva.md`) y activo el tope de registros seguidos.
- **Demora:** 1 hora tuya; 1 a 2 días míos; la verificación del dominio tarda hasta 1 día.

---

## 5. Respaldos de la base de datos

- **Nivel 1 (pilotos):** Supabase Pro guarda una copia diaria por 7 días. Sirve si algo se borra por error.
- **Nivel 2 (antes de crecer):** una copia **fuera** de Supabase, por si Supabase falla o la cuenta se bloquea. La
  propuesta del repo es una cuenta de **AWS** con un depósito S3 (unos 1 a 5 USD/mes con pocos GB). Alternativa más simple:
  **Cloudflare R2** (10 GB gratis). El rol `abasto_respaldo` de la base ya está pensado para esto.
- **Simulacro:** B10 exige restaurar una copia y medir cuánto demora. Se repite cada 3 meses.
- **Tú:** crear la cuenta de AWS o R2 (con 2FA) y aprobar el gasto.
- **Yo:** programo el respaldo nocturno cifrado, la alerta si falla y el simulacro; te dejo un instructivo de restauración.
- **Demora:** 2 a 3 días míos; 1 hora tuya.

---

## 6. Segunda clave (2FA)

- **Qué es:** además de la contraseña, un código de 6 dígitos de una app del celular (Google Authenticator, Microsoft
  Authenticator, Bitwarden).
- **En la app:** B10 la activa para los Administradores; las acciones delicadas pasan a pedir el código en vez de la
  contraseña. Better Auth ya trae esta función; no cuesta nada.
- **En tus cuentas:** todas las cuentas del negocio (GitHub, Supabase, Vercel, Render, Resend, Anthropic, NIC Chile,
  Cloudflare, AWS, banco) deben tener 2FA, con los códigos de respaldo guardados en el gestor de contraseñas.
- **Tú:** activar 2FA en cada cuenta (10 minutos por cuenta) y probar el ingreso en la app.
- **Yo:** activo y pruebo la 2FA en Abasto, más la recuperación asistida si alguien pierde el celular.
- **Demora:** 2 a 3 días míos.

---

## 7. Abastín por WhatsApp y Teams (etapa 3, después de los pilotos)

### WhatsApp Business API (primero)

- **Requisitos de Meta:**
  1. Una cuenta de **Meta Business** (business.facebook.com) a nombre del negocio.
  2. **Verificación del negocio**: Meta pide documentos de la empresa (en Chile, normalmente la escritura o el RUT de la
     SpA y una cuenta de servicios o el sitio web con el mismo nombre). Por eso conviene tener antes la SpA y el dominio.
  3. Un **número de teléfono** que no esté usado en la app de WhatsApp normal (puede ser un chip nuevo, unos 5.000 CLP).
  4. Un **nombre visible** ("Abastín de Abasto") que Meta revisa.
  5. **Plantillas de mensaje**: cada aviso que Abastín inicie (ej. "hay quiebre de stock") se aprueba antes en Meta.
- **Costo:** Meta cobra por mensaje según tipo y país. Las respuestas dentro de 24 horas desde que el cliente escribe
  son gratis; los avisos de utilidad iniciados por Abasto cuestan del orden de 0,01 a 0,03 USD cada uno en Chile. Para
  300 empresas con 1 aviso diario: unos 100 a 250 USD/mes. Se puede usar Meta directo (sin intermediario) para no pagar
  más.
- **Tú:** crear la cuenta de Meta Business, subir los documentos, comprar el chip, aprobar las plantillas.
- **Yo:** conecto la API de WhatsApp Cloud, escribo las plantillas y programo la aprobación de OC por WhatsApp con
  confirmación.
- **Demora:** la verificación de Meta tarda de 2 días a 4 semanas (es lo más lento: empezar con tiempo); yo 1 a 2 semanas.

### Microsoft Teams (después)

- **Requisitos de Microsoft:**
  1. Una cuenta de **Microsoft 365** de prueba o de negocio y un registro en **Azure** (Entra ID) para crear el bot. El
     servicio "Azure Bot" tiene un nivel gratis para canales estándar como Teams.
  2. Para que cualquier empresa lo instale desde la tienda de Teams: registrarse en **Microsoft Partner Center**
     (gratis) y pasar la revisión de la app (1 a 4 semanas). Para los primeros clientes, el administrador de Teams de
     cada empresa puede instalar el bot a mano, sin tienda.
  3. Cada empresa cliente debe permitir apps personalizadas en su Teams (lo decide su encargado de TI).
- **Costo:** casi 0 USD; Microsoft 365 Business Basic cuesta unos 6 USD/mes por si se necesita una cuenta propia.
- **Tú:** crear las cuentas de Microsoft y Partner Center; pedir a un piloto que pruebe en su Teams.
- **Yo:** programo el bot y armo el paquete para la tienda.
- **Demora:** 1 a 2 semanas mías; revisión de la tienda 1 a 4 semanas.

---

## 8. Clave de la API de Claude y su costo

- **Hoy:** se pagan con los créditos de API del plan Max (100 USD/mes, sin tarjeta; si se acaban, Abastín deja de
  responder hasta el mes siguiente). Sirve para pruebas y probablemente para 3 pilotos.
- **Para clientes:** conviene una **organización propia en console.anthropic.com** con tarjeta, un **tope de gasto
  mensual** y aviso al 80 %. Así un corte de créditos no deja a los clientes sin Abastín.
- **Reglas que se mantienen:** la clave va solo en el servidor (nunca el ingreso de tu suscripción), con un nombre de
  variable propio, nunca `ANTHROPIC_API_KEY` en tu PC.
- **Costo estimado por empresa** (supuesto: 20 a 40 preguntas a Abastín por empresa al mes, cada una con unos 6.000
  palabras-token de contexto y 500 de respuesta, con caché de contexto). Los precios de los modelos se verifican antes de
  decidir (08 pide revisarlos):

  | Modelo | Uso | Costo aproximado por empresa al mes |
  | --- | --- | --- |
  | Modelo chico (Haiku) | Respuestas simples, clasificar columnas | 0,10 a 0,50 USD |
  | Modelo medio (Sonnet) | Explicar sugerencias, conversar | 0,50 a 2 USD |
  | Modelo grande (Opus) | Casos difíciles | 2 a 6 USD |

  Con mezcla de modelos, **1 a 3 USD por empresa al mes**: 3 pilotos ≈ 10 USD; 300 empresas ≈ 300 a 900 USD/mes. El
  "comprador digital" por etapas puede gastar más; se medirá con la página de costos del mes de B10.
- **Tú:** crear la organización en la consola, poner la tarjeta y el tope, crear la clave y pegarla en Render.
- **Yo:** programo el control de gasto por empresa (tope y aviso), el registro de tokens usados y la elección del modelo
  según la tarea.
- **Demora:** 30 minutos tuyos; 2 a 3 días míos.

---

## 9. Términos y política de privacidad

- **Leyes:**
  - **Ley 19.628** (vigente): protección de la vida privada; exige informar para qué se usan los datos personales.
  - **Ley 21.719** (nueva ley de datos personales, publicada en diciembre de 2024): **entra en plena vigencia el 1 de
    diciembre de 2026**. Crea la Agencia de Protección de Datos Personales, multas altas y derechos de acceso,
    rectificación, supresión, oposición y portabilidad. El bloque B2 ya implementa las solicitudes de la ley.
- **Documentos necesarios:**
  1. **Términos y condiciones** del servicio (qué ofrece Abasto, pagos, suspensión, límites de responsabilidad).
  2. **Política de privacidad**: qué datos se guardan, para qué, dónde (EE.UU.: Supabase, Render, Vercel, Anthropic,
     Resend, Sentry), cuánto tiempo, y cómo pedir borrarlos.
  3. **Acuerdo de tratamiento de datos (DPA)** con cada empresa cliente: la empresa es "responsable" de los datos de su
     gente y Abasto es "encargado". Las pymes más grandes lo pedirán.
  4. Lista de **subencargados** (los proveedores de arriba) y aceptación de los DPA de cada proveedor (todos los
     ofrecen gratis en su panel).
- **Recomendación:** yo redacto un borrador base, pero **un abogado chileno de datos personales debe revisarlo** antes del
  primer piloto (presupuesto aproximado: 300.000 a 800.000 CLP por el paquete). Los pilotos pueden firmar un acuerdo de
  piloto sencillo mientras tanto.
- **Tú:** contratar al abogado, aprobar los textos, firmar con los pilotos.
- **Yo:** borradores, páginas `/terminos` y `/privacidad` en la web y registro de la aceptación de cada usuario.
- **Demora:** borrador 1 a 2 días; revisión del abogado 1 a 3 semanas.

---

## 10. Cobro por transferencia y facturación

- **Al inicio (pilotos y primeros clientes):** como ya está diseñado, la empresa pide el plan Pago en Abasto, tú la
  llamas, acuerdan el precio y paga por **transferencia bancaria** a la cuenta del negocio. Tú activas el plan a mano en
  el panel del fundador. Los pilotos pueden ser gratis o con descuento por un tiempo definido por escrito.
- **Para facturar** necesitas:
  1. **Una SpA** (se crea gratis y en un día en "Tu Empresa en un Día", registrodeempresasysociedades.cl).
  2. **Inicio de actividades en el SII** (en línea, gratis) con un giro de servicios informáticos o software.
  3. **Cuenta bancaria de empresa** (cuenta vista o corriente pyme; varias son sin costo el primer año).
  4. **Factura electrónica**: el sistema gratis del SII sirve para pocas facturas al mes (se emite a mano). Con decenas
     de clientes conviene un emisor pagado (Bsale, Nubox, Defontana u otro; unos 15.000 a 40.000 CLP/mes).
  5. Un contador para el IVA mensual y la renta anual (unos 50.000 a 150.000 CLP/mes en pymes pequeñas).
- **Más adelante (etapa 4):** cobro en línea con **Flow.cl** o **Mercado Pago** (comisión aproximada de 3 % por pago) y
  factura automática conectada.
- **Tú:** crear la SpA, iniciar actividades, abrir la cuenta, elegir contador, emitir facturas.
- **Yo:** registro de pagos y vencimientos en el panel, aviso de plan por vencer y, en la etapa 4, la integración de
  cobro y factura.
- **Demora:** SpA 1 a 3 días; inicio de actividades 1 día; cuenta bancaria 1 a 2 semanas.

---

## 11. Resumen de costos aproximados al mes

| Concepto | Pilotos (3) | 200 a 300 empresas |
| --- | --- | --- |
| Supabase | 25 | 60 a 210 |
| Render (API + trabajador) | 14 | 75 a 100 |
| Vercel | 20 | 20 a 40 |
| Resend | 0 | 20 |
| Sentry, GitHub | 4 | 30 |
| Respaldo externo | 0 a 2 | 5 |
| Claude | 10 (o créditos Max) | 300 a 900 |
| WhatsApp | — | 100 a 250 |
| **Total técnico** | **≈ 75 a 80 USD** | **≈ 600 a 1.550 USD** |

A esto se suman el dominio (anual), el abogado (una vez) y el contador y emisor de facturas (mensual, en pesos).
**Verificar todos los precios antes de pagar.**

---

## 12. Lo que falta del código antes de los pilotos

Del bloque B10 y de `pendientes-definitiva.md`, lo que hago yo: ambiente de producción separado, 2FA, correo real
(y quitar las ayudas locales), trabajador aparte de la API, monitoreo y alertas, respaldos y simulacro, control de gasto
de Claude, recorridos completos automáticos en verde, página de costos del mes, páginas legales y la puerta de
publicación. Estimación: **3 a 5 semanas de trabajo** con revisiones tuyas.

---

## 13. Los primeros 10 pasos, en orden

1. **Tú:** decidir el nombre del dominio y comprarlo en NIC Chile (y el `.com` si está libre); activar 2FA. *(1 día)*
2. **Tú:** crear la SpA en "Tu Empresa en un Día" e iniciar actividades en el SII; pedir la cuenta bancaria de empresa.
   *(1 a 2 semanas, en paralelo con lo demás)*
3. **Tú:** aprobar por escrito el presupuesto de pilotos (≈ 80 USD/mes) en `docs/operacion/costos.md`. **Yo:** dejo la
   tabla lista para que la firmes. *(1 día)*
4. **Yo:** termino lo pendiente de B10 en el código (producción separada, 2FA, correo real, trabajador, monitoreo).
   *(3 a 5 semanas)*
5. **Tú:** pasar Supabase a Pro, Render a Starter, Vercel a Pro y GitHub a Team, y crear el proyecto de producción
   siguiendo mi instructivo. *(2 horas)*
6. **Tú:** crear la cuenta de Resend y pegar los registros DNS; **yo** conecto el correo y pruebo SPF, DKIM y DMARC.
   *(1 a 2 días)*
7. **Tú:** crear la organización de API en la consola de Anthropic con tope de gasto y pegar la clave en Render; **yo**
   activo el control de gasto. *(1 día)*
8. **Yo:** redacto términos, privacidad y DPA; **tú** los llevas a un abogado de datos personales (Ley 19.628 y 21.719).
   *(1 a 3 semanas)*
9. **Tú:** crear la cuenta del respaldo externo (AWS o Cloudflare R2); **yo** programo el respaldo y hacemos juntos el
   simulacro de restauración. *(2 a 3 días)*
10. **Juntos:** publicar a producción con la puerta de B10, invitar a la primera empresa piloto y acordar su pago por
    transferencia. Empezar en paralelo la verificación de Meta Business para WhatsApp, que es el trámite más lento.
    *(1 día, y la verificación de Meta de 2 días a 4 semanas)*
