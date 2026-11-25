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

   Muestra la pública, la privada y la huella de la pública. `RESPALDO_CLAVE_PRIVADA` va **solo** a tu gestor de contraseñas y a una copia fuera de línea (impresa o en
   un pendrive guardado). **Sin ella no se restaura nada, y nadie puede reponerla.** Nunca la pegues en GitHub, Render ni un chat:
   nada te avisaría si lo haces (el flujo no puede ver secretos que no usa). Cierra esa ventana de PowerShell al terminar.

   **Fija la clave pública:** en `infra/respaldo/clave_publica.huella` reemplaza `PENDIENTE` por la huella (64 letras y números) y
   únelo por un PR. Así, quien cambie la variable de GitHub por su propia clave no logra nada: el flujo compara y falla.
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
  `app.registrar_corrida_respaldo`, con la que podría anotar un respaldo falso): tu GitHub debe tener 2FA. GitHub queda así como encargado que guarda copias cifradas de la base.
  Con GitHub Free privado, cualquier flujo de una rama del repositorio podría leerlo (riesgo D5 de `secretos.md`): no des permiso
  de escritura en el repositorio a nadie en quien no confíes así.
- **Lo que ningún código impide:** quien pueda escribir en el repositorio puede cambiar el flujo en su rama, quitarle los controles y
  correrlo con el secreto. En este repositorio (privado, GitHub Free) las reglas de rama y los conjuntos de reglas
  responden 403 (comprobado el 24-11-2026) y los ambientes protegidos exigen Pro o Team (según su documentación). Con **GitHub Pro** (4 USD al mes, por confirmar en github.com/pricing) sí: protege
  `main` y mueve el secreto a un ambiente `respaldo` que solo acepte la rama `main`.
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

> **Decisión pendiente del fundador.** RF-OPS-008.CA2 y CA4 piden restaurar en un Postgres aislado en `us-east-1`, **sin dejar una
> copia descifrada en tu equipo** ni al alcance de los agentes. El simulacro de abajo se aparta de eso: mientras dura, los datos
> reales quedan descifrados en tu disco, en un PostgreSQL aparte que se borra al terminar (borrado normal, no seguro; con BitLocker
> activo el disco va cifrado). A cambio no cuesta nada. Por eso exige escribir `--acepto-copia-local`. Si no lo aceptas, usa la
> alternativa de más abajo. Mientras corre, no tengas agentes trabajando en el equipo.

1. GitHub → *Actions → Respaldo* → la última corrida verde. Abajo, en *Artifacts*, baja `respaldo-…` y descomprímelo en una carpeta
   vacía fuera de OneDrive, por ejemplo `C:\respaldos`.
2. Copia la **huella SHA-256 de una fuente distinta del artefacto**: el *Summary* de esa corrida, o en Supabase → *SQL Editor*:
   `SELECT detalle ->> 'archivo', sha256 FROM abasto.respaldo_ejecucion WHERE estado = 'exitoso' ORDER BY terminado_en DESC LIMIT 3;`
   Si las dos no son iguales, no restaures y avisa: alguien cambió el artefacto.
3. En la carpeta de Abasto (pide la clave privada sin mostrarla; pégala y Enter):

   ```powershell
   $env:RESPALDO_DESTINO = "C:\respaldos"
   powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo probar-restauracion --acepto-copia-local --sha256 <huella>
   ```

4. Debe decir `Simulacro APROBADO: … en N s`. Anota la fecha y los segundos en `docs/operacion/costos.md` o en el registro de
   operaciones, y borra `C:\respaldos`.

Qué hace: compara la huella, descifra **en memoria** directo hacia `pg_restore`, crea un PostgreSQL **nuevo** (nunca el de
desarrollo) en `%LOCALAPPDATA%\abasto-simulacros`, con puerto y claves al azar y sin registro de consultas, restaura con
`abasto_migraciones` (sin superusuario), compara con el manifiesto cifrado filas, revisión, tablas, RLS, vistas, secuencias, índices,
restricciones, disparadores, funciones, tipos, permisos y privilegios por defecto, y **lo borra siempre**, también si falla o lo
cortas. Si se apaga el equipo a mitad, corre `… -m infra.respaldo.respaldo limpiar-simulacros` (el siguiente simulacro también lo
limpia). Si dice `FALLÓ`, no se publica nada a producción hasta que uno apruebe.

Alternativa que sí cumple CA2 y CA4: un proyecto **temporal** de Supabase en `us-east-1`, con la «Restauración de verdad» de abajo
(pasos 1 y 2) y borrando el proyecto al terminar, en menos de 24 h.

Además, cada cambio del código corre en GitHub el ciclo completo con datos sintéticos (respaldar, cifrar, descifrar, restaurar sin
superusuario, comparar todo y comprobar la RLS con el rol de la API): `infra/respaldo/pruebas`, job `migraciones`. El clúster aparte
del simulacro se prueba solo donde hay un PostgreSQL 17 completo (tu equipo); el runner de GitHub no lo trae.

## Restauración de verdad (si se pierde la base)

1. Supabase: crea un proyecto **nuevo** en `us-east-1` y sigue `puesta-en-linea.md` 3.4 a 3.7 (roles con tu `roles-supabase.sql`
   y certificado). **No despliegues la API todavía**: sus migraciones crearían las tablas y la restauración se niega a pisarlas.
2. Baja el último artefacto a `C:\respaldos`, copia su huella del *Summary* de la corrida (la base se perdió: ahí está el registro
   independiente) y corre, con la URL de `BD_MIGRACIONES_URL` del proyecto **nuevo** (se pide sin mostrarla):

   ```powershell
   $s = Read-Host "URL de abasto_migraciones del proyecto nuevo" -AsSecureString
   $env:RESTAURACION_URL = [Net.NetworkCredential]::new("", $s).Password
   $env:PGSSLROOTCERT = "C:\ruta\al\certificado.crt"
   $env:RESPALDO_DESTINO = "C:\respaldos"
   powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo restaurar --confirmar-host <servidor> --confirmar-proyecto <REF nuevo> --sha256 <huella>
   ```

   Escribe tú el servidor y el **REF del proyecto nuevo** (`abasto_migraciones.<REF>`): el servidor es el mismo para todos tus
   proyectos, así que el REF es lo que evita tocar producción. Se niega con un superusuario o si la base ya tiene algún esquema de
   Abasto. Debe decir `Restauración COMPLETA`. Si se corta (internet, luz) o dice `FALLÓ`, **repite la misma orden**: retoma desde
   donde quedó, y solo se da por cerrada si todo calza.
3. **Antes de reabrir (RF-OPS-009.CA2):** cierra todas las sesiones y vuelve a borrar lo que se borró después del respaldo.
   - Si la base vieja todavía responde: `$env:BD_RESPALDO_URL` con su URL y
     `… exportar-borrados --desde <nombre del respaldo> --salida C:\respaldos\borrados.json` (solo lleva ids).
   - Si no, escribe ese archivo a mano con los pedidos de baja que recibiste por correo desde el respaldo:
     `{"empresas": ["<id>"], "membresias": ["<id>"], "usuarios": ["<id>"]}`.

   ```powershell
   powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo despues-de-restaurar --confirmar-host <servidor> --confirmar-proyecto <REF nuevo> --borrados C:\respaldos\borrados.json
   Remove-Item Env:RESTAURACION_URL
   ```

   Con `--sin-borrados` declaras que no hubo ninguno. Solo corre en una base que `restaurar` acaba de cerrar (deja una marca) y la
   quita al terminar: en cualquier otra, también en producción, se niega. Todo va en una transacción: borra sesiones,
   verificaciones, claves de los JWT y dispositivos conocidos (todos vuelven a entrar), deja esas empresas `por_eliminar`, desactiva
   esas membresías y da de baja esas cuentas. Si un id no existe en la copia, o algo no queda hecho, no cambia nada y dice cuál.

   **Lo que no hace, y tienes que ver tú:**
   - **Contraseñas y segundas claves:** vuelven las que había al respaldar. Quien cambió la suya después (quizá porque se la
     robaron) queda con la antigua. Pide a todos que la cambien con «Olvidé mi contraseña» al entrar y, a quien haya avisado un robo
     o un cambio de 2FA en ese lapso, restablécele la 2FA desde el panel antes de reabrir.
   - **Roles, sucursales e invitaciones** cambiados después del respaldo vuelven a como estaban: pide a cada Administrador que revise
     su equipo. Perdida la base, las membresías desactivadas dependen de tu registro, igual que los borrados.
   - El producto todavía no tiene el borrado definitivo de una empresa, y sin depósito no existe el prefijo `borrados/` de
     RF-OPS-009.
4. Cambia en Render, Vercel y GitHub las URL al proyecto nuevo y despliega. Se pierde lo escrito después del respaldo (hasta ~26 h).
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
- Sube dos archivos: `abasto_<fecha>.dump.cifrado` (con las filas por tabla, la revisión y el catálogo **adentro**, también
  cifrados) y su `.manifiesto.json` (solo nombre, tamaño, duración y SHA-256).
- Si aparece un esquema que no conoce (o una tabla en `public`), falla: podría haber datos que no se copian.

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

Con la misma `BD_RESPALDO_URL` (`abasto_respaldo` solo lee y, además, ejecuta `app.registrar_corrida_respaldo`, que valida cada campo y pone la hora), cada corrida deja una fila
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
- Correr las pruebas de aislamiento completas sobre la copia restaurada (RF-OPS-008.CA2); hoy el simulacro compara el catálogo
  entero y la prueba automática comprueba que la API solo ve su empresa en `empresa`.
- Registrar el simulacro en `respaldo_ejecucion` (RF-OPS-008.CA3).
- El prefijo `borrados/` fuera de la base (RF-OPS-009.CA2) y el borrado definitivo de empresas.
- El artefacto de GitHub no cumple el bloqueo de objetos de RF-OPS-007.CA4: quien administre el repositorio puede borrarlo.
