### Task 15: Armazón visual de la web, menú por rol y páginas legales (sub-tareas 15a y 15b)

Cumple 01 RF-PLAT-041.CA1 y CA3; RF-PLAT-040.CA2 (la parte de la web: el aviso en palabras; la respuesta `SIN_PERMISO` de la API es de la Tarea 8); RF-PLAT-012.CA3, y la parte de la web de CA1 (el selector con el nombre y el rol de cada empresa; la lista de empresas y la que se abre al entrar son de la Tarea 10) y de CA2 (activar la organización en Better Auth, avisar a la API y volver a /inicio; la ruta `POST /api/v1/sesion/empresa_activa` es de la Tarea 10); RF-PLAT-007.CA1 (el pie de toda pantalla; el registro y la entrada con Google usan `EnlacesLegales` en la Tarea 16); RF-ADM-001.CA3 (la parte de la web: la página `/plataforma` con "No tienes permiso para ver esta página."; la parte de la API es de la Tarea 8, como dice su "Cumple"); 06 RF-SEG-026.CA1 y CA2.

Aporta, sin cerrarlos: 01 RF-PLAT-110.CA1 (la campana de la barra y su refresco cada `avisos_refresco_segundos`, con la marca `RF-PLAT-110.CA1` en sus pruebas; el CA lo cierra la Tarea 17 con la bandeja) y 06 RNF-ARQ-001.CA2 (el armazón y las páginas públicas a 1.280 y 360 px sin desplazamiento horizontal; el CA completo se cierra en B3 con las cargas, como dice la Tarea 18 de B0). El inicio de cada rol (01 RF-PLAT-041.CA2) sigue en "Diferidos con motivo" por D27; esta tarea construye el `/inicio` de D27 y lo prueba con la marca `D27`.

Esta tarea no requiere al fundador: no usa cuentas externas ni decisiones suyas. No agrega dependencias de npm ni de Python (los componentes son propios, las pruebas usan `react-dom`, `jsdom` y Playwright, que ya están fijados), así que `docs/operacion/versiones.md` no cambia.

**Sub-tareas (D44).** Dos ramas, dos revisiones por otra sesión sin contexto y dos uniones, en orden (15a → 15b). Las decisiones, Files, Interfaces y Steps de abajo son el detalle común; cada sub-tarea escribe y ejecuta solo lo que este bloque le asigna. **Revisión de Alembic (D43):** ninguna de las dos.

- **Tarea 15a · Estilos y componentes base.** Rama `b1/t15a-componentes-base`; depende de la Tarea 1 (no usa la sesión ni la API, así que puede correr desde temprano).
  - Decisiones: D36 (la paleta, el foco, el ámbar y el semáforo en `globals.css`) y D37.
  - Files: `apps/web/src/app/globals.css`; `apps/web/src/componentes/Boton.tsx`, `Aviso.tsx`, `Campo.tsx`, `Formulario.tsx`, `Dialogo.tsx` y `Tabla.tsx`; `apps/web/src/lib/errores_api.ts` y `apps/web/src/lib/formulario.ts`.
  - Pruebas: `estilos.test.ts` (7), `componentes.dom.test.tsx` (6) y `formulario.test.ts` (4).
  - Steps: 1 con esas tres; 2 con `npm run prueba -w apps/web -- src/app/estilos.test.ts src/componentes/componentes.dom.test.tsx src/lib/formulario.test.ts` (`Error: Falta la variable --petroleo`, `Failed to resolve import "./Boton"` y `"./formulario"`); de 4, solo `errores_api.ts` y `formulario.ts`; 5 completo; 7 con esas tres (`17 passed`) más `npm run prueba`, `lint` y `tipos` de la web; 9; y el commit `git add apps/web/src/app/globals.css apps/web/src/componentes apps/web/src/lib/errores_api.ts apps/web/src/lib/formulario.ts apps/web/src/lib/formulario.test.ts apps/web/src/app/estilos.test.ts` con `feat(web): estilos de la maqueta y componentes base (D36, D37)`.
- **Tarea 15b · Armazón, menú por rol, campana, sesión y páginas legales.** Rama `b1/t15b-armazon-y-legales`; depende de las Tareas 8, 14c y 15a.
  - Decisiones: D36 (el marco), D38 a D42.
  - Files: todo lo demás de "Files" (`componentes/armazon/`, `componentes/legal/`, `componentes/ejemplos/`, `legal/`, los grupos `(publico)` y `(app)`, `api/avisos/no-leidos`, `ejemplos/armazon/[rol]`, los `lib/` que no son de la 15a, `claves_web.py`, los `layout.tsx`, `page.tsx`, `not-found.tsx` y `error.tsx` y `base.spec.ts`).
  - Pruebas: las 75 restantes de Vitest (`menu` 14, `armazon` 26, `legales` 12, `servidor` 7, `campana` 3, `empresa_activa` 3, `avisos` 4, `claves_web` 1, `page` 1, `ejemplos/armazon/[rol]` 2 y 2 de `layout`), `test_claves_web.py` (5) y `armazon.spec.ts`.
  - Steps: 1 y 2 con esas pruebas; 3; 4 sin `errores_api.ts` ni `formulario.ts`; 6; 7 (la primera corrida de Vitest da los `98 passed` de abajo, que incluyen las 17 de la 15a); 8; 9; y el commit del Step 10.

**Decisiones del plan de esta tarea** (el controlador las copia a "Desviaciones y decisiones del plan" del encabezado al unir las partes; D36 a D42 son números propuestos, y si ya están tomados toma los siguientes).

- **D36** · Estilos y marco. Decisión del plan: la paleta de la maqueta va como variables en `globals.css` (`--petroleo` `#0E5A74`, `--crema` `#F7F3EA`, `--ambar` `#F2B134`, `--texto` `#12262E`, más `--petroleo-oscuro`, `--azul-suave`, `--texto-2`, `--borde`, `--blanco`, `--error` y `--error-fondo`, todas de la maqueta); la web pasa a ser solo clara (se quita el modo oscuro que dejó B0, porque la paleta de la maqueta no tiene versión oscura); el ámbar solo se usa en `background` (la franja del ambiente y el número de la campana); el semáforo `--semaforo-verde`, `--semaforo-ambar` y `--semaforo-rojo` se define pero ninguna regla lo usa (queda para el stock); el único color de estado que usa B1 es el rojo del error, siempre con la palabra "Error:" para lectores de pantalla y un ícono de otra forma; información, éxito y atención usan la familia petróleo. Ningún componente lleva `style=` (la política de seguridad solo admite estilos de archivo, 06 RF-SEG-018.CA1). El `<main>` lo pone cada grupo de rutas (`(publico)`, `(app)`, `not-found`, `error`) y el pie lo pone el diseño raíz, así que el pie sale en todas las pantallas (RF-SEG-026.CA1). — Por qué: es lo que pide el encargo y la Global Constraint de diseño del encabezado; un `<main>` en el raíz haría dos `<main>` dentro del marco autenticado. — Costo si me equivoco: renombrar una variable o sumar un modo oscuro es un archivo de CSS; los dos casos de `layout.test.ts` de B0 que miraban el pie viejo y `base.spec.ts` (que abría `/`) ya se corrigen aquí.
- **D37** · Componentes base propios, sin librería. Decisión del plan: `Boton`, `Campo`, `Formulario`, `Aviso`, `Dialogo` y `Tabla` se escriben aquí. `Formulario` usa `useActionState` y `useFormStatus` de React 19, lleva `noValidate` (los mensajes de validación son los de la API, en español, y no los del navegador), muestra el error del formato único de 07 RF-API-003 en un resumen y junto a su campo (`campos[].campo` = `name` del campo) y mueve el foco al resumen. Una contraseña o un token (`name` que empieza con `contrasena` o `token`) nunca vuelve al navegador: `valoresVisibles` los saca del estado que devuelve la acción. `Dialogo` usa el `<dialog>` nativo con `showModal()` (foco atrapado, Escape y retorno del foco los hace el navegador). `jsdom` no trae `showModal` ni `close`: las pruebas de Vitest los reemplazan y el comportamiento real lo prueba Playwright. — Por qué: la política de seguridad no admite guiones de terceros, el diseño es chico y cada dependencia nueva exige la regla de 14 días. — Costo si me equivoco: si más adelante conviene una librería, los seis componentes cambian por dentro y sus firmas quedan.
- **D38** · Las claves de la semilla que lee la web. Decisión del plan: la web no pide a la API la frecuencia de la campana (`avisos_refresco_segundos`, D26), la versión vigente de los términos (`terminos_version_vigente`) ni los plazos de la política de privacidad (las 19 claves `retencion_*` de 06 RF-SEG-031, más `derechos_respuesta_dias_corridos`, `incidente_aviso_empresas_horas`, `subencargado_aviso_dias_corridos` y `eliminacion_gracia_dias_corridos`): `uv run python -m abasto_api.claves_web exportar` las copia de la semilla a `apps/web/src/lib/claves_web.generado.json` y una prueba de `calidad` exige que coincidan, igual que D23 y D24. Las páginas legales son públicas y no pueden llamar a la API sin sesión; el texto legal y su versión cambian juntos al publicar la web. Consecuencia: cambiar estas claves en el panel (B2, RF-ADM-006) rige solo al publicar la web, y B2 debe decirlo en la pantalla. — Por qué: ninguna ruta de la API entrega la configuración de plataforma sin sesión y 07 no define una pública. — Costo si me equivoco: una ruta pública `GET /api/v1/configuracion_publica` (una tarea de B2) y cambiar `claves_web.ts`.
- **D39** · Qué se prueba en el navegador sin la API. Decisión del plan: esta tarea (la 15b) depende de las Tareas 8 y 14c, no de la 10 (`GET /api/v1/sesion`), la 13 (avisos) ni la 16 (`/entrar`), así que el marco autenticado se prueba con una página de ejemplos, `/ejemplos/armazon/[rol]`, que arma una sesión sintética por rol (`administrador`, `comprador`, `encargado_sucursal`, `super_admin` y `administrador_con_dos_empresas`) y muestra los componentes base. La página responde 404 salvo en los ambientes `local` y `ci` (lo prueba Vitest). El cableado real (`(app)/layout.tsx` con la sesión de la API) se prueba en Vitest con la sesión y la API simuladas, y de punta a punta lo cubren las Tareas 16 y 18. — Por qué: Playwright necesita un navegador de verdad para medir 1.280 y 360 px, y levantar sesiones reales aquí exigiría rutas que aún no existen. — Costo si me equivoco: si la página de ejemplos molesta, se borra con su prueba; las pruebas de Playwright pasan a usar sesiones reales en la Tarea 18.
- **D40** · Lo que esta tarea espera de otras tareas (todo queda en tres archivos: `lib/sesion_servidor.ts`, `lib/avisos_servidor.ts` y `lib/empresa_activa.ts`). Decisión del plan: (a) de la Tarea 14, `apps/web/src/lib/api.ts` exporta `llamarApi<T>(peticion: { metodo: "GET" | "POST" | "PATCH" | "PUT" | "DELETE"; ruta: string; cuerpo?: unknown }): Promise<RespuestaApi<T>>`, con `RespuestaApi<T> = { ok: true; estado: number; datos: T } | { ok: false; estado: number; error: ErrorApi }` (la forma de `ErrorApi` es la de 07 RF-API-003.CA1, definida aquí en `lib/errores_api.ts`); sin sesión de Better Auth responde `{ ok: false, estado: 401, error: { codigo: "NO_AUTENTICADO", ... } }` sin llamar a la API; y `apps/web/src/lib/auth/servidor.ts` exporta `auth`, con `auth.api.setActiveOrganization({ headers, body: { organizationId } })`; (b) de la Tarea 10, `GET /api/v1/sesion` con la forma `RespuestaSesion` de su "Produces" y `POST /api/v1/sesion/empresa_activa`; (c) de la Tarea 13, `GET /api/v1/notificaciones?no_leidas=true` con `{"datos": [...], "pagina": {"limite", "siguiente_cursor", "total"}}`. La web define su propia `RespuestaSesion` en `lib/sesion.ts` (copia de la forma de la Tarea 10) porque el tipo generado puede no existir cuando se hace esta tarea; la Tarea 16, que depende de la 10, la cambia por `components["schemas"]["RespuestaSesion"]`. — Por qué: las Tareas 10, 13 y 14 se escriben en paralelo y sus firmas finales no están a la vista. — Costo si me equivoco: el nombre o la forma distinta se corrige en esos tres archivos y en `servidor.test.ts` y `empresa_activa.test.ts` (media hora).
- **D41** · Menú, permisos en pantalla y secciones de otros bloques. Decisión del plan: (a) `lib/menu.ts` guarda el catálogo `SECCIONES` con la acción de la matriz que abre cada sección (`permisos.generado.json`, D24) y `disponible` (verdadero solo si existe su página `src/app/(app)<ruta>/page.tsx`; una prueba lo exige en los dos sentidos, así que quien crea una página tiene que encender su sección). Las secciones de otros bloques (Sugerencias y Indicadores, B4; Cargas, B3; Órdenes de compra, B6; Traslados, B5, con la función `red_multisucursal`) ya están declaradas con `accion: null`: nadie las ve hasta que su bloque agrega su fila a la matriz. (b) "Inicio" no es una sección del menú (01 RF-PLAT-041.CA1 no la lista para el Encargado): la marca de la barra lateral lleva a `/inicio`. (c) El único lugar donde el menú ofrece menos que la matriz es "Sucursales" para el Encargado (`ocultaA`): la matriz le da `sucursales.ver` para que la API filtre por sus sucursales, pero 01 RF-PLAT-041.CA1 dice que el Encargado ve solo Cargas, Sugerencias, Órdenes de compra, Traslados, Indicadores, Abastin, Avisos y Perfil; una prueba fija que sea el único caso. (d) Cada página de `(app)` envuelve su contenido en `<Protegida accion="...">` con la acción de su sección: si el rol no la tiene, `Protegida` muestra "No tienes permiso para <acción>. Pídeselo a un Administrador de tu empresa." en lugar del contenido, sin ruta ni código (RF-PLAT-040.CA2 y RF-PLAT-041.CA3). La guarda va en la página y no en el diseño porque Next.js no vuelve a dibujar un diseño al navegar entre páginas hermanas; una prueba exige que toda página de `(app)` la use con la acción de su fila. (e) Para las acciones `plataforma.*` el mensaje no manda a pedirlo a un Administrador (no tiene sentido) y queda "No tienes permiso para ver esta página." (RF-ADM-001.CA3). — Por qué: así la matriz sigue siendo la única regla de permisos (Global Constraints) y las Tareas 16 y 17 solo tienen que crear su página y encender su fila. — Costo si me equivoco: quitar `ocultaA` o mover la guarda al diseño es un archivo.
- **D42** · Texto legal de la versión de prueba. Decisión del plan: `/terminos`, `/privacidad` y `/subencargados` llevan texto propio escrito para B1, con una nota visible "Este es el texto de la versión de prueba de Abasto: todavía no tiene revisión legal y no se atiende a clientes reales."; el contacto de privacidad es la dirección sintética `privacidad@abasto.test`; la fecha de vigencia es `2026-11-02`; la versión es `terminos_version_vigente` (D38). La política describe solo lo que B1 guarda (06 RF-SEG-025 sin el secreto TOTP ni los códigos de respaldo, que llegan con la 2FA en B10 por C3: la política sube de versión entonces) y dice que los acuerdos de tratamiento con los proveedores se aceptan antes de atender a clientes reales (06 RF-SEG-027.CA3 los exige y aún no existen). La revisión legal real (06 RF-SEG-026.CA5, "Diferidos con motivo", B10) reemplaza el texto, el contacto y quita la nota. — Por qué: el CA2 pide contenido mínimo desde B1 y la versión 1 es de prueba con datos sintéticos. — Costo si me equivoco: reescribir tres archivos de `src/legal/` y sus frases de prueba.
- Decisión del plan: `/` pasa a redirigir a `/inicio`, y el diseño de `(app)` manda a `/entrar` a quien no tiene sesión, a `/terminos-pendientes` a quien debe aceptar los términos (01 RF-PLAT-007.CA3) y a `/crear-empresa` a quien no tiene ninguna empresa. Esas tres pantallas son de la Tarea 16 y van fuera del grupo `(app)` (no llevan menú ni barra). Hasta que exista `/entrar`, un visitante sin sesión ve la página 404. `pruebas_e2e/pruebas/base.spec.ts` de B0 pasa de `/` a `/terminos` (una página pública que no depende de la sesión). — Por qué: la raíz ya no tiene contenido propio. — Costo si me equivoco: cambiar una línea en `page.tsx`.
- Decisión del plan: el botón "Cerrar sesión" lo agrega la Tarea 16 en `BarraSuperior` (junto a la campana), porque su acción de servidor es de Better Auth. La barra deja el lugar en `.barra__acciones`. — Por qué: no hay otra cosa que cerrar sin las pantallas de la Tarea 16. — Costo si me equivoco: una línea.
- Decisión del plan: si la empresa activa está `suspendida` o `por_eliminar`, el diseño de `(app)` muestra en lugar de la página "La cuenta de <empresa> en Abasto está suspendida." (o "está programada para eliminarse.") y "Si tienes otra empresa, elígela en la barra superior."; los textos con `correo_contacto_plataforma` de 01 RF-PLAT-004.CA4 los pone la Tarea 16 sobre `EmpresaNoDisponible`. Si la persona tiene empresas pero ninguna activa en su sesión, el diseño muestra `ElegirEmpresa` (un botón por empresa) que usa la misma acción que el selector. — Por qué: la API ya responde `EMPRESA_SUSPENDIDA` y `EMPRESA_POR_ELIMINAR` en las rutas de negocio y la pantalla no debe mostrar una página rota. — Costo si me equivoco: cambiar dos componentes.
- Decisión del plan: la campana cuenta los avisos no leídos de la primera página de `GET /api/v1/notificaciones?no_leidas=true` y muestra `N+` si hay otra (`siguiente_cursor` no nulo). El navegador pide el número a una ruta de la propia web, `GET /api/avisos/no-leidos` (así el token de la API no sale del servidor, 06 RF-ARQ-005), cada `avisos_refresco_segundos`, y no pide nada con la pestaña oculta. — Por qué: la paginación de 07 no trae total y un conteo exacto exigiría una ruta nueva; con la pestaña oculta nadie ve el número. — Costo si me equivoco: una ruta `GET /api/v1/notificaciones/no_leidas/total` en la Tarea 13 y una línea aquí.

**Files:**
- Create: `apps/web/src/componentes/Boton.tsx`, `Aviso.tsx`, `Campo.tsx`, `Formulario.tsx`, `Dialogo.tsx`, `Tabla.tsx`
- Create: `apps/web/src/componentes/armazon/ArmazonCliente.tsx`, `BarraSuperior.tsx`, `Campana.tsx`, `EnlacesLegales.tsx`, `EstadosDeEmpresa.tsx`, `InicioDeRol.tsx`, `Marca.tsx`, `MarcoApp.tsx`, `MenuLateral.tsx`, `Pie.tsx`, `Protegida.tsx`, `SelectorEmpresa.tsx`, `SinPermiso.tsx`
- Create: `apps/web/src/componentes/legal/PaginaLegal.tsx`; `apps/web/src/componentes/ejemplos/Galeria.tsx`, `sesiones.ts`
- Create: `apps/web/src/legal/modelo.ts`, `terminos.ts`, `privacidad.ts`, `subencargados.ts`
- Create: `apps/web/src/app/(publico)/layout.tsx`, `(publico)/terminos/page.tsx`, `(publico)/privacidad/page.tsx`, `(publico)/subencargados/page.tsx`
- Create: `apps/web/src/app/(app)/layout.tsx`, `(app)/inicio/page.tsx`, `(app)/plataforma/page.tsx`
- Create: `apps/web/src/app/api/avisos/no-leidos/route.ts`; `apps/web/src/app/ejemplos/armazon/[rol]/page.tsx`
- Create: `apps/web/src/lib/acceso.ts`, `avisos.ts`, `avisos_servidor.ts`, `claves_web.ts`, `claves_web.generado.json` (generado, no se edita a mano), `empresa_activa.ts`, `errores_api.ts`, `formulario.ts`, `inicio.ts`, `menu.ts`, `sesion.ts`, `sesion_servidor.ts`
- Create: `apps/api/src/abasto_api/claves_web.py`
- Modify: `apps/web/src/app/globals.css` (se reescribe), `apps/web/src/app/layout.tsx` (sin `<main>`, con `Pie`), `apps/web/src/app/page.tsx` (redirige a `/inicio`), `apps/web/src/app/not-found.tsx` y `apps/web/src/app/error.tsx` (llevan su `<main>`), `apps/web/src/app/layout.test.ts`, `pruebas_e2e/pruebas/base.spec.ts` (`/` pasa a `/terminos`)
- Test: `apps/web/src/lib/menu.test.ts`, `avisos.test.ts`, `formulario.test.ts`, `claves_web.test.ts`, `empresa_activa.test.ts`, `servidor.test.ts`; `apps/web/src/componentes/componentes.dom.test.tsx`; `apps/web/src/componentes/armazon/armazon.test.tsx`, `campana.dom.test.tsx`; `apps/web/src/legal/legales.test.tsx`; `apps/web/src/app/estilos.test.ts`, `page.test.ts`, `layout.test.ts`; `apps/web/src/app/ejemplos/armazon/[rol]/page.test.tsx`; `apps/api/pruebas/calidad/test_claves_web.py`; `pruebas_e2e/pruebas/armazon.spec.ts`

**Interfaces:**
- Consumes:
  - Tarea 8: `apps/web/src/lib/permisos.ts` con `type Accion`, `type Actor`, `puede(accion: Accion, actor: Actor): boolean` y `textoDeAccion(accion: Accion): string`, y `permisos.generado.json` con las 28 acciones de su matriz. Esta tarea usa `cuenta.propia`, `empresa.ver`, `sucursales.ver`, `usuarios.ver`, `plan.ver`, `soporte.autorizar`, `auditoria.ver`, `abastin.usar` y `plataforma.panel`, y los textos `ver los usuarios y las invitaciones`, `ver la auditoría` y `ver esta página`.
  - Tarea 14 (D40): `llamarApi` de `lib/api.ts` y `auth` de `lib/auth/servidor.ts`, con la forma de D40.
  - Tarea 10 (D40): `GET /api/v1/sesion` (`RespuestaSesion`) y `POST /api/v1/sesion/empresa_activa`.
  - Tarea 13 (D40): `GET /api/v1/notificaciones?no_leidas=true`.
  - Tarea 4: la semilla trae `avisos_refresco_segundos` = 60 (D26) en `apps/api/migraciones/datos/20261102_b1_avisos/configuracion_plataforma.json`; `abasto_api.semilla.valores_configuracion_semilla` y `abasto_api.ubicaciones.RUTA_DATOS_MIGRACIONES` (B0).
  - B0: `textoPie(version: string): string`, `textoFranja(ambiente: Ambiente): string | null`, `leerConfiguracionWeb`, `METAS_CONFIGURACION`, `CABECERA_SOLICITUD`, `META_SOLICITUD`, `nuevaSolicitud` (Tarea 15 de B0); la marca `@pytest.mark.criterio` (conftest raíz); `npm run prueba`, `lint`, `tipos` y `build` de `apps/web`; el `playwright.config.ts` de `pruebas_e2e`.
- Produces:
  - `lib/errores_api.ts`: `interface CampoErrorApi { campo: string; codigo: string; mensaje: string }`; `interface ErrorApi { codigo: string; mensaje: string; detalle: Record<string, unknown>; campos: CampoErrorApi[]; traza_id: string }`; `esErrorApi(valor: unknown): valor is ErrorApi`; `mensajesPorCampo(error: ErrorApi): Record<string, string>` (el primer mensaje de cada `campo`).
  - `lib/formulario.ts`: `interface EstadoFormulario { error: ErrorApi | null; exito: string | null; valores: Record<string, string> }`; `ESTADO_INICIAL`; `valoresVisibles(datos: FormData): Record<string, string>` (sin archivos ni campos `contrasena*` o `token*`); `estadoDeError(error: ErrorApi, datos: FormData): EstadoFormulario`; `estadoDeExito(mensaje: string): EstadoFormulario`. Las acciones de servidor de las Tareas 16 y 17 devuelven estos estados.
  - `lib/sesion.ts`: `type RolEmpresa`, `interface FuncionesPlan`, `CifrasPlan`, `EmpresaActiva`, `EmpresaDelUsuario`, `RespuestaSesion` (la forma de la Tarea 10); `actorDeSesion(sesion: RespuestaSesion): Actor | null` (`super_admin` si `usuario.es_super_admin`, si no el `rol` de `empresa_activa`); `etiquetaDeRol(rol: string): string` (`Administrador`, `Comprador`, `Encargado de sucursal`, `Administración de la plataforma`); `primerNombre(nombre: string | null): string | null`.
  - `lib/menu.ts`: `type GrupoMenu = "operacion" | "configuracion" | "cuenta"`; `interface Seccion { id; etiqueta; ruta; grupo; accion: Accion | null; bloque; disponible: boolean; ocultaA?: readonly Actor[]; funcion?: keyof FuncionesPlan }`; `SECCIONES: readonly Seccion[]`; `TITULO_DE_GRUPO`; `seccionesVisibles(sesion: RespuestaSesion, opciones?: { incluirNoDisponibles?: boolean }): Seccion[]`. Las Tareas 16 y 17 encienden `disponible` en su fila.
  - `lib/acceso.ts`: `mensajeSinPermiso(accion: Accion): string`.
  - `lib/avisos.ts`: `interface ResultadoAvisos { cantidad: number; hayMas: boolean }`; `RUTA_AVISOS_NO_LEIDOS = "/api/avisos/no-leidos"`; `etiquetaCampana`, `descripcionCampana` y `pedirNoLeidos(pedir?: typeof fetch): Promise<ResultadoAvisos | null>`. `lib/avisos_servidor.ts`: `contarNoLeidos(): Promise<ResultadoAvisos | null>`.
  - `lib/sesion_servidor.ts`: `sesionActual: () => Promise<RespuestaSesion | null>` (una vez por petición, con `cache` de React; `null` si la API responde 401). `lib/empresa_activa.ts`: acción de servidor `cambiarEmpresa(datos: FormData): Promise<void>` (campo `empresa_id`).
  - `lib/claves_web.ts`: `CLAVES_WEB` (el JSON generado) y `clavesDeRetencion(): ClaveWeb[]`. `abasto_api/claves_web.py`: `claves_de_la_web(raiz?) -> dict[str, object]`, `exportar_claves_web(raiz?) -> str`, `RUTA_EXPORTACION`, `CLAVES_FIJAS`, `MENSAJE_DESACTUALIZADO` y la orden `python -m abasto_api.claves_web exportar|verificar [--ruta]`.
  - `componentes/`: `Boton` (`variante: "primario" | "secundario" | "fantasma"`, `pequeno`, `cargando`), `Aviso` (`variante: "info" | "exito" | "atencion" | "error"`, `titulo`), `Campo` (con `ContextoFormulario`), `Formulario` (`accion`, `textoEnviar`, `textoEnviando`), `Dialogo` (`abierto`, `titulo`, `onCerrar`, `acciones`), `Tabla<T>` (`titulo`, `columnas`, `filas`, `clave`, `vacio`).
  - `componentes/armazon/`: `MarcoApp({ sesion, secciones, avisos, refrescoSegundos, children })`, `Protegida({ accion, children })` (componente de servidor), `SinPermiso({ mensaje })`, `EnlacesLegales({ incluirSubencargados? })` y `ENLACES_LEGALES` (los usa el registro de la Tarea 16), `Pie({ version })`, `Campana`, `SelectorEmpresa`, `ElegirEmpresa`, `EmpresaNoDisponible`, `InicioDeRol`.
  - `legal/`: `DocumentoLegal`, `VERSION_LEGAL`, `FECHA_VIGENCIA`, `CORREO_PRIVACIDAD`, `fechaLarga`, `TERMINOS`, `PRIVACIDAD`, `SUBENCARGADOS_DOCUMENTO`, `textoDePlazo`.
  - Rutas: `/terminos`, `/privacidad` y `/subencargados` (públicas), `/inicio` y `/plataforma` (con sesión), `GET /api/avisos/no-leidos` (de la web) y `/ejemplos/armazon/[rol]` (solo `local` y `ci`).

- [ ] **Step 1: Escribir las pruebas que fallan**

Primero el dato de ejemplo que usan las pruebas y la página de ejemplos, `apps/web/src/componentes/ejemplos/sesiones.ts`:

```ts
// Sesiones sintéticas para las pruebas de la web y la página de ejemplos (datos de prueba, C1).
import type { EmpresaActiva, RespuestaSesion } from "../../lib/sesion";

export const EMPRESA_UNO = "6f1c2a52-0d6e-4c1b-9a53-7a1d3a9a0001";
export const EMPRESA_DOS = "6f1c2a52-0d6e-4c1b-9a53-7a1d3a9a0002";

const FUNCIONES_GRATIS = {
  red_multisucursal: false,
  abastin_permanente: false,
  conectores: false,
  canales_mensajeria: false,
  cobro_en_linea: false,
  onboarding_conversacional: true,
};

export type RolDePrueba = "administrador" | "comprador" | "encargado_sucursal" | "super_admin" | "sin_empresa";

export function empresaActiva(rol: EmpresaActiva["rol"], cambios: Partial<EmpresaActiva> = {}): EmpresaActiva {
  return {
    id: EMPRESA_UNO,
    nombre_fantasia: "Ferretería Prueba Uno SpA",
    estado: "activa",
    rol,
    sucursal_ids: ["6f1c2a52-0d6e-4c1b-9a53-7a1d3a9a00a1"],
    plan_codigo: "gratis",
    funciones: FUNCIONES_GRATIS,
    limites: { limite_sucursales: 1, limite_usuarios: 2, limite_productos: 5000 },
    uso: { limite_sucursales: 1, limite_usuarios: 1, limite_productos: 0 },
    ...cambios,
  };
}

export function sesionDe(rol: RolDePrueba, cambios: Partial<RespuestaSesion> = {}): RespuestaSesion {
  const conEmpresa = rol !== "super_admin" && rol !== "sin_empresa";
  return {
    usuario: {
      id: "6f1c2a52-0d6e-4c1b-9a53-7a1d3a9a00f1",
      correo: "ana@abasto.test",
      nombre: "Ana Prueba Soto",
      es_super_admin: rol === "super_admin",
      revision: 1,
    },
    empresa_activa: conEmpresa ? empresaActiva(rol) : null,
    empresa_sugerida_id: null,
    empresa_no_disponible: null,
    empresas: conEmpresa
      ? [{ empresa_id: EMPRESA_UNO, nombre_fantasia: "Ferretería Prueba Uno SpA", estado: "activa", rol }]
      : [],
    terminos_pendientes: false,
    terminos_version_vigente: "1",
    requiere_reautenticacion: false,
    ...cambios,
  };
}

/** La misma persona con una segunda empresa, en la que es Comprador (para probar el selector de empresa). */
export function sesionConDosEmpresas(rol: "administrador" | "comprador" = "administrador"): RespuestaSesion {
  const base = sesionDe(rol);
  return {
    ...base,
    empresas: [
      { empresa_id: EMPRESA_UNO, nombre_fantasia: "Ferretería Prueba Uno SpA", estado: "activa", rol },
      { empresa_id: EMPRESA_DOS, nombre_fantasia: "Ferretería Prueba Dos Ltda.", estado: "activa", rol: "comprador" },
    ],
  };
}
```

Menú y permisos en pantalla, `apps/web/src/lib/menu.test.ts`:

```ts
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, test } from "vitest";

import { empresaActiva, sesionDe } from "../componentes/ejemplos/sesiones";
import { mensajeSinPermiso } from "./acceso";
import { SECCIONES, seccionesVisibles } from "./menu";
import { puede } from "./permisos";
import { actorDeSesion, etiquetaDeRol, primerNombre } from "./sesion";

const ids = (rol: Parameters<typeof sesionDe>[0]) =>
  seccionesVisibles(sesionDe(rol), { incluirNoDisponibles: true }).map((s) => s.id);

test("RF-PLAT-041.CA1 · el Administrador ve todas las secciones con una acción suya", () => {
  expect(ids("administrador")).toEqual([
    "abastin", "empresa", "sucursales", "usuarios", "plan", "seguridad", "auditoria", "avisos", "perfil",
  ]);
});

test("RF-PLAT-041.CA1 · el Comprador no ve Usuarios, Plan y uso, Seguridad ni Auditoría", () => {
  expect(ids("comprador")).toEqual(["abastin", "empresa", "sucursales", "avisos", "perfil"]);
  for (const prohibida of ["usuarios", "plan", "seguridad", "auditoria"]) expect(ids("comprador")).not.toContain(prohibida);
});

test("RF-PLAT-041.CA1 · el Encargado ve solo Abastin, Avisos y Perfil entre las secciones que ya tienen acción", () => {
  expect(ids("encargado_sucursal")).toEqual(["abastin", "avisos", "perfil"]);
});

test("RF-PLAT-041.CA1 · el super-admin ve Plataforma, Avisos y Perfil", () => {
  expect(ids("super_admin")).toEqual(["plataforma", "avisos", "perfil"]);
});

test("RF-PLAT-041.CA1 · una persona sin empresa activa no ve ninguna sección", () => {
  expect(ids("sin_empresa")).toEqual([]);
});

test("RF-PLAT-041.CA1 · toda sección visible tiene una acción permitida para el rol", () => {
  for (const rol of ["administrador", "comprador", "encargado_sucursal", "super_admin"] as const) {
    const actor = actorDeSesion(sesionDe(rol));
    for (const s of seccionesVisibles(sesionDe(rol), { incluirNoDisponibles: true })) {
      expect(s.accion !== null && actor !== null && puede(s.accion, actor)).toBe(true);
    }
  }
});

test("RF-PLAT-041.CA1 · Traslados exige la función red_multisucursal del plan", () => {
  const traslados = SECCIONES.find((s) => s.id === "traslados");
  expect(traslados?.funcion).toBe("red_multisucursal");
});

test("RF-PLAT-041.CA1 · las secciones de otros bloques ya están declaradas con su bloque", () => {
  const futuras = SECCIONES.filter((s) => s.accion === null).map((s) => [s.etiqueta, s.bloque]);
  expect(futuras).toEqual([
    ["Sugerencias", "B4"], ["Cargas", "B3"], ["Órdenes de compra", "B6"], ["Traslados", "B5"], ["Indicadores", "B4"],
  ]);
});

test("RF-PLAT-041.CA1 · el único caso en que el menú ofrece menos que la matriz es Sucursales para el Encargado", () => {
  expect(SECCIONES.filter((s) => s.ocultaA !== undefined).map((s) => [s.id, s.ocultaA])).toEqual([
    ["sucursales", ["encargado_sucursal"]],
  ]);
  expect(puede("sucursales.ver", "encargado_sucursal")).toBe(true);
});

test("RF-PLAT-041.CA1 · el menú solo ofrece páginas que existen y cada sección con página está disponible", () => {
  for (const s of SECCIONES) {
    const pagina = resolve(__dirname, "../app/(app)", `.${s.ruta}`, "page.tsx");
    expect(`${s.id}:${existsSync(pagina)}`).toBe(`${s.id}:${s.disponible}`);
  }
});

test("RF-PLAT-040.CA2 · el mensaje de permiso va en palabras, sin ruta ni código", () => {
  expect(mensajeSinPermiso("usuarios.ver")).toBe(
    "No tienes permiso para ver los usuarios y las invitaciones. Pídeselo a un Administrador de tu empresa.",
  );
  expect(mensajeSinPermiso("auditoria.ver")).toBe("No tienes permiso para ver la auditoría. Pídeselo a un Administrador de tu empresa.");
});

test("RF-ADM-001.CA3 · el mensaje de una página de plataforma no manda a pedirlo a un Administrador", () => {
  expect(mensajeSinPermiso("plataforma.panel")).toBe("No tienes permiso para ver esta página.");
});

describe("sesión", () => {
  test("D36 · actor, etiquetas y primer nombre", () => {
    expect(actorDeSesion(sesionDe("administrador"))).toBe("administrador");
    expect(actorDeSesion(sesionDe("super_admin"))).toBe("super_admin");
    expect(actorDeSesion(sesionDe("sin_empresa"))).toBeNull();
    expect(etiquetaDeRol("encargado_sucursal")).toBe("Encargado de sucursal");
    expect(primerNombre("Ana Prueba Soto")).toBe("Ana");
    expect(primerNombre(null)).toBeNull();
    expect(primerNombre("   ")).toBeNull();
    expect(empresaActiva("comprador").rol).toBe("comprador");
  });
});

test("RF-PLAT-041.CA3 · toda página de (app) envuelve su contenido en Protegida con la acción de su sección", () => {
  const raiz = resolve(__dirname, "../app/(app)");
  const paginas = (readdirSync(raiz, { recursive: true }) as string[])
    .map((a) => a.replaceAll("\\", "/"))
    .filter((a) => a.endsWith("page.tsx"));
  expect(paginas.length).toBeGreaterThanOrEqual(2);
  for (const pagina of paginas) {
    const ruta = `/${pagina.replace(/\/?page\.tsx$/, "")}`;
    const accion = ruta === "/inicio" ? "cuenta.propia" : SECCIONES.find((s) => s.ruta === ruta)?.accion;
    expect(accion, `la página ${ruta} no está en SECCIONES`).toBeTruthy();
    expect(readFileSync(join(raiz, pagina), "utf-8"), ruta).toContain(`<Protegida accion="${accion}">`);
  }
});
```

Campana, errores y formularios, `apps/web/src/lib/avisos.test.ts`:

```ts
import { expect, test, vi } from "vitest";

import { descripcionCampana, etiquetaCampana, pedirNoLeidos, RUTA_AVISOS_NO_LEIDOS } from "./avisos";

test("RF-PLAT-110.CA1 · la campana muestra el número de no leídos y un + si hay más de una página", () => {
  expect(etiquetaCampana(null)).toBe("");
  expect(etiquetaCampana({ cantidad: 0, hayMas: false })).toBe("");
  expect(etiquetaCampana({ cantidad: 3, hayMas: false })).toBe("3");
  expect(etiquetaCampana({ cantidad: 50, hayMas: true })).toBe("50+");
});

test("RF-PLAT-110.CA1 · la campana dice lo mismo en palabras para quien no la ve", () => {
  expect(descripcionCampana(null)).toBe("Avisos: ninguno sin leer");
  expect(descripcionCampana({ cantidad: 0, hayMas: false })).toBe("Avisos: ninguno sin leer");
  expect(descripcionCampana({ cantidad: 1, hayMas: false })).toBe("Avisos: 1 sin leer");
  expect(descripcionCampana({ cantidad: 50, hayMas: true })).toBe("Avisos: más de 50 sin leer");
});

test("RF-PLAT-110.CA1 · pide el número a la ruta de la web, sin guardarlo en caché del navegador", async () => {
  const pedir = vi.fn(async () => Response.json({ cantidad: 4, hay_mas: false }));
  expect(await pedirNoLeidos(pedir as unknown as typeof fetch)).toEqual({ cantidad: 4, hayMas: false });
  expect(pedir).toHaveBeenCalledWith(RUTA_AVISOS_NO_LEIDOS, { cache: "no-store", credentials: "same-origin" });
  expect(RUTA_AVISOS_NO_LEIDOS).toBe("/api/avisos/no-leidos");
});

test("RF-PLAT-110.CA1 · si la respuesta falla o viene rara, no cambia lo que se ve", async () => {
  const falla = vi.fn(async () => Response.json({ error: "no" }, { status: 503 }));
  const rara = vi.fn(async () => Response.json({ cantidad: "4" }));
  const sinRed = vi.fn(async () => {
    throw new TypeError("Failed to fetch");
  });
  expect(await pedirNoLeidos(falla as unknown as typeof fetch)).toBeNull();
  expect(await pedirNoLeidos(rara as unknown as typeof fetch)).toBeNull();
  expect(await pedirNoLeidos(sinRed as unknown as typeof fetch)).toBeNull();
});
```

`apps/web/src/lib/formulario.test.ts`:

```ts
import { expect, test } from "vitest";

import { esErrorApi, type ErrorApi, mensajesPorCampo } from "./errores_api";
import { ESTADO_INICIAL, estadoDeError, estadoDeExito, valoresVisibles } from "./formulario";

const ERROR: ErrorApi = {
  codigo: "VALIDACION",
  mensaje: "Revisa los datos marcados.",
  detalle: {},
  campos: [
    { campo: "nombre", codigo: "FUERA_DE_RANGO", mensaje: "Escribe entre 2 y 80 caracteres." },
    { campo: "nombre", codigo: "REQUERIDO", mensaje: "Este campo es obligatorio." },
    { campo: "lineas[2].cantidad", codigo: "DEBE_SER_POSITIVO", mensaje: "Debe ser mayor que cero." },
  ],
  traza_id: "3f2a",
};

test("D37 · el primer mensaje de cada campo gana y la ruta JSON se deja tal cual", () => {
  expect(mensajesPorCampo(ERROR)).toEqual({
    nombre: "Escribe entre 2 y 80 caracteres.",
    "lineas[2].cantidad": "Debe ser mayor que cero.",
  });
});

test("D37 · reconoce el formato único de error de 07 RF-API-003", () => {
  expect(esErrorApi(ERROR)).toBe(true);
  expect(esErrorApi({ codigo: "X", mensaje: "y" })).toBe(false);
  expect(esErrorApi(null)).toBe(false);
});

test("D37 · el formulario no devuelve al navegador las contraseñas ni los tokens", () => {
  const datos = new FormData();
  datos.set("nombre", "Ana");
  datos.set("correo", "ana@abasto.test");
  datos.set("contrasena", "clave-secreta-1");
  datos.set("contrasena_nueva", "clave-secreta-2");
  datos.set("token", "abc");
  datos.set("archivo", new File(["x"], "x.csv"));
  expect(valoresVisibles(datos)).toEqual({ nombre: "Ana", correo: "ana@abasto.test" });
  expect(estadoDeError(ERROR, datos)).toEqual({ error: ERROR, exito: null, valores: { nombre: "Ana", correo: "ana@abasto.test" } });
});

test("D37 · estados de partida y de éxito", () => {
  expect(ESTADO_INICIAL).toEqual({ error: null, exito: null, valores: {} });
  expect(estadoDeExito("Guardamos los cambios.")).toEqual({ error: null, exito: "Guardamos los cambios.", valores: {} });
});
```

`apps/web/src/lib/claves_web.test.ts`:

```ts
import { expect, test } from "vitest";

import { CLAVES_WEB, clavesDeRetencion } from "./claves_web";

test("D38 · las claves que la web lee de la semilla", () => {
  expect(CLAVES_WEB.avisos_refresco_segundos).toBe(60);
  expect(CLAVES_WEB.terminos_version_vigente).toBe("1");
  expect(CLAVES_WEB.eliminacion_gracia_dias_corridos).toBe(14);
  expect(CLAVES_WEB.derechos_respuesta_dias_corridos).toBe(30);
  expect(CLAVES_WEB.incidente_aviso_empresas_horas).toBe(24);
  expect(CLAVES_WEB.subencargado_aviso_dias_corridos).toBe(30);
  expect(clavesDeRetencion()).toHaveLength(19);
});
```

Lo que esta tarea espera de las Tareas 10, 13 y 14 (D40), `apps/web/src/lib/empresa_activa.test.ts` y `apps/web/src/lib/servidor.test.ts`:

```ts
// empresa_activa.test.ts
import { beforeEach, expect, test, vi } from "vitest";

const auth = vi.hoisted(() => ({ activar: vi.fn() }));
const api = vi.hoisted(() => ({ llamar: vi.fn() }));

vi.mock("./auth/servidor", () => ({ auth: { api: { setActiveOrganization: auth.activar } } }));
vi.mock("./api", () => ({ llamarApi: api.llamar }));
vi.mock("next/headers", () => ({ headers: async () => new Headers({ cookie: "sesion=1" }) }));
vi.mock("next/navigation", () => ({
  redirect: (destino: string) => {
    throw new Error(`REDIRECT:${destino}`);
  },
}));

import { cambiarEmpresa } from "./empresa_activa";

const EMPRESA = "6f1c2a52-0d6e-4c1b-9a53-7a1d3a9a0002";

function datos(empresaId?: string): FormData {
  const formulario = new FormData();
  if (empresaId !== undefined) formulario.set("empresa_id", empresaId);
  return formulario;
}

beforeEach(() => {
  auth.activar.mockReset();
  api.llamar.mockReset();
  api.llamar.mockResolvedValue({ ok: true, estado: 200, datos: {} });
});

test("RF-PLAT-012.CA2 · cambiar de empresa activa la organización, avisa a la API y vuelve a /inicio", async () => {
  await expect(cambiarEmpresa(datos(EMPRESA))).rejects.toThrow("REDIRECT:/inicio");
  expect(auth.activar).toHaveBeenCalledWith({ headers: expect.any(Headers), body: { organizationId: EMPRESA } });
  expect(api.llamar).toHaveBeenCalledWith({ metodo: "POST", ruta: "/api/v1/sesion/empresa_activa" });
  expect(auth.activar.mock.invocationCallOrder[0]).toBeLessThan(api.llamar.mock.invocationCallOrder[0] ?? 0);
});

test("RF-PLAT-012.CA2 · un empresa_id que no es un uuid no toca ni Better Auth ni la API", async () => {
  for (const malo of [undefined, "", "no-es-uuid", "6f1c2a52", `${EMPRESA}x`]) {
    await expect(cambiarEmpresa(datos(malo))).rejects.toThrow("REDIRECT:/inicio");
  }
  expect(auth.activar).not.toHaveBeenCalled();
  expect(api.llamar).not.toHaveBeenCalled();
});

test("RF-PLAT-012.CA2 · si la API rechaza el cambio, no lleva a /inicio: falla con el código de referencia", async () => {
  api.llamar.mockResolvedValue({
    ok: false,
    estado: 403,
    error: { codigo: "MEMBRESIA_DESACTIVADA", mensaje: "x", detalle: {}, campos: [], traza_id: "3f2a" },
  });
  await expect(cambiarEmpresa(datos(EMPRESA))).rejects.toThrow("No se pudo cambiar de empresa (MEMBRESIA_DESACTIVADA, 3f2a)");
});
```

```ts
// servidor.test.ts
import { beforeEach, expect, test, vi } from "vitest";

const api = vi.hoisted(() => ({ llamar: vi.fn() }));
vi.mock("./api", () => ({ llamarApi: api.llamar }));

import { contarNoLeidos } from "./avisos_servidor";
import { sesionActual } from "./sesion_servidor";
import { sesionDe } from "../componentes/ejemplos/sesiones";
import { GET } from "../app/api/avisos/no-leidos/route";

const ERROR_API = { codigo: "ERROR_INTERNO", mensaje: "x", detalle: {}, campos: [], traza_id: "3f2a" };

beforeEach(() => {
  api.llamar.mockReset();
});

test("D40 · la sesión sale de GET /api/v1/sesion", async () => {
  const sesion = sesionDe("administrador");
  api.llamar.mockResolvedValue({ ok: true, estado: 200, datos: sesion });
  expect(await sesionActual()).toEqual(sesion);
  expect(api.llamar).toHaveBeenCalledWith({ metodo: "GET", ruta: "/api/v1/sesion" });
});

test("D40 · un 401 de la API quiere decir que no hay sesión", async () => {
  api.llamar.mockResolvedValue({ ok: false, estado: 401, error: { ...ERROR_API, codigo: "NO_AUTENTICADO" } });
  expect(await sesionActual()).toBeNull();
});

test("D40 · cualquier otro error al leer la sesión lanza con el código de referencia", async () => {
  api.llamar.mockResolvedValue({ ok: false, estado: 500, error: ERROR_API });
  await expect(sesionActual()).rejects.toThrow("No se pudo leer la sesión (ERROR_INTERNO, 3f2a)");
});

test("RF-PLAT-110.CA1 · los avisos sin leer se cuentan en la primera página y hayMas dice si hay otra", async () => {
  api.llamar.mockResolvedValue({ ok: true, estado: 200, datos: { datos: [{}, {}, {}], pagina: { limite: 50, siguiente_cursor: null, total: null } } });
  expect(await contarNoLeidos()).toEqual({ cantidad: 3, hayMas: false });
  expect(api.llamar).toHaveBeenCalledWith({ metodo: "GET", ruta: "/api/v1/notificaciones?no_leidas=true" });
  api.llamar.mockResolvedValue({ ok: true, estado: 200, datos: { datos: [{}], pagina: { limite: 1, siguiente_cursor: "abc", total: null } } });
  expect(await contarNoLeidos()).toEqual({ cantidad: 1, hayMas: true });
});

test("RF-PLAT-110.CA1 · si la API falla o lanza, no se sabe el número y el marco se muestra igual", async () => {
  api.llamar.mockResolvedValue({ ok: false, estado: 404, error: ERROR_API });
  expect(await contarNoLeidos()).toBeNull();
  api.llamar.mockRejectedValue(new Error("sin red"));
  expect(await contarNoLeidos()).toBeNull();
});

test("RF-PLAT-110.CA1 · la ruta de la web que lee la campana devuelve el número sin guardarlo en caché", async () => {
  api.llamar.mockResolvedValue({ ok: true, estado: 200, datos: { datos: [{}, {}], pagina: { limite: 50, siguiente_cursor: null, total: null } } });
  const respuesta = await GET();
  expect(respuesta.status).toBe(200);
  expect(respuesta.headers.get("Cache-Control")).toBe("no-store");
  expect(await respuesta.json()).toEqual({ cantidad: 2, hay_mas: false });
});

test("RF-PLAT-110.CA1 · la ruta de la web responde 503 si no se pudo leer el número", async () => {
  api.llamar.mockResolvedValue({ ok: false, estado: 401, error: ERROR_API });
  const respuesta = await GET();
  expect(respuesta.status).toBe(503);
  expect(respuesta.headers.get("Cache-Control")).toBe("no-store");
});
```

Componentes base, `apps/web/src/componentes/componentes.dom.test.tsx`:

```tsx
// @vitest-environment jsdom
import { act, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeAll, beforeEach, expect, test, vi } from "vitest";

import type { ErrorApi } from "../lib/errores_api";
import { estadoDeError, type EstadoFormulario } from "../lib/formulario";
import { Aviso } from "./Aviso";
import { Boton } from "./Boton";
import { Campo } from "./Campo";
import { Dialogo } from "./Dialogo";
import { Formulario } from "./Formulario";
import { Tabla } from "./Tabla";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;
let raiz: Root;

beforeAll(() => {
  // jsdom no trae `showModal` ni `close` en <dialog>.
  HTMLDialogElement.prototype.showModal = vi.fn(function (this: HTMLDialogElement) {
    this.open = true;
  });
  HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) {
    this.open = false;
    this.dispatchEvent(new Event("close"));
  });
});

beforeEach(() => {
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

async function mostrar(nodo: ReactNode): Promise<void> {
  await act(async () => {
    raiz.render(nodo);
  });
}

const ERROR_VALIDACION: ErrorApi = {
  codigo: "VALIDACION",
  mensaje: "Revisa los datos marcados.",
  detalle: {},
  campos: [
    { campo: "nombre", codigo: "FUERA_DE_RANGO", mensaje: "Escribe entre 2 y 80 caracteres." },
    { campo: "nombre", codigo: "REQUERIDO", mensaje: "Este campo es obligatorio." },
  ],
  traza_id: "3f2a",
};

test("D37 · Boton: tipo button por defecto, variante y estado cargando", async () => {
  await mostrar(
    <>
      <Boton>Guardar</Boton>
      <Boton variante="secundario" pequeno>
        Volver
      </Boton>
      <Boton cargando>Enviando</Boton>
    </>,
  );
  const [normal, secundario, ocupado] = Array.from(contenedor.querySelectorAll("button"));
  expect(normal?.getAttribute("type")).toBe("button");
  expect(normal?.className).toBe("boton boton--primario");
  expect(secundario?.className).toBe("boton boton--secundario boton--pequeno");
  expect(ocupado?.disabled).toBe(true);
  expect(ocupado?.getAttribute("aria-busy")).toBe("true");
  expect(normal?.hasAttribute("aria-busy")).toBe(false);
});

test("D37 · Aviso: el error se anuncia como alerta y el resto como estado, con la variante dicha en palabras", async () => {
  await mostrar(
    <>
      <Aviso variante="error">Algo falló</Aviso>
      <Aviso>Una nota</Aviso>
    </>,
  );
  const [error, nota] = Array.from(contenedor.querySelectorAll(".aviso"));
  expect(error?.getAttribute("role")).toBe("alert");
  expect(error?.textContent).toBe("Error: Algo falló");
  expect(nota?.getAttribute("role")).toBe("status");
  expect(nota?.textContent).toBe("Información: Una nota");
});

test("D37 · Campo: etiqueta asociada, ayuda enlazada y sin aria-invalid cuando no hay error", async () => {
  await mostrar(<Campo nombre="nombre" etiqueta="Nombre" ayuda="Como en tu carnet." requerido />);
  const entrada = contenedor.querySelector("input") as HTMLInputElement;
  expect(contenedor.querySelector("label")?.getAttribute("for")).toBe(entrada.id);
  expect(contenedor.querySelector("label")?.textContent).toBe("Nombre (obligatorio)");
  expect(entrada.getAttribute("aria-describedby")).toBe("campo-nombre-ayuda");
  expect(entrada.getAttribute("aria-required")).toBe("true");
  expect(entrada.hasAttribute("aria-invalid")).toBe(false);
  expect(entrada.hasAttribute("required")).toBe(false);
});

test("D37 · Formulario: el error de la API aparece en el resumen y junto a su campo, sin mostrar el código", async () => {
  const accion = vi.fn(async (_anterior: EstadoFormulario, datos: FormData) => estadoDeError(ERROR_VALIDACION, datos));
  await mostrar(
    <Formulario accion={accion} textoEnviar="Guardar">
      <Campo nombre="nombre" etiqueta="Nombre" />
      <Campo nombre="contrasena" etiqueta="Contraseña" tipo="password" />
    </Formulario>,
  );
  const formulario = contenedor.querySelector("form") as HTMLFormElement;
  expect(formulario.noValidate).toBe(true);
  (contenedor.querySelector("#campo-nombre") as HTMLInputElement).value = "A";
  (contenedor.querySelector("#campo-contrasena") as HTMLInputElement).value = "secreta-123";
  await act(async () => {
    formulario.requestSubmit();
  });
  expect(accion).toHaveBeenCalledTimes(1);
  expect(contenedor.querySelector(".formulario__resumen")?.textContent).toBe("Error: Revisa los datos marcados.");
  const nombre = contenedor.querySelector("#campo-nombre") as HTMLInputElement;
  expect(nombre.getAttribute("aria-invalid")).toBe("true");
  expect(nombre.getAttribute("aria-describedby")).toBe("campo-nombre-error");
  expect(contenedor.querySelector("#campo-nombre-error")?.textContent).toBe("Escribe entre 2 y 80 caracteres.");
  expect(nombre.value).toBe("A");
  expect((contenedor.querySelector("#campo-contrasena") as HTMLInputElement).value).toBe("");
  expect(contenedor.textContent).not.toContain("VALIDACION");
  expect(document.activeElement).toBe(contenedor.querySelector(".formulario__resumen"));
});

test("D37 · Dialogo: se abre y se cierra, y avisa a quien lo usa cuando se cierra por dentro", async () => {
  const alCerrar = vi.fn();
  await mostrar(
    <Dialogo abierto titulo="Confirma con tu contraseña" onCerrar={alCerrar}>
      <p>Para dar el rol Administrador.</p>
    </Dialogo>,
  );
  const dialogo = contenedor.querySelector("dialog") as HTMLDialogElement;
  expect(HTMLDialogElement.prototype.showModal).toHaveBeenCalledTimes(1);
  expect(dialogo.getAttribute("aria-labelledby")).toBe(dialogo.querySelector("h2")?.id);
  expect(dialogo.querySelector("h2")?.textContent).toBe("Confirma con tu contraseña");
  await act(async () => {
    (dialogo.querySelector(".dialogo__acciones button") as HTMLButtonElement).click();
  });
  expect(alCerrar).toHaveBeenCalledTimes(1);
  await mostrar(
    <Dialogo abierto={false} titulo="Confirma con tu contraseña" onCerrar={alCerrar}>
      <p>Para dar el rol Administrador.</p>
    </Dialogo>,
  );
  expect(dialogo.open).toBe(false);
});

test("D37 · Tabla: título, columnas con alcance, números a la derecha y fila vacía con su texto", async () => {
  type Fila = { id: string; nombre: string; usuarios: number };
  const columnas = [
    { clave: "nombre", titulo: "Sucursal", celda: (f: Fila) => f.nombre },
    { clave: "usuarios", titulo: "Usuarios", celda: (f: Fila) => f.usuarios, numerica: true },
  ];
  await mostrar(<Tabla titulo="Sucursales" columnas={columnas} filas={[{ id: "a", nombre: "Principal", usuarios: 2 }]} clave={(f) => f.id} vacio="Aún no hay sucursales." />);
  expect(contenedor.querySelector("caption")?.textContent).toBe("Sucursales");
  expect(Array.from(contenedor.querySelectorAll("th")).map((th) => [th.textContent, th.getAttribute("scope"), th.className])).toEqual([
    ["Sucursal", "col", ""],
    ["Usuarios", "col", "num"],
  ]);
  expect(contenedor.querySelector("tbody td.num")?.textContent).toBe("2");
  expect(contenedor.querySelector(".tabla-cont")?.getAttribute("role")).toBe("region");
  await mostrar(<Tabla titulo="Sucursales" columnas={columnas} filas={[]} clave={(f: Fila) => f.id} vacio="Aún no hay sucursales." />);
  const vacia = contenedor.querySelector("tbody td") as HTMLTableCellElement;
  expect(vacia.textContent).toBe("Aún no hay sucursales.");
  expect(vacia.colSpan).toBe(2);
});
```

Campana, `apps/web/src/componentes/armazon/campana.dom.test.tsx`:

```tsx
// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Campana } from "./Campana";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let contenedor: HTMLElement;
let raiz: Root;

beforeEach(() => {
  vi.useFakeTimers();
  contenedor = document.body.appendChild(document.createElement("div"));
  raiz = createRoot(contenedor);
});

afterEach(() => {
  act(() => raiz.unmount());
  document.body.innerHTML = "";
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const enlace = () => contenedor.querySelector("a") as HTMLAnchorElement;

test("RF-PLAT-110.CA1 · la campana vuelve a pedir el número cada avisos_refresco_segundos, sin recargar la página", async () => {
  const pedir = vi.fn(async () => Response.json({ cantidad: 5, hay_mas: false }));
  vi.stubGlobal("fetch", pedir);
  await act(async () => {
    raiz.render(<Campana inicial={{ cantidad: 3, hayMas: false }} refrescoSegundos={60} />);
  });
  expect(enlace().getAttribute("aria-label")).toBe("Avisos: 3 sin leer");
  expect(contenedor.querySelector(".campana__numero")?.textContent).toBe("3");

  await act(async () => {
    await vi.advanceTimersByTimeAsync(59_999);
  });
  expect(pedir).not.toHaveBeenCalled();

  await act(async () => {
    await vi.advanceTimersByTimeAsync(1);
  });
  expect(pedir).toHaveBeenCalledTimes(1);
  expect(contenedor.querySelector(".campana__numero")?.textContent).toBe("5");
  expect(enlace().getAttribute("aria-label")).toBe("Avisos: 5 sin leer");
  expect(enlace().getAttribute("href")).toBe("/avisos");
});

test("RF-PLAT-110.CA1 · si el pedido falla, la campana conserva el último número", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ error: "no" }, { status: 503 })));
  await act(async () => {
    raiz.render(<Campana inicial={{ cantidad: 3, hayMas: false }} refrescoSegundos={60} />);
  });
  await act(async () => {
    await vi.advanceTimersByTimeAsync(120_000);
  });
  expect(contenedor.querySelector(".campana__numero")?.textContent).toBe("3");
});

test("RF-PLAT-110.CA1 · con la pestaña oculta no pide nada y al desmontar deja de pedir", async () => {
  const pedir = vi.fn(async () => Response.json({ cantidad: 9, hay_mas: false }));
  vi.stubGlobal("fetch", pedir);
  const visibilidad = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
  await act(async () => {
    raiz.render(<Campana inicial={null} refrescoSegundos={60} />);
  });
  expect(contenedor.querySelector(".campana__numero")).toBeNull();
  await act(async () => {
    await vi.advanceTimersByTimeAsync(60_000);
  });
  expect(pedir).not.toHaveBeenCalled();
  visibilidad.mockReturnValue("visible");
  act(() => raiz.unmount());
  await vi.advanceTimersByTimeAsync(120_000);
  expect(pedir).not.toHaveBeenCalled();
  raiz = createRoot(contenedor);
});
```

Armazón, menú por rol, permisos y diseño de `(app)`, `apps/web/src/componentes/armazon/armazon.test.tsx`:

```tsx
import type { ReactElement, ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, test, vi } from "vitest";

import { sesionConDosEmpresas, sesionDe } from "../ejemplos/sesiones";
import type { RespuestaSesion } from "../../lib/sesion";
import { seccionesVisibles } from "../../lib/menu";

const sesion = vi.hoisted(() => ({ actual: null as RespuestaSesion | null }));
const avisos = vi.hoisted(() => ({ contar: vi.fn() }));
const navegacion = vi.hoisted(() => ({
  ruta: "/inicio",
  redirect: vi.fn((destino: string) => {
    throw new Error(`REDIRECT:${destino}`);
  }),
}));

vi.mock("../../lib/sesion_servidor", () => ({ sesionActual: async () => sesion.actual }));
vi.mock("../../lib/avisos_servidor", () => ({ contarNoLeidos: avisos.contar }));
vi.mock("../../lib/empresa_activa", () => ({ cambiarEmpresa: async () => undefined }));
vi.mock("next/navigation", () => ({ usePathname: () => navegacion.ruta, redirect: navegacion.redirect }));

import LayoutApp from "../../app/(app)/layout";
import Inicio from "../../app/(app)/inicio/page";
import Plataforma from "../../app/(app)/plataforma/page";
import { BarraSuperior } from "./BarraSuperior";
import { MarcoApp } from "./MarcoApp";
import { Pie } from "./Pie";
import { Protegida } from "./Protegida";

beforeEach(() => {
  navegacion.ruta = "/inicio";
  navegacion.redirect.mockClear();
  avisos.contar.mockReset();
  avisos.contar.mockResolvedValue({ cantidad: 2, hayMas: false });
});

/** Dibuja un componente de servidor asíncrono: lo resuelve y después lo pasa a `renderToStaticMarkup`. */
async function dibujar(elemento: ReactElement): Promise<string> {
  const componente = elemento.type as (propiedades: unknown) => ReactNode | Promise<ReactNode>;
  return renderToStaticMarkup((await componente(elemento.props)) as ReactElement);
}

test("RF-PLAT-012.CA3 · la barra muestra siempre el nombre de la empresa activa, con cualquier rol", () => {
  for (const rol of ["administrador", "comprador", "encargado_sucursal"] as const) {
    const html = renderToStaticMarkup(<BarraSuperior sesion={sesionDe(rol)} avisos={null} refrescoSegundos={60} />);
    expect(html).toContain('<span class="barra__empresa">Ferretería Prueba Uno SpA</span>');
  }
});

test("RF-PLAT-012.CA3 · la barra dice quién eres, con qué rol y en qué plan", () => {
  const html = renderToStaticMarkup(<BarraSuperior sesion={sesionDe("comprador")} avisos={null} refrescoSegundos={60} />);
  expect(html).toContain("Ana Prueba Soto · Comprador · Plan Gratis");
});

test("RF-PLAT-012.CA1 · con más de una empresa la barra ofrece un selector con el nombre y el rol de cada una", () => {
  const html = renderToStaticMarkup(<BarraSuperior sesion={sesionConDosEmpresas()} avisos={null} refrescoSegundos={60} />);
  expect(html).toContain("<select");
  expect(html).toContain("Ferretería Prueba Uno SpA · Administrador");
  expect(html).toContain("Ferretería Prueba Dos Ltda. · Comprador");
  expect(html).toContain('<option value="6f1c2a52-0d6e-4c1b-9a53-7a1d3a9a0001" selected="">');
});

test("RF-PLAT-012.CA1 · con una sola empresa no hay selector", () => {
  const html = renderToStaticMarkup(<BarraSuperior sesion={sesionDe("administrador")} avisos={null} refrescoSegundos={60} />);
  expect(html).not.toContain("<select");
});

test("RF-ADM-001.CA3 · el super-admin, que no tiene empresa, ve la marca y su rol en la barra", () => {
  const html = renderToStaticMarkup(<BarraSuperior sesion={sesionDe("super_admin")} avisos={null} refrescoSegundos={60} />);
  expect(html).toContain('<span class="barra__empresa">Abasto</span>');
  expect(html).toContain("Administración de la plataforma");
});

function marco(rol: Parameters<typeof sesionDe>[0]): string {
  const s = sesionDe(rol);
  return renderToStaticMarkup(
    <MarcoApp sesion={s} secciones={seccionesVisibles(s, { incluirNoDisponibles: true })} avisos={{ cantidad: 3, hayMas: false }} refrescoSegundos={60}>
      <p>Contenido</p>
    </MarcoApp>,
  );
}

const enlacesDelMenu = (html: string) =>
  Array.from(html.matchAll(/<a href="(\/[^"]*)"[^>]*>([^<]+)<\/a>/g))
    .map((m) => m[2])
    .filter((texto) => !["abasto", "Saltar al contenido"].includes(texto ?? ""));

test("RF-PLAT-041.CA1 · el menú del Comprador no trae Usuarios, Plan y uso, Seguridad ni Auditoría", () => {
  const menu = enlacesDelMenu(marco("comprador"));
  expect(menu).toEqual(["Abastin", "Empresa", "Sucursales", "Avisos", "Perfil"]);
});

test("RF-PLAT-041.CA1 · el menú del Administrador trae todas las secciones con una acción suya, agrupadas", () => {
  const html = marco("administrador");
  expect(enlacesDelMenu(html)).toEqual(["Abastin", "Empresa", "Sucursales", "Usuarios", "Plan y uso", "Seguridad", "Auditoría", "Avisos", "Perfil"]);
  expect(html).toContain('<h2 class="menu-grupo__titulo">Configuración</h2>');
  expect(html).toContain('<h2 class="menu-grupo__titulo">Mi cuenta</h2>');
});

test("RF-PLAT-041.CA1 · el menú del Encargado trae solo Abastin, Avisos y Perfil", () => {
  expect(enlacesDelMenu(marco("encargado_sucursal"))).toEqual(["Abastin", "Avisos", "Perfil"]);
});

test("RF-PLAT-041.CA1 · el menú marca la sección en la que estás", () => {
  navegacion.ruta = "/configuracion/usuarios";
  const html = marco("administrador");
  expect(html).toContain('<a aria-current="page" href="/configuracion/usuarios">Usuarios</a>');
  expect(html.match(/aria-current="page"/g)).toHaveLength(1);
});

test("D36 · el marco tiene salto al contenido, menú con nombre, botón de menú para pantallas chicas y un solo main", () => {
  const html = marco("administrador");
  expect(html).toContain('<a class="saltar" href="#contenido">Saltar al contenido</a>');
  expect(html).toContain('<nav id="menu-principal" class="lateral" aria-label="Menú principal">');
  expect(html).toContain('aria-controls="menu-principal" aria-expanded="false"');
  expect(html.match(/<main /g)).toHaveLength(1);
  expect(html).toContain('<main id="contenido" tabindex="-1" class="contenido"><p>Contenido</p></main>');
});

test("RF-SEG-026.CA1 · el pie enlaza las tres páginas legales y muestra la versión", () => {
  const html = renderToStaticMarkup(<Pie version="1a2b3c4d5e6f" />);
  expect(html).toContain('<a href="/terminos">Términos de servicio</a>');
  expect(html).toContain('<a href="/privacidad">Política de privacidad</a>');
  expect(html).toContain('<a href="/subencargados">Subencargados</a>');
  expect(html).toContain('<p class="pie__version">Versión 1a2b3c4</p>');
});

test("RF-PLAT-007.CA1 · el pie lleva los enlaces a los términos y a la política de privacidad", () => {
  const html = renderToStaticMarkup(<Pie version="abc" />);
  expect(html).toContain('<nav aria-label="Información legal">');
  expect(html).toContain('href="/terminos"');
  expect(html).toContain('href="/privacidad"');
});

test("RF-PLAT-040.CA2 · una sección que el rol no ve muestra el mensaje en palabras, sin ruta ni código", async () => {
  sesion.actual = sesionDe("comprador");
  const html = await dibujar(<Protegida accion="usuarios.ver">Usuarios secretos</Protegida>);
  expect(html).toContain("No tienes permiso para ver los usuarios y las invitaciones. Pídeselo a un Administrador de tu empresa.");
  expect(html).not.toContain("Usuarios secretos");
  for (const prohibido of ["403", "SIN_PERMISO", "/configuracion", "usuarios.ver"]) expect(html).not.toContain(prohibido);
});

test("RF-PLAT-041.CA3 · quien abre una sección de su rol ve el contenido", async () => {
  sesion.actual = sesionDe("administrador");
  expect(await dibujar(<Protegida accion="usuarios.ver">Usuarios visibles</Protegida>)).toBe("Usuarios visibles");
});

test("RF-PLAT-041.CA3 · el Encargado que abre Auditoría o Usuarios ve el mensaje de permiso", async () => {
  sesion.actual = sesionDe("encargado_sucursal");
  for (const accion of ["auditoria.ver", "usuarios.ver", "plan.ver"] as const) {
    expect(await dibujar(<Protegida accion={accion}>x</Protegida>)).toContain("No tienes permiso para ver");
  }
});

test("RF-ADM-001.CA3 · quien no es super-admin y abre /plataforma ve No tienes permiso para ver esta página.", async () => {
  sesion.actual = sesionDe("administrador");
  const html = await dibujar(await Plataforma());
  expect(html).toContain("No tienes permiso para ver esta página.");
  expect(html).not.toContain("Pídeselo a un Administrador");
  expect(html).not.toContain("Panel de plataforma");
});

test("RF-ADM-001.CA3 · el super-admin ve el panel de plataforma", async () => {
  sesion.actual = sesionDe("super_admin");
  expect(await dibujar(await Plataforma())).toContain("Panel de plataforma");
});

test("D27 · cada rol llega a /inicio con su texto y lo que viene después", async () => {
  sesion.actual = sesionDe("administrador");
  let html = await dibujar(await Inicio());
  expect(html).toContain("Hola, Ana");
  expect(html).toContain("Eres Administrador de Ferretería Prueba Uno SpA.");
  expect(html).toContain("Desde aquí vas a configurar tu empresa, invitar a tu equipo y revisar lo que se hizo.");
  expect(html).toContain("Más adelante llegarán la configuración inicial, las cargas de ventas y stock y las sugerencias de compra.");

  sesion.actual = sesionDe("comprador");
  html = await dibujar(await Inicio());
  expect(html).toContain("Eres Comprador de Ferretería Prueba Uno SpA.");
  expect(html).toContain("Desde aquí vas a revisar las sugerencias de compra y armar las órdenes de compra.");

  sesion.actual = sesionDe("encargado_sucursal");
  html = await dibujar(await Inicio());
  expect(html).toContain("Eres Encargado de sucursal de Ferretería Prueba Uno SpA.");
  expect(html).toContain("Desde aquí vas a subir las cargas de ventas y stock de tus sucursales.");
});

test("D27 · el super-admin que abre /inicio va a /plataforma", async () => {
  sesion.actual = sesionDe("super_admin");
  await expect(Inicio()).rejects.toThrow("REDIRECT:/plataforma");
});

test("D36 · el diseño de (app) manda a /entrar a quien no tiene sesión", async () => {
  sesion.actual = null;
  await expect(LayoutApp({ children: null })).rejects.toThrow("REDIRECT:/entrar");
});

test("D36 · el diseño de (app) manda a los términos pendientes y a crear la empresa a quien aún no tiene una", async () => {
  sesion.actual = sesionDe("administrador", { terminos_pendientes: true });
  await expect(LayoutApp({ children: null })).rejects.toThrow("REDIRECT:/terminos-pendientes");
  sesion.actual = sesionDe("sin_empresa");
  await expect(LayoutApp({ children: null })).rejects.toThrow("REDIRECT:/crear-empresa");
});

test("D36 · el diseño de (app) deja pasar al super-admin sin empresa", async () => {
  sesion.actual = sesionDe("super_admin");
  const html = renderToStaticMarkup((await LayoutApp({ children: <p>Panel</p> })) as ReactElement);
  expect(html).toContain("<p>Panel</p>");
  expect(navegacion.redirect).not.toHaveBeenCalled();
});

test("D36 · el diseño de (app) pone el marco, el menú del rol y el número de avisos de la campana", async () => {
  sesion.actual = sesionDe("administrador");
  const html = renderToStaticMarkup((await LayoutApp({ children: <p>Contenido</p> })) as ReactElement);
  expect(html).toContain("<p>Contenido</p>");
  expect(html).toContain('aria-label="Avisos: 2 sin leer"');
  expect(html).toContain("Ferretería Prueba Uno SpA");
  expect(avisos.contar).toHaveBeenCalledTimes(1);
});

test("D36 · si no se puede saber el número de avisos, el marco se muestra igual y sin número", async () => {
  sesion.actual = sesionDe("administrador");
  avisos.contar.mockResolvedValue(null);
  const html = renderToStaticMarkup((await LayoutApp({ children: <p>Contenido</p> })) as ReactElement);
  expect(html).toContain('aria-label="Avisos: ninguno sin leer"');
  expect(html).not.toContain("campana__numero");
});

test("D36 · una empresa suspendida o por eliminar no muestra su contenido", async () => {
  const base = sesionDe("administrador");
  sesion.actual = { ...base, empresa_activa: { ...base.empresa_activa!, estado: "suspendida" } };
  const html = renderToStaticMarkup((await LayoutApp({ children: <p>Datos de la empresa</p> })) as ReactElement);
  expect(html).toContain("La cuenta de Ferretería Prueba Uno SpA en Abasto está suspendida.");
  expect(html).not.toContain("Datos de la empresa");
});

test("RF-PLAT-012.CA1 · quien tiene empresas pero ninguna activa elige con cuál trabajar", async () => {
  const base = sesionConDosEmpresas();
  sesion.actual = { ...base, empresa_activa: null, empresa_sugerida_id: base.empresas[0]!.empresa_id };
  const html = renderToStaticMarkup((await LayoutApp({ children: <p>Contenido</p> })) as ReactElement);
  expect(html).toContain("Elige con qué empresa quieres trabajar");
  expect(html).toContain("Ferretería Prueba Dos Ltda. · Comprador");
  expect(html).not.toContain("<p>Contenido</p>");
});
```

Páginas legales, `apps/web/src/legal/legales.test.tsx`:

```tsx
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { PaginaLegal } from "../componentes/legal/PaginaLegal";
import { CLAVES_WEB, clavesDeRetencion } from "../lib/claves_web";
import { AVISO_TEXTO_DE_PRUEBA, CORREO_PRIVACIDAD, fechaLarga, VERSION_LEGAL } from "./modelo";
import { DATO_DE_RETENCION, PRIVACIDAD, textoDePlazo } from "./privacidad";
import { PAIS_DE_LOS_SUBENCARGADOS, SUBENCARGADOS, SUBENCARGADOS_DOCUMENTO } from "./subencargados";
import { TERMINOS } from "./terminos";

const html = (documento: Parameters<typeof PaginaLegal>[0]["documento"]) => renderToStaticMarkup(<PaginaLegal documento={documento} />);
const pagina = (nombre: string) => resolve(__dirname, "../app/(publico)", nombre, "page.tsx");

test("RF-SEG-026.CA1 · /terminos, /privacidad y /subencargados son páginas públicas, fuera de (app) y sin leer la sesión", () => {
  for (const nombre of ["terminos", "privacidad", "subencargados"]) {
    expect(existsSync(pagina(nombre))).toBe(true);
    expect(existsSync(resolve(__dirname, "../app/(app)", nombre))).toBe(false);
    expect(readFileSync(pagina(nombre), "utf-8")).not.toMatch(/sesion|llamarApi|redirect/);
  }
});

test("RF-SEG-026.CA1 · cada página lleva su título, la versión y la fecha de vigencia", () => {
  expect(VERSION_LEGAL).toBe("1");
  for (const [documento, titulo] of [
    [TERMINOS, "Términos de servicio"],
    [PRIVACIDAD, "Política de privacidad"],
    [SUBENCARGADOS_DOCUMENTO, "Subencargados"],
  ] as const) {
    const salida = html(documento);
    expect(salida).toContain(`<h1>${titulo}</h1>`);
    expect(salida).toContain("Versión 1 · Vigente desde el 2 de noviembre de 2026");
    expect(salida).toContain(AVISO_TEXTO_DE_PRUEBA);
  }
});

test("RF-SEG-026.CA1 · la fecha de vigencia se escribe en palabras", () => {
  expect(fechaLarga("2026-11-02")).toBe("2 de noviembre de 2026");
  expect(fechaLarga("2027-01-15")).toBe("15 de enero de 2027");
  expect(fechaLarga("2026-12-31")).toBe("31 de diciembre de 2026");
});

test("RF-SEG-026.CA2 · la política trae las once secciones del contenido mínimo, en orden", () => {
  expect(PRIVACIDAD.secciones.map((s) => s.titulo)).toEqual([
    "Quién es el responsable",
    "Para qué usamos tus datos",
    "Qué datos guardamos",
    "Cuánto tiempo los guardamos",
    "Con quién compartimos los datos",
    "Transferencia a Estados Unidos",
    "Tus derechos",
    "Cómo protegemos tus datos",
    "Si hay una vulneración de seguridad",
    "Qué queda fuera de Abasto después de un borrado",
    "Cómo te avisamos de los cambios",
  ]);
});

test("RF-SEG-026.CA2 · la política dice quién es el responsable y su correo de contacto de privacidad", () => {
  expect(CORREO_PRIVACIDAD).toBe("privacidad@abasto.test");
  expect(html(PRIVACIDAD)).toContain("Correo de contacto de privacidad: privacidad@abasto.test");
});

test("RF-SEG-026.CA2 · la política lista las categorías de datos de 06 RF-SEG-025 que B1 guarda", () => {
  const salida = html(PRIVACIDAD);
  for (const dato of [
    "Correo y nombre",
    "Contraseña (solo su huella cifrada) y vínculo con Google",
    "Dirección IP y navegador de cada sesión",
    "Dirección IP en acciones de seguridad",
    "Correo de la persona invitada",
    "Nombre, correo y teléfono de contacto",
  ]) {
    expect(salida).toContain(dato);
  }
});

test("RF-SEG-026.CA2 · los plazos de la política son los de la tabla única, con los valores de la semilla", () => {
  const salida = html(PRIVACIDAD);
  expect(clavesDeRetencion()).toHaveLength(19);
  expect(Object.keys(DATO_DE_RETENCION).sort()).toEqual([...clavesDeRetencion()].sort());
  for (const clave of clavesDeRetencion()) {
    expect(salida).toContain(DATO_DE_RETENCION[clave]);
    expect(salida).toContain(textoDePlazo(clave));
  }
  expect(textoDePlazo("retencion_archivo_original_dias_corridos")).toBe("90 días corridos");
  expect(textoDePlazo("retencion_hechos_meses")).toBe("36 meses");
  expect(textoDePlazo("retencion_auditoria_meses")).toBe("24 meses");
  expect(textoDePlazo("retencion_incidente_anios")).toBe("5 años");
  expect(textoDePlazo("retencion_respaldo_dias_corridos")).toBe("30 días corridos");
});

test("RF-SEG-026.CA2 · la política dice qué queda en los proveedores después de un borrado", () => {
  const salida = html(PRIVACIDAD);
  expect(salida).toContain("los registros del correo transaccional");
  expect(salida).toContain("los eventos del monitoreo con identificadores");
  expect(salida).toContain("lo que conserve el proveedor del modelo de lenguaje");
  expect(salida).toContain("vencen a más tardar a los 30 días corridos");
});

test("RF-SEG-026.CA2 · la política dice que los datos están en Estados Unidos y remite a cada subencargado con su país", () => {
  const salida = html(PRIVACIDAD);
  expect(salida).toContain("Guardamos y procesamos los datos en Estados Unidos (costa este)");
  expect(salida).toContain("Usamos los proveedores de la lista de subencargados, cada uno con su país");
});

test("RF-SEG-026.CA2 · la política dice cómo ejercer los derechos, las medidas de seguridad, el aviso de vulneraciones y los cambios", () => {
  const salida = html(PRIVACIDAD);
  expect(salida).toContain("respondemos en un máximo de 30 días corridos");
  expect(salida).toContain("Las contraseñas se guardan solo como una huella cifrada.");
  expect(salida).toContain("en un máximo de 24 horas: qué pasó, cuándo, qué datos, qué hicimos y a quién contactar");
  expect(salida).toContain("al menos 30 días corridos de anticipación");
  expect(CLAVES_WEB.derechos_respuesta_dias_corridos).toBe(30);
  expect(CLAVES_WEB.incidente_aviso_empresas_horas).toBe(24);
});

test("RF-SEG-026.CA2 · /subencargados lista a los siete proveedores con lo que procesan y su país", () => {
  expect(SUBENCARGADOS.map(([proveedor]) => proveedor)).toEqual(["Supabase", "Vercel", "Render", "Anthropic", "Resend", "Sentry", "AWS (respaldo)"]);
  const salida = html(SUBENCARGADOS_DOCUMENTO);
  expect(salida.match(new RegExp(PAIS_DE_LOS_SUBENCARGADOS, "g"))).toHaveLength(7);
  expect(salida).toContain("Códigos de error e identificadores, sin datos personales ni de negocio");
});

test("RF-SEG-026.CA2 · los términos dicen que Abasto no vende los datos y el plazo de gracia del borrado", () => {
  const salida = html(TERMINOS);
  expect(salida).toContain("no los vende y no los usa para entrenar modelos");
  expect(salida).toContain("se borra definitivamente a los 14 días corridos del pedido");
});
```

Estilos y raíz, `apps/web/src/app/estilos.test.ts`:

```ts
import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { expect, test } from "vitest";

const CSS = readFileSync(resolve(__dirname, "globals.css"), "utf-8");

/** Cada declaración `propiedad: valor` de una regla, sin las de variables (`--x`). */
function declaraciones(): { propiedad: string; valor: string }[] {
  const salida: { propiedad: string; valor: string }[] = [];
  for (const m of CSS.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([a-z-]+)\s*:\s*([^;{}]+);/g)) {
    const propiedad = m[1] ?? "";
    if (!propiedad.startsWith("--")) salida.push({ propiedad, valor: (m[2] ?? "").trim() });
  }
  return salida;
}

function variable(nombre: string): string {
  const m = new RegExp(`${nombre}:\\s*(#[0-9a-f]{6})\\s*;`, "i").exec(CSS);
  if (!m) throw new Error(`Falta la variable ${nombre}`);
  return (m[1] ?? "").toLowerCase();
}

function luminancia(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contraste(a: string, b: string): number {
  const [claro, oscuro] = [luminancia(a), luminancia(b)].sort((x, y) => y - x) as [number, number];
  return (claro + 0.05) / (oscuro + 0.05);
}

test("D36 · la paleta es la de la maqueta", () => {
  expect(variable("--petroleo")).toBe("#0e5a74");
  expect(variable("--crema")).toBe("#f7f3ea");
  expect(variable("--ambar")).toBe("#f2b134");
  expect(variable("--texto")).toBe("#12262e");
});

test("D36 · el ámbar solo se usa como relleno, nunca como texto ni como borde", () => {
  const conAmbar = declaraciones().filter((d) => /var\(--ambar\)|#f2b134/i.test(d.valor));
  expect(conAmbar.length).toBeGreaterThanOrEqual(2);
  for (const d of conAmbar) expect(["background", "background-color"]).toContain(d.propiedad);
});

test("D36 · el semáforo verde, ámbar y rojo no se usa en ninguna regla: está reservado al stock", () => {
  expect(CSS).not.toMatch(/var\(--semaforo-/);
  expect(variable("--semaforo-verde")).toBe("#1f7a4d");
  expect(variable("--semaforo-rojo")).toBe("#b3261e");
});

test("D36 · el foco se ve con un contorno de 3 px y la web es solo clara", () => {
  expect(CSS).toMatch(/:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--petroleo\)/);
  expect(CSS).not.toMatch(/prefers-color-scheme/);
});

test("D36 · en pantallas de 860 px o menos el menú pasa a un panel que se abre con el botón", () => {
  expect(CSS).toMatch(/@media \(max-width: 860px\)[\s\S]*\.app\[data-menu="abierto"\] \.lateral/);
  expect(CSS).toMatch(/\.boton-menu\s*\{[^}]*display:\s*none/);
});

test("D36 · los pares de colores del texto cumplen el contraste AA (4,5 a 1)", () => {
  const c = (nombre: string) => variable(`--${nombre}`);
  const pares: [string, string][] = [
    ["texto", "crema"],
    ["texto", "blanco"],
    ["crema", "petroleo"],
    ["blanco", "petroleo"],
    ["blanco", "petroleo-oscuro"],
    ["petroleo", "blanco"],
    ["petroleo", "crema"],
    ["petroleo", "azul-suave"],
    ["texto", "ambar"],
    ["texto", "azul-suave"],
    ["texto-2", "blanco"],
    ["texto-2", "crema"],
    ["error", "error-fondo"],
    ["error", "blanco"],
  ];
  for (const [texto, fondo] of pares) expect(contraste(c(texto), c(fondo)), `${texto} sobre ${fondo}`).toBeGreaterThanOrEqual(4.5);
});

test("D36 · ningún componente usa atributos style: la política de seguridad solo admite estilos de archivo", () => {
  const raiz = resolve(__dirname, "..");
  const archivos = (readdirSync(raiz, { recursive: true }) as string[]).filter((a) => a.endsWith(".tsx") && !a.includes(".test."));
  expect(archivos.length).toBeGreaterThan(20);
  for (const archivo of archivos) expect(readFileSync(join(raiz, archivo), "utf-8"), archivo).not.toMatch(/\sstyle=\{/);
});
```

`apps/web/src/app/page.test.ts`:

```ts
import { expect, test, vi } from "vitest";

vi.mock("next/navigation", () => ({
  redirect: (destino: string) => {
    throw new Error(`REDIRECT:${destino}`);
  },
}));

import Raiz from "./page";

test("D36 · la raíz no tiene contenido: lleva a /inicio", () => {
  expect(() => Raiz()).toThrow("REDIRECT:/inicio");
});
```

`apps/web/src/app/ejemplos/armazon/[rol]/page.test.tsx`:

```tsx
import { afterEach, expect, test, vi } from "vitest";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NOT_FOUND");
  },
  usePathname: () => "/ejemplos/armazon/administrador",
}));
vi.mock("../../../../lib/empresa_activa", () => ({ cambiarEmpresa: async () => undefined }));

import EjemploDeArmazon from "./page";

afterEach(() => {
  vi.unstubAllEnvs();
});

const pedir = (rol: string) => EjemploDeArmazon({ params: Promise.resolve({ rol }) });

test("D39 · la página de ejemplos del marco solo existe en local y en CI", async () => {
  vi.stubEnv("ABASTO_VERSION", "abc");
  for (const ambiente of ["pruebas", "produccion"]) {
    vi.stubEnv("ABASTO_AMBIENTE", ambiente);
    await expect(pedir("administrador")).rejects.toThrow("NOT_FOUND");
  }
  for (const ambiente of ["local", "ci"]) {
    vi.stubEnv("ABASTO_AMBIENTE", ambiente);
    expect(await pedir("administrador")).toBeTruthy();
  }
});

test("D39 · un rol de ejemplo que no existe da 404", async () => {
  vi.stubEnv("ABASTO_AMBIENTE", "ci");
  vi.stubEnv("ABASTO_VERSION", "abc");
  await expect(pedir("duenio")).rejects.toThrow("NOT_FOUND");
});
```

En `apps/web/src/app/layout.test.ts` de B0 se cambia el pie viejo. En los dos casos que hoy comprueban `<footer>Versión 1a2b3c4</footer>` (el de `pruebas` y el de `produccion`), esa línea pasa a `expect(html).toContain('<p class="pie__version">Versión 1a2b3c4</p>');`, y se agregan al final del archivo estos dos casos:

```ts
test("RF-SEG-026.CA1 · el pie de todas las pantallas enlaza los términos, la política y los subencargados", async () => {
  vi.stubEnv("ABASTO_AMBIENTE", "pruebas");
  vi.stubEnv("ABASTO_VERSION", "1a2b3c4d5e6f");
  const html = await dibujar();
  expect(html).toContain('<footer class="pie"><nav aria-label="Información legal">');
  for (const ruta of ["/terminos", "/privacidad", "/subencargados"]) expect(html).toContain(`href="${ruta}"`);
});

test("D36 · el diseño raíz no pone main: cada grupo de rutas pone el suyo", async () => {
  vi.stubEnv("ABASTO_AMBIENTE", "pruebas");
  vi.stubEnv("ABASTO_VERSION", "abc");
  expect(await dibujar()).not.toContain("<main");
});
```

La claves de la semilla, `apps/api/pruebas/calidad/test_claves_web.py`:

```python
"""Las claves que la web lee de la semilla están al día en `claves_web.generado.json` (D38 del plan de B1)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from abasto_api.claves_web import CLAVES_FIJAS, MENSAJE_DESACTUALIZADO, RUTA_EXPORTACION, claves_de_la_web, exportar_claves_web
from abasto_api.semilla import valores_configuracion_semilla


def _correr(*argumentos: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "abasto_api.claves_web", *argumentos],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_el_archivo_de_la_web_coincide_con_la_semilla() -> None:
    assert RUTA_EXPORTACION.read_text(encoding="utf-8") == exportar_claves_web()
    guardado = json.loads(RUTA_EXPORTACION.read_text(encoding="utf-8"))
    semilla = valores_configuracion_semilla()
    assert guardado["terminos_version_vigente"] == semilla["terminos_version_vigente"] == "1"
    assert guardado["avisos_refresco_segundos"] == semilla["avisos_refresco_segundos"] == 60


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_trae_todos_los_plazos_de_retencion_y_las_claves_fijas() -> None:
    claves = claves_de_la_web()
    retencion = sorted(c for c in valores_configuracion_semilla() if c.startswith("retencion_"))
    assert len(retencion) == 19
    assert sorted(c for c in claves if c.startswith("retencion_")) == retencion
    assert set(CLAVES_FIJAS) <= set(claves)
    assert list(claves) == sorted(claves)


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_verificar_sale_con_1_si_el_archivo_esta_desactualizado(tmp_path: Path) -> None:
    desactualizado = tmp_path / "claves.json"
    desactualizado.write_text("{}\n", encoding="utf-8")
    resultado = _correr("verificar", "--ruta", str(desactualizado))
    assert resultado.returncode == 1
    assert MENSAJE_DESACTUALIZADO in resultado.stderr


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_verificar_sale_con_0_si_esta_al_dia_y_exportar_lo_escribe(tmp_path: Path) -> None:
    destino = tmp_path / "claves.json"
    assert _correr("exportar", "--ruta", str(destino)).returncode == 0
    assert destino.read_text(encoding="utf-8") == exportar_claves_web()
    assert _correr("verificar", "--ruta", str(destino)).returncode == 0
    assert _correr("verificar").returncode == 0


@pytest.mark.criterio("RF-SEG-026.CA2")
def test_sin_una_clave_fija_en_la_semilla_falla_con_su_nombre(tmp_path: Path) -> None:
    carpeta = tmp_path / "20261101_referencia"
    carpeta.mkdir()
    (carpeta / "configuracion_plataforma.json").write_text(
        json.dumps({"terminos_version_vigente": {"valor": "1", "motivo": "prueba"}}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="avisos_refresco_segundos"):
        claves_de_la_web(tmp_path)
```

El recorrido en el navegador, `pruebas_e2e/pruebas/armazon.spec.ts` (corre en los tres navegadores de B0; dos pruebas de teclado se saltan en WebKit, que no pasa el foco a enlaces y botones con Tab si no se activa una opción del sistema):

```ts
import { expect, type Page, test } from "@playwright/test";

const ANCHOS = [1280, 360] as const;
const ROLES = ["administrador", "comprador", "encargado_sucursal", "super_admin", "administrador_con_dos_empresas"] as const;
const LEGALES = ["/terminos", "/privacidad", "/subencargados"] as const;

/** Espera a que React haya hidratado la página: abrir el diálogo de ejemplo solo funciona con los manejadores puestos. */
async function esperarHidratacion(page: Page): Promise<void> {
  const abrir = page.getByRole("button", { name: "Abrir diálogo" });
  await abrir.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog", { name: "Confirma con tu contraseña" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();
}

const sinDesplazamiento = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth);

for (const ancho of ANCHOS) {
  test.describe(`a ${ancho} px`, () => {
    test.use({ viewport: { width: ancho, height: 800 } });

    for (const rol of ROLES) {
      test(`RNF-ARQ-001.CA2 · el marco autenticado de ${rol} no se desplaza horizontalmente a ${ancho} px`, async ({ page }) => {
        await page.goto(`/ejemplos/armazon/${rol}`);
        await expect(page.getByRole("heading", { name: "Componentes base" })).toBeVisible();
        expect(await sinDesplazamiento(page)).toBe(true);
      });
    }

    for (const ruta of LEGALES) {
      test(`RF-SEG-026.CA1 · ${ruta} se abre sin sesión, con versión y vigencia, y sin desplazamiento horizontal a ${ancho} px`, async ({ page }) => {
        await page.goto(ruta);
        await expect(page.getByText("Versión 1 · Vigente desde el 2 de noviembre de 2026")).toBeVisible();
        expect(await sinDesplazamiento(page)).toBe(true);
      });
    }

    test(`RNF-ARQ-001.CA2 · la caja de una tabla ancha cabe en la pantalla y no desplaza la página a ${ancho} px`, async ({ page }) => {
      await page.goto("/ejemplos/armazon/administrador");
      const caja = page.getByRole("region", { name: "Sucursales de ejemplo" });
      await expect(caja).toBeVisible();
      expect((await caja.boundingBox())!.width).toBeLessThanOrEqual(ancho);
      expect(await sinDesplazamiento(page)).toBe(true);
    });

    test(`RF-PLAT-012.CA3 · la barra muestra la empresa activa a ${ancho} px`, async ({ page }) => {
      await page.goto("/ejemplos/armazon/comprador");
      await expect(page.locator(".barra__empresa")).toHaveText("Ferretería Prueba Uno SpA");
      await expect(page.locator(".barra__empresa")).toBeInViewport();
    });

    test(`RF-PLAT-012.CA1 · con dos empresas la barra ofrece el selector a ${ancho} px`, async ({ page }) => {
      await page.goto("/ejemplos/armazon/administrador_con_dos_empresas");
      const selector = page.getByLabel("Empresa activa");
      await expect(selector).toBeVisible();
      await expect(selector.locator("option")).toHaveText(["Ferretería Prueba Uno SpA · Administrador", "Ferretería Prueba Dos Ltda. · Comprador"]);
      await expect(selector).toHaveValue("6f1c2a52-0d6e-4c1b-9a53-7a1d3a9a0001");
      expect(await sinDesplazamiento(page)).toBe(true);
    });
  });
}

test.describe("menú por rol", () => {
  test.use({ viewport: { width: 1280, height: 800 } });

  const esperado: Record<string, string[]> = {
    administrador: ["Abastin", "Empresa", "Sucursales", "Usuarios", "Plan y uso", "Seguridad", "Auditoría", "Avisos", "Perfil"],
    comprador: ["Abastin", "Empresa", "Sucursales", "Avisos", "Perfil"],
    encargado_sucursal: ["Abastin", "Avisos", "Perfil"],
    super_admin: ["Plataforma", "Avisos", "Perfil"],
  };
  for (const [rol, secciones] of Object.entries(esperado)) {
    test(`RF-PLAT-041.CA1 · el menú de ${rol} a 1.280 px trae solo ${secciones.join(", ")}`, async ({ page }) => {
      await page.goto(`/ejemplos/armazon/${rol}`);
      const menu = page.getByRole("navigation", { name: "Menú principal" });
      await expect(menu).toBeVisible();
      await expect(menu.locator(".menu a")).toHaveText(secciones);
    });
  }
});

test.describe("menú en pantalla chica", () => {
  test.use({ viewport: { width: 360, height: 800 } });

  test("RF-PLAT-041.CA1 · a 360 px el menú está cerrado, se abre con el botón y se cierra con Escape", async ({ page }) => {
    await page.goto("/ejemplos/armazon/administrador");
    const menu = page.getByRole("navigation", { name: "Menú principal" });
    const boton = page.getByRole("button", { name: "Menú", exact: true });
    await expect(menu).toBeHidden();
    await expect(boton).toHaveAttribute("aria-expanded", "false");
    await boton.click();
    await expect(menu).toBeVisible();
    await expect(boton).toHaveAttribute("aria-expanded", "true");
    await expect(menu.getByRole("link", { name: "Usuarios" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(menu).toBeHidden();
    await expect(boton).toHaveAttribute("aria-expanded", "false");
  });
});

test.describe("pie, teclado y componentes", () => {
  test.use({ viewport: { width: 1280, height: 800 } });

  test("RF-SEG-026.CA1 · el pie de toda pantalla enlaza las tres páginas legales y lleva a ellas", async ({ page }) => {
    await page.goto("/ejemplos/armazon/administrador");
    const pie = page.getByRole("contentinfo");
    await expect(pie.getByRole("link")).toHaveText(["Términos de servicio", "Política de privacidad", "Subencargados"]);
    await pie.getByRole("link", { name: "Política de privacidad" }).click();
    await expect(page).toHaveURL(/\/privacidad$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Política de privacidad");
  });

  test("RF-PLAT-007.CA1 · el pie de una página pública lleva los enlaces a los términos y a la política", async ({ page }) => {
    await page.goto("/terminos");
    const pie = page.getByRole("contentinfo");
    await expect(pie.getByRole("link", { name: "Términos de servicio" })).toHaveAttribute("href", "/terminos");
    await expect(pie.getByRole("link", { name: "Política de privacidad" })).toHaveAttribute("href", "/privacidad");
  });

  test("D36 · el primer Tab llega al salto al contenido, con el foco visible, y Enter lleva al contenido", async ({ page, browserName }) => {
    test.skip(browserName === "webkit", "Safari no pasa el foco a los enlaces con Tab si no se activa la opción del sistema");
    await page.goto("/ejemplos/armazon/administrador");
    await page.keyboard.press("Tab");
    const salto = page.getByRole("link", { name: "Saltar al contenido" });
    await expect(salto).toBeFocused();
    await expect(salto).toBeInViewport();
    await page.keyboard.press("Enter");
    await expect(page.locator("#contenido")).toBeFocused();
  });

  test("D36 · el foco de un botón se ve con un contorno de 3 px", async ({ page, browserName }) => {
    test.skip(browserName === "webkit", "Safari no pasa el foco a los botones con Tab si no se activa la opción del sistema");
    await page.goto("/ejemplos/armazon/administrador");
    const boton = page.getByRole("button", { name: "Abrir diálogo" });
    await boton.focus();
    await page.keyboard.press("Shift+Tab");
    await page.keyboard.press("Tab");
    await expect(boton).toBeFocused();
    await expect(boton).toHaveCSS("outline-style", "solid");
    await expect(boton).toHaveCSS("outline-width", "3px");
  });

  test("D37 · el diálogo se abre con el foco dentro, Escape lo cierra y el foco vuelve al botón que lo abrió", async ({ page }) => {
    await page.goto("/ejemplos/armazon/administrador");
    const abrir = page.getByRole("button", { name: "Abrir diálogo" });
    await abrir.focus();
    await page.keyboard.press("Enter");
    const dialogo = page.getByRole("dialog", { name: "Confirma con tu contraseña" });
    await expect(dialogo).toBeVisible();
    expect(await dialogo.evaluate((d) => d.contains(document.activeElement))).toBe(true);
    await page.keyboard.press("Escape");
    await expect(dialogo).toBeHidden();
    await expect(abrir).toBeFocused();
  });

  test("D37 · el formulario muestra el error junto al campo y en el resumen, deja el foco en el resumen y no devuelve la contraseña", async ({ page }) => {
    await page.goto("/ejemplos/armazon/administrador");
    await page.getByLabel("Nombre de la empresa").fill("A");
    await page.getByLabel("Contraseña", { exact: true }).fill("clave-secreta-123");
    await page.getByRole("button", { name: "Guardar" }).click();
    await expect(page.locator(".formulario__resumen")).toHaveText("Error: Revisa los datos marcados.");
    await expect(page.getByText("Escribe entre 2 y 80 caracteres.")).toBeVisible();
    await expect(page.getByLabel("Nombre de la empresa")).toHaveAttribute("aria-invalid", "true");
    await expect(page.getByLabel("Nombre de la empresa")).toHaveValue("A");
    await expect(page.getByLabel("Contraseña", { exact: true })).toHaveValue("");
    await expect(page.locator(".formulario__resumen")).toBeFocused();
    await page.getByLabel("Nombre de la empresa").fill("Ferretería Prueba Uno SpA");
    await page.getByRole("button", { name: "Guardar" }).click();
    await expect(page.getByText("Listo: Guardamos los cambios.")).toBeVisible();
  });

  test("RF-PLAT-110.CA1 · la campana pasa de 3 a 5 a los 60 segundos sin recargar la página", async ({ page }) => {
    await page.clock.install();
    let pedidos = 0;
    await page.route("**/api/avisos/no-leidos", async (ruta) => {
      pedidos += 1;
      await ruta.fulfill({ json: { cantidad: 5, hay_mas: false } });
    });
    await page.goto("/ejemplos/armazon/administrador");
    await esperarHidratacion(page);
    const campana = page.getByRole("link", { name: /^Avisos:/ });
    await expect(campana).toHaveAttribute("aria-label", "Avisos: 3 sin leer");
    await page.evaluate(() => {
      (window as unknown as { marca: number }).marca = 1;
    });
    await page.clock.fastForward(59_000);
    expect(pedidos).toBe(0);
    await page.clock.fastForward(2_000);
    await expect(campana).toHaveAttribute("aria-label", "Avisos: 5 sin leer");
    await expect(campana.locator(".campana__numero")).toHaveText("5");
    expect(pedidos).toBe(1);
    expect(await page.evaluate(() => (window as unknown as { marca?: number }).marca)).toBe(1);
  });
});
```

En `pruebas_e2e/pruebas/base.spec.ts`, las dos líneas `await page.goto("/");` pasan a `await page.goto("/terminos");` (la raíz ahora redirige a una pantalla que pide sesión).

- [ ] **Step 2: Ver que fallan**

Run: `npm run prueba -w apps/web -- src/componentes src/legal src/app src/lib/menu.test.ts src/lib/avisos.test.ts src/lib/formulario.test.ts src/lib/claves_web.test.ts src/lib/empresa_activa.test.ts src/lib/servidor.test.ts; uv run pytest apps/api/pruebas/calidad/test_claves_web.py -v`
Expected: Vitest con los 13 archivos nuevos en rojo (`Failed to resolve import "./menu"`, `"./Boton"`, `"./Campana"`, `"./privacidad"`, `"./claves_web"`, `"./empresa_activa"` y `"./avisos"`; `estilos.test.ts` con `Error: Falta la variable --petroleo`; `page.test.ts` con `expected [Function] to throw an error`) y 4 casos de `layout.test.ts` en rojo (los dos del pie viejo y los dos nuevos); `error.dom.test.ts` y los otros dos casos de `layout.test.ts` siguen en verde. Pytest: `ModuleNotFoundError: No module named 'abasto_api.claves_web'`.

- [ ] **Step 3: Las claves de la semilla que lee la web (D38)**

Crear `apps/api/src/abasto_api/claves_web.py`:

```python
"""Las claves de `configuracion_plataforma` que la web lee sin pedírselas a la API (D38 del plan de B1).

`uv run python -m abasto_api.claves_web exportar` escribe `apps/web/src/lib/claves_web.generado.json` desde la semilla de las
migraciones; `verificar` sale con 1 si el archivo está desactualizado. La web las usa en las páginas legales (plazos, versión) y
en la campana de avisos (frecuencia de refresco). Cambiarlas en el panel de plataforma exige publicar la web.
"""

import argparse
import json
import sys
from pathlib import Path

from abasto_api.semilla import valores_configuracion_semilla
from abasto_api.ubicaciones import RUTA_DATOS_MIGRACIONES

RUTA_EXPORTACION: Path = Path(__file__).resolve().parents[4] / "apps/web/src/lib/claves_web.generado.json"

MENSAJE_DESACTUALIZADO = (
    'apps/web/src/lib/claves_web.generado.json está desactualizado: corre "uv run python -m abasto_api.claves_web exportar"'
)

# Claves fijas, además de todas las `retencion_*` (06 RF-SEG-031: la política de privacidad declara todos los plazos).
CLAVES_FIJAS: tuple[str, ...] = (
    "avisos_refresco_segundos",
    "derechos_respuesta_dias_corridos",
    "eliminacion_gracia_dias_corridos",
    "incidente_aviso_empresas_horas",
    "subencargado_aviso_dias_corridos",
    "terminos_version_vigente",
)


def claves_de_la_web(raiz: Path = RUTA_DATOS_MIGRACIONES) -> dict[str, object]:
    """Clave → valor de la semilla, solo las que lee la web, ordenadas por clave."""
    semilla = valores_configuracion_semilla(raiz)
    faltan = [clave for clave in CLAVES_FIJAS if clave not in semilla]
    if faltan:
        raise ValueError(f"La semilla no trae las claves que lee la web: {', '.join(faltan)}.")
    elegidas = {clave: valor for clave, valor in semilla.items() if clave in CLAVES_FIJAS or clave.startswith("retencion_")}
    return dict(sorted(elegidas.items()))


def exportar_claves_web(raiz: Path = RUTA_DATOS_MIGRACIONES) -> str:
    """El archivo de la web: claves ordenadas, sangría de 2 espacios, `ensure_ascii=False` y salto de línea final."""
    return json.dumps(claves_de_la_web(raiz), indent=2, ensure_ascii=False) + "\n"


def principal(argumentos: list[str] | None = None) -> int:
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]  # Windows usa cp1252 por defecto
    analizador = argparse.ArgumentParser(prog="abasto_api.claves_web", description=__doc__)
    analizador.add_argument("accion", choices=["exportar", "verificar"])
    analizador.add_argument("--ruta", type=Path, default=RUTA_EXPORTACION, help="archivo de la web (por defecto, el de apps/web)")
    datos = analizador.parse_args(argumentos)
    if datos.accion == "exportar":
        with datos.ruta.open("w", encoding="utf-8", newline="\n") as archivo:
            archivo.write(exportar_claves_web())
        return 0
    if datos.ruta.is_file() and datos.ruta.read_text(encoding="utf-8") == exportar_claves_web():
        return 0
    print(MENSAJE_DESACTUALIZADO, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(principal())
```

Después: `uv run python -m abasto_api.claves_web exportar` y `uv run pytest apps/api/pruebas/calidad/test_claves_web.py -v` (5 pasan). El archivo generado queda con 25 claves: las 6 fijas y las 19 `retencion_*`.

- [ ] **Step 4: Implementar `lib/` (sesión, menú, avisos, formularios, acceso)**

`apps/web/src/lib/errores_api.ts`: `CampoErrorApi`, `ErrorApi`, `esErrorApi` (objeto con `codigo`, `mensaje` y `traza_id` en texto, `campos` arreglo y `detalle` objeto no nulo) y `mensajesPorCampo` (`mensajes[campo] ??= mensaje` recorriendo `error.campos`).

`apps/web/src/lib/formulario.ts`:

```ts
import type { ErrorApi } from "./errores_api";

export interface EstadoFormulario {
  error: ErrorApi | null;
  exito: string | null;
  valores: Record<string, string>;
}

export const ESTADO_INICIAL: EstadoFormulario = { error: null, exito: null, valores: {} };

/** Los campos que nunca vuelven al navegador: contraseñas y tokens. */
const CAMPOS_SECRETOS = /^(contrasena|token)/;

export function valoresVisibles(datos: FormData): Record<string, string> {
  const valores: Record<string, string> = {};
  for (const [nombre, valor] of datos.entries()) {
    if (typeof valor === "string" && !CAMPOS_SECRETOS.test(nombre)) valores[nombre] = valor;
  }
  return valores;
}

export function estadoDeError(error: ErrorApi, datos: FormData): EstadoFormulario {
  return { error, exito: null, valores: valoresVisibles(datos) };
}

export function estadoDeExito(mensaje: string): EstadoFormulario {
  return { error: null, exito: mensaje, valores: {} };
}
```

`apps/web/src/lib/sesion.ts`:

```ts
// Forma de `GET /api/v1/sesion` (Tarea 10) y lo que la web deduce de ella (D40).
import type { Actor } from "./permisos";

export type RolEmpresa = "administrador" | "comprador" | "encargado_sucursal";

export interface FuncionesPlan {
  red_multisucursal: boolean;
  abastin_permanente: boolean;
  conectores: boolean;
  canales_mensajeria: boolean;
  cobro_en_linea: boolean;
  onboarding_conversacional: boolean;
}

export interface CifrasPlan {
  limite_sucursales: number;
  limite_usuarios: number;
  limite_productos: number;
}

export interface EmpresaActiva {
  id: string;
  nombre_fantasia: string;
  estado: "activa" | "suspendida" | "por_eliminar";
  rol: RolEmpresa;
  sucursal_ids: string[];
  plan_codigo: "gratis" | "pago";
  funciones: FuncionesPlan;
  limites: CifrasPlan;
  uso: CifrasPlan;
}

export interface EmpresaDelUsuario {
  empresa_id: string;
  nombre_fantasia: string;
  estado: string;
  rol: string;
}

export interface RespuestaSesion {
  usuario: { id: string; correo: string; nombre: string | null; es_super_admin: boolean; revision: number };
  empresa_activa: EmpresaActiva | null;
  empresa_sugerida_id: string | null;
  empresa_no_disponible: { empresa_id: string; motivo: "membresia_desactivada" | "sin_membresia" } | null;
  empresas: EmpresaDelUsuario[];
  terminos_pendientes: boolean;
  terminos_version_vigente: string;
  requiere_reautenticacion: boolean;
}

export function actorDeSesion(sesion: RespuestaSesion): Actor | null {
  if (sesion.usuario.es_super_admin) return "super_admin";
  return sesion.empresa_activa?.rol ?? null;
}

const ETIQUETAS_DE_ROL: Record<string, string> = {
  administrador: "Administrador",
  comprador: "Comprador",
  encargado_sucursal: "Encargado de sucursal",
  super_admin: "Administración de la plataforma",
};

export function etiquetaDeRol(rol: string): string {
  return ETIQUETAS_DE_ROL[rol] ?? rol;
}

export function primerNombre(nombre: string | null): string | null {
  const primero = nombre?.trim().split(/\s+/)[0];
  return primero ? primero : null;
}
```

`apps/web/src/lib/menu.ts` (las filas son exactas: las pruebas fijan el orden, las acciones y los bloques):

```ts
// Menú por rol (01 RF-PLAT-041.CA1). Las acciones salen de la matriz única (`permisos.generado.json`); aquí solo se
// dice qué acción abre cada sección y si su página ya existe (D41).
import { type Accion, type Actor, puede } from "./permisos";
import { actorDeSesion, type FuncionesPlan, type RespuestaSesion } from "./sesion";

export type GrupoMenu = "operacion" | "configuracion" | "cuenta";
export type BloqueDueno = "B1" | "B2" | "B3" | "B4" | "B5" | "B6" | "B7";

export interface Seccion {
  id: string;
  etiqueta: string;
  ruta: string;
  grupo: GrupoMenu;
  /** Nula mientras el bloque dueño no agrega su fila a la matriz: sin acción, nadie la ve. */
  accion: Accion | null;
  bloque: BloqueDueno;
  /** Verdadero solo cuando existe `src/app/(app)<ruta>/page.tsx`. */
  disponible: boolean;
  /** Roles a los que el menú no la ofrece aunque la matriz les permita la acción (01 RF-PLAT-041.CA1). */
  ocultaA?: readonly Actor[];
  /** Función del plan que la empresa debe tener (01 RF-PLAT-041.CA1: "Traslados (plan Pago)"). */
  funcion?: keyof FuncionesPlan;
}

export const SECCIONES: readonly Seccion[] = [
  { id: "plataforma", etiqueta: "Plataforma", ruta: "/plataforma", grupo: "operacion", accion: "plataforma.panel", bloque: "B1", disponible: true },
  { id: "sugerencias", etiqueta: "Sugerencias", ruta: "/sugerencias", grupo: "operacion", accion: null, bloque: "B4", disponible: false },
  { id: "cargas", etiqueta: "Cargas", ruta: "/cargas", grupo: "operacion", accion: null, bloque: "B3", disponible: false },
  { id: "ordenes_compra", etiqueta: "Órdenes de compra", ruta: "/ordenes-de-compra", grupo: "operacion", accion: null, bloque: "B6", disponible: false },
  { id: "traslados", etiqueta: "Traslados", ruta: "/traslados", grupo: "operacion", accion: null, bloque: "B5", disponible: false, funcion: "red_multisucursal" },
  { id: "indicadores", etiqueta: "Indicadores", ruta: "/indicadores", grupo: "operacion", accion: null, bloque: "B4", disponible: false },
  { id: "abastin", etiqueta: "Abastin", ruta: "/abastin", grupo: "operacion", accion: "abastin.usar", bloque: "B7", disponible: false },
  { id: "empresa", etiqueta: "Empresa", ruta: "/configuracion/empresa", grupo: "configuracion", accion: "empresa.ver", bloque: "B1", disponible: false },
  { id: "sucursales", etiqueta: "Sucursales", ruta: "/configuracion/sucursales", grupo: "configuracion", accion: "sucursales.ver", bloque: "B1", disponible: false, ocultaA: ["encargado_sucursal"] },
  { id: "usuarios", etiqueta: "Usuarios", ruta: "/configuracion/usuarios", grupo: "configuracion", accion: "usuarios.ver", bloque: "B1", disponible: false },
  { id: "plan", etiqueta: "Plan y uso", ruta: "/configuracion/plan", grupo: "configuracion", accion: "plan.ver", bloque: "B2", disponible: false },
  { id: "seguridad", etiqueta: "Seguridad", ruta: "/configuracion/seguridad", grupo: "configuracion", accion: "soporte.autorizar", bloque: "B2", disponible: false },
  { id: "auditoria", etiqueta: "Auditoría", ruta: "/auditoria", grupo: "configuracion", accion: "auditoria.ver", bloque: "B1", disponible: false },
  { id: "avisos", etiqueta: "Avisos", ruta: "/avisos", grupo: "cuenta", accion: "cuenta.propia", bloque: "B1", disponible: false },
  { id: "perfil", etiqueta: "Perfil", ruta: "/perfil", grupo: "cuenta", accion: "cuenta.propia", bloque: "B1", disponible: false },
];

export const TITULO_DE_GRUPO: Record<GrupoMenu, string | null> = { operacion: null, configuracion: "Configuración", cuenta: "Mi cuenta" };

export function seccionesVisibles(sesion: RespuestaSesion, opciones: { incluirNoDisponibles?: boolean } = {}): Seccion[] {
  const actor = actorDeSesion(sesion);
  if (actor === null) return [];
  return SECCIONES.filter(
    (s) =>
      (s.disponible || opciones.incluirNoDisponibles === true) &&
      s.accion !== null &&
      puede(s.accion, actor) &&
      !s.ocultaA?.includes(actor) &&
      (s.funcion === undefined || sesion.empresa_activa?.funciones[s.funcion] === true),
  );
}
```

`apps/web/src/lib/acceso.ts`:

```ts
import { type Accion, textoDeAccion } from "./permisos";

/** El mensaje de 01 RF-PLAT-040.CA2; el de las acciones de plataforma no manda a pedirlo a un Administrador (RF-ADM-001.CA3). */
export function mensajeSinPermiso(accion: Accion): string {
  const texto = textoDeAccion(accion);
  if (accion.startsWith("plataforma.")) return `No tienes permiso para ${texto}.`;
  return `No tienes permiso para ${texto}. Pídeselo a un Administrador de tu empresa.`;
}
```

`apps/web/src/lib/avisos.ts`:

```ts
// Campana de avisos: lo que la barra muestra y cómo lo pide el navegador (01 RF-PLAT-110.CA1).

export interface ResultadoAvisos {
  cantidad: number;
  hayMas: boolean;
}

export const RUTA_AVISOS_NO_LEIDOS = "/api/avisos/no-leidos";

export function etiquetaCampana(avisos: ResultadoAvisos | null): string {
  if (avisos === null || avisos.cantidad === 0) return "";
  return avisos.hayMas ? `${avisos.cantidad}+` : String(avisos.cantidad);
}

export function descripcionCampana(avisos: ResultadoAvisos | null): string {
  if (avisos === null || avisos.cantidad === 0) return "Avisos: ninguno sin leer";
  if (avisos.hayMas) return `Avisos: más de ${avisos.cantidad} sin leer`;
  return `Avisos: ${avisos.cantidad} sin leer`;
}

export async function pedirNoLeidos(pedir: typeof fetch = fetch): Promise<ResultadoAvisos | null> {
  try {
    const respuesta = await pedir(RUTA_AVISOS_NO_LEIDOS, { cache: "no-store", credentials: "same-origin" });
    if (!respuesta.ok) return null;
    const cuerpo: unknown = await respuesta.json();
    if (typeof cuerpo !== "object" || cuerpo === null) return null;
    const { cantidad, hay_mas } = cuerpo as { cantidad?: unknown; hay_mas?: unknown };
    if (typeof cantidad !== "number" || typeof hay_mas !== "boolean") return null;
    return { cantidad, hayMas: hay_mas };
  } catch {
    return null;
  }
}
```

Los tres archivos que tocan a las Tareas 10, 13 y 14 (D40), con sus usos exactos:

```ts
// apps/web/src/lib/sesion_servidor.ts
import { cache } from "react";

import { llamarApi } from "./api";
import type { RespuestaSesion } from "./sesion";

/**
 * La sesión de la petición en curso, o `null` si la persona no tiene sesión (la API respondió 401). Se pide una sola vez
 * por petición aunque la usen el diseño y la página.
 */
export const sesionActual = cache(async (): Promise<RespuestaSesion | null> => {
  const respuesta = await llamarApi<RespuestaSesion>({ metodo: "GET", ruta: "/api/v1/sesion" });
  if (respuesta.ok) return respuesta.datos;
  if (respuesta.estado === 401) return null;
  throw new Error(`No se pudo leer la sesión (${respuesta.error.codigo}, ${respuesta.error.traza_id})`);
});
```

```ts
// apps/web/src/lib/avisos_servidor.ts
import { llamarApi } from "./api";
import type { ResultadoAvisos } from "./avisos";

interface ListaNotificaciones {
  datos: unknown[];
  pagina: { siguiente_cursor: string | null };
}

/** Cuántos avisos sin leer tiene la persona (hasta una página; `hayMas` si hay otra), o `null` si no se pudo saber. */
export async function contarNoLeidos(): Promise<ResultadoAvisos | null> {
  try {
    const respuesta = await llamarApi<ListaNotificaciones>({ metodo: "GET", ruta: "/api/v1/notificaciones?no_leidas=true" });
    if (!respuesta.ok) return null;
    return { cantidad: respuesta.datos.datos.length, hayMas: respuesta.datos.pagina.siguiente_cursor !== null };
  } catch {
    return null;
  }
}
```

```ts
// apps/web/src/lib/empresa_activa.ts
"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";

import { llamarApi } from "./api";
import { auth } from "./auth/servidor";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

/**
 * Cambia la empresa activa (01 RF-PLAT-012.CA2): activa la organización en Better Auth, que comprueba la membresía, y le
 * dice a la API que guarde `usuario.ultima_empresa_id`. Después lleva a /inicio, ya con la empresa nueva.
 */
export async function cambiarEmpresa(datos: FormData): Promise<void> {
  const empresaId = datos.get("empresa_id");
  if (typeof empresaId !== "string" || !UUID.test(empresaId)) redirect("/inicio");
  await auth.api.setActiveOrganization({ headers: await headers(), body: { organizationId: empresaId } });
  const respuesta = await llamarApi({ metodo: "POST", ruta: "/api/v1/sesion/empresa_activa" });
  if (!respuesta.ok) throw new Error(`No se pudo cambiar de empresa (${respuesta.error.codigo}, ${respuesta.error.traza_id})`);
  redirect("/inicio");
}
```

`apps/web/src/app/api/avisos/no-leidos/route.ts`:

```ts
import { contarNoLeidos } from "../../../../lib/avisos_servidor";

const SIN_CACHE = { "Cache-Control": "no-store" };

export async function GET(): Promise<Response> {
  const avisos = await contarNoLeidos();
  if (avisos === null) return Response.json({ error: "No se pudo leer" }, { status: 503, headers: SIN_CACHE });
  return Response.json({ cantidad: avisos.cantidad, hay_mas: avisos.hayMas }, { headers: SIN_CACHE });
}
```

`apps/web/src/lib/claves_web.ts`:

```ts
// Las claves de plataforma que la web lee sin pedírselas a la API. El archivo lo genera
// `uv run python -m abasto_api.claves_web exportar` desde la semilla de `configuracion_plataforma` (D38), y una prueba de
// `calidad` exige que coincida con ella.
import claves from "./claves_web.generado.json";

export const CLAVES_WEB = claves;

export type ClaveWeb = keyof typeof claves;

export function clavesDeRetencion(): ClaveWeb[] {
  return (Object.keys(claves) as ClaveWeb[]).filter((clave) => clave.startsWith("retencion_"));
}
```

`apps/web/src/lib/inicio.ts`: `TEXTO_DE_INICIO: Record<RolEmpresa, { introduccion: string; proximo: string }>` con estos textos exactos:

| Rol | `introduccion` | `proximo` |
|---|---|---|
| `administrador` | Desde aquí vas a configurar tu empresa, invitar a tu equipo y revisar lo que se hizo. | Más adelante llegarán la configuración inicial, las cargas de ventas y stock y las sugerencias de compra. |
| `comprador` | Desde aquí vas a revisar las sugerencias de compra y armar las órdenes de compra. | Por ahora puedes ver los datos de la empresa y sus sucursales. Las sugerencias llegan cuando la empresa suba sus primeras cargas. |
| `encargado_sucursal` | Desde aquí vas a subir las cargas de ventas y stock de tus sucursales. | Por ahora puedes ver tus avisos y tu perfil. Las cargas llegan en una próxima versión. |

- [ ] **Step 5: Implementar los estilos y los componentes base**

`apps/web/src/app/globals.css` se reescribe entero. El contenido de abajo es el que comprueban las pruebas de Vitest y de Playwright de esta tarea (el bloque `:root` y las reglas de foco, ámbar, semáforo, menú a 860 px y tablas son exactos):

```css
/* Estilos de la web. Van en un archivo propio (no en atributos `style`) porque la política de seguridad solo admite
   estilos de la propia web (06 RF-SEG-018.CA1). La paleta es la de la maqueta de diseño (D36). */

*,
*::before,
*::after {
  box-sizing: border-box;
}

:root {
  /* Marca */
  --petroleo: #0e5a74;
  --petroleo-oscuro: #0a465c;
  --crema: #f7f3ea;
  --azul-suave: #e3f0f4;
  --texto: #12262e;
  --texto-2: #5b6b73;
  --borde: #d5dee2;
  --blanco: #ffffff;
  /* Relleno de marca: nunca texto ni borde de estado. */
  --ambar: #f2b134;
  /* Error: el único color de estado que usa la web de B1. */
  --error: #b3261e;
  --error-fondo: #fbeceb;
  /* Semáforo de stock: reservado para el estado del stock (B3 en adelante); nada de B1 lo usa. */
  --semaforo-verde: #1f7a4d;
  --semaforo-ambar: #f2b134;
  --semaforo-rojo: #b3261e;
  --radio: 12px;
  --radio-s: 8px;
  --sombra: 0 1px 2px rgba(18, 38, 46, 0.06), 0 2px 8px rgba(18, 38, 46, 0.06);
  --fuente: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --fuente-marca: ui-rounded, "SF Pro Rounded", "Arial Rounded MT Bold", "Nunito", "Varela Round", "Segoe UI", system-ui, sans-serif;
  --ancho-menu: 248px;
}

html {
  color-scheme: light;
  -webkit-text-size-adjust: 100%;
}

body {
  margin: 0;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--crema);
  color: var(--texto);
  font-family: var(--fuente);
  font-size: 16px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.pagina {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

a {
  color: var(--petroleo);
}

a:hover {
  color: var(--petroleo-oscuro);
}

h1,
h2,
h3 {
  line-height: 1.25;
  margin: 0 0 0.5rem;
}

h1 {
  font-size: 1.5rem;
}

h2 {
  font-size: 1.15rem;
}

p {
  margin: 0 0 0.75rem;
}

.sec {
  color: var(--texto-2);
  font-size: 0.9rem;
}

.oculto-visual {
  position: absolute !important;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

:focus {
  outline: none;
}

:focus-visible {
  outline: 3px solid var(--petroleo);
  outline-offset: 2px;
  border-radius: 4px;
}

.lateral :focus-visible {
  outline-color: var(--crema);
}

.saltar {
  position: absolute;
  left: 8px;
  top: -60px;
  z-index: 100;
  padding: 0.5rem 1rem;
  border-radius: var(--radio-s);
  background: var(--petroleo);
  color: var(--blanco);
}

.saltar:focus {
  top: 8px;
  color: var(--blanco);
}

.franja {
  padding: 0.375rem 1rem;
  background: var(--ambar);
  color: var(--texto);
  font-size: 0.875rem;
  font-weight: 600;
  text-align: center;
}

/* Botones */
.boton {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  min-height: 44px;
  padding: 0.55rem 1rem;
  border: 1px solid var(--petroleo);
  border-radius: var(--radio-s);
  background: var(--petroleo);
  color: var(--blanco);
  font: inherit;
  font-weight: 600;
  cursor: pointer;
  text-decoration: none;
}

.boton:hover {
  background: var(--petroleo-oscuro);
  border-color: var(--petroleo-oscuro);
  color: var(--blanco);
}

.boton--secundario {
  background: var(--blanco);
  color: var(--petroleo);
}

.boton--secundario:hover {
  background: var(--azul-suave);
  color: var(--petroleo-oscuro);
}

.boton--fantasma {
  background: transparent;
  border-color: transparent;
  color: var(--petroleo);
}

.boton--fantasma:hover {
  background: var(--azul-suave);
  color: var(--petroleo-oscuro);
}

.boton--pequeno {
  min-height: 36px;
  padding: 0.3rem 0.7rem;
  font-size: 0.9rem;
}

.boton:disabled {
  background: #e9eef0;
  border-color: var(--borde);
  color: var(--texto-2);
  cursor: not-allowed;
}

/* Formularios */
.formulario {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  max-width: 28rem;
}

.formulario__resumen:empty {
  display: none;
}

.campo {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.campo label {
  font-weight: 600;
}

.campo__obligatorio {
  color: var(--texto-2);
  font-weight: 400;
}

.campo input,
.selector-empresa select {
  min-height: 44px;
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--texto-2);
  border-radius: var(--radio-s);
  background: var(--blanco);
  color: var(--texto);
  font: inherit;
}

.campo input[aria-invalid="true"] {
  border-color: var(--error);
}

.campo__ayuda {
  margin: 0;
  color: var(--texto-2);
  font-size: 0.9rem;
}

.campo__error {
  margin: 0;
  color: var(--error);
  font-size: 0.9rem;
  font-weight: 600;
}

/* Avisos */
.aviso {
  display: flex;
  gap: 0.6rem;
  align-items: flex-start;
  margin-bottom: 1rem;
  padding: 0.7rem 0.9rem;
  border: 1px solid #c5dde5;
  border-radius: var(--radio-s);
  background: var(--azul-suave);
  font-size: 0.95rem;
}

.aviso p {
  margin: 0;
}

.aviso__icono {
  flex: none;
  width: 0.9rem;
  height: 0.9rem;
  margin-top: 0.3rem;
  border-radius: 50%;
  background: var(--petroleo);
}

.aviso__titulo {
  font-weight: 700;
}

.aviso--atencion {
  background: var(--blanco);
  border-color: var(--petroleo);
}

.aviso--exito .aviso__icono {
  border-radius: 2px;
}

.aviso--error {
  background: var(--error-fondo);
  border-color: var(--error);
}

.aviso--error .aviso__icono {
  background: var(--error);
  border-radius: 2px;
  transform: rotate(45deg);
}

/* Tablas */
.tabla-cont {
  overflow-x: auto;
  border: 1px solid var(--borde);
  border-radius: var(--radio);
  background: var(--blanco);
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.92rem;
}

caption {
  padding: 0.75rem 1rem;
  font-weight: 700;
  text-align: left;
}

th,
td {
  overflow-wrap: normal;
  padding: 0.6rem 0.7rem;
  border-bottom: 1px solid var(--borde);
  text-align: left;
  vertical-align: top;
}

thead th {
  background: #f1f5f6;
  font-size: 0.82rem;
  white-space: nowrap;
}

th.num,
td.num {
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.tabla-vacia {
  color: var(--texto-2);
  text-align: center;
}

/* Diálogo */
.dialogo {
  width: min(32rem, calc(100vw - 2rem));
  padding: 0;
  border: 1px solid var(--borde);
  border-radius: var(--radio);
  color: var(--texto);
  box-shadow: var(--sombra);
}

.dialogo::backdrop {
  background: rgba(18, 38, 46, 0.5);
}

.dialogo__contenido {
  padding: 1.25rem;
}

.dialogo__acciones {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.5rem;
}

.tarjeta {
  padding: 1.1rem 1.2rem;
  border: 1px solid var(--borde);
  border-radius: var(--radio);
  background: var(--blanco);
  box-shadow: var(--sombra);
}

.lista-limpia {
  margin: 0;
  padding: 0;
  list-style: none;
}

/* Contenido */
.contenido {
  flex: 1;
  width: 100%;
  max-width: 1240px;
  margin: 0 auto;
  padding: 1.5rem;
}

.contenido--angosto {
  max-width: 48rem;
}

.cabecera-publica {
  padding: 0.75rem 1.5rem;
  background: var(--petroleo);
}

/* Marco autenticado */
.app {
  display: grid;
  flex: 1;
  grid-template-columns: var(--ancho-menu) minmax(0, 1fr);
}

.lateral {
  position: sticky;
  top: 0;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  height: 100vh;
  padding: 1.25rem 0.75rem;
  overflow-y: auto;
  background: var(--petroleo);
  color: var(--crema);
}

.marca {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0 0.5rem;
  color: var(--crema);
  text-decoration: none;
}

.marca:hover {
  color: var(--crema);
}

.simbolo {
  display: grid;
  flex: none;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--crema);
  color: var(--petroleo);
  font-family: var(--fuente-marca);
  font-size: 1.35rem;
  font-weight: 800;
  line-height: 1;
}

.wordmark {
  font-family: var(--fuente-marca);
  font-size: 1.6rem;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.menu-grupo__titulo {
  margin: 0.5rem 0.75rem 0.25rem;
  color: var(--crema);
  font-size: 0.8rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.menu {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.menu a {
  display: flex;
  align-items: center;
  min-height: 44px;
  padding: 0.5rem 0.75rem;
  border-radius: var(--radio-s);
  color: var(--crema);
  text-decoration: none;
}

.menu a:hover {
  background: var(--petroleo-oscuro);
  color: var(--blanco);
}

.menu a[aria-current="page"] {
  background: var(--crema);
  color: var(--petroleo);
  font-weight: 700;
}

.principal {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.barra {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem 1.5rem;
  border-bottom: 1px solid var(--borde);
  background: var(--blanco);
}

.barra__identidad {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.barra__empresa {
  font-weight: 700;
}

.barra__rol {
  color: var(--texto-2);
  font-size: 0.9rem;
}

.barra__acciones {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-left: auto;
}

.boton-menu {
  display: none;
}

.selector-empresa {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  min-width: 0;
}

.selector-empresa select {
  min-width: 0;
  max-width: 100%;
  font-weight: 700;
  text-overflow: ellipsis;
}

.campana {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: var(--radio-s);
  color: var(--petroleo);
}

.campana:hover {
  background: var(--azul-suave);
}

.campana__numero {
  position: absolute;
  top: 2px;
  right: 0;
  min-width: 1.25rem;
  padding: 0 0.3rem;
  border-radius: 999px;
  background: var(--ambar);
  color: var(--texto);
  font-size: 0.75rem;
  font-weight: 700;
  line-height: 1.25rem;
  text-align: center;
}

.velo {
  position: fixed;
  inset: 0;
  z-index: 40;
  border: 0;
  background: rgba(18, 38, 46, 0.5);
}

/* Pie */
.pie {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.5rem;
  align-items: center;
  justify-content: space-between;
  padding: 1rem 1.5rem;
  border-top: 1px solid var(--borde);
  background: var(--blanco);
  color: var(--texto-2);
  font-size: 0.875rem;
}

.pie p {
  margin: 0;
}

.enlaces-legales {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 1.25rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

/* Páginas legales */
.legal {
  max-width: 44rem;
}

.legal__vigencia {
  color: var(--texto-2);
}

.legal section {
  margin-top: 1.5rem;
}

@media (max-width: 860px) {
  .app {
    grid-template-columns: minmax(0, 1fr);
  }

  .lateral {
    position: fixed;
    top: 0;
    left: 0;
    z-index: 45;
    width: 270px;
    max-width: 85vw;
    transform: translateX(-100%);
    visibility: hidden;
    transition:
      transform 0.2s,
      visibility 0.2s;
  }

  .app[data-menu="abierto"] .lateral {
    transform: none;
    visibility: visible;
  }

  .boton-menu {
    display: inline-flex;
  }

  .barra {
    padding: 0.6rem 1rem;
  }

  .barra__rol {
    display: none;
  }

  .contenido {
    padding: 1rem;
  }

  .pie {
    padding: 1rem;
  }
}

@media (prefers-reduced-motion: reduce) {
  * {
    transition: none !important;
  }
}
```

Componentes de `apps/web/src/componentes/` (ninguno lleva `style=`):

- `Boton.tsx`: `<button {...resto} type={type} className=... disabled={disabled || cargando} aria-busy={cargando ? "true" : undefined} />`, con `type = "button"` por defecto y `className` = `boton boton--<variante>` más ` boton--pequeno` y el `className` recibido.
- `Aviso.tsx`: `<div className="aviso aviso--<variante>" role={error ? "alert" : "status"}>` con `<span className="aviso__icono" aria-hidden="true" />` y `<div className="aviso__texto">`, que lleva `<p className="aviso__titulo">` si hay título y un `<div>` con `<span className="oculto-visual">` (`Información: `, `Listo: `, `Atención: ` o `Error: `) y los hijos.
- `Campo.tsx` (`"use client"`), exporta `ContextoFormulario` (contexto con `{ errores, valores }`) y `Campo`:

```tsx
export function Campo({ nombre, etiqueta, tipo = "text", ayuda, requerido = false, autoComplete, maxLength, minLength, valorInicial, soloLectura, deshabilitado }: PropiedadesCampo) {
  const { errores, valores } = useContext(ContextoFormulario);
  const error = errores[nombre];
  const id = `campo-${nombre}`;
  const describedby = [ayuda ? `${id}-ayuda` : "", error ? `${id}-error` : ""].filter(Boolean).join(" ") || undefined;
  // Una contraseña nunca vuelve a escribirse en el campo.
  const valor = tipo === "password" ? undefined : (valores[nombre] ?? valorInicial);
  return (
    <div className="campo">
      <label htmlFor={id}>
        {etiqueta}
        {requerido ? <span className="campo__obligatorio"> (obligatorio)</span> : null}
      </label>
      <input id={id} name={nombre} type={tipo} defaultValue={valor} autoComplete={autoComplete} maxLength={maxLength} minLength={minLength}
        readOnly={soloLectura} disabled={deshabilitado} aria-required={requerido ? "true" : undefined}
        aria-invalid={error ? "true" : undefined} aria-describedby={describedby} />
      {ayuda ? <p id={`${id}-ayuda`} className="campo__ayuda">{ayuda}</p> : null}
      {error ? <p id={`${id}-error`} className="campo__error">{error}</p> : null}
    </div>
  );
}
```

- `Formulario.tsx` (`"use client"`):

```tsx
export function Formulario({ accion, textoEnviar, textoEnviando = "Enviando…", children }: PropiedadesFormulario) {
  const [estado, enviar] = useActionState(accion, ESTADO_INICIAL);
  const resumen = useRef<HTMLDivElement>(null);
  const hayResultado = estado.error !== null || estado.exito !== null;
  // Al volver con un error o un resultado, el foco va al resumen para que se lea.
  useEffect(() => {
    if (hayResultado) resumen.current?.focus();
  }, [estado, hayResultado]);
  const errores = estado.error ? mensajesPorCampo(estado.error) : {};
  return (
    <ContextoFormulario value={{ errores, valores: estado.valores }}>
      <form action={enviar} noValidate className="formulario">
        <div ref={resumen} tabIndex={-1} className="formulario__resumen">
          {estado.error ? <Aviso variante="error">{estado.error.mensaje}</Aviso> : null}
          {estado.exito ? <Aviso variante="exito">{estado.exito}</Aviso> : null}
        </div>
        {children}
        <BotonEnviar texto={textoEnviar} textoEnviando={textoEnviando} />
      </form>
    </ContextoFormulario>
  );
}
```

  con `BotonEnviar` (interno) que usa `useFormStatus().pending` para `<Boton type="submit" cargando={pending}>` y cambia su texto a `textoEnviando`.
- `Dialogo.tsx` (`"use client"`):

```tsx
export function Dialogo({ abierto, titulo, onCerrar, children, acciones }: PropiedadesDialogo) {
  const ref = useRef<HTMLDialogElement>(null);
  const idTitulo = useId();
  useEffect(() => {
    const dialogo = ref.current;
    if (!dialogo) return;
    if (abierto && !dialogo.open) dialogo.showModal();
    if (!abierto && dialogo.open) dialogo.close();
  }, [abierto]);
  return (
    <dialog ref={ref} className="dialogo" aria-labelledby={idTitulo} onClose={onCerrar}
      onClick={(evento) => { if (evento.target === ref.current) ref.current?.close(); }}>
      <div className="dialogo__contenido">
        <h2 id={idTitulo}>{titulo}</h2>
        {children}
        <div className="dialogo__acciones">
          {acciones}
          <Boton variante="secundario" onClick={() => ref.current?.close()}>Cerrar</Boton>
        </div>
      </div>
    </dialog>
  );
}
```

- `Tabla.tsx` (genérico, sin hooks): `<div className="tabla-cont" role="region" aria-label={titulo} tabIndex={0}>` con `<table><caption>{titulo}</caption>`, un `<th scope="col" className={numerica ? "num" : undefined}>` por columna y, si `filas` está vacío, una fila con `<td colSpan={columnas.length} className="tabla-vacia">{vacio}</td>`; las celdas numéricas llevan `className="num"`; las filas usan `clave(fila)` como `key`.

- [ ] **Step 6: Implementar el armazón, las páginas y el texto legal**

Componentes de `apps/web/src/componentes/armazon/` (todos sin `style=`; los de servidor no llevan `"use client"`):

- `Marca.tsx`: `<Link href="/inicio" className="marca" aria-label="abasto, ir al inicio">` con `<span className="simbolo" aria-hidden="true">a</span>` y `<span className="wordmark" aria-hidden="true">abasto</span>`.
- `EnlacesLegales.tsx`: `ENLACES_LEGALES = [{ href: "/terminos", etiqueta: "Términos de servicio" }, { href: "/privacidad", etiqueta: "Política de privacidad" }, { href: "/subencargados", etiqueta: "Subencargados" }] as const` y `EnlacesLegales({ incluirSubencargados = true })`, que dibuja `<ul className="enlaces-legales">` con un `<li><Link href>` por enlace.
- `Pie.tsx`: `<footer className="pie"><nav aria-label="Información legal"><EnlacesLegales /></nav><p className="pie__version">{textoPie(version)}</p></footer>`.
- `SinPermiso.tsx`: `<section aria-labelledby="sin-permiso-titulo">` con `<h1 id="sin-permiso-titulo">Esta sección no está disponible para ti</h1>` y `<Aviso variante="atencion">{mensaje}</Aviso>`.
- `Protegida.tsx` (servidor, asíncrono): lee `sesionActual()`; si `actorDeSesion` es nulo o `!puede(accion, actor)`, devuelve `<SinPermiso mensaje={mensajeSinPermiso(accion)} />`; si no, `children`.
- `Campana.tsx` (`"use client"`):

```tsx
export function Campana({ inicial, refrescoSegundos }: PropiedadesCampana) {
  const [avisos, setAvisos] = useState(inicial);
  useEffect(() => {
    let vigente = true;
    const temporizador = setInterval(async () => {
      if (document.visibilityState === "hidden") return;
      const nuevo = await pedirNoLeidos();
      if (vigente && nuevo !== null) setAvisos(nuevo);
    }, refrescoSegundos * 1000);
    return () => {
      vigente = false;
      clearInterval(temporizador);
    };
  }, [refrescoSegundos]);
  const etiqueta = etiquetaCampana(avisos);
  return (
    <Link href="/avisos" className="campana" aria-label={descripcionCampana(avisos)}>
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <path d="M6 9a6 6 0 0112 0c0 6 2 7 2 7H4s2-1 2-7" />
        <path d="M10 20a2 2 0 004 0" />
      </svg>
      {etiqueta ? <span className="campana__numero">{etiqueta}</span> : null}
    </Link>
  );
}
```

- `SelectorEmpresa.tsx` (servidor): `<form action={cambiarEmpresa} className="selector-empresa">` con `<label htmlFor="selector-empresa" className="oculto-visual">Empresa activa</label>`, `<select id="selector-empresa" name="empresa_id" defaultValue={empresaActivaId}>` con una `<option value>` por empresa (`{nombre_fantasia} · {etiquetaDeRol(rol)}`) y `<Boton type="submit" variante="secundario" pequeno>Cambiar</Boton>`.
- `BarraSuperior.tsx` (servidor): `<div className="barra__identidad">` con el `SelectorEmpresa` si `empresa_activa` existe y `sesion.empresas.length > 1`, y si no `<span className="barra__empresa">` con el nombre de la empresa activa o `Abasto` si no hay (super-admin); después `<span className="barra__rol">` con `{nombre ?? correo}`, ` · {etiquetaDeRol(actor)}` y, con empresa, ` · Plan Gratis` o ` · Plan Pago`; y `<div className="barra__acciones"><Campana inicial={avisos} refrescoSegundos={refrescoSegundos} /></div>`.
- `MenuLateral.tsx` (`"use client"`): por cada grupo de `["operacion", "configuracion", "cuenta"]` con secciones, un `<div className="menu-grupo">` con `<h2 className="menu-grupo__titulo">` (`TITULO_DE_GRUPO`, sin título en `operacion`) y `<ul className="menu">`; cada `<li><Link href={ruta} aria-current=...>` lleva `aria-current="page"` si `usePathname()` es la ruta o empieza con `ruta + "/"`.
- `ArmazonCliente.tsx` (`"use client"`), el marco con el menú que se abre en pantallas chicas:

```tsx
export function ArmazonCliente({ marca, menu, barra, children }: PropiedadesArmazon) {
  const ruta = usePathname() ?? "";
  // El menú abierto vale solo en la ruta donde se abrió: al navegar se cierra sin necesidad de un efecto.
  const [abiertoEn, setAbiertoEn] = useState<string | null>(null);
  const abierto = abiertoEn === ruta;
  useEffect(() => {
    if (!abierto) return;
    const alTeclear = (evento: KeyboardEvent) => {
      if (evento.key === "Escape") setAbiertoEn(null);
    };
    document.addEventListener("keydown", alTeclear);
    return () => document.removeEventListener("keydown", alTeclear);
  }, [abierto]);
  return (
    <div className="app" data-menu={abierto ? "abierto" : "cerrado"}>
      <nav id="menu-principal" className="lateral" aria-label="Menú principal">
        {marca}
        {menu}
      </nav>
      {abierto ? <button type="button" className="velo" aria-label="Cerrar el menú" tabIndex={-1} onClick={() => setAbiertoEn(null)} /> : null}
      <div className="principal">
        <header className="barra">
          <button type="button" className="boton boton--secundario boton--pequeno boton-menu" aria-controls="menu-principal" aria-expanded={abierto}
            onClick={() => setAbiertoEn(abierto ? null : ruta)}>
            Menú
          </button>
          {barra}
        </header>
        <main id="contenido" tabIndex={-1} className="contenido">
          {children}
        </main>
      </div>
    </div>
  );
}
```

- `MarcoApp.tsx` (servidor): `<a className="saltar" href="#contenido">Saltar al contenido</a>` y `<ArmazonCliente marca={<Marca />} menu={<MenuLateral secciones={secciones.map(({ id, etiqueta, ruta, grupo }) => ({ id, etiqueta, ruta, grupo }))} />} barra={<BarraSuperior sesion avisos refrescoSegundos />}>{children}</ArmazonCliente>`.
- `EstadosDeEmpresa.tsx`: `ElegirEmpresa({ empresas })` (`<section aria-labelledby="elegir-empresa-titulo">`, `<h1 id=...>Elige con qué empresa quieres trabajar</h1>` y un `<form action={cambiarEmpresa}>` por empresa con `<input type="hidden" name="empresa_id" value>` y `<Boton type="submit" variante="secundario">{nombre_fantasia} · {rol}</Boton>`) y `EmpresaNoDisponible({ empresa })` (`<h1>Esta empresa no está disponible</h1>` y `<Aviso variante="atencion">La cuenta de {nombre} en Abasto {está suspendida | está programada para eliminarse}. Si tienes otra empresa, elígela en la barra superior.</Aviso>`).
- `InicioDeRol.tsx`: `<section aria-labelledby="inicio-titulo">` con `<h1 id="inicio-titulo">Hola, {primerNombre}</h1>` (solo `Hola` si no hay nombre), `<p className="sec">Eres {etiquetaDeRol(rol)} de {empresa}.</p>` y `<div className="tarjeta">` con `<p>{introduccion}</p>` y `<p className="sec">{proximo}</p>`.

`apps/web/src/componentes/legal/PaginaLegal.tsx` (servidor): `<article className="legal">` con `<h1>{titulo}</h1>`, `<p className="legal__vigencia">Versión {VERSION_LEGAL} · Vigente desde el {fechaLarga(FECHA_VIGENCIA)}</p>`, `<Aviso variante="info">{AVISO_TEXTO_DE_PRUEBA}</Aviso>`, el párrafo de introducción y, por sección, `<section id aria-labelledby>` con `<h2 id="<id>-titulo">`; un bloque `parrafo` es `<p>`, uno `lista` es `<ul>` y uno `tabla` es la `Tabla` de arriba con una columna por título (`celda: (fila) => fila[indice]`) y `clave: (fila) => fila.join("|")`.

`apps/web/src/componentes/ejemplos/Galeria.tsx` (`"use client"`): `<div className="galeria">` con `<h1>Componentes base</h1>`, un `Aviso` informativo ("Un aviso informativo.") y uno de error ("Un aviso de error."), un `Formulario` con `Campo` "Nombre de la empresa" (obligatorio, ayuda "Entre 2 y 80 caracteres.") y `Campo` "Contraseña" (`tipo="password"`), cuya acción local devuelve `estadoDeError` con el `ErrorApi` `{ codigo: "VALIDACION", mensaje: "Revisa los datos marcados.", campos: [{ campo: "nombre", codigo: "FUERA_DE_RANGO", mensaje: "Escribe entre 2 y 80 caracteres." }], ... }` si el nombre tiene menos de 2 caracteres y `estadoDeExito("Guardamos los cambios.")` si no; un `Boton` "Abrir diálogo" que abre un `Dialogo` "Confirma con tu contraseña" con "Para dar el rol Administrador."; y una `Tabla` "Sucursales de ejemplo" con las columnas Código, Nombre, Región y Usuarios (numérica) y dos filas, la segunda con el nombre largo "Sucursal Norte con un nombre bastante largo para probar el ancho".

Diseños y páginas de `apps/web/src/app/`:

- `layout.tsx` (raíz): igual que el de B0, pero el `<body>` es `{franja && <div className="franja">{franja}</div>}`, `<div className="pagina">{children}</div>` y `<Pie version={configuracion.version} />`; sin `<main>`.
- `page.tsx`: `export default function Raiz(): never { redirect("/inicio"); }`.
- `not-found.tsx` y `error.tsx`: lo mismo que hoy, dentro de `<main id="contenido" className="contenido contenido--angosto">` (el botón de `error.tsx` lleva `className="boton boton--primario"`).
- `(publico)/layout.tsx`: salto al contenido, `<header className="cabecera-publica">` con la marca (`<Link href="/" className="marca marca--clara" ...>`) y `<main id="contenido" tabIndex={-1} className="contenido contenido--angosto">{children}</main>`. Las tres páginas (`terminos`, `privacidad`, `subencargados`) exportan `metadata = { title: "<Nombre> · Abasto" }` y devuelven `<PaginaLegal documento={...} />`; no leen la sesión.
- `(app)/layout.tsx`:

```tsx
export default async function LayoutApp({ children }: { children: ReactNode }) {
  const sesion = await sesionActual();
  if (sesion === null) redirect("/entrar");
  if (sesion.terminos_pendientes) redirect("/terminos-pendientes");
  const empresa = sesion.empresa_activa;
  if (empresa === null && !sesion.usuario.es_super_admin && sesion.empresas.length === 0) redirect("/crear-empresa");

  const avisos = await contarNoLeidos();
  let contenido: ReactNode = children;
  if (empresa === null && !sesion.usuario.es_super_admin) contenido = <ElegirEmpresa empresas={sesion.empresas} />;
  else if (empresa !== null && empresa.estado !== "activa") contenido = <EmpresaNoDisponible empresa={empresa} />;

  return (
    <MarcoApp sesion={sesion} secciones={seccionesVisibles(sesion)} avisos={avisos} refrescoSegundos={CLAVES_WEB.avisos_refresco_segundos}>
      {contenido}
    </MarcoApp>
  );
}
```

- `(app)/inicio/page.tsx`: `metadata = { title: "Inicio · Abasto" }`; lee `sesionActual()`, manda a `/entrar` sin sesión y a `/plataforma` al super-admin, y devuelve `<Protegida accion="cuenta.propia">` con `<InicioDeRol nombre={sesion.usuario.nombre} empresa={empresa.nombre_fantasia} rol={empresa.rol} />` (nada si no hay empresa).
- `(app)/plataforma/page.tsx`: `metadata = { title: "Plataforma · Abasto" }` y `<Protegida accion="plataforma.panel"><h1>Panel de plataforma</h1><p>Aquí van a estar las secciones Empresas, Solicitudes, Alertas, Configuración y Auditoría. Llegan en la etapa B2.</p></Protegida>`.
- `ejemplos/armazon/[rol]/page.tsx`:

```tsx
const EJEMPLOS: Record<string, () => RespuestaSesion> = {
  administrador: () => sesionDe("administrador"),
  comprador: () => sesionDe("comprador"),
  encargado_sucursal: () => sesionDe("encargado_sucursal"),
  super_admin: () => sesionDe("super_admin"),
  administrador_con_dos_empresas: () => sesionConDosEmpresas("administrador"),
};

/** El marco autenticado con una sesión de ejemplo por rol, para probarlo en un navegador sin API. Solo existe en `local` y `ci`. */
export default async function EjemploDeArmazon({ params }: { params: Promise<{ rol: string }> }) {
  const { rol } = await params;
  const { ambiente } = leerConfiguracionWeb(process.env);
  const ejemplo = EJEMPLOS[rol];
  if ((ambiente !== "local" && ambiente !== "ci") || ejemplo === undefined) notFound();
  const sesion = ejemplo();
  return (
    <MarcoApp sesion={sesion} secciones={seccionesVisibles(sesion, { incluirNoDisponibles: true })} avisos={{ cantidad: 3, hayMas: false }} refrescoSegundos={CLAVES_WEB.avisos_refresco_segundos}>
      <Galeria />
    </MarcoApp>
  );
}
```

Texto legal, `apps/web/src/legal/` (D42; las pruebas fijan las frases que se repiten en las tablas de abajo):

`modelo.ts`:

```ts
import { CLAVES_WEB } from "../lib/claves_web";

export type BloqueLegal =
  | { tipo: "parrafo"; texto: string }
  | { tipo: "lista"; items: readonly string[] }
  | { tipo: "tabla"; titulo: string; columnas: readonly string[]; filas: readonly (readonly string[])[] };

export interface SeccionLegal {
  id: string;
  titulo: string;
  bloques: readonly BloqueLegal[];
}

export interface DocumentoLegal {
  titulo: string;
  introduccion: string;
  secciones: readonly SeccionLegal[];
}

/** Contacto de privacidad de la versión de prueba: una dirección sintética (C1). Se cambia por la real en B10, con la revisión legal. */
export const CORREO_PRIVACIDAD = "privacidad@abasto.test";

/** Versión de los términos y la política: es `terminos_version_vigente` de la semilla (01 RF-PLAT-007). */
export const VERSION_LEGAL: string = CLAVES_WEB.terminos_version_vigente;

/** Desde cuándo rige el texto de esta versión. Se cambia junto con la versión cuando cambia el texto. */
export const FECHA_VIGENCIA = "2026-11-02";

const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

/** `2026-11-02` → `2 de noviembre de 2026`. */
export function fechaLarga(fechaIso: string): string {
  const [anio, mes, dia] = fechaIso.split("-").map(Number);
  return `${dia} de ${MESES[(mes ?? 1) - 1]} de ${anio}`;
}

export const AVISO_TEXTO_DE_PRUEBA =
  "Este es el texto de la versión de prueba de Abasto: todavía no tiene revisión legal y no se atiende a clientes reales.";
```

`terminos.ts` exporta `TERMINOS: DocumentoLegal` con título `Términos de servicio`, la introducción "Estos términos regulan el uso de Abasto, el servicio que dice a las pymes de Chile qué comprar, cuánto y cuándo." y estas diez secciones (`id`, título y texto):

| `id` | Título | Texto |
|---|---|---|
| `servicio` | Qué es Abasto | Abasto usa las ventas y el stock de tu empresa para sugerir qué comprar, cuánto y cuándo. Esta es una versión de prueba. |
| `cuenta` | Tu cuenta | Cada persona usa su propia cuenta, con su correo y una contraseña o con Google. No compartas tu contraseña: eres responsable de lo que se haga con tu cuenta. Puedes pedir la baja de tu cuenta cuando quieras desde Perfil. |
| `empresas` | Empresas y equipo | Quien crea una empresa queda como su Administrador. El Administrador invita a su equipo, elige el rol de cada persona (Administrador, Comprador o Encargado de sucursal) y responde por quién accede a los datos de su empresa. Cada empresa ve solo sus propios datos. |
| `planes` | Planes y límites | El plan Gratis tiene límites de sucursales, usuarios y productos. Cuando llegas a un límite, Abasto te avisa y no te deja pasar de él. El plan Pago se acuerda con el equipo de Abasto. |
| `datos` | Tus datos | Los datos que cargas son de tu empresa. Abasto los usa solo para prestarte el servicio, no los vende y no los usa para entrenar modelos. La política de privacidad explica qué datos guardamos, por cuánto tiempo y con qué proveedores. |
| `uso` | Uso aceptable | No uses Abasto para fines ilícitos, para acceder a datos de otras empresas ni para dañar o sobrecargar el servicio. |
| `disponibilidad` | Disponibilidad | Esta es una versión de prueba: puede tener fallas, cambios y pausas por mantención, y no garantiza continuidad. |
| `baja` | Baja de una empresa | `` `El Administrador puede pedir el borrado de su empresa. La empresa queda sin acceso y se borra definitivamente a los ${CLAVES_WEB.eliminacion_gracia_dias_corridos} días corridos del pedido; hasta entonces se puede cancelar.` `` |
| `cambios` | Cambios en estos términos | Si cambiamos estos términos o la política de privacidad, publicamos la versión nueva en esta página y te pedimos aceptarla en tu siguiente ingreso, antes de seguir usando Abasto. |
| `contacto` | Ley aplicable y contacto | `` `Estos términos se rigen por las leyes de Chile. Para consultas, escribe a ${CORREO_PRIVACIDAD}.` `` |

`subencargados.ts` exporta `PAIS_DE_LOS_SUBENCARGADOS = "Estados Unidos"`, `SUBENCARGADOS: readonly (readonly [string, string, string])[]` (proveedor, para qué, qué datos) y `SUBENCARGADOS_DOCUMENTO` (título `Subencargados`, introducción "Estos son los proveedores que procesan datos por encargo de Abasto, qué datos procesa cada uno y en qué país.", una sección `lista` con la tabla `Subencargados de Abasto` de columnas Proveedor, Para qué, Qué datos procesa y País, y una sección `cambios` "Cómo te avisamos si cambian" con "Si agregamos o cambiamos un proveedor, actualizamos esta página y avisamos a los Administradores de cada empresa con anticipación. Pueden oponerse y descargar sus datos."). La palabra "Estados Unidos" aparece solo en la columna País (la prueba cuenta 7). Las filas:

| Proveedor | Para qué | Qué datos procesa |
|---|---|---|
| Supabase | Base de datos | Todos los datos de las cuentas y de las empresas |
| Vercel | Alojamiento de la web | Las páginas que ves, direcciones IP y registros de solicitudes |
| Render | Alojamiento de la API y del trabajador | Los datos de la empresa mientras se procesan, y registros sin contenido de negocio |
| Anthropic | Modelo de lenguaje de Abastin | El texto de tus conversaciones con Abastin y los datos de la empresa que se usen para responder |
| Resend | Envío de correo | Nombre y correo de quien recibe el correo, y el contenido del correo |
| Sentry | Monitoreo de errores | Códigos de error e identificadores, sin datos personales ni de negocio |
| AWS (respaldo) | Copias de respaldo externas | Una copia de la base de datos |

`privacidad.ts` exporta `DATO_DE_RETENCION: Record<string, string>`, `textoDePlazo(clave: ClaveWeb): string` y `PRIVACIDAD: DocumentoLegal`. `textoDePlazo` devuelve `` `${CLAVES_WEB[clave]} ${unidad}` `` con la unidad según el sufijo (`_dias_corridos` → `días corridos`, `_meses` → `meses`, `_anios` → `años`) y lanza `Error` si el sufijo no es ninguno. Los 19 textos de `DATO_DE_RETENCION`:

| Clave | Dato |
|---|---|
| `retencion_archivo_original_dias_corridos` | Archivos originales de cargas aceptadas o reemplazadas |
| `retencion_archivo_rechazado_dias_corridos` | Archivos de cargas rechazadas o descartadas |
| `retencion_hechos_reemplazados_dias_corridos` | Ventas y stock de una carga reemplazada |
| `retencion_hechos_meses` | Ventas, stock y comprometido |
| `retencion_resultado_dias_corridos` | Números de cada cálculo diario |
| `retencion_explicacion_dias_corridos` | Explicación paso a paso de cada cálculo |
| `retencion_corrida_auxiliar_dias_corridos` | Resultados de cálculos de prueba, fallidos o que no son los del día |
| `retencion_foto_mensual_meses` | Foto mensual de los resultados |
| `retencion_clasificacion_meses` | Clasificación de productos |
| `retencion_conversacion_dias_corridos` | Contenido de las conversaciones con Abastin |
| `retencion_exportacion_dias_corridos` | Exportaciones |
| `retencion_auditoria_meses` | Registro de auditoría |
| `retencion_invitacion_dias_corridos` | Correo de una invitación terminada |
| `retencion_solicitud_plan_pago_meses` | Datos de contacto de una solicitud de plan terminada |
| `retencion_envio_correo_meses` | Registro de correos enviados |
| `retencion_sesion_vencida_dias_corridos` | Sesiones y verificaciones vencidas |
| `retencion_trabajo_cola_dias_corridos` | Trabajos terminados de la cola |
| `retencion_incidente_anios` | Registro de incidentes de seguridad |
| `retencion_respaldo_dias_corridos` | Copias de respaldo externas |

`PRIVACIDAD` tiene el título `Política de privacidad`, la introducción "Esta política explica qué datos personales guarda Abasto, para qué, por cuánto tiempo y con quién los comparte." y estas once secciones, en este orden (las frases entre comillas las fijan las pruebas):

| `id` | Título | Contenido |
|---|---|---|
| `responsable` | Quién es el responsable | Un párrafo: `` `Responsable: el equipo de Abasto (versión de prueba). Correo de contacto de privacidad: ${CORREO_PRIVACIDAD} (dirección de prueba). Cuando Abasto atienda a clientes reales, aquí aparecerán los datos del responsable.` `` |
| `finalidades` | Para qué usamos tus datos | Una lista: "Crear y proteger tu cuenta.", "Identificar a las personas de cada empresa y darles el acceso que les corresponde.", "Avisarte de lo que pasa en tu empresa.", "Registrar quién hizo qué, para que la empresa pueda revisarlo.", "Enviarte los correos necesarios del servicio.", "Investigar incidentes de seguridad." |
| `datos` | Qué datos guardamos | La tabla `Datos personales que guarda Abasto` (columnas Dato, De quién, Para qué, Por cuánto tiempo) con seis filas: (1) "Correo y nombre", Tú, "Identificarte y avisarte", "Mientras exista tu cuenta"; (2) "Contraseña (solo su huella cifrada) y vínculo con Google", Tú, "Comprobar que eres tú", "Mientras exista tu cuenta"; (3) "Dirección IP y navegador de cada sesión", Tú, "Mostrarte y cerrar tus sesiones", `` `La vigencia de la sesión más ${textoDePlazo("retencion_sesion_vencida_dias_corridos")}` ``; (4) "Dirección IP en acciones de seguridad", Tú, "Investigar incidentes", `textoDePlazo("retencion_auditoria_meses")`; (5) "Correo de la persona invitada", "Persona invitada", "Enviar y aceptar la invitación", `` `Se reemplaza por un valor anónimo a los ${textoDePlazo("retencion_invitacion_dias_corridos")} de quedar aceptada, vencida o revocada` ``; (6) "Nombre, correo y teléfono de contacto", "Quien pide el plan Pago", "Agendar y seguir la solicitud", `` `${textoDePlazo("retencion_solicitud_plan_pago_meses")} desde que la solicitud termina` ``. Después un párrafo: "Los datos de tu empresa (ventas, stock, productos y proveedores) los guardamos solo para prestarte el servicio, por los plazos de la sección siguiente." |
| `plazos` | Cuánto tiempo los guardamos | La tabla `Plazos de conservación` (columnas Dato y Plazo) con una fila `[DATO_DE_RETENCION[clave], textoDePlazo(clave)]` por cada `clavesDeRetencion()`, y el párrafo "Lo demás (productos, proveedores, órdenes de compra, recepciones, traslados y registros de carga) se conserva mientras exista la empresa y se borra con ella." |
| `proveedores` | Con quién compartimos los datos | "Usamos los proveedores de la lista de subencargados, cada uno con su país. No vendemos tus datos." |
| `transferencia` | Transferencia a Estados Unidos | "Guardamos y procesamos los datos en Estados Unidos (costa este). Cada proveedor trata los datos según un acuerdo de tratamiento de datos que Abasto acepta antes de atender a clientes reales." |
| `derechos` | Tus derechos | `` `Puedes ver, corregir y borrar tus datos. Desde Perfil puedes corregir tu nombre y pedir la baja de tu cuenta. Para descargar tus datos o ejercer otro derecho, escribe a ${CORREO_PRIVACIDAD}; respondemos en un máximo de ${CLAVES_WEB.derechos_respuesta_dias_corridos} días corridos. Si tu solicitud trata de datos de clientes o proveedores de una empresa, la derivamos a esa empresa, que es la responsable.` `` |
| `seguridad` | Cómo protegemos tus datos | Una lista: "Las contraseñas se guardan solo como una huella cifrada.", "Cada empresa ve únicamente sus propios datos, y cada persona solo lo que su rol permite.", "Todo viaja cifrado entre tu navegador y Abasto.", "Las acciones importantes quedan registradas en la auditoría de la empresa.", "Las sesiones vencen y puedes cerrarlas.", "Hacemos copias de respaldo." |
| `vulneraciones` | Si hay una vulneración de seguridad | `` `Si confirmamos una vulneración que afecte datos personales con riesgo razonable para sus titulares, avisamos a los Administradores de las empresas afectadas, por correo y dentro de Abasto, en un máximo de ${CLAVES_WEB.incidente_aviso_empresas_horas} horas: qué pasó, cuándo, qué datos, qué hicimos y a quién contactar.` `` |
| `despues_del_borrado` | Qué queda fuera de Abasto después de un borrado | `` `Al borrar una empresa o una cuenta quedan fuera de Abasto los registros del correo transaccional (por el plazo de ese proveedor), los eventos del monitoreo con identificadores, los registros del servidor y lo que conserve el proveedor del modelo de lenguaje. Las copias de respaldo con esos datos vencen a más tardar a los ${CLAVES_WEB.retencion_respaldo_dias_corridos} días corridos.` `` |
| `cambios` | Cómo te avisamos de los cambios | `` `Publicamos cada versión nueva en esta página y te pedimos aceptarla en tu siguiente ingreso. Si agregamos o cambiamos un proveedor, avisamos a los Administradores con al menos ${CLAVES_WEB.subencargado_aviso_dias_corridos} días corridos de anticipación; pueden oponerse y descargar sus datos.` `` |

Por último, `pruebas_e2e/pruebas/base.spec.ts`: las dos líneas `page.goto("/")` pasan a `page.goto("/terminos")`.

- [ ] **Step 7: Ver que pasan las pruebas de Vitest y de calidad**

Run: `uv run python -m abasto_api.claves_web exportar && npm run prueba -w apps/web -- src/componentes src/legal src/app src/lib/menu.test.ts src/lib/avisos.test.ts src/lib/formulario.test.ts src/lib/claves_web.test.ts src/lib/empresa_activa.test.ts src/lib/servidor.test.ts && npm run prueba -w apps/web && npm run lint -w apps/web && npm run tipos -w apps/web && uv run pytest apps/api/pruebas/calidad/test_claves_web.py -v && uv run ruff format --check . && uv run ruff check . && uv run mypy`
Expected: la primera corrida de Vitest `Test Files  15 passed (15)` y `Tests  98 passed (98)` (92 nuevas y 6 de B0: 2 de `error.dom.test.ts` y 4 de `layout.test.ts`) con `Type Errors  no errors`; después la suite completa de la web en verde; ESLint y `tsc` sin errores; `5 passed` en pytest; ruff y mypy sin cambios. Las 92 nuevas son: `menu.test.ts` 14, `armazon.test.tsx` 26, `legales.test.tsx` 12, `estilos.test.ts` 7, `componentes.dom.test.tsx` 6, `servidor.test.ts` 7, `campana.dom.test.tsx` 3, `empresa_activa.test.ts` 3, `avisos.test.ts` 4, `formulario.test.ts` 4, `claves_web.test.ts` 1, `page.test.ts` 1, `ejemplos/armazon/[rol]/page.test.tsx` 2 y 2 nuevas en `layout.test.ts`. Si `lib/api.ts` o `lib/auth/servidor.ts` de la Tarea 14 no exportan lo que dice D40, lo único que se toca es `sesion_servidor.ts`, `avisos_servidor.ts` y `empresa_activa.ts`, junto con los dos archivos de prueba que los simulan.

- [ ] **Step 8: Recorrido en el navegador a 1.280 y 360 px**

Run: `npm run build -w apps/web && PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright" ABASTO_AMBIENTE=ci ABASTO_VERSION=$(git rev-parse HEAD) ABASTO_ESQUEMA_ESPERADO=$(uv run python -c "from abasto_api.bd.revision import cabeza_esperada; print(cabeza_esperada())") API_URL=http://127.0.0.1:8000 npx --no-install playwright test -c pruebas_e2e`
Expected: `✓ Compiled successfully` en la construcción (las rutas `/terminos`, `/privacidad`, `/subencargados`, `/inicio`, `/plataforma`, `/api/avisos/no-leidos` y `/ejemplos/armazon/[rol]` en la lista) y `112 passed` y `2 skipped` en Playwright: los 12 casos de `base.spec.ts` (4 por navegador) y los 102 de `armazon.spec.ts` (34 por navegador, con 2 de teclado que se saltan en WebKit).

Mirada humana, una vez, con la maqueta al lado: `ABASTO_AMBIENTE=local ABASTO_VERSION=local npm run dev -w apps/web` y abrir `http://localhost:3000/ejemplos/armazon/administrador`, `.../comprador`, `.../encargado_sucursal` y `.../administrador_con_dos_empresas` a 1.280 px y a 360 px (con las herramientas del navegador), y `http://localhost:3000/terminos`, `/privacidad` y `/subencargados`. Se revisa que el azul petróleo, la crema, el ámbar solo en la franja y en el número de la campana, el menú de cada rol y el pie con las tres páginas legales se vean como en la maqueta (`C:\Users\ignac\OneDrive\Documentos\ABASTO\maqueta-abasto\index.html`).

- [ ] **Step 9: Verificación completa**

Run: `uv run python -m infra.ci.verificar_local`
Expected: todo en verde, incluida la prueba de contrato (esta tarea no cambia el contrato de la API) y la de estructura (`claves_web.py` queda en `abasto_api`). Antes de unir a `main` (D30), la rama va al día con `main` y esta orden vuelve a correr. La prueba de punta a punta con sesiones reales (registrarse, crear la empresa y ver el marco con la empresa activa) es de las Tareas 16 y 18; aquí el cableado con la sesión de la API se prueba con la sesión simulada.

- [ ] **Step 10: Commit**

```bash
git add apps/web/src apps/api/src/abasto_api/claves_web.py apps/api/pruebas/calidad/test_claves_web.py pruebas_e2e/pruebas
git commit -m "feat(web): armazón visual, menú por rol, aviso de permiso y páginas legales"
```
