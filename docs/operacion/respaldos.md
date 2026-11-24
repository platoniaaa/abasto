# Respaldos externos y simulacro de restauración

Para el fundador. Cubre 06 RF-OPS-007 (respaldo nocturno) y RF-OPS-008 (simulacro). El código está en
`infra/respaldo/respaldo.py`. Hay dos maneras de correrlo, con el mismo cifrado y la misma restauración:

| | Planes gratis (hoy) | Producción pagada |
| --- | --- | --- |
| Quién lo corre | GitHub Actions, `.github/workflows/respaldo.yml`, todos los días a las 06:23 UTC | Cron `abasto-respaldo` de Render |
| Dónde queda | Artefacto privado de la corrida, 30 días | AWS S3 o Cloudflare R2 |
| Qué configuras | «Planes gratis, paso a paso» | «Producción pagada: cron de Render» |

## Planes gratis, paso a paso (≈ 30 minutos, una sola vez)

Supabase Free no guarda copias y Render Free no tiene cron. El flujo `Respaldo` de GitHub lee la base con `abasto_respaldo`, la
**cifra con tu clave pública sin dejarla nunca en claro en el disco** y sube solo el archivo cifrado y su manifiesto. Si falta
algo de esta lista, falla (en rojo) y abre el aviso `respaldo-fallido`: nunca sube algo a medias ni sin cifrar.

1. **Genera el par de claves** en tu computador, en la carpeta de Abasto:

   ```powershell
   powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo generar-claves
   ```

   Muestra dos líneas. `RESPALDO_CLAVE_PRIVADA` va **solo** a tu gestor de contraseñas y a una copia fuera de línea (impresa o en
   un pendrive guardado). **Sin ella no se restaura nada, y nadie puede reponerla.** Nunca la pegues en GitHub, Render ni un chat:
   si aparece en GitHub, el flujo falla a propósito. Cierra esa ventana de PowerShell al terminar.
2. **Un secreto** [SECRETO]. En GitHub → repositorio de Abasto → *Settings → Secrets and variables → Actions →* pestaña
   **Secrets** → *New repository secret*:

   | Nombre exacto | Qué pegar (de `secretos-produccion.txt`, sección «RENDER > abasto-respaldo») |
   | --- | --- |
   | `BD_RESPALDO_PRODUCCION_URL` | El valor de `BD_RESPALDO_URL`: usuario `abasto_respaldo.<REF>`, `…pooler.supabase.com:5432/postgres?sslmode=verify-full` |

   Con tu `<REF>` y tu `<REGION>` ya puestos. Solo se admiten `sslmode` y `sslrootcert` después del `?`.
3. **Dos variables** (no son secretas). Misma página, pestaña **Variables** → *New repository variable*:

   | Nombre exacto | Qué pegar |
   | --- | --- |
   | `RESPALDO_CLAVE_PUBLICA` | Lo que salió después de `RESPALDO_CLAVE_PUBLICA=` en el paso 1 |
   | `BD_CERTIFICADO_PRODUCCION` | Todo el `.crt` que bajaste de Supabase (`puesta-en-linea.md` 3.6), desde `-----BEGIN CERTIFICATE-----` hasta `-----END CERTIFICATE-----` |

4. **Pruébalo**, después de desplegar la API con la revisión `b7d9e1f3a5c8` (sin ella, el registro del éxito falla): GitHub → *Actions → Respaldo → Run workflow* → rama `main`. Debe terminar en verde en unos 3 minutos y, abajo,
   en *Artifacts*, mostrar `respaldo-<número>`. La alerta `respaldo_fallido` del panel se cierra sola.
5. **Haz el primer simulacro** (más abajo) con ese artefacto. Un respaldo que nunca se restauró no cuenta.
6. Anota las fechas en `docs/operacion/secretos.md`.

Qué debes saber:

- **Dónde está la seguridad:** quien entre a tu cuenta de GitHub puede bajar los artefactos, pero no leerlos sin la clave privada. El
  secreto del paso 2 sí da acceso de lectura a toda la base (`abasto_respaldo` no puede escribir ninguna tabla; solo ejecuta
  `app.registrar_respaldo`): tu GitHub debe tener 2FA. GitHub queda así como encargado que guarda copias cifradas de la base.
  Con GitHub Free privado, cualquier flujo de una rama del repositorio podría leerlo (riesgo D5 de `secretos.md`): no des permiso
  de escritura en el repositorio a nadie en quien no confíes así.
- **Espacio:** GitHub Free guarda 500 MB de artefactos en toda la cuenta y hay 30 respaldos vivos. El flujo avisa cuando uno pasa
  de 13 MB; si se llena, la subida falla y te enteras por el aviso. Entonces: menos días en `retention-days` o pasar a S3/R2.
- **Minutos:** unos 3 por día, de los 2.000 gratis al mes.
- **Retención:** 30 días y GitHub los borra. Para guardar uno más tiempo, baja el artefacto (sigue cifrado).
- **El horario es aproximado:** GitHub puede atrasarlo o, rara vez, saltarse uno. La API avisa si pasan 26 h sin uno exitoso, pero
  solo mientras está despierta; un flujo que falla avisa igual por GitHub.
- **No cubre los archivos** del almacenamiento de objetos (todavía no existe en el plan gratis): solo la base.

### Si el flujo `Respaldo` falla

Abre la corrida y mira el paso en rojo. `Falló: falta la variable de entorno X` o `X debe usar …`: corrige ese secreto o variable
(la lista de arriba). `OperationalError`: la base no respondió (proyecto de Supabase en pausa, clave rotada o certificado vencido).
En *upload-artifact*: se acabó el espacio. Corregido, corre *Run workflow* otra vez y cierra el aviso `respaldo-fallido`.

## Simulacro de restauración (antes del primer piloto y cada 3 meses)

Con planes gratis no necesitas pagar ni crear nada: se restaura en el PostgreSQL local de tu PC, que ya tiene los roles de Abasto.

1. GitHub → *Actions → Respaldo* → la última corrida verde → *Artifacts* → baja `respaldo-…` y descomprímelo en una carpeta vacía
   fuera de OneDrive, por ejemplo `C:\respaldos`.
2. En la carpeta de Abasto (la segunda orden pide la clave privada sin mostrarla; pégala y Enter):

   ```powershell
   powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.local.levantar
   $env:RESPALDO_DESTINO = "C:\respaldos"
   powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo probar-restauracion
   ```

3. Debe decir `Simulacro APROBADO: … en N s`. Anota la fecha y los segundos en `docs/operacion/costos.md` o en el registro de
   operaciones, y borra `C:\respaldos`.

El guion revisa el SHA-256, descifra **en memoria** directo hacia `pg_restore` (no queda una copia descifrada en el disco, salvo la
base temporal), restaura en una base nueva `abasto_restauracion_<azar>`, compara filas de los cuatro esquemas, revisión, RLS,
políticas, dueños y permisos con el manifiesto, mide el tiempo y **borra la base**. Si dice `FALLÓ`, no se publica nada a
producción hasta que un simulacro apruebe. Con S3 o R2, `RESPALDO_DESTINO` es `s3://<depósito>/bd`, con una credencial de
**lectura**; otro servidor de prueba va en `RESTAURACION_ADMIN_URL` (con un superusuario y los roles de Abasto).

Además, cada cambio del código corre en GitHub el ciclo completo con datos sintéticos (respaldar, cifrar, descifrar, restaurar sin
superusuario, contar filas y comprobar la RLS con el rol de la API): `infra/respaldo/pruebas`, job `migraciones`.

## Restauración de verdad (si se pierde la base)

1. Supabase: crea un proyecto **nuevo** en `us-east-1` y sigue `puesta-en-linea.md` 3.4 a 3.7 (roles con tu `roles-supabase.sql`
   y certificado). **No despliegues la API todavía**: sus migraciones crearían las tablas y la restauración se niega a pisarlas.
2. Baja el último artefacto a `C:\respaldos` y corre, con la URL de `BD_MIGRACIONES_URL` del proyecto **nuevo**. Las dos primeras
   órdenes la piden sin mostrarla, para que no quede en el historial:

   ```powershell
   $s = Read-Host "URL de abasto_migraciones del proyecto nuevo" -AsSecureString
   $env:RESTAURACION_URL = [Net.NetworkCredential]::new("", $s).Password
   $env:PGSSLROOTCERT = "C:\ruta\al\certificado.crt"
   $env:RESPALDO_DESTINO = "C:\respaldos"
   powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo restaurar --confirmar-host aws-1-us-east-1.pooler.supabase.com
   Remove-Item Env:RESTAURACION_URL
   ```

   `--confirmar-host` debe ser exactamente el servidor de la URL. Se niega si la base ya tiene algún esquema de Abasto. Corre en una
   sola transacción: si falla, no queda nada a medias y se puede repetir. Debe decir `Restauración COMPLETA`.
3. Cambia en Render, Vercel y GitHub las URL al proyecto nuevo y despliega. Se pierde lo escrito después del respaldo (hasta ~26 h).
   Avisa a los clientes y revisa los envíos de ese día: la cola (`procrastinate`) vuelve como estaba al respaldar y puede repetir
   un correo.

## Dos capas en producción pagada

1. **Supabase Pro** guarda una copia diaria por 7 días. Sirve si algo se borra por error, pero restaurar deja el proyecto
   inaccesible mientras dura: no sirve para ensayar.
2. **Copia propia, cifrada, fuera de Supabase** (este documento): cada noche, en un depósito de AWS S3 (`us-east-1`) o de
   Cloudflare R2.

## Cómo funciona

- El cron corre a las 05:00 UTC (02:00 en Santiago con horario de verano). Usa el rol `abasto_respaldo`, que **solo lee**.
- Vuelca los esquemas `abasto`, `app`, `better_auth` y `procrastinate` con `pg_dump -Fc`.
- Lo cifra al vuelo con una **clave pública**. La clave privada, la única que descifra, **no está en ningún servicio**: solo en tu gestor
  de contraseñas y en una copia fuera de línea. Si alguien roba el depósito o el cron, no puede leer el respaldo.
- Sube dos archivos: `abasto_<fecha>.dump.cifrado` y su `.manifiesto.json` (filas por tabla, revisión de la base, SHA-256 y una foto de RLS, dueños y permisos).
  El manifiesto no tiene datos de clientes: solo conteos, nombres de tablas y funciones, y huellas.

## Producción pagada: cron de Render (una sola vez, ≈ 1 hora)

La imagen del cron está en `infra/docker/respaldo.Dockerfile`; el cron, en `infra/render.produccion.yaml` (`abasto-respaldo`).

1. Genera el par de claves en tu computador:

   ```powershell
   powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo generar-claves
   ```

   Guarda `RESPALDO_CLAVE_PRIVADA` en tu gestor de contraseñas y en una copia impresa o en un pendrive guardado. **Sin ella no se
   puede restaurar nada.** No la pegues en Render, GitHub ni en ningún chat.
2. Crea la cuenta de AWS (o Cloudflare R2) con 2FA y un depósito privado, con versionado y bloqueo de objetos de 30 días
   (RF-OPS-007.CA4). Crea una credencial que **solo pueda escribir objetos nuevos** en el prefijo `bd/` (sin leer ni borrar).
3. En Render, en el cron `abasto-respaldo`, completa: `BD_RESPALDO_URL` (rol `abasto_respaldo` de Supabase, con
   `sslmode=verify-full`), `RESPALDO_CLAVE_PUBLICA`, `RESPALDO_DESTINO` (`s3://<depósito>/bd`), `AWS_ACCESS_KEY_ID`,
   `AWS_SECRET_ACCESS_KEY` y, solo con R2, `RESPALDO_S3_ENDPOINT`.
4. Corre el cron a mano una vez desde el panel de Render ("Trigger Run") y revisa que aparezcan los dos archivos.

## Registro de cada corrida y alerta

Con la misma `BD_RESPALDO_URL` (`abasto_respaldo` solo lee y, además, ejecuta `app.registrar_respaldo`), cada corrida deja una fila
`respaldo_ejecucion` (tipo, estado, tamaño, SHA-256, ubicación sin credenciales). Si falla, se abre la alerta `respaldo_fallido`
del panel (o suma una ocurrencia); un respaldo de la base exitoso la cierra. El trabajador revisa cada hora que haya uno exitoso en
las últimas 26 h (`mantencion.respaldo_ausente`, solo en pruebas y producción). En GitHub Actions el éxito se registra recién
después de subir el artefacto, y la ubicación es el enlace de la corrida.

## Archivos del almacenamiento

Con `RESPALDO_ARCHIVOS_ORIGEN` (`s3://depósito/prefijo` con una credencial de solo lectura propia, `ALMACENAMIENTO_AWS_PROFILE` o
`ALMACENAMIENTO_AWS_ACCESS_KEY_ID` y `ALMACENAMIENTO_AWS_SECRET_ACCESS_KEY`, distinta de la `AWS_*` que escribe los respaldos; sin
ella el cron falla en vez de usar la misma; o una carpeta local), el mismo cron
empaqueta los archivos, los cifra con la misma clave pública y los sube al prefijo `archivos/` (o a `RESPALDO_ARCHIVOS_DESTINO`).

## Pendiente (TODO(definitiva))

- Copiar solo los objetos nuevos o cambiados desde la corrida anterior (RF-OPS-007.CA3); hoy se copian todos.
- Correr las pruebas de aislamiento completas sobre la copia restaurada (RF-OPS-008.CA2); hoy el simulacro compara RLS, políticas,
  dueños y permisos, y la prueba automática comprueba que la API solo ve su empresa en `empresa`.
