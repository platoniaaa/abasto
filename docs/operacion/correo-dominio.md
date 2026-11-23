# Correo de Abasto con dominio propio (.cl) — guía para el fundador

Esta guía explica, sin tecnicismos, cómo dejar listo el envío de correos de Abasto desde tu dominio `.cl` usando **Resend**.
Mientras no la sigas, Abasto en local guarda los correos en un buzón de archivos (se ven en `http://localhost:3040/dev/correos`)
y no sale nada a internet.

## 1. Qué necesitas

- El dominio `.cl` comprado en NIC Chile (por ejemplo `abasto.cl`) y acceso al panel donde se editan sus **registros DNS**
  (NIC Chile, Cloudflare u otro).
- Una cuenta en Resend (plan gratis: 3.000 correos al mes y 100 al día, suficiente para partir).

## 2. Remitentes recomendados

| Dirección | Para qué |
|---|---|
| `avisos@abasto.cl` | Correos automáticos: avisos, resúmenes, prueba, pagos, seguridad. |
| `soporte@abasto.cl` | Respuestas de personas (Reply-To); `contacto@` para contacto comercial. |
| `no-responder@` | Evítalo: los correos con «no responder» se leen peor y Gmail los clasifica peor. |

En producción se verifica en Resend el **dominio raíz** (`abastoapp.cl`) y se envía desde `Abasto <avisos@abastoapp.cl>`, con
remitentes por tipo (`abastin@`, `pedidos@`, `facturacion@`; ver `apps/api/src/abasto_api/correo/remitentes.py`) y
`ABASTO_CORREO_RESPONDER_A=soporte@abastoapp.cl`. No se agrega un MX de Resend en la raíz: la raíz queda para Cloudflare Email
Routing (`contacto@`, `soporte@` e `ignacio.calderon@` se reenvían al Gmail del fundador). Ver `puesta-en-linea.md` §7.

## 3. Registros DNS (los copias desde Resend)

Al agregar el dominio en Resend (*Domains → Add domain*), Resend te muestra los valores exactos. Cópialos tal cual en tu panel DNS:

1. **SPF** (registro TXT): dice qué servidores pueden enviar en nombre de tu dominio. Ejemplo:
   `v=spf1 include:amazonses.com ~all` en `send.abasto.cl` (el nombre que indique Resend). Debe haber **un solo** registro SPF por nombre.
2. **DKIM** (registro TXT, nombre tipo `resend._domainkey`): la firma que prueba que el correo no se alteró.
3. **MX de retorno** (registro MX en el subdominio): para recibir los rebotes.
4. **DMARC** (registro TXT en `_dmarc.abasto.cl`): qué hacer si un correo falla SPF/DKIM. Parte suave y endurece después:
   - Semana 1–4: `v=DMARC1; p=none; rua=mailto:dmarc@abasto.cl`
   - Cuando todo pase limpio: `p=quarantine`, y más adelante `p=reject`.

Los cambios DNS tardan de minutos a 24 horas. En Resend el dominio debe quedar **Verified** en verde.

## 4. Conectar Abasto

En el ambiente de la nube (nunca en el repositorio):

- `CORREO_CLAVE_TRABAJADOR`: la API key de Resend (solo permiso «Sending access», del dominio verificado).
- `ABASTO_CORREO_REMITENTE`: `Abasto <avisos@abasto.cl>`.
- `ABASTO_WEB_URL`: la dirección pública de la web (la usan los enlaces de los correos y el de «dejar de recibir»).

Abasto ya manda la cabecera `List-Unsubscribe` con un enlace firmado en los correos opcionales (resumen matutino, datos sin
actualizar, renovación). Gmail y Yahoo la exigen desde 2024 a quien envía en volumen.

## 5. Calentamiento (las primeras semanas)

Un dominio nuevo que manda muchos correos de golpe parece spam. Sube de a poco:

| Semana | Correos al día, aprox. |
|---|---|
| 1 | hasta 20 (tú y clientes piloto) |
| 2 | hasta 50 |
| 3 | hasta 150 |
| 4 en adelante | según crezcan los clientes |

Consejos: que los primeros destinatarios sean personas que esperan el correo y lo abren; pídeles que lo marquen como «No es spam»
si cae ahí; no compres listas ni mandes publicidad desde `avisos@`.

## 6. Cómo probar

1. **En local**: corre Abasto, provoca un correo (por ejemplo, regístrate) y míralo en `http://localhost:3040/dev/correos`.
   Las muestras de todos los correos están en `docs/operacion/muestras-correos/index.html` (ábrelo con doble clic).
2. **Con el dominio ya verificado**: manda un correo de prueba desde Resend a una casilla Gmail y otra Outlook tuyas.
   En Gmail, abre el correo → menú ⋮ → *Mostrar original*: SPF, DKIM y DMARC deben decir **PASS**.
3. Usa [mail-tester.com](https://www.mail-tester.com): te da una dirección, le mandas un correo y te pone nota (apunta a 9/10 o más).
4. Revisa en Resend la pestaña *Emails*: rebotes (*bounced*) y quejas (*complained*) deben ser casi cero.

## 7. Si algo falla

- *El correo cae en spam*: revisa que SPF/DKIM/DMARC digan PASS, baja el volumen y evita asuntos en MAYÚSCULAS o con «gratis!!!».
- *Resend dice «domain not verified»*: falta o está mal copiado un registro DNS; espera y vuelve a verificar.
- *Rebotes altos*: hay direcciones mal escritas; Abasto deja de insistir tras los reintentos y lo anota en el envío.
