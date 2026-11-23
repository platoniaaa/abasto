# App instalable (PWA) y notificaciones push

Abasto se instala desde el navegador del celular, sin tiendas. Es la misma web: manifiesto (`apps/web/src/app/manifest.ts`),
service worker propio (`apps/web/public/sw.js`) e íconos (`apps/web/public/iconos`, generados con
`node apps/web/scripts/generar-iconos.mjs` desde `public/marca/abasto-logo-icono.png`).

## Cómo instalarla

- **Android (Chrome, Edge, Samsung Internet):** al entrar a Abasto aparece abajo «Instala Abasto en tu teléfono» con el botón
  **Instalar** (el aviso nativo del sistema). También desde el menú ⋮ → «Instalar app» / «Agregar a pantalla principal».
- **iPhone / iPad (Safari, iOS 16.4 o más):** el aviso explica los pasos: **Compartir** (cuadrado con flecha) → **Agregar a
  inicio**. Las notificaciones en iPhone solo funcionan con Abasto abierto desde ese ícono.
- **Computador (Chrome o Edge):** ícono de instalar en la barra de direcciones.
- «Ahora no» cierra la invitación y no vuelve en 30 días (se guarda solo en ese navegador).

Accesos directos del ícono (mantener presionado): **Inicio** y **Órdenes por aprobar**.

## Qué guarda en el teléfono

- Solo recursos estáticos y públicos (`/_next/static`, íconos, logo y la página «sin conexión»).
- Nunca respuestas de la API ni páginas: llevan datos de la empresa. Sin señal se ve la página «Estás sin conexión».
- Al cerrar sesión se borran las cachés, se da de baja el push del navegador y se avisa a la API. En la pantalla de entrar se
  repite la limpieza por si la sesión venció sola.
- Cambiar `VERSION` en `sw.js` obliga a todos los navegadores a descartar la caché anterior.

## Notificaciones push

- La persona las activa en **Mi perfil → Notificaciones en este teléfono**. Llegan «orden lista para aprobar» (`oc.por_aprobar`,
  a los Administradores) y alertas importantes (`EVENTOS_PUSH` en `apps/api/src/abasto_api/push/envio.py`), solo si no apagó ese
  aviso en sus preferencias, y solo de la empresa en que las activó. Tocar el aviso abre la orden.
- Tabla `abasto.suscripcion_push` (migración `f1a3c5e7b9d2`): RLS por empresa y, para la API, por persona. El trabajo
  `push.enviar` (cola `push`) manda y borra las suscripciones vencidas (404/410 del servicio o `expira_en` pasado).
- **Local, CI y pruebas:** nada sale a internet. El navegador no se suscribe al servicio externo; se guarda una suscripción
  sintética (`https://push.invalid/local/...`) y el trabajador escribe en `.push/`. Se ven en **/dev/push** (botón «Mostrar en el
  teléfono» para ver la notificación real del service worker). La API rechaza ese endpoint fuera de local.

### Claves VAPID para producción

1. Generar una sola vez, en un equipo de confianza:
   `powershell -File infra/local/py.ps1 -m abasto_api.push.vapid --generar --contacto mailto:soporte@abasto.cl`
2. Cargar en el servicio de la API y el trabajador (Render) como variables de entorno: `ABASTO_VAPID_PUBLICA`,
   `ABASTO_VAPID_PRIVADA` (secreto, ver `secretos.md`) y `ABASTO_VAPID_CONTACTO`. Nunca al repositorio ni a la base.
3. La API valida al arrancar el envío que la pública corresponda a la privada. Sin claves no hay push y los avisos siguen por la
   bandeja y el correo.
4. Rotar la clave invalida todas las suscripciones: cada persona tiene que volver a activar las notificaciones.

TODO(definitiva): probar el envío real (`WebPushVapid`) contra FCM (Chrome/Edge Android), Mozilla y Apple antes de abrirlo a
clientes; y emitir también el aviso cuando Abastin deja propuestas listas para aprobar.

## Paso futuro a App Store y Play Store

La idea es envolver esta misma web con **Capacitor** (no se hizo todavía). Lo que ya queda preparado:

- Manifiesto, nombre, colores e íconos en un solo lugar; `generar-iconos.mjs` es la fuente de los íconos nativos
  (`npx @capacitor/assets generate` puede partir de `icono-512.png`/`maskable-512.png`).
- La app no depende de caché offline ni de rutas con datos guardados: un WebView que carga `https://app.abasto.cl` funciona igual.
- El push está detrás de `AdaptadorPush`: en las apps nativas se agrega un adaptador FCM/APNs (plugin
  `@capacitor/push-notifications`) que guarde el token en la misma tabla con otro tipo de endpoint.
- Pendientes de ese paso: cuentas de desarrollador de Apple (USD 99/año) y Google (USD 25 una vez), políticas de privacidad
  en las fichas, `capacitor.config.ts` con `server.url`, enlaces universales para abrir `/ordenes/...` y revisión de tiendas
  (Apple pide funciones propias más allá de una web: notificaciones nativas y accesos directos ayudan).
