# Errores de la página web en Sentry

Qué pegar en Vercel para que la web avise sus errores (los del servidor y los del navegador de cada persona), y qué nunca
sale hacia Sentry. La API tiene su propio proyecto y su propia variable (`SENTRY_DSN_API`, en Render): ver
[puesta-en-linea.md](puesta-en-linea.md), paso 2.

## 1. Qué pegar en Vercel

*Project Settings → Environment Variables* del proyecto `abasto-web`. Pega cada variable en el ambiente que dice la tabla y
después vuelve a desplegar (*Deployments → … → Redeploy*): Vercel no cambia las variables de un despliegue ya publicado.

| Variable | Ambientes de Vercel | Qué pegar | Si falta |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_SENTRY_DSN` | **Production** (y **Preview** si usas despliegues de prueba) | El DSN del proyecto `abasto-web` en Sentry: *Settings → Projects → abasto-web → Client Keys (DSN)*. Empieza con `https://` y termina en `.sentry.io/<número>` | La web funciona igual y **no envía nada**. En producción pégala siempre: sin ella no te enteras de los errores |
| `ABASTO_AMBIENTE` | Production: `produccion`. Preview: `pruebas` | Ya está pegada (paso 6 de la puesta en línea). Sentry la usa para separar los errores de producción de los de prueba | La web no arranca (es obligatoria desde antes) |

**No pegues:**

- `ABASTO_VERSION`: la web usa sola el código del commit que publicó Vercel (`VERCEL_GIT_COMMIT_SHA`), y con eso Sentry sabe
  en qué versión apareció cada error.
- `SENTRY_DSN_API` en Vercel: es de la API y va en Render.
- `SENTRY_AUTH_TOKEN`: hoy la web no sube mapas de código a Sentry (ver §4).

El DSN no es una contraseña: el navegador lo necesita para enviar los errores y cualquiera lo ve en la página. Aun así,
cópialo tal cual: si tiene una forma inválida (por ejemplo, le falta `https://`), la web no arranca y el despliegue lo
muestra en *Logs* con el mensaje "La variable de entorno NEXT_PUBLIC_SENTRY_DSN no es una dirección válida". Es a propósito:
un DSN mal pegado que se ignorara en silencio te dejaría sin avisos sin saberlo.

## 2. Cómo comprobar que llegan los errores

1. Con el despliegue nuevo publicado, abre `https://abastoapp.cl` y entra.
2. En Sentry, *Issues*, filtra por el proyecto `abasto-web` y el ambiente `produccion`. Un despliegue sano no trae errores:
   para ver uno de prueba, en el navegador abre las herramientas de desarrollo (F12), pestaña *Console*, y escribe
   `setTimeout(() => { throw new Error("prueba-monitoreo") })`. En un minuto aparece un error `Error` en Sentry.
3. Abre el error: debe traer `environment = produccion`, `release` = el commit publicado y, si vino de una pantalla, la
   etiqueta `solicitud_id`, que es el mismo "Código de referencia" que vio la persona. El texto del error sale reemplazado por
   su tipo (`Error`): es el filtro de datos (§3), no una falla.
4. Resuelve el error de prueba en Sentry (*Resolve*).

## 3. Qué nunca sale hacia Sentry

La web filtra cada evento antes de enviarlo (`apps/web/src/lib/monitoreo.ts`, igual que la API en
`apps/api/src/abasto_api/monitoreo.py`):

- Ni cookies, ni cabeceras, ni el cuerpo de las peticiones, ni la consulta (`?…`) de las direcciones, ni variables locales.
- Ni los tokens de los enlaces de invitación, aprobación, pedido al proveedor y restablecimiento de contraseña.
- Ni correos, RUT ni teléfonos en ningún texto: salen como `[correo]`, `[rut]`, `[telefono]`.
- El texto de las excepciones se reemplaza por su tipo (y su código, si lo tiene): ahí podrían ir nombres de productos o de
  empresas.
- Ni lo que se escribe en la consola del navegador ni los clics y teclas: esas "migas" pueden llevar nombres de productos,
  proveedores o empresas, y se descartan. Quedan las navegaciones y las peticiones, sin consulta ni token.
- Sin grabación de sesiones de pantalla.
- Del usuario solo puede salir su identificador interno (un UUID), nunca el correo ni el nombre.

Si el monitoreo de Sentry falla al iniciar, la web sigue funcionando sin él y deja en los registros de Vercel un aviso
"El monitoreo no inició (…); la web sigue sin él.".

## 4. Pendiente

- **Mapas de código.** Sin subirlos, la línea de un error del navegador en producción es la del archivo compilado: se sabe
  qué pasó, en qué pantalla y con qué código de referencia, pero no la línea exacta del código fuente. Subirlos pide un
  `SENTRY_AUTH_TOKEN` (secreto) en la construcción de Vercel y un cambio en `next.config.ts`; se hará cuando haga falta.
