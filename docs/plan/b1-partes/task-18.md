### Task 18: Recorrido completo en local y demo de cierre de B1

**Revisión de Alembic (D43):** no.

Cumple la demo de la fila B1 de 08 §3.2 (recorrido automático `pruebas_e2e/pruebas/b1.spec.ts` y guion `docs/operacion/demo-b1.md`); 08 RF-ETP-010.CA1 (la parte de B1: la fila B1 de 08 §3.2 queda corregida con la tabla de diferidos y cada ID de esa fila está en un solo bloque); 08 RF-ETP-020.CA1 (la parte de B1: cada CA de los IDs de la fila B1, y de los que la tabla D14 del plan B0 entrega a B1, tiene una prueba que lo nombra, un paso del guion o una fila de "Diferidos con motivo"). Completa la parte web de 01 RF-ADM-001.CA3 (la página `/plataforma`); el CA sigue asignado a la Tarea 8, que cumple la parte de la API. Los títulos del recorrido nombran CA que ya cumplen las Tareas 10 a 17: los refuerzan de punta a punta y no cambian su tarea dueña.

**Requiere del fundador** (ningún agente lo hace por él; Global Constraints, "Google" y "Secretos nuevos"):

1. Google (D17, pregunta 71, plan sin costo): crear en Google Cloud un proyecto, su pantalla de consentimiento (tipo "Externo", en modo de prueba, con su propia cuenta de Google como usuario de prueba) y un cliente OAuth de tipo "Aplicación web" con el origen `http://localhost:3000` y el URI de retorno `http://localhost:3000/api/auth/callback/google`; escribir él mismo `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` en su `.env` con un editor (nunca en el chat ni en la terminal compartida con un agente), reiniciar la web y hacer la entrada real con Google de la segunda pyme en el paso 5 del guion. Si no lo hace, el guion anota `Google: pendiente del fundador` y B1 cierra su fase local con la entrada simulada de las Tareas 14 y 16.
2. Super-admin (01 RF-ADM-001.CA1 y CA3): correr él mismo `uv run --env-file .env abasto-admin otorgar-super-admin fundador@abasto.test` en el paso 15 del guion y ver que `/plataforma` le abre a él y no a un Administrador.
3. Revisar la demo local paso por paso, con fecha, y aprobarla o dejar observaciones en `docs/operacion/demo-b1.md` (RF-ETP-011.CA2 en su forma local; ver la decisión de abajo sobre `docs/demos/`).

**Decisiones de esta tarea** (el controlador las copia a "Desviaciones y decisiones del plan" al unir las partes):

- Decisión del plan: las utilidades de cobertura (`ids_de_fila`, `criterios_por_requisito`, `criterios_de_bloque`, `criterios_entregados`, `criterios_diferidos`, `criterios_citados`, `criterios_de_texto` y `tabla_de_diferidos_para_08`) nacen aquí, en `apps/api/pruebas/utiles_especificacion.py`, con el bloque como parámetro; la Tarea 28 del plan B0, que sigue pendiente con la fase B, las usa con `"B0"` en lugar de escribir las suyas — por qué: B1 llega antes que la Tarea 28 de B0 y las dos piden lo mismo — costo si me equivoco: la Tarea 28 de B0 ajusta los nombres de su texto (media hora).
- Decisión del plan: el conjunto de CA que B1 debe cubrir es la fila B1 de 08 §3.2 (70 IDs, 407 CA al escribir este plan) más los 9 CA que la tabla D14 del plan B0 entrega a B1 (`RF-ARQ-001.CA5`, `RF-ARQ-003.CA2`, `RF-ARQ-006.CA2`, `RF-BD-027.CA8`, `RF-BD-028.CA3`, `RF-PRU-001.CA1`, `RF-PRU-001.CA5`, `RF-SEG-018.CA2`, `RNF-SEG-001.CA4`) — por qué: el esquema del plan dice que esos CA "se cierran en la tarea que los nombra" y nadie más los cuenta — costo si me equivoco: ninguno funcional; si 08 cambia un CA de la fila, la prueba de conteo lo muestra y se actualiza con la cita.
- Decisión del plan: en "Diferidos con motivo", un CA diferido solo en parte se escribe `CAn (solo <lo que se difiere>)`; un CA sin esa marca está diferido completo. La prueba exige prueba o paso para todo CA de B1 salvo los diferidos completos, así que un diferido en parte necesita su prueba. La Step 5 reescribe las filas del encabezado que no siguen la regla y saca la mención de `RF-PLAT-011` sin CA (la propuesta `empresa.actualizar_datos` está en sus "Relacionados", no en un CA) a una nota bajo la tabla — por qué: una lectura automática no distingue "(motor)" de "(pantalla de inicio de cada rol)" y, sin la marca, un CA a medias quedaría sin prueba — costo si me equivoco: reescribir el paréntesis de una fila.
- Decisión del plan: la corrección de 08 no toca la celda "IDs que cubre" de la fila B1; agrega bajo la tabla de §3.2 el apartado `##### CA de B1 que se cierran en otro bloque`, con una fila por CA generada por `tabla_de_diferidos_para_08`, y una prueba exige que ese texto esté tal cual en 08 — por qué: la celda sigue siendo legible por `ids_de_fila` y el apartado no puede quedar distinto del plan — costo si me equivoco: mover el apartado a otra sección de 08 (una línea en la prueba).
- Decisión del plan: `b1.spec.ts` corre solo en el proyecto `chromium`, en modo `serial`; `base.spec.ts` sigue en los tres navegadores — por qué: el recorrido escribe en la base local y en el buzón compartidos, y cada paso depende del anterior; la forma de las pantallas en Firefox y WebKit la prueba la Tarea 15 — costo si me equivoco: un error de formulario propio de Firefox o Safari aparece recién en los recorridos de B10 (RF-PRU-004).
- Decisión del plan: el recorrido no borra la base; cada corrida usa un sufijo propio (`ABASTO_E2E_CORRIDA`, base 36 de la hora) en los correos y en los nombres de empresa, y su propio buzón `.buzon/e2e/`, que la preparación global vacía — por qué: se puede correr muchas veces sobre el clúster de `levantar` sin chocar con "Ya tienes una cuenta" — costo si me equivoco: la base local acumula empresas sintéticas de corridas viejas; se limpian rehaciendo el clúster.
- Decisión del plan: el recorrido envejece `better_auth.session.reautenticado_en` con `uv run python -m infra.local.e2e envejecer-reautenticacion <correo> 11` antes de dar el rol Administrador. La herramienta usa `BD_ADMIN_URL` (la regla de B0 la permite en herramientas locales), corre solo con `ABASTO_AMBIENTE` `local` o `ci` y solo con correos `@abasto.test` — por qué: toda sesión nueva fija `reautenticado_en` (D15), así que sin envejecerla el diálogo de contraseña no aparecería y no se vería el caso "vencida"; esperar 10 minutos reales no cabe en una prueba — costo si me equivoco: si la web reutiliza tokens (Tarea 14, decisión de la Tarea 8), el envejecimiento tarda hasta 5 min en valer; se corrige igual que allá.
- Decisión del plan: el límite de 2 usuarios se muestra en la primera pyme (Administrador + Comprador invitado; la invitación del Encargado choca) y el flujo del Encargado de sucursal se muestra en la segunda pyme — por qué: en Gratis no hay cupo para los dos en la misma empresa, y la demo pide ver los dos roles invitados y el límite — costo si me equivoco: ninguno.
- Decisión del plan: la página web `/plataforma` la crea esta tarea, fuera del grupo `(app)` (no exige empresa activa): a quien no es super-admin le muestra "No tienes permiso para ver esta página." (01 RF-ADM-001.CA3) y al super-admin "El panel de plataforma llega en B2." (RF-ADM-001.CA6 está diferido a B2). No agrega rutas a la API — por qué: la demo pide ver la respuesta de una ruta de plataforma y en B1 `/api/v1/plataforma/` no tiene rutas reales (Tarea 8); inventar una ruta de API cambiaría el contrato de 07 — costo si me equivoco: B2 reemplaza el contenido de la página.
- Decisión del plan: el recorrido no corre `abasto-admin otorgar-super-admin`; lo corre el fundador en la demo — por qué: `super_admin_max` es 2 y cada corrida crearía una cuenta más; el comando ya tiene sus pruebas en la Tarea 5 — costo si me equivoco: el lado del super-admin de `/plataforma` queda probado solo por Vitest y por la demo.
- Decisión del plan: la entrada real con Google usa la cuenta de Google del fundador, cuyo correo queda solo en la base local de su PC, y el paso 18 del guion la elimina al terminar ("Eliminar mi cuenta", 01 RF-PLAT-008). Es la única excepción a "solo datos sintéticos" (C1, RF-ETP-011.CA4) y queda anotada en el guion — por qué: Google no emite cuentas `@abasto.test` — costo si me equivoco: ninguno fuera del PC; si el fundador no la quiere, el paso 5 se hace con correo y queda `Google: pendiente del fundador`.
- Decisión del plan: el guion de la demo local vive en `docs/operacion/demo-b1.md`, con su resultado y su aprobación. El registro de cierre en `docs/demos/` y el estado "cerrado" en `docs/plan/README.md` esperan a la fase nube, porque 08 RF-ETP-011.CA1 y RF-ETP-021.CA2 y CA3 piden la demo y los recorridos en el ambiente de pruebas (D18). El README dice "fase local terminada" — por qué: B1 se probó solo en el PC por pedido del fundador — costo si me equivoco: si el fundador da B1 por cerrado sin la fase nube, se copia el guion a `docs/demos/<fecha>-b1-cuentas-empresa-equipo.md` y se cambia una celda del README.
- Decisión del plan: el recorrido lee la auditoría y la bandeja por atributos de datos: `data-accion="<accion>"` en cada fila de `/auditoria` y `data-evento="<evento>"` y `data-leido="si"|"no"` en cada aviso de `/avisos`. Si la Tarea 17 no los dejó, esta tarea los agrega (una línea por pantalla, sin cambiar lo que se ve) — por qué: el texto en palabras de cada acción puede cambiar en su capítulo dueño y el recorrido no debe romperse por eso — costo si me equivoco: ninguno.
- Decisión del plan: el aislamiento se ve en la web con `/configuracion/sucursales/<id>`: con un id propio responde 200 y con el de la otra empresa 404. La comprobación del id propio va primero para que una ruta inexistente (que también daría 404) no pase por buena. Si la Tarea 17 editó las sucursales en un diálogo, sin esa ruta, esta tarea crea la página mínima de detalle, sin `loading.tsx` en su segmento, para que `notFound()` responda 404 y no 200 con streaming — por qué: el navegador nunca tiene el token de la API, así que el recorrido no puede llamar a la API directo — costo si me equivoco: una página de solo lectura más.

**Files:**
- Create: `pruebas_e2e/pruebas/b1.spec.ts`; `pruebas_e2e/utiles/datos.ts`, `pruebas_e2e/utiles/buzon.ts`, `pruebas_e2e/utiles/cuentas.ts`, `pruebas_e2e/utiles/equipo.ts`, `pruebas_e2e/utiles/local.ts`; `pruebas_e2e/preparacion_global.ts`
- Create: `infra/local/e2e.py`
- Create: `apps/web/src/app/plataforma/page.tsx`, `apps/web/src/app/plataforma/page.test.tsx`
- Create solo si la Tarea 17 no la dejó: `apps/web/src/app/(app)/configuracion/sucursales/[id]/page.tsx`
- Create: `apps/api/pruebas/calidad/test_cobertura_b1.py`, `apps/api/pruebas/herramientas/test_e2e_local.py`
- Create: `docs/operacion/demo-b1.md`
- Modify: `pruebas_e2e/playwright.config.ts` (variables del recorrido, `globalSetup`, `testMatch` por proyecto, `TRABAJADOR_EN_PROCESO` de la API)
- Modify: `apps/api/pruebas/utiles_especificacion.py` (utilidades de cobertura), `infra/rutas.py` (`RUTA_PLAN_B1`, `RUTA_DEMO_B1`)
- Modify, solo si faltan los atributos: la página de `/auditoria` y la de `/avisos` de la Tarea 17 (`data-accion`, `data-evento`, `data-leido`)
- Modify: `docs/plan/<fecha>-b1-cuentas-empresa-equipo.md` (filas de "Diferidos con motivo" con la marca `(solo …)` y la nota de RF-PLAT-011)
- Modify: `docs/requerimientos/08-etapas-y-construccion.md` §3.2 (apartado `##### CA de B1 que se cierran en otro bloque`, citando C3, D18 y el plan B1)
- Modify: `docs/plan/README.md` (estado de B1)
- Test: `apps/api/pruebas/calidad/test_cobertura_b1.py`, `apps/api/pruebas/herramientas/test_e2e_local.py`, `apps/web/src/app/plataforma/page.test.tsx`, `pruebas_e2e/pruebas/b1.spec.ts` y el propio guion, paso por paso

**Interfaces:**
- Consumes:
  - B0: `RAIZ_REPO`, `RUTA_08`, `RUTA_PLAN` (plan B0) y `RUTAS_CAPITULOS` de `infra/rutas.py`; `tabla_markdown` de `utiles_especificacion.py`; la configuración de Playwright de la Tarea 18 de B0 (`webServer` con `npm run start -w apps/web -- -p 3000` y `uv run --env-file .env abasto-api`, `WEB_URL`, `API_URL`); `infra.local.levantar`; las fixtures `base_desechable` (`UrlsBase` con `admin`, `migraciones`, `api`, `trabajador`, `auth`).
  - Tarea 5: `uv run --env-file .env abasto-admin otorgar-super-admin <correo>` (sale con 0 al otorgar; `super_admin_max` = 2).
  - Tarea 6: `uv run --env-file .env python -m infra.seeds.cargar dos_empresas` (el guion no lo usa: registra sus pymes por la web) y la batería de aislamiento que cubre RF-PRU-002 en la base.
  - Tarea 7: el formato del buzón (versión 1): por mensaje, un `.eml` y un `.json` con `v` (1), `id`, `creado_en`, `pieza`, `tipo`, `destinatario`, `remitente`, `asunto`, `enlaces`, `referencia` y `archivo`; los tipos `verificacion` e `invitacion`; `ABASTO_BUZON_DIR`; `uv run --env-file .env python -m infra.local.buzon [--para <correo>] [--ultimos N]`; `ETIQUETA_DE_ROL` (`Administrador`, `Comprador`, `Encargado de sucursal`).
  - Tarea 8: `utiles_auth.py` con `crear_usuario_ba(conexion_auth, correo, ...) -> UsuarioBA`, `crear_sesion_ba(conexion_auth, usuario, empresa_id, *, vigencia, reautenticado_en) -> SesionBA`, `crear_empresa_prueba`, `crear_sucursal_prueba`, `crear_membresia_prueba` y `ahora()`; `reauth_en` en el token desde `session.reautenticado_en`, con un token nuevo por llamada.
  - Tareas 13 a 17, las pantallas y sus nombres accesibles, tal como los usa el recorrido (si una tarea dejó otro nombre, se cambia el recorrido, no la pantalla):
    - `/registro`: campos "Nombre", "Correo" (de solo lectura cuando viene de una invitación) y "Contraseña", casilla con nombre que contiene "Términos", botón "Crear cuenta"; después, el texto "Revisa tu correo: te enviamos un enlace a <correo> para continuar." y el botón "Reenviar correo" (01 RF-PLAT-001.CA2).
    - `/entrar`: "Correo", "Contraseña", botón "Entrar"; "Continuar con Google" solo con Google configurado (D17).
    - `/crear-empresa`: campo "Nombre de tu empresa" y botón "Crear mi empresa"; lleva a `/inicio`.
    - La barra superior (`role="banner"`) con el nombre de la empresa activa; el menú `role="navigation"` con nombre "Menú principal"; el mensaje "No tienes permiso para <acción>. Pídeselo a un Administrador de tu empresa." (01 RF-PLAT-040.CA2).
    - `/configuracion/sucursales`: fila de "Sucursal principal", el texto "1 de 1" y el botón "Agregar sucursal" deshabilitado en el límite; `/configuracion/sucursales/[id]` con el nombre de la sucursal.
    - `/configuracion/usuarios`: botón "Invitar" que abre un formulario con "Correo", "Rol" (opciones "Administrador", "Comprador", "Encargado de sucursal"), una casilla por sucursal activa y el botón "Enviar invitación"; una fila (`role="row"`) por membresía o invitación con el correo y una celda con el rol y otra con el estado ("Pendiente" para la invitación); en cada fila de membresía, el botón "Cambiar rol", que abre "Rol" y "Guardar"; el mensaje de límite de 01 RF-PLAT-063.CA2 con "Quiero el plan Pago"; el diálogo `role="dialog"` "Confirma tu contraseña" con el campo "Contraseña" y los botones "Confirmar" y "Cancelar", que repite la acción al confirmar (Tarea 17, D15).
    - `/invitacion/[token]`: empresa, rol, quién invitó y vencimiento, con "Crear cuenta", "Entrar" y, solo con Google configurado, "Continuar con Google"; al terminar, el botón "Aceptar invitación" si la aceptación no es automática, y luego `/inicio`.
    - `/auditoria`: filas `tbody tr[data-accion]` de la más nueva a la más antigua, con el nombre del actor y los cambios "antes → después" con las etiquetas de rol; `/avisos`: un elemento por aviso con `data-evento`, `data-leido` y el nombre de la empresa, y el botón "Marcar todo como leído".
  - Tarea 14: el cliente de servidor `apps/web/src/lib/api.ts` (solo servidor) y la respuesta de `GET /api/v1/sesion` de la Tarea 10 con `usuario.es_super_admin`.
- Produces:
  - `infra/rutas.py`: `RUTA_PLAN_B1: Path` (el único archivo `docs/plan/*-b1-cuentas-empresa-equipo.md`; si hay cero o más de uno, la importación lanza `RuntimeError("Debe haber exactamente un plan de B1 en docs/plan/")`) y `RUTA_DEMO_B1: Path = RAIZ_REPO / "docs" / "operacion" / "demo-b1.md"`.
  - `apps/api/pruebas/utiles_especificacion.py`:
    - `BLOQUES: tuple[str, ...] = ("B0", "B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "B9", "B10")`.
    - `@dataclass(frozen=True) class Diferidos: completos: frozenset[str]; parciales: frozenset[str]` (un CA que aparece una vez con `(solo …)` es parcial aunque aparezca en otra fila sin la marca; `completos` nunca incluye un parcial).
    - `ids_de_fila(ruta_08: Path, bloque: str) -> list[str]`: lee la celda "IDs que cubre" de la fila de 08 §3.2 que empieza con `| <bloque> ·`; los grupos van separados por `;`, los elementos por `,`; un elemento es `<PREFIJO>-NNN`, `NNN` (toma el prefijo anterior del grupo) o `NNN a MMM` (expande el rango). Devuelve los IDs en orden y sin repetir. Un elemento que no sigue la forma lanza `ValueError(f"08 §3.2, {bloque}: no entiendo «{elemento}»")`.
    - `criterios_por_requisito(capitulos: Mapping[str, Path]) -> dict[str, tuple[str, ...]]`: por cada encabezado `#### <ID> ·` o `##### <ID> ·` (`<ID>` = `R(?:N)?F-[A-Z]+-\d{3}`) de cada capítulo, sus CA (líneas `N. **CAk (...).**`) hasta la siguiente línea que empieza con `#`, como `("RF-PLAT-001.CA1", ...)`. Un ID repetido en dos capítulos lanza `ValueError`.
    - `criterios_de_bloque(ruta_08: Path, bloque: str, capitulos: Mapping[str, Path]) -> set[str]`: los CA de todos los IDs de `ids_de_fila`; un ID sin encabezado o sin CA lanza `ValueError(f"08 §3.2, {bloque}: {id_} no tiene criterios en los capítulos")`.
    - `criterios_de_texto(texto: str) -> list[tuple[str, str | None]]`: los CA de un texto de celda, con el texto del `(solo …)` que lo sigue o `None`. Ignora los prefijos de capítulo (`01 `, `06 `, `07 `), acepta `ID.CAn`, `CAn` suelto (del último ID), `CAn a CAm` (rango del mismo ID), `,` e `y`, y descarta entero el contenido de cada paréntesis (no lee IDs dentro de él). `—` y el texto vacío devuelven `[]`. Un ID sin CA lanza `ValueError(f"{id_} sin CA en «{texto}»")`; un `CAn` sin ID anterior, `ValueError(f"CA suelto sin ID en «{texto}»")`.
    - `criterios_diferidos(ruta_plan: Path, titulo: str = "Diferidos con motivo") -> Diferidos`: la columna "CA" de la tabla bajo ese encabezado, con `criterios_de_texto`.
    - `criterios_entregados(ruta_plan_b0: Path, bloque: str) -> set[str]`: los CA de la columna "CA" de la tabla que sigue a la línea que empieza con `**CA de IDs de B0 que se cierran en otro bloque (D14).**`, en las filas cuya celda "Bloque" contiene `bloque` como palabra (`\bB1\b`, que no toma `B10`).
    - `criterios_citados(raiz: Path, guiones: Sequence[Path] = (), archivos: Iterable[Path] | None = None) -> set[str]`: con `archivos=None`, los de `git ls-files --cached --others --exclude-standard -- '*.py' '*.ts' '*.tsx'` bajo `raiz`. En `.py`, los argumentos de texto de toda llamada `<algo>.criterio(...)` del árbol `ast` (los comentarios y los textos sueltos no cuentan). En `.ts` y `.tsx`, todos los `ID.CAn` seguidos con que empieza el título de `test(`, `it(`, `describe(`, `test.describe(` o `test.describe.serial(` (comillas simples, dobles o invertidas), separados por ` · `, `, `, ` y ` o un espacio, hasta el primer texto que no es un ID (un ID que aparece después de ese texto no cuenta); así se leen la forma fijada en las Global Constraints (`ID.CAn, ID.CAm · texto`) y las que ya usan las Tareas 1, 14, 16 y 17 (`ID.CAn · ID.CAm · texto` e `ID.CAn ID.CAm texto`). En `test.each(<tabla>)(<título>, …)`, `it.each` y `describe.each`, el título se lee igual y, si empieza con `%s`, cuenta además el primer elemento de cada fila de la tabla cuando es un texto con la forma `ID.CAn` (así se leen las tablas de la Tarea 16 cuyo título es `"%s · %s"`); `test.skip`, `test.fixme` y `test.step` no cuentan. De cada guion, la columna "CA" de su tabla `## Pasos`, con `criterios_de_texto`.
    - `tabla_de_diferidos_para_08(ruta_plan: Path) -> str`: la tabla Markdown `| CA | Motivo | Bloque |` con una fila por aparición de cada CA en "Diferidos con motivo", en el orden de esa tabla y, dentro de una fila, en el de su texto; la celda "CA" es `RF-PLAT-004.CA1 (solo el segundo factor)` o `RF-PLAT-002.CA5`, y "Motivo" y "Bloque" se copian de la fila del plan. Termina sin salto de línea.
  - `infra/local/e2e.py`: `principal(argv: Sequence[str] | None = None, entorno: Mapping[str, str] = os.environ) -> int` con los subcomandos `envejecer-reautenticacion <correo> <minutos>` (imprime `Sesiones envejecidas: <n>`; 0 si `n ≥ 1`, 1 si `n = 0`) e `ids-de-empresa <correo de un miembro activo>` (imprime `{"empresa_id": "<uuid>", "sucursal_principal_id": "<uuid>"}`; 1 y `No hay una empresa activa para <correo>.` si no hay exactamente una membresía activa); sale con 2 y `infra.local.e2e solo corre en local o en CI.` si `ABASTO_AMBIENTE` no es `local` ni `ci`, y con 2 y `infra.local.e2e solo acepta correos @abasto.test.` si el correo no termina así (sin distinguir mayúsculas). `envejecer_reautenticacion(url_admin: str, correo: str, minutos: int) -> int` e `ids_de_empresa(url_admin: str, correo: str) -> dict[str, str] | None`. Lee `BD_ADMIN_URL`.
  - `pruebas_e2e/utiles/datos.ts`: `CORRIDA: string` y `CLAVE: string` (de `ABASTO_E2E_CORRIDA` y `ABASTO_E2E_CLAVE`, que fija la configuración); `type Persona = { nombre: string; correo: string }`; `type Pyme = { etiqueta: string; empresa: string; administrador: Persona }`; `PYMES: readonly [Pyme, Pyme]`; `COMPRADOR`, `ENCARGADO_UNO`, `ENCARGADO_DOS: Persona`; `PERMISO_DENEGADO: RegExp` (`/^No tienes permiso para .+\. Pídeselo a un Administrador de tu empresa\.$/`); `escapar(texto: string): string` (para `RegExp`).
  - `pruebas_e2e/utiles/buzon.ts`: `type CorreoBuzon` (las claves del formato de la Tarea 7); `PLAZO_CORREO_MS = 30_000`; `carpetaBuzon(): string` (lanza si falta `ABASTO_BUZON_DIR`); `correosPara(destinatario: string, tipo?: string): CorreoBuzon[]` (del más nuevo al más antiguo por `creado_en`; ignora los `.json` que no son `v` 1); `esperarCorreo(destinatario: string, tipo: string, plazoMs?: number): Promise<CorreoBuzon>` (sondea cada 250 ms y devuelve el más nuevo; si no llega, lanza `Error(\`No llegó un correo ${tipo} a ${destinatario} en ${plazoMs} ms\`)`); `unicoEnlace(correo: CorreoBuzon): string` (lanza si `enlaces` no tiene exactamente uno).
  - `pruebas_e2e/utiles/cuentas.ts`: `registrarYVerificar(page: Page, persona: Persona): Promise<void>`; `entrar(page: Page, persona: Persona): Promise<void>`; `crearEmpresa(page: Page, nombre: string): Promise<void>`; `aceptarInvitacion(navegador: Browser, persona: Persona, enlace: string, esperado: { empresa: string; rol: string; invito: string }): Promise<Page>` (en un contexto nuevo; comprueba la página de la invitación, crea la cuenta con el correo fijo, sigue el correo de verificación si la web lo pide, acepta y espera `/inicio`).
  - `pruebas_e2e/utiles/equipo.ts`: `invitar(page: Page, correo: string, rol: "Administrador" | "Comprador" | "Encargado de sucursal", sucursales?: readonly string[]): Promise<void>`; `filaDe(page: Page, correo: string): Locator`; `cambiarRol(page: Page, correo: string, rol: "Administrador" | "Comprador" | "Encargado de sucursal"): Promise<void>`.
  - `pruebas_e2e/utiles/local.ts`: `envejecerReautenticacion(correo: string, minutos: number): number` e `idsDeEmpresa(correo: string): { empresa_id: string; sucursal_principal_id: string }`, que corren `uv run --env-file .env python -m infra.local.e2e ...` con `execFileSync` desde la raíz del repositorio (las variables de la corrida, como `ABASTO_AMBIENTE`, mandan sobre las de `.env`).
  - `pruebas_e2e/preparacion_global.ts`: `export default async function preparacionGlobal(): Promise<void>` (lanza `Error("El recorrido de B1 corre solo en local o en CI.")` si `ABASTO_AMBIENTE` no es `local` ni `ci`; borra y vuelve a crear `ABASTO_BUZON_DIR`).
  - `apps/web/src/app/plataforma/page.tsx`: página de servidor que pide `GET /api/v1/sesion` con el cliente de la Tarea 14 (sin sesión, redirige a `/entrar`) y muestra "No tienes permiso para ver esta página." o, al super-admin, "El panel de plataforma llega en B2.".

- [ ] **Step 0: Comprobar lo que la tarea consume**

Run: `git log --oneline main | head -40 && ls docs/plan/*-b1-cuentas-empresa-equipo.md && uv run --env-file .env python -m infra.local.buzon --ultimos 1 && uv run --env-file .env abasto-admin --help`
Expected: los commits de las Tareas 1 a 17 en `main` (las dependencias directas son 6, 13 y 17), exactamente un plan de B1 unido, el lector del buzón responde (`El buzón está vacío (...)` o un mensaje) y `abasto-admin` muestra `otorgar-super-admin`. Si falta algo, la tarea no empieza.

- [ ] **Step 1: Escribir las pruebas de cobertura que fallan**

```python
# apps/api/pruebas/calidad/test_cobertura_b1.py
from pathlib import Path

import pytest
from utiles_especificacion import (
    BLOQUES,
    criterios_citados,
    criterios_de_bloque,
    criterios_de_texto,
    criterios_diferidos,
    criterios_entregados,
    ids_de_fila,
    tabla_de_diferidos_para_08,
)

from infra.rutas import RAIZ_REPO, RUTA_08, RUTA_DEMO_B1, RUTA_PLAN, RUTA_PLAN_B1, RUTAS_CAPITULOS

ENTREGADOS_A_B1 = {
    "RF-ARQ-001.CA5", "RF-ARQ-003.CA2", "RF-ARQ-006.CA2", "RF-BD-027.CA8", "RF-BD-028.CA3",
    "RF-PRU-001.CA1", "RF-PRU-001.CA5", "RF-SEG-018.CA2", "RNF-SEG-001.CA4",
}


def _universo_b1() -> set[str]:
    return criterios_de_bloque(RUTA_08, "B1", RUTAS_CAPITULOS) | criterios_entregados(RUTA_PLAN, "B1")


@pytest.mark.criterio("RF-ETP-020.CA1")
def test_cada_criterio_de_b1_tiene_prueba_o_diferido() -> None:
    faltan = _universo_b1() - criterios_citados(RAIZ_REPO, guiones=[RUTA_DEMO_B1]) - criterios_diferidos(RUTA_PLAN_B1).completos
    assert sorted(faltan) == []


@pytest.mark.criterio("RF-ETP-020.CA1")
def test_fila_b1_tiene_70_ids_407_criterios_y_9_entregados() -> None:
    assert len(ids_de_fila(RUTA_08, "B1")) == 70
    assert len(criterios_de_bloque(RUTA_08, "B1", RUTAS_CAPITULOS)) == 407
    assert criterios_entregados(RUTA_PLAN, "B1") == ENTREGADOS_A_B1


@pytest.mark.criterio("RF-ETP-020.CA1")
def test_ningun_diferido_es_ajeno_a_b1() -> None:
    diferidos = criterios_diferidos(RUTA_PLAN_B1)
    assert sorted((diferidos.completos | diferidos.parciales) - _universo_b1()) == []


@pytest.mark.criterio("RF-ETP-010.CA1")
def test_fila_b1_de_08_lista_los_diferidos_del_plan() -> None:
    tabla = tabla_de_diferidos_para_08(RUTA_PLAN_B1)
    assert tabla in RUTA_08.read_text(encoding="utf-8")
    assert all(not linea.endswith("| B1 |") for linea in tabla.splitlines())


@pytest.mark.criterio("RF-ETP-010.CA1")
def test_cada_id_de_b1_esta_en_un_solo_bloque() -> None:
    por_bloque = {bloque: set(ids_de_fila(RUTA_08, bloque)) for bloque in BLOQUES}
    repetidos = {id_: [b for b, ids in por_bloque.items() if id_ in ids] for id_ in por_bloque["B1"]}
    assert {id_: bloques for id_, bloques in repetidos.items() if bloques != ["B1"]} == {}


@pytest.mark.criterio("RF-ETP-020.CA1")
def test_ids_de_fila_expande_rangos_y_prefijos(tmp_path: Path) -> None:
    ruta = tmp_path / "08.md"
    ruta.write_text(
        "| Bloque | Objetivo | IDs que cubre | Depende de | Demo |\n|---|---|---|---|---|\n"
        "| B9 · Juguete | x | RF-PLAT-001 a 003, 010; RF-ADM-001; RNF-PLAT-002 a 003 | B0 | y |\n",
        encoding="utf-8",
    )
    assert ids_de_fila(ruta, "B9") == [
        "RF-PLAT-001", "RF-PLAT-002", "RF-PLAT-003", "RF-PLAT-010", "RF-ADM-001", "RNF-PLAT-002", "RNF-PLAT-003",
    ]


@pytest.mark.criterio("RF-ETP-020.CA1")
def test_un_diferido_en_parte_necesita_su_prueba(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text(
        "### Diferidos con motivo\n\n| CA | Motivo | Bloque |\n|---|---|---|\n"
        "| 01 RF-PLAT-002.CA5; RF-PLAT-004.CA1 (solo el segundo factor) | C3 | B10 |\n"
        "| 06 RF-ARQ-010.CA2, CA5 y CA8 (cuenta de `RF-XXX-001.CA1`) | D18 | Fase nube de B1 |\n"
        "| RF-PRU-003.CA5 a CA6; RF-PLAT-004.CA1 | x | B3 |\n",
        encoding="utf-8",
    )
    diferidos = criterios_diferidos(plan)
    assert diferidos.parciales == {"RF-PLAT-004.CA1"}
    assert diferidos.completos == {
        "RF-PLAT-002.CA5", "RF-ARQ-010.CA2", "RF-ARQ-010.CA5", "RF-ARQ-010.CA8", "RF-PRU-003.CA5", "RF-PRU-003.CA6",
    }
    assert tabla_de_diferidos_para_08(plan).splitlines()[2:4] == [
        "| RF-PLAT-002.CA5 | C3 | B10 |",
        "| RF-PLAT-004.CA1 (solo el segundo factor) | C3 | B10 |",
    ]


@pytest.mark.criterio("RF-ETP-020.CA1")
@pytest.mark.parametrize(
    ("texto", "mensaje"),
    [
        ("RF-PLAT-011 (propuesta `empresa.actualizar_datos`, C4)", "RF-PLAT-011 sin CA"),
        ("CA4 y CA5", "CA suelto sin ID"),
    ],
)
def test_un_diferido_sin_id_y_ca_es_un_error(texto: str, mensaje: str) -> None:
    with pytest.raises(ValueError, match=mensaje):
        criterios_de_texto(texto)


@pytest.mark.criterio("RF-ETP-020.CA1")
def test_criterios_citados_lee_pytest_vitest_playwright_y_el_guion(tmp_path: Path) -> None:
    (tmp_path / "test_a.py").write_text(
        'import pytest\n# criterio("RF-PLAT-099.CA9") no cuenta\nTEXTO = "RF-PLAT-098.CA1"\n'
        '@pytest.mark.criterio("RF-PLAT-001.CA1", "RF-PLAT-001.CA2")\ndef test_x() -> None: ...\n',
        encoding="utf-8",
    )
    (tmp_path / "b.test.ts").write_text(
        'test(`RF-PLAT-003.CA1, RF-PLAT-003.CA2 · algo ${n}`, () => {});\n'
        'test.skip("RF-PLAT-097.CA1 · saltada", () => {});\nconst t = "RF-PLAT-096.CA1 · suelto";\n'
        'it("RF-PLAT-004.CA1 · RF-PLAT-004.CA2 · varios con punto medio", () => {});\n'
        'test("RF-PLAT-005.CA1 RF-PLAT-005.CA2 separados por espacio", () => {});\n'
        'test("RF-PLAT-006.CA1 · el texto cita RF-PLAT-095.CA1 y no cuenta", () => {});\n'
        'test.each([\n  ["RF-PLAT-007.CA1", "uno"],\n  ["RF-PLAT-007.CA2", "dos"],\n])("%s · caso %s", () => {});\n'
        'it.each([[1], [2]])("RF-PLAT-008.CA1 · número %i", () => {});\n',
        encoding="utf-8",
    )
    (tmp_path / "c.spec.ts").write_text("test('RF-PLAT-030.CA1 y RF-PLAT-063.CA2 · límite', async () => {});\n", encoding="utf-8")
    guion = tmp_path / "demo.md"
    guion.write_text(
        "## Pasos\n\n| Paso | Acción | Resultado esperado | CA | Obtenido |\n|---|---|---|---|---|\n"
        "| 1 | a | b | — | |\n| 2 | a | b | RF-ADM-001.CA3; RF-PLAT-002.CA1 | |\n",
        encoding="utf-8",
    )
    archivos = [tmp_path / "test_a.py", tmp_path / "b.test.ts", tmp_path / "c.spec.ts"]
    assert criterios_citados(tmp_path, guiones=[guion], archivos=archivos) == {
        "RF-PLAT-001.CA1", "RF-PLAT-001.CA2", "RF-PLAT-003.CA1", "RF-PLAT-003.CA2",
        "RF-PLAT-030.CA1", "RF-PLAT-063.CA2", "RF-ADM-001.CA3", "RF-PLAT-002.CA1",
        "RF-PLAT-004.CA1", "RF-PLAT-004.CA2", "RF-PLAT-005.CA1", "RF-PLAT-005.CA2", "RF-PLAT-006.CA1",
        "RF-PLAT-007.CA1", "RF-PLAT-007.CA2", "RF-PLAT-008.CA1",
    }
```

- [ ] **Step 2: Ver que fallan**

Run: `uv run pytest apps/api/pruebas/calidad/test_cobertura_b1.py -v`
Expected: error de colección `ImportError: cannot import name 'BLOQUES' from 'utiles_especificacion'`.

- [ ] **Step 3: Implementar las utilidades de cobertura y las rutas**

En `infra/rutas.py`, `RUTA_PLAN_B1` con `sorted((RAIZ_REPO / "docs" / "plan").glob("*-b1-cuentas-empresa-equipo.md"))` y el `RuntimeError` de Interfaces si no hay exactamente uno, y `RUTA_DEMO_B1`. En `utiles_especificacion.py`, las funciones de Interfaces. `criterios_de_texto` es un recorrido de izquierda a derecha con un solo `re.finditer` cuyas alternativas, en este orden, son: un paréntesis completo (`\((?:[^()]|\([^()]*\))*\)`), un ID con CA opcional, un `CAn` suelto y la palabra `a`; el paréntesis se consume entero, así que los IDs que cita no cuentan, y solo si empieza con `(solo ` marca como parcial el último CA leído. Un `a` entre dos CA del mismo ID expande el rango. `criterios_citados` usa `ast.parse` y `ast.walk` (un archivo que no compila hace fallar la prueba con su nombre), y para TypeScript la expresión `(?<![\w.])(?:test|it|describe|test\.describe(?:\.serial)?)\(\s*[`"'](?P<ids>R(?:N)?F-[A-Z]+-\d{3}\.CA\d+(?:(?: · |, | y | )R(?:N)?F-[A-Z]+-\d{3}\.CA\d+)*)(?![\w.])`, de cuyo grupo `ids` se toman los CA con `re.findall(r"R(?:N)?F-[A-Z]+-\d{3}\.CA\d+", ...)`. Para las tablas, una segunda expresión con `re.S`: `(?<![\w.])(?:test|it|describe)\.each\(\s*\[(?P<tabla>.*?)\]\s*\)\(\s*[`"'](?P<titulo>[^`"']*)`; del `titulo` se leen los IDs iniciales con la misma regla y, si empieza con `%s`, de la `tabla` los que abren una fila (`\[\s*[`"'](R(?:N)?F-[A-Z]+-\d{3}\.CA\d+)[`"']`). `git ls-files` corre con `cwd=raiz` y las rutas se vuelven absolutas.

- [ ] **Step 4: Ver qué pasa contra el plan real**

Run: `uv run pytest apps/api/pruebas/calidad/test_cobertura_b1.py -v`
Expected: `7 passed, 3 failed`. Pasan las 5 de juguete (una parametrizada con 2 casos), `test_fila_b1_tiene_70_ids_407_criterios_y_9_entregados` y `test_cada_id_de_b1_esta_en_un_solo_bloque`; las tres que leen "Diferidos con motivo" del plan real (`test_cada_criterio_de_b1_tiene_prueba_o_diferido`, `test_ningun_diferido_es_ajeno_a_b1` y `test_fila_b1_de_08_lista_los_diferidos_del_plan`) fallan con `ValueError: RF-PLAT-011 sin CA en «...»`, porque esa fila todavía no sigue la regla.

- [ ] **Step 5: Normalizar "Diferidos con motivo" y corregir la fila B1 de 08**

En `docs/plan/<fecha>-b1-cuentas-empresa-equipo.md`, sección "Diferidos con motivo", sin cambiar ningún motivo ni bloque:

1. Se quita de su fila `RF-PLAT-011 (propuesta `empresa.actualizar_datos`, C4)` y se agrega bajo la tabla: "Nota: la propuesta `empresa.actualizar_datos` de 01 RF-PLAT-011 (sus "Relacionados", no un CA) llega con Abastin en B7 (C4)."
2. Se escriben con la marca `(solo …)` los CA que alguna tarea de este plan cumple en parte, según los "Cumple" de las Tareas 1 a 17. Al escribir el plan son estos (si una tarea unida cambió su "Cumple", manda lo unido):

| Texto actual | Texto nuevo |
|---|---|
| `RF-PLAT-006.CA1 (estado de la 2FA y códigos de respaldo)` | `RF-PLAT-006.CA1 (solo el estado de la 2FA y los códigos de respaldo)` |
| `RF-PLAT-010.CA3 (configurar la 2FA)` | `RF-PLAT-010.CA3 (solo configurar la 2FA)` |
| `RF-PLAT-034.CA4 (configurar la 2FA)` | `RF-PLAT-034.CA4 (solo configurar la 2FA)` |
| `RF-ADM-001.CA5 (exigir la 2FA)` | `RF-ADM-001.CA5 (solo exigir la 2FA)` |
| `RF-PLAT-008.CA1 (borrar mensajes y títulos de Abastin)` | `RF-PLAT-008.CA1 (solo borrar los mensajes y títulos de Abastin)` |
| `RF-PLAT-010.CA3 (llevar al onboarding)` | `RF-PLAT-010.CA3 (solo llevar al onboarding)` |
| `RF-PLAT-101.CA3 (super-admin con soporte)` | `RF-PLAT-101.CA3 (solo el super-admin con soporte)` |
| `RF-PLAT-063.CA5 (alerta `limite_alcanzado` al super-admin; el aviso a los Administradores sí va en B1)` | `RF-PLAT-063.CA5 (solo la alerta `limite_alcanzado` al super-admin)` |
| `RF-PLAT-113.CA1 (eventos de cuenta de 2FA y cambio de correo)` | `RF-PLAT-113.CA1 (solo los eventos de cuenta de 2FA y de cambio de correo)` |
| `RF-PLAT-114.CA1 (correos de solicitud de plan, borrado y cambio de correo)` | `RF-PLAT-114.CA1 (solo los correos de solicitud de plan, borrado y cambio de correo)` |
| `RF-SEG-010.CA4 (desactivar la 2FA)` | `RF-SEG-010.CA4 (solo desactivar la 2FA)` |
| `RF-SEG-009.CA1 (plugin `twoFactor`)` | `RF-SEG-009.CA1 (solo el plugin `twoFactor`)` |
| `RF-API-002.CA5 (segundo factor)` | `RF-API-002.CA5 (solo el segundo factor)` |
| `RF-PLAT-022.CA1 (motor)` | `RF-PLAT-022.CA1 (solo el motor)` |
| `RF-PLAT-022.CA1 (rechazo de cargas)` | `RF-PLAT-022.CA1 (solo el rechazo de cargas)` |
| `RF-PLAT-032.CA4 (cambio de estado por la tarea diaria; el vencimiento lógico sí va en B1)` | `RF-PLAT-032.CA4 (solo el cambio de estado por la tarea diaria)` |
| `RF-SEG-005.CA1 (`cargas.procesar`, `documentos.exportar`)` | `RF-SEG-005.CA1 (solo `cargas.procesar` y `documentos.exportar`)` |
| `RF-SEG-003.CA7 (Abastin)` | `RF-SEG-003.CA7 (solo Abastin)` |
| `RF-SEG-012.CA1 (acciones sensibles de B2: …)` | `RF-SEG-012.CA1 (solo las acciones sensibles de B2: …)` |
| `RF-ARQ-006.CA2 (contra el pooler 6543)` | `RF-ARQ-006.CA2 (solo contra el pooler 6543)` |
| `RF-SEG-010.CA2 (prefijo `__Secure-` medido en pruebas)` | `RF-SEG-010.CA2 (solo el prefijo `__Secure-` medido en pruebas)` |

`RF-PLAT-004.CA1 (solo el segundo factor)` ya sigue la regla. Los demás paréntesis de la tabla describen un CA diferido completo y no cambian.

Después, en 08 §3.2, después del párrafo "Verificaciones técnicas de arranque (parte de B0)" y antes de `#### RF-ETP-010`, se agrega:

```markdown
##### CA de B1 que se cierran en otro bloque

Los IDs de la fila B1 se cierran en B1 salvo estos CA (plan B1, "Diferidos con motivo"; cambios C3 y C4 del maestro y D18 del plan). Un CA marcado "(solo …)" se cierra en B1 salvo esa parte.

<salida de tabla_de_diferidos_para_08>
```

con la tabla que imprime `uv run python -c "import sys; sys.path.insert(0, 'apps/api/pruebas'); from utiles_especificacion import tabla_de_diferidos_para_08; from infra.rutas import RUTA_PLAN_B1; print(tabla_de_diferidos_para_08(RUTA_PLAN_B1))"`, pegada sin tocarla.

Run: `uv run pytest apps/api/pruebas/calidad/test_cobertura_b1.py -v`
Expected: `10 passed` (9 funciones, una parametrizada con 2 casos). Si `test_cada_criterio_de_b1_tiene_prueba_o_diferido` lista CA, cada uno vuelve a su tarea dueña, que agrega la prueba que lo nombra antes de seguir; un CA no pasa a "Diferidos con motivo" sin una fila nueva en "Desviaciones" aprobada por el dueño de su capítulo (RF-ETP-011.CA3).

- [ ] **Step 6: Herramienta local del recorrido, con sus pruebas**

```python
# apps/api/pruebas/herramientas/test_e2e_local.py
import json
from datetime import timedelta

import psycopg
import pytest
from utiles_auth import ahora, crear_empresa_prueba, crear_membresia_prueba, crear_sesion_ba, crear_sucursal_prueba, crear_usuario_ba

from infra.local.e2e import principal

URL_FALSA = "postgresql://x@127.0.0.1:1/x"


@pytest.mark.criterio("RF-ETP-011.CA4")
@pytest.mark.parametrize("ambiente", ["pruebas", "produccion"])
def test_e2e_se_niega_fuera_de_local(ambiente: str, capsys: pytest.CaptureFixture[str]) -> None:
    entorno = {"ABASTO_AMBIENTE": ambiente, "BD_ADMIN_URL": URL_FALSA}
    assert principal(["envejecer-reautenticacion", "ana.e2e@abasto.test", "11"], entorno) == 2
    assert capsys.readouterr().err.strip() == "infra.local.e2e solo corre en local o en CI."


@pytest.mark.criterio("RF-ETP-011.CA4")
def test_e2e_se_niega_con_un_correo_que_no_es_sintetico(capsys: pytest.CaptureFixture[str]) -> None:
    assert principal(["ids-de-empresa", "ana@gmail.com"], {"ABASTO_AMBIENTE": "local", "BD_ADMIN_URL": URL_FALSA}) == 2
    assert capsys.readouterr().err.strip() == "infra.local.e2e solo acepta correos @abasto.test."


@pytest.mark.bd
def test_envejecer_mueve_solo_las_sesiones_vigentes_del_correo(base_desechable, capsys) -> None:
    with psycopg.connect(base_desechable.auth, autocommit=True) as auth:
        ana, otro = crear_usuario_ba(auth, "ana.e2e@abasto.test"), crear_usuario_ba(auth, "otro.e2e@abasto.test")
        vigente = crear_sesion_ba(auth, ana, None, reautenticado_en=ahora())
        vencida = crear_sesion_ba(auth, ana, None, vigencia=timedelta(seconds=-1), reautenticado_en=ahora())
        ajena = crear_sesion_ba(auth, otro, None, reautenticado_en=ahora())
    entorno = {"ABASTO_AMBIENTE": "local", "BD_ADMIN_URL": base_desechable.admin}
    assert principal(["envejecer-reautenticacion", "Ana.E2E@abasto.test", "11"], entorno) == 0
    assert capsys.readouterr().out.strip() == "Sesiones envejecidas: 1"
    with psycopg.connect(base_desechable.admin) as con:
        edad = dict(con.execute("SELECT id, now() - reautenticado_en FROM better_auth.session").fetchall())
    assert edad[vigente.sid] >= timedelta(minutes=11)
    assert edad[vencida.sid] < timedelta(minutes=1) and edad[ajena.sid] < timedelta(minutes=1)


@pytest.mark.bd
def test_envejecer_sin_sesiones_sale_con_1(base_desechable, capsys) -> None:
    entorno = {"ABASTO_AMBIENTE": "ci", "BD_ADMIN_URL": base_desechable.admin}
    assert principal(["envejecer-reautenticacion", "nadie.e2e@abasto.test", "11"], entorno) == 1
    assert capsys.readouterr().out.strip() == "Sesiones envejecidas: 0"


@pytest.mark.bd
def test_ids_de_empresa_de_un_miembro_activo(base_desechable, capsys) -> None:
    with psycopg.connect(base_desechable.auth, autocommit=True) as auth:
        ana = crear_usuario_ba(auth, "ana.e2e@abasto.test")
    with psycopg.connect(base_desechable.admin, autocommit=True) as admin:
        empresa = crear_empresa_prueba(admin, "Ferretería Prueba Uno SpA")
        principal_id = crear_sucursal_prueba(admin, empresa, "principal")
        crear_membresia_prueba(admin, empresa, ana, "comprador")
    assert principal(["ids-de-empresa", "ana.e2e@abasto.test"], {"ABASTO_AMBIENTE": "local", "BD_ADMIN_URL": base_desechable.admin}) == 0
    assert json.loads(capsys.readouterr().out) == {"empresa_id": str(empresa), "sucursal_principal_id": str(principal_id)}
```

Run: `uv run pytest apps/api/pruebas/herramientas/test_e2e_local.py -v`
Expected: `ModuleNotFoundError: No module named 'infra.local.e2e'`.

Implementación en `infra/local/e2e.py` (`argparse` con los dos subcomandos; las guardas van antes de conectarse):

- `envejecer_reautenticacion`: `UPDATE better_auth.session s SET reautenticado_en = now() - make_interval(mins => %(minutos)s) FROM better_auth."user" u WHERE s."userId" = u.id AND lower(u.email) = lower(%(correo)s) AND s."expiresAt" > now()` y devuelve `rowcount`.
- `ids_de_empresa`: `SELECT e.id, s.id FROM abasto.usuario u JOIN abasto.membresia m ON m.usuario_id = u.id AND m.estado = 'activa' JOIN abasto.empresa e ON e.id = m.empresa_id JOIN abasto.sucursal s ON s.empresa_id = e.id AND s.codigo = 'principal' AND s.eliminado_en IS NULL WHERE u.correo = lower(%(correo)s)`; con exactamente una fila devuelve el diccionario y, si no, `None`.
- Los nombres de columna de `better_auth` son los del DDL de la Tarea 1 (`"userId"`, `"expiresAt"`, `email`, `reautenticado_en`); si el DDL fijado usa otros, se copian de `apps/api/migraciones/datos/better_auth_<v>_esquema.sql`.

Run: `uv run pytest apps/api/pruebas/herramientas/test_e2e_local.py -v`
Expected: `6 passed`.

- [ ] **Step 7: Página `/plataforma`, con su prueba**

```tsx
// apps/web/src/app/plataforma/page.test.tsx
vi.mock("../../lib/api", () => ({ pedirApi: vi.fn() }));

test("RF-ADM-001.CA3 · /plataforma muestra 'No tienes permiso para ver esta página.' a quien no es super-admin", async () => {
  vi.mocked(pedirApi).mockResolvedValue(sesionDePrueba({ es_super_admin: false }));
  render(await Plataforma());
  expect(screen.getByText("No tienes permiso para ver esta página.")).toBeInTheDocument();
  expect(screen.queryByText("El panel de plataforma llega en B2.")).toBeNull();
});

test("RF-ADM-001.CA3 · el super-admin ve que el panel llega en B2", async () => {
  vi.mocked(pedirApi).mockResolvedValue(sesionDePrueba({ es_super_admin: true }));
  render(await Plataforma());
  expect(screen.getByText("El panel de plataforma llega en B2.")).toBeInTheDocument();
});
```

`pedirApi` y `sesionDePrueba` son los nombres de la función de servidor de `apps/web/src/lib/api.ts` (Tarea 14) y de la utilidad de pruebas de sesión de la Tarea 15; si se llaman de otra forma, la prueba usa los de `main`. La página no está en `(app)`: no exige empresa activa, porque el super-admin no tiene membresías (01 RF-ADM-001.CA4).

Run: `npm run prueba -w apps/web -- src/app/plataforma`
Expected: primero, `Failed to resolve import "./page"`; después de crear `page.tsx` (componente de servidor `async function Plataforma()` que llama a `GET /api/v1/sesion`, redirige a `/entrar` con 401 y muestra uno de los dos textos con el componente `Aviso` de la Tarea 15), `2 passed`.

- [ ] **Step 8: Escribir el recorrido que falla**

```ts
// pruebas_e2e/pruebas/b1.spec.ts
import { expect, test } from "@playwright/test";
import { correosPara, esperarCorreo, unicoEnlace } from "../utiles/buzon";
import { aceptarInvitacion, crearEmpresa, entrar, registrarYVerificar } from "../utiles/cuentas";
import { CLAVE, COMPRADOR, ENCARGADO_DOS, ENCARGADO_UNO, PERMISO_DENEGADO, PYMES } from "../utiles/datos";
import { cambiarRol, filaDe, invitar } from "../utiles/equipo";
import { envejecerReautenticacion, idsDeEmpresa } from "../utiles/local";

test.describe.configure({ mode: "serial", timeout: 120_000 });
const [UNO, DOS] = PYMES;
const LIMITE_GRATIS = "Llegaste al límite de tu plan Gratis: 2 usuarios. Con el plan Pago puedes tener más.";
const ACCIONES_DEL_RECORRIDO = ["membresia.rol_cambiado", "invitacion.aceptada", "invitacion.creada", "empresa.creada"];

for (const pyme of PYMES) {
  test(`RF-PLAT-001.CA2, RF-PLAT-003.CA2 · ${pyme.etiqueta} se registra con correo y lo verifica desde el buzón`, async ({ page }) => {
    await registrarYVerificar(page, pyme.administrador);
    await expect(page).toHaveURL(/\/crear-empresa$/);
  });
}

for (const pyme of PYMES) {
  test(`RF-PLAT-010.CA2, RF-PLAT-020.CA1 · ${pyme.etiqueta} crea su empresa en Gratis con su sucursal principal`, async ({ page }) => {
    await entrar(page, pyme.administrador);
    await crearEmpresa(page, pyme.empresa);
    await expect(page).toHaveURL(/\/inicio$/);
    await expect(page.getByRole("banner")).toContainText(pyme.empresa);
    await page.goto("/configuracion/sucursales");
    await expect(page.getByRole("row", { name: /Sucursal principal/ })).toBeVisible();
    await expect(page.getByText("1 de 1", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Agregar sucursal" })).toBeDisabled();
  });
}

test("RF-PLAT-030.CA1, RF-PLAT-063.CA2 · la invitación del Comprador pasa y la del Encargado choca con el límite de 2 usuarios", async ({ page }) => {
  await entrar(page, UNO.administrador);
  await page.goto("/configuracion/usuarios");
  await invitar(page, COMPRADOR.correo, "Comprador");
  await expect(filaDe(page, COMPRADOR.correo).getByRole("cell", { name: "Pendiente", exact: true })).toBeVisible();
  expect((await esperarCorreo(COMPRADOR.correo, "invitacion")).asunto).toContain(UNO.empresa);
  await invitar(page, ENCARGADO_UNO.correo, "Encargado de sucursal", ["Sucursal principal"]);
  await expect(page.getByText(LIMITE_GRATIS, { exact: true })).toBeVisible();
  await expect(page.getByText("Quiero el plan Pago", { exact: true })).toBeVisible();
  await expect(filaDe(page, ENCARGADO_UNO.correo)).toHaveCount(0);
  expect(correosPara(ENCARGADO_UNO.correo)).toEqual([]);
});

test("RF-PLAT-031.CA1, RF-PLAT-031.CA3 · el Comprador acepta su invitación desde el correo", async ({ browser }) => {
  const enlace = unicoEnlace(await esperarCorreo(COMPRADOR.correo, "invitacion"));
  const comprador = await aceptarInvitacion(browser, COMPRADOR, enlace, { empresa: UNO.empresa, rol: "Comprador", invito: UNO.administrador.nombre });
  await expect(comprador.getByRole("banner")).toContainText(UNO.empresa);
  await comprador.context().close();
});

test("RF-PLAT-041.CA1, RF-PLAT-041.CA3 · el Comprador ve solo las secciones de su rol", async ({ page }) => {
  await entrar(page, COMPRADOR);
  const menu = page.getByRole("navigation", { name: "Menú principal" });
  for (const seccion of ["Usuarios", "Plan y uso", "Seguridad", "Auditoría"]) {
    await expect(menu.getByRole("link", { name: seccion, exact: true })).toHaveCount(0);
  }
  await page.goto("/auditoria");
  await expect(page.getByText(PERMISO_DENEGADO)).toBeVisible();
});

test("RF-SEG-012.CA2, RF-PLAT-033.CA2 · dar el rol Administrador pide la contraseña y sin ella o vencida nada cambia", async ({ page }) => {
  await entrar(page, UNO.administrador);
  expect(envejecerReautenticacion(UNO.administrador.correo, 11)).toBeGreaterThan(0);
  await page.goto("/configuracion/usuarios");
  const rol = (nombre: string) => filaDe(page, COMPRADOR.correo).getByRole("cell", { name: nombre, exact: true });
  const dialogo = page.getByRole("dialog", { name: "Confirma tu contraseña" });

  await cambiarRol(page, COMPRADOR.correo, "Administrador");            // vencida: pide la contraseña
  await expect(dialogo).toBeVisible();
  await dialogo.getByRole("button", { name: "Cancelar" }).click();      // sin escribirla
  await page.reload();
  await expect(rol("Comprador")).toBeVisible();

  await cambiarRol(page, COMPRADOR.correo, "Administrador");            // con una contraseña equivocada
  await dialogo.getByLabel("Contraseña").fill(`${CLAVE}-otra`);
  await dialogo.getByRole("button", { name: "Confirmar" }).click();
  await expect(dialogo).toBeVisible();
  await page.reload();
  await expect(rol("Comprador")).toBeVisible();

  await cambiarRol(page, COMPRADOR.correo, "Administrador");            // recién escrita: pasa y la acción se repite sola
  await dialogo.getByLabel("Contraseña").fill(CLAVE);
  await dialogo.getByRole("button", { name: "Confirmar" }).click();
  await expect(dialogo).toBeHidden();
  await page.reload();
  await expect(rol("Administrador")).toBeVisible();
});

test("RF-PLAT-030.CA2, RF-PLAT-041.CA1 · la segunda pyme suma a su Encargado de sucursal", async ({ page, browser }) => {
  await entrar(page, DOS.administrador);
  await page.goto("/configuracion/usuarios");
  await invitar(page, ENCARGADO_DOS.correo, "Encargado de sucursal", ["Sucursal principal"]);
  const enlace = unicoEnlace(await esperarCorreo(ENCARGADO_DOS.correo, "invitacion"));
  const encargado = await aceptarInvitacion(browser, ENCARGADO_DOS, enlace, { empresa: DOS.empresa, rol: "Encargado de sucursal", invito: DOS.administrador.nombre });
  await expect(encargado.getByRole("banner")).toContainText(DOS.empresa);
  await encargado.goto("/configuracion/usuarios");
  await expect(encargado.getByText(PERMISO_DENEGADO)).toBeVisible();
  await encargado.context().close();
});

test("RF-SEG-018.CA6 · cada empresa ve solo lo suyo y el id de la otra da 404", async ({ page }) => {
  const deUno = idsDeEmpresa(UNO.administrador.correo);
  const deDos = idsDeEmpresa(ENCARGADO_DOS.correo);
  await entrar(page, UNO.administrador);
  expect((await page.goto(`/configuracion/sucursales/${deUno.sucursal_principal_id}`))?.status()).toBe(200);
  await expect(page.getByRole("main")).toContainText("Sucursal principal");
  expect((await page.goto(`/configuracion/sucursales/${deDos.sucursal_principal_id}`))?.status()).toBe(404);
  await expect(page.getByRole("main")).not.toContainText(DOS.empresa);
  for (const ruta of ["/configuracion/usuarios", "/auditoria", "/avisos"]) {
    await page.goto(ruta);
    for (const ajeno of [DOS.empresa, DOS.administrador.correo, ENCARGADO_DOS.correo]) {
      await expect(page.getByRole("main")).not.toContainText(ajeno);
    }
  }
});

test("RF-PLAT-101.CA1, RF-PLAT-110.CA2, RF-PLAT-110.CA4 · la auditoría y la bandeja muestran lo hecho", async ({ page }) => {
  await entrar(page, UNO.administrador);
  await page.goto("/auditoria");
  const acciones = await page.locator("tbody tr[data-accion]").evaluateAll((filas) => filas.map((f) => f.getAttribute("data-accion") ?? ""));
  expect(acciones.filter((a) => ACCIONES_DEL_RECORRIDO.includes(a))).toEqual(ACCIONES_DEL_RECORRIDO);
  const cambio = page.locator('tbody tr[data-accion="membresia.rol_cambiado"]');
  await expect(cambio).toContainText(UNO.administrador.nombre);
  await expect(cambio).toContainText("Comprador → Administrador");
  await page.goto("/avisos");
  const aviso = page.locator('[data-evento="invitacion.aceptada"]');
  await expect(aviso).toHaveCount(1);
  await expect(aviso).toContainText(UNO.empresa);
  await expect(aviso).toHaveAttribute("data-leido", "no");
  await page.getByRole("button", { name: "Marcar todo como leído" }).click();
  await expect(aviso).toHaveAttribute("data-leido", "si");
});

test("RF-ADM-001.CA3 · la página de plataforma no abre a quien no es super-admin", async ({ page }) => {
  await entrar(page, UNO.administrador);
  await page.goto("/plataforma");
  await expect(page.getByText("No tienes permiso para ver esta página.", { exact: true })).toBeVisible();
});
```

La lista filtrada de la auditoría, exactamente `["membresia.rol_cambiado", "invitacion.aceptada", "invitacion.creada", "empresa.creada"]`, comprueba a la vez el orden (lo más nuevo primero), que la invitación rechazada por el límite no dejó `invitacion.creada` y que cancelar el diálogo y la contraseña equivocada no dejaron `membresia.rol_cambiado`.

Run: `uv run --env-file .env npx --no-install playwright test -c pruebas_e2e --project=chromium pruebas/b1.spec.ts`
Expected: `Error: Cannot find module '../utiles/buzon'`.

- [ ] **Step 9: Utilidades y configuración del recorrido**

En `pruebas_e2e/playwright.config.ts`, antes de `defineConfig`:

```ts
const raiz = path.resolve(import.meta.dirname, "..");
process.env.ABASTO_BUZON_DIR = path.join(raiz, ".buzon", "e2e");   // absoluta: la web corre en apps/web y la API en la raíz
process.env.ABASTO_E2E_CORRIDA ??= Date.now().toString(36);        // la heredan los trabajadores de Playwright
process.env.ABASTO_E2E_CLAVE ??= `Prueba-${randomBytes(12).toString("base64url")}`;
```

y en la configuración: `globalSetup: "./preparacion_global.ts"`; `firefox` y `webkit` con `testMatch: /base\.spec\.ts/`; el `webServer` de la API con `env: { PORT: "8000", TRABAJADOR_EN_PROCESO: "si" }`; el de la web pasa a `uv run --env-file .env npm run start -w apps/web -- -p 3000`, porque desde la Tarea 14 la web necesita las variables de Better Auth y del correo, y `next start` corre en `apps/web`, donde no hay `.env`. El propio Playwright corre bajo `uv run --env-file .env` para leer `GOOGLE_CLIENT_ID` (D17) y `BD_ADMIN_URL`. La clave de prueba nace en cada corrida, no se imprime ni se guarda (Global Constraints, "Secretos nuevos").

En `datos.ts`, los datos sintéticos (con `c = (quien) => \`${quien}.${CORRIDA}@abasto.test\``):

| Quién | Nombre | Correo | Empresa |
|---|---|---|---|
| Administradora de la primera pyme | Ana Prueba Uno | `admin.uno.<corrida>@abasto.test` | `Ferretería Prueba Uno <corrida>` |
| Administrador de la segunda pyme | Bruno Prueba Dos | `admin.dos.<corrida>@abasto.test` | `Distribuidora Prueba Dos <corrida>` |
| Comprador de la primera | Carla Compradora Uno | `comprador.uno.<corrida>@abasto.test` | — |
| Encargado que choca con el límite | Elisa Encargada Uno | `encargado.uno.<corrida>@abasto.test` | — |
| Encargado de la segunda | Diego Encargado Dos | `encargado.dos.<corrida>@abasto.test` | — |

`etiqueta` es "la primera pyme" y "la segunda pyme". En `cuentas.ts`: `registrarYVerificar` llena `/registro`, marca la casilla, envía, espera el texto exacto de 01 RF-PLAT-001.CA2 y el botón "Reenviar correo", toma `unicoEnlace(await esperarCorreo(correo, "verificacion"))` y lo abre; `entrar` llena `/entrar` y espera salir de esa ruta; `crearEmpresa` espera `/crear-empresa`, llena "Nombre de tu empresa" y pulsa "Crear mi empresa"; `aceptarInvitacion` abre un contexto nuevo, va al enlace, comprueba `esperado.empresa`, `esperado.rol` y `esperado.invito`, que "Continuar con Google" tenga 0 elementos si no hay `GOOGLE_CLIENT_ID` (D17), pulsa "Crear cuenta", comprueba que "Correo" vale `persona.correo` y no se puede editar, llena el resto con `CLAVE` y, si aparece "Revisa tu correo", abre el enlace de `verificacion` del buzón; pulsa "Aceptar invitación" si está visible y espera `/inicio`. En `equipo.ts`, `filaDe` es `page.getByRole("row", { name: new RegExp(escapar(correo)) })`. `buzon.ts` lee la carpeta con `readdirSync` y `JSON.parse` de cada `.json`.

Run: `npm run build -w apps/web && ABASTO_AMBIENTE=local uv run --env-file .env npx --no-install playwright test -c pruebas_e2e --project=chromium pruebas/b1.spec.ts`
Expected: `12 passed` (4 de las dos pymes, 7 del recorrido de la primera y la segunda, 1 de plataforma). Si un paso falla porque una pantalla usa otro nombre accesible, se cambia el recorrido; si falla porque falta un atributo de datos o la página de detalle de sucursal, se agrega según las decisiones; si falla el comportamiento, el error vuelve a la tarea dueña (RF-ETP-011.CA3).

Run: `PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright" ABASTO_AMBIENTE=ci ABASTO_VERSION=$(git rev-parse HEAD) ABASTO_ESQUEMA_ESPERADO=$(uv run python -c "from abasto_api.bd.revision import cabeza_esperada; print(cabeza_esperada())") API_URL=http://127.0.0.1:8000 uv run --env-file .env npx --no-install playwright test -c pruebas_e2e`
Expected: `24 passed` (las 4 de `base.spec.ts` en los tres navegadores y las 12 de `b1.spec.ts` en `chromium`).

- [ ] **Step 10: Escribir el guion de la demo y el estado del plan**

`docs/operacion/demo-b1.md`, con estas secciones en este orden:

1. **Encabezado:** "Demo local de B1 · Cuentas, empresa y equipo", la fecha, el ambiente ("PC del fundador, PostgreSQL local, sin nube: D18") y la regla de datos (solo `@abasto.test`, con la única excepción de la cuenta de Google del fundador en el paso 5, que el paso 18 elimina).
2. **Preparación** (Git Bash, cada proceso en su terminal):

```bash
cd /c/dev/abasto
uv sync && npm ci
uv run python -m infra.local.levantar
npm run build -w apps/web
# Terminal 1: API con el trabajador en el mismo proceso (D2 de B0)
TRABAJADOR_EN_PROCESO=si PORT=8000 uv run --env-file .env abasto-api
# Terminal 2: web
uv run --env-file .env npm run start -w apps/web -- -p 3000
# Terminal 3: buzón (enlaces de verificación e invitación)
uv run --env-file .env python -m infra.local.buzon --ultimos 5
```

Si la demo se repite sobre la misma base, se agrega `.2` antes de la arroba de cada correo (por ejemplo `admin.uno.2@abasto.test`).

3. **Pasos** (la tabla que lee `criterios_citados`; la columna "Obtenido" se llena en la Step 11):

| Paso | Acción | Resultado esperado | CA | Obtenido |
|---|---|---|---|---|
| 1 | `curl -s http://127.0.0.1:8000/api/v1/salud` y abrir `http://localhost:3000` | `{"estado":"ok",...}` y la página de inicio con el pie de versión | — | |
| 2 | En `/registro`: "Ana Prueba Uno", `admin.uno@abasto.test`, una contraseña de 10 o más caracteres y la casilla de términos | "Revisa tu correo: te enviamos un enlace a admin.uno@abasto.test para continuar." con "Reenviar correo" | RF-PLAT-001.CA1; RF-PLAT-001.CA2 | |
| 3 | `uv run --env-file .env python -m infra.local.buzon --para admin.uno@abasto.test` y abrir el enlace | Sesión abierta en "Crear mi empresa" | RF-PLAT-003.CA1; RF-PLAT-003.CA2 | |
| 4 | Crear "Ferretería Prueba Uno SpA" y abrir "Sucursales" | `/inicio` con el nombre en la barra; "Sucursal principal" y "1 de 1", con "Agregar sucursal" deshabilitado | RF-PLAT-010.CA2; RF-PLAT-020.CA1 | |
| 5 | En otra ventana privada, `/entrar` → "Continuar con Google" con la cuenta del fundador, aceptar los términos y crear "Distribuidora Prueba Dos SpA". Sin Google configurado: registrarse con `admin.dos@abasto.test` como en los pasos 2 a 4 y anotar `Google: pendiente del fundador` | Sesión sin pedir verificación de correo, términos pedidos antes de seguir y la empresa creada | RF-PLAT-002.CA1 | |
| 6 | Ana invita a `comprador.uno@abasto.test` como Comprador | Fila "Pendiente" con quién invitó y vencimiento; en el buzón, el correo de invitación con su enlace | RF-PLAT-030.CA1; RF-PLAT-030.CA2; RF-PLAT-032.CA1 | |
| 7 | Ana invita a `encargado.uno@abasto.test` como Encargado de sucursal, con "Sucursal principal" | "Llegaste al límite de tu plan Gratis: 2 usuarios. Con el plan Pago puedes tener más." con "Quiero el plan Pago"; no hay fila ni correo nuevos | RF-PLAT-063.CA1; RF-PLAT-063.CA2 | |
| 8 | En una ventana privada, el enlace del Comprador → "Crear cuenta" con el correo fijo → aceptar | La empresa, el rol y quién invitó; luego `/inicio` de Ferretería, sin "Usuarios" ni "Auditoría" en el menú; `/auditoria` muestra el mensaje "No tienes permiso para <acción>. Pídeselo a un Administrador de tu empresa." | RF-PLAT-031.CA1; RF-PLAT-031.CA3; RF-PLAT-041.CA1; RF-PLAT-040.CA2 | |
| 9 | `uv run --env-file .env python -m infra.local.e2e envejecer-reautenticacion admin.uno@abasto.test 11` (o esperar 11 minutos desde que Ana entró) y, como Ana, "Cambiar rol" del Comprador a Administrador → "Cancelar" | Se pide la contraseña; al cancelar, sigue Comprador | RF-SEG-012.CA2 | |
| 10 | Repetir y escribir la contraseña de Ana | El diálogo se cierra, la acción se repite sola y el Comprador queda Administrador | RF-PLAT-033.CA2 | |
| 11 | El Administrador de la segunda pyme invita a `encargado.dos@abasto.test` como Encargado de sucursal con "Sucursal principal", y el Encargado acepta en otra ventana privada | El Encargado entra a Distribuidora y ve solo sus secciones; "Usuarios" le muestra el mensaje de permiso | RF-PLAT-030.CA1; RF-PLAT-041.CA1 | |
| 12 | `uv run --env-file .env python -m infra.local.e2e ids-de-empresa encargado.dos@abasto.test` y, como Ana, abrir `/configuracion/sucursales/<sucursal_principal_id>`; después, la de su propia sucursal | La ajena responde la página 404 sin ningún dato de Distribuidora; la propia abre con "Sucursal principal" | RF-SEG-018.CA6 | |
| 13 | Ana abre "Auditoría" | De lo más nuevo a lo más antiguo: rol cambiado (Comprador → Administrador, por Ana), invitación aceptada, invitación creada (una sola) y empresa creada, con quién y qué en palabras | RF-PLAT-101.CA1; RF-PLAT-101.CA4 | |
| 14 | Ana abre la campana y "Avisos" → "Marcar todo como leído" | El número de no leídos en la barra, el aviso de la invitación aceptada con la empresa y la hora; todo queda leído | RF-PLAT-110.CA1; RF-PLAT-110.CA2; RF-PLAT-110.CA4 | |
| 15 | El fundador registra y verifica `fundador@abasto.test`, corre `uv run --env-file .env abasto-admin otorgar-super-admin fundador@abasto.test` y abre `/plataforma`; Ana abre `/plataforma` | Él ve "El panel de plataforma llega en B2."; Ana ve "No tienes permiso para ver esta página." | RF-ADM-001.CA1; RF-ADM-001.CA3 | |
| 16 | `ABASTO_AMBIENTE=local uv run --env-file .env npx --no-install playwright test -c pruebas_e2e --project=chromium pruebas/b1.spec.ts` | `12 passed` | — | |
| 17 | `uv run pytest apps/api/pruebas/calidad/test_cobertura_b1.py -q` | `10 passed` | — | |
| 18 | Solo si el paso 5 usó Google: el Administrador de Distribuidora da el rol Administrador al Encargado (con su reautenticación), y después elimina su propia cuenta en `/perfil` → "Eliminar mi cuenta" | Se le pide volver a entrar con Google (la cuenta no tiene contraseña) y, al confirmar, su cuenta y su correo de Google salen de la base local; Distribuidora sigue con un Administrador | RF-PLAT-008.CA1 | |

4. **Google:** el texto de "Requiere del fundador" punto 1 y una línea de resultado que queda `Google: hecho el <fecha>` o `Google: pendiente del fundador` (D17).
5. **Resultado, observaciones y aprobación:** fecha, lo obtenido por paso, las observaciones y "Aprobada por el fundador el <fecha>" o "Con observaciones" (RF-ETP-011.CA2 y CA3 en su forma local).

En `docs/plan/README.md`, la fila de B1 de "Estado por bloque" queda `fase local terminada el <fecha de la aprobación del guion>; cierre pendiente de la fase nube (D18; 08 RF-ETP-021.CA2 y CA3)`, con el enlace al plan unido. Si la tabla "Plan vigente" no tiene la fila de B1 con su fecha de aprobación, la tarea se detiene: el plan se unió sin aprobación (RF-MET-001.CA2).

Run: `uv run pytest apps/api/pruebas/calidad/test_cobertura_b1.py -v`
Expected: `10 passed`; ahora los CA de la columna "CA" del guion también cuentan como citados.

- [ ] **Step 11: Correr la demo con el fundador**

Expected: los pasos 1 a 18 coinciden con lo esperado y la columna "Obtenido" queda llena; el fundador anota su aprobación u observaciones con fecha. Un paso que falla deja B1 abierto y el cambio pasa por el capítulo dueño antes de corregirse (RF-ETP-011.CA3).

- [ ] **Step 12: Verificación completa**

Run: `uv run python -m infra.ci.verificar_local`
Expected: todo en verde, con `test_cobertura_b1.py` dentro de la suite de `calidad`, las pruebas de `herramientas/` (las de base con `@pytest.mark.bd`), Vitest con las 2 pruebas nuevas de `/plataforma`, `lint` y `tipos` de la web y de `pruebas_e2e`. El recorrido de Playwright no está en `verificar_local` (en B0 corre en `recorridos`, decisión 14 de B0); su corrida de la Step 9 se pega en la descripción de la revisión.

- [ ] **Step 13: Commit**

```bash
git add pruebas_e2e infra/local/e2e.py infra/rutas.py apps/api/pruebas/utiles_especificacion.py apps/api/pruebas/calidad/test_cobertura_b1.py apps/api/pruebas/herramientas apps/web/src/app docs/operacion/demo-b1.md docs/plan docs/requerimientos/08-etapas-y-construccion.md
git commit -m "test(recorridos): recorrido de B1 en local, cobertura de criterios y guion de la demo"
```
