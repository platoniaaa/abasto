# Entrar con Google y con Microsoft

Guía para el fundador, paso a paso. Las dos cosas son gratis y no necesitan tarjeta. Mientras no existan las claves, Abasto
funciona igual y los botones «Continuar con Google» y «Continuar con Microsoft» no aparecen.

Direcciones de vuelta (URI de redirección) que se piden más abajo:

| Ambiente | Google | Microsoft |
| --- | --- | --- |
| Local | `http://localhost:3010/api/auth/callback/google` | `http://localhost:3010/api/auth/callback/microsoft` |
| Producción | `https://<dominio de la web>/api/auth/callback/google` | `https://<dominio de la web>/api/auth/callback/microsoft` |

`<dominio de la web>` es el mismo valor de `BETTER_AUTH_URL` sin `https://`. Si en local usas otro puerto, cambia `3010`.

Alcances (permisos) que se piden: solo `openid`, `email` y `profile`. Abasto no lee correos, archivos ni calendario.

## 1. Google (Google Cloud Console)

1. Entra a https://console.cloud.google.com con la cuenta de Google de la empresa.
2. Arriba, en el selector de proyectos, elige «Proyecto nuevo». Nombre: `Abasto`. Crear.
3. Menú ☰ → «APIs y servicios» → «Pantalla de consentimiento de OAuth» (o «Google Auth Platform»).
   - Tipo de usuario: **Externo**.
   - Nombre de la app: `Abasto`. Correo de asistencia: el tuyo. Logo: opcional.
   - Dominios autorizados: el dominio de la web de producción.
   - Enlaces: la página de privacidad (`/privacidad`) y de términos (`/terminos`) de la web.
   - Alcances: agrega `openid`, `.../auth/userinfo.email` y `.../auth/userinfo.profile`. Nada más (así no hace falta revisión de Google).
   - Publica la app («Publicar app» / «En producción»). Mientras esté «En prueba», solo entran los correos que agregues como usuarios de prueba.
4. «APIs y servicios» → «Credenciales» → «Crear credenciales» → «ID de cliente de OAuth».
   - Tipo de aplicación: **Aplicación web**. Nombre: `Abasto web`.
   - Orígenes autorizados de JavaScript: `http://localhost:3010` y `https://<dominio de la web>`.
   - URI de redireccionamiento autorizados: las dos de la columna Google de la tabla de arriba.
   - Crear. Google muestra el **ID de cliente** y el **Secreto del cliente**.
5. Guarda los dos:
   - En tu `.env` local: `GOOGLE_CLIENT_ID=...` y `GOOGLE_CLIENT_SECRET=...`.
   - En producción (variables del proyecto de la web en Vercel): las mismas dos, el secreto marcado como secreto.
   - Nunca en un archivo del repositorio ni en un chat.

## 2. Microsoft (Microsoft Entra)

Sirve para cuentas de trabajo (Outlook/Teams de la empresa, Microsoft 365) y cuentas personales (outlook.com, hotmail.com).

1. Entra a https://entra.microsoft.com con una cuenta Microsoft (si no tienes inquilino, una cuenta personal sirve).
2. «Identidad» → «Aplicaciones» → «Registros de aplicaciones» → «Nuevo registro».
   - Nombre: `Abasto`.
   - Tipos de cuenta admitidos: **«Cuentas en cualquier directorio organizativo y cuentas Microsoft personales»** (multiinquilino + personales). Esto corresponde a `MICROSOFT_TENANT_ID=common`.
   - URI de redirección: plataforma **Web**, `http://localhost:3010/api/auth/callback/microsoft`. Registrar.
3. En la app: «Autenticación» → «Agregar URI» → la de producción de la tabla. Guardar. No marques «Tokens de acceso» ni «Tokens de id» (flujo implícito): no se usan.
4. «Certificados y secretos» → «Nuevo secreto de cliente». Descripción: `Abasto web`. Vencimiento: 24 meses. Agregar.
   Copia el **Valor** en ese momento (después no se vuelve a ver). Anota en el calendario la fecha de vencimiento para renovarlo.
5. «Permisos de API»: deja solo `Microsoft Graph` → `openid`, `email`, `profile` (delegados). Quita `User.Read` si aparece: no se usa.
6. «Información general»: copia el **Id. de aplicación (cliente)**.
7. Opcional pero recomendado, «Personalización de marca»: nombre, logo, URL de términos y privacidad, y «Comprobación del editor» si la empresa tiene MPN. Sin esto Microsoft muestra «no comprobado» en la pantalla de permiso.
8. Guarda:
   - `.env` local y variables de producción: `MICROSOFT_CLIENT_ID=<Id. de aplicación>`, `MICROSOFT_CLIENT_SECRET=<Valor>`, `MICROSOFT_TENANT_ID=common`.

## 3. Comprobar

1. Reinicia la web. En `/entrar` y en `/registro` aparecen los botones.
2. Crea una cuenta con Google: te pide aceptar términos y privacidad, después registrar la empresa.
3. Si ya tenías cuenta con contraseña y el mismo correo, entrar con Google o Microsoft la une a la tuya (solo si el proveedor dice que el correo está verificado). Queda en la auditoría como «Unió su cuenta de Google o Microsoft».

## Qué hace Abasto por seguridad

- Solo acepta correos que Google o Microsoft dan por verificados; si no, vuelve a `/entrar` con un aviso.
- `state` y PKCE activos (Better Auth); las vueltas son siempre a rutas internas de la web.
- La verificación en dos pasos y las reglas de sesión de la API aplican igual que con contraseña.

## Prueba en local sin cuentas reales

Con `ABASTO_AMBIENTE=local` y `ABASTO_OAUTH_SIMULADO=1` en el `.env`, los dos botones abren una pantalla simulada de la propia web
(`/oauth-simulado`) donde eliges el correo. En pruebas y producción la web no arranca con esa variable. Recorrido:
`CANAL=msedge BASE=http://localhost:3080 node pruebas_e2e/recorrido_entrar_con_google.mjs`.
