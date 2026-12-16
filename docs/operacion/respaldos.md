# Respaldos externos y simulacro de restauración

Para el fundador. Cubre 06 RF-OPS-007 (respaldo nocturno) y RF-OPS-008 (simulacro). El código está en
`infra/respaldo/respaldo.py`; la imagen del cron, en `infra/docker/respaldo.Dockerfile`; el cron, en
`infra/render.produccion.yaml` (`abasto-respaldo`).

## Dos capas

1. **Supabase Pro** guarda una copia diaria por 7 días. Sirve si algo se borra por error, pero restaurar deja el proyecto
   inaccesible mientras dura: no sirve para ensayar.
2. **Copia propia, cifrada, fuera de Supabase** (este documento): cada noche, en un depósito de AWS S3 (`us-east-1`) o de
   Cloudflare R2.

## Cómo funciona

- El cron corre a las 05:00 UTC (02:00 en Santiago con horario de verano). Usa el rol `abasto_respaldo`, que **solo lee**.
- Vuelca los esquemas `abasto`, `app`, `better_auth` y `procrastinate` con `pg_dump -Fc`.
- Lo cifra con una **clave pública**. La clave privada, la única que descifra, **no está en ningún servicio**: solo en tu gestor
  de contraseñas y en una copia fuera de línea. Si alguien roba el depósito o el cron, no puede leer el respaldo.
- Sube dos archivos: `abasto_<fecha>.dump.cifrado` y su `.manifiesto.json` (filas por tabla, revisión de la base, SHA-256).
  El manifiesto no tiene datos de clientes, solo conteos.

## Lo que haces tú, una sola vez (≈ 1 hora)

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

## Simulacro de restauración (antes del primer piloto y cada 3 meses)

El respaldo trae los dueños y los permisos de cada rol. El servidor donde se restaura necesita antes los roles: corre
`infra/sql/roles.sql`. Los respaldos hechos antes del 16-12-2026 no traen permisos y no aprueban
el simulacro: haz uno nuevo.

Necesitas: la clave privada, una credencial de **lectura** del depósito (distinta de la del cron) y un Postgres 17 desechable
**con un usuario superusuario** (el Postgres local de tu worktree u otro Postgres propio). Un proyecto de Supabase no sirve para el
simulacro: no entrega superusuario y los dueños de las tablas no se pueden restaurar.

```powershell
$env:RESPALDO_DESTINO = "s3://<depósito>/bd"
$env:RESTAURACION_ADMIN_URL = "<URL del Postgres desechable, con un usuario que pueda crear bases>"
$env:RESPALDO_CLAVE_PRIVADA = "<de tu gestor de contraseñas>"
powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo probar-restauracion
Remove-Item Env:RESPALDO_CLAVE_PRIVADA
```

El guion baja el respaldo más nuevo, revisa su SHA-256, lo descifra **en memoria** directo hacia `pg_restore` (no queda una copia
descifrada en el disco), lo restaura en una base nueva `abasto_restauracion_<azar>`, compara filas y revisión con el manifiesto,
mide el tiempo y **borra la base**. Solo muestra conteos y tiempos: `Simulacro APROBADO: ... en N s`. Si dice `FALLÓ`, no se
publica nada a producción hasta que un simulacro apruebe. Después del ensayo, borra el Postgres desechable.

Anota la fecha y el tiempo del simulacro en `docs/operacion/costos.md` o en el registro de operaciones.

## Volcado previo a una migración (GitHub)

Antes de migrar, GitHub guarda un volcado cifrado con `RESPALDO_CLAVE_PUBLICA` (`volcado.dump.cifrado`). Para abrirlo, bájalo de la
corrida de GitHub Actions y, en tu computador:

```powershell
$env:RESPALDO_CLAVE_PRIVADA = "<de tu gestor de contraseñas>"
powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m infra.respaldo.respaldo descifrar-volcado --entrada volcado.dump.cifrado --salida volcado.dump
Remove-Item Env:RESPALDO_CLAVE_PRIVADA
```

`volcado.dump` queda **sin cifrar y con datos de clientes**: restáuralo con `pg_restore` y bórralo apenas termines.

## Registro de cada corrida y alerta

Con `BD_RESPALDO_REGISTRO_URL` (la URL de `abasto_worker`, que solo ejecuta `app.registrar_respaldo`), cada corrida deja una fila
`respaldo_ejecucion` (tipo, estado, tamaño, SHA-256, ubicación sin credenciales). Si falla, se abre la alerta `respaldo_fallido`
del panel (o suma una ocurrencia); un respaldo de la base exitoso la cierra. El trabajador revisa cada hora que haya uno exitoso en
las últimas 26 h (`mantencion.respaldo_ausente`, solo en pruebas y producción).

## Archivos del almacenamiento

Con `RESPALDO_ARCHIVOS_ORIGEN` (`s3://depósito/prefijo` con una credencial de solo lectura propia, `ALMACENAMIENTO_AWS_PROFILE` o
`ALMACENAMIENTO_AWS_ACCESS_KEY_ID` y `ALMACENAMIENTO_AWS_SECRET_ACCESS_KEY`, distinta de la `AWS_*` que escribe los respaldos; sin
ella el cron falla en vez de usar la misma; o una carpeta local), el mismo cron
empaqueta los archivos, los cifra con la misma clave pública y los sube al prefijo `archivos/` (o a `RESPALDO_ARCHIVOS_DESTINO`).

## Empresas borradas y respaldos

Un respaldo anterior a un borrado todavía trae los datos de esa empresa hasta que vence (30 días). Si alguna vez se restaura uno en
producción, antes de abrir la web: anota las filas `empresa.eliminada` de `abasto.auditoria` de la base que se reemplaza y vuelve a
borrar esas empresas. Las que en el respaldo ya estaban `por_eliminar` con el plazo vencido las borra solo el trabajador
(`empresa.eliminar`, cada hora); las demás hay que programarlas otra vez.

## Pendiente (TODO(definitiva))

- Dejar `borrados/{empresa_id}.json` en el bucket al borrar una empresa, para no depender de la base reemplazada (06 RF-SEG-028.CA5).

- Copiar solo los objetos nuevos o cambiados desde la corrida anterior (RF-OPS-007.CA3); hoy se copian todos.
- Correr las pruebas de aislamiento sobre la copia restaurada (RF-OPS-008.CA2).
