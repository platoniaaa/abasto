// Monitoreo de errores y código de referencia de cada solicitud (06 RF-OPS-003 y RF-OPS-004).
//
// Este módulo solo importa tipos de Sentry: lo cargan el proxy y las pruebas, que no deben arrastrar el SDK.

import type { Breadcrumb, ErrorEvent, init } from "@sentry/nextjs";

import type { Ambiente } from "./ambiente";

/** Cabecera que lleva el código de la solicitud desde la web hasta la API y los trabajos (06 RF-OPS-004.CA2). */
export const CABECERA_SOLICITUD = "X-Abasto-Solicitud";

/** `<meta>` con que `layout.tsx` publica el código de la solicitud en curso; lo leen `error.tsx` y `etiquetarSolicitud`. */
export const META_SOLICITUD = "abasto-solicitud";

/** Muestreo de trazas: 10 % en producción y 100 % en el resto (06 RF-OPS-003.CA3, [PROPUESTA]). */
const TASA_TRAZAS_PRODUCCION = 0.1;
const TASA_TRAZAS_OTROS_AMBIENTES = 1;

const FORMA_SOLICITUD = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

/**
 * Código de la solicitud que el proxy puso en la petición, para etiquetar los errores del servidor, que no tienen
 * documento. `null` si falta o no es un UUID versión 4. Next.js entrega los nombres de las cabeceras en minúsculas.
 */
export function solicitudDeCabeceras(cabeceras: Record<string, string | string[] | undefined>): string | null {
  const valor = cabeceras[CABECERA_SOLICITUD.toLowerCase()];
  const codigo = Array.isArray(valor) ? valor[0] : valor;
  return codigo !== undefined && FORMA_SOLICITUD.test(codigo) ? codigo : null;
}

/** Código nuevo para una solicitud: un UUID versión 4. */
export function nuevaSolicitud(): string {
  return crypto.randomUUID();
}

/** Mensaje que ve la persona cuando una pantalla falla (06 RF-OPS-003.CA4). */
export function mensajeError(solicitudId: string): string {
  return `Algo falló de nuestro lado. Código de referencia: ${solicitudId}.`;
}

/** Código de la solicitud que el servidor publicó en el documento, o `null` si no hay. */
export function leerSolicitud(documento: ParentNode): string | null {
  const codigo = documento.querySelector<HTMLMetaElement>(`meta[name="${META_SOLICITUD}"]`)?.content;
  return codigo ? codigo : null;
}

function esNodoPadre(candidato: unknown): candidato is ParentNode {
  return typeof candidato === "object" && candidato !== null && typeof (candidato as ParentNode).querySelector === "function";
}

/**
 * `beforeSend` del monitoreo: fija la etiqueta `solicitud_id` con el código que muestra la pantalla, para que
 * la persona y quien revisa el evento hablen del mismo código. Sentry llama a `beforeSend(evento, pista)`: si el
 * segundo argumento no es un documento, se usa el del navegador, y en el servidor, que no tiene documento, el
 * evento pasa sin cambios.
 */
export function etiquetarSolicitud(evento: ErrorEvent, documento?: unknown): ErrorEvent {
  const donde = esNodoPadre(documento) ? documento : typeof document === "undefined" ? undefined : document;
  const solicitud = donde ? leerSolicitud(donde) : null;
  if (solicitud) evento.tags = { ...evento.tags, solicitud_id: solicitud };
  return evento;
}

// --- Filtro de datos personales (06 RF-OPS-003.CA2; RF-SEG-025.CA4 prohíbe datos personales en el monitoreo) ---
//
// Sentry llama a `beforeSend` con el evento ya armado, así que este es el último punto donde se puede quitar lo que
// no debe salir. `dataCollection` ya apaga cookies, cabeceras, cuerpos y consultas en el origen; esto cubre lo que
// el SDK no sabe: el texto de las excepciones y de los mensajes, que puede traer un correo, un RUT o un teléfono.

type Objeto = Record<string, unknown>;
/** Evento de una transacción: el SDK no exporta su tipo, así que se toma de `beforeSendTransaction`. */
type TransactionEvent = Parameters<NonNullable<NonNullable<Parameters<typeof init>[0]>["beforeSendTransaction"]>>[0];
type Vistos = WeakMap<object, unknown>;

/** Etiquetas que un evento puede llevar (06 RF-OPS-003.CA2); `trabajo` no aplica a la web. */
const ETIQUETAS_PERMITIDAS: ReadonlySet<string> = new Set(["empresa_id", "usuario_id", "solicitud_id", "ruta"]);

/** Campos de la solicitud que un evento puede llevar: sin cookies, cabeceras, consulta ni cuerpo. */
const CAMPOS_DE_SOLICITUD: ReadonlySet<string> = new Set(["url", "method"]);

/** Campos que el SDK arma por su cuenta y que no llevan texto de la persona: pasan sin tocarse, con su referencia. */
const CLAVES_SIN_TOCAR: ReadonlySet<string> = new Set(["type", "sdk", "sdkProcessingMetadata", "modules", "debug_meta"]);

/** Claves que no deben salir en ningún lugar del evento (también dentro de migas de pan y de contextos de trazas). */
const CLAVES_PROHIBIDAS: ReadonlySet<string> = new Set([
  "authorization",
  "cookie",
  "cookies",
  "set-cookie",
  "query_string",
  "http.query",
  "url.query",
]);

const FORMA_UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Un código de error: mayúsculas, dígitos y `_ . -` (`ECONNREFUSED`, `ACCESO_DENEGADO`). */
const FORMA_CODIGO = /^[A-Z][A-Z0-9_.-]{1,63}$/;

// Los límites impiden que un identificador, un UUID o una marca de tiempo se lea como dato personal, y mantienen
// lineal el costo de recorrer textos largos.
const SIN_LETRA_NI_DIGITO_ANTES = String.raw`(?<![\p{L}\p{N}_])`;
const SIN_LETRA_NI_DIGITO_DESPUES = String.raw`(?![\p{L}\p{N}_])`;

const CORREO = /(?<![\p{L}\p{N}._%+-])[\p{L}\p{N}._%+-]+(?:@|%40)[\p{L}\p{N}-]+(?:\.[\p{L}\p{N}-]+)+/gu;

/** RUT chileno con guion y dígito verificador, con o sin puntos: `12.345.678-5`, `12345678-K`. */
const RUT = new RegExp(
  `${SIN_LETRA_NI_DIGITO_ANTES}\\d{1,2}\\.?\\d{3}\\.?\\d{3}-[\\dkK]${SIN_LETRA_NI_DIGITO_DESPUES}`,
  "gu",
);

/**
 * Teléfono internacional (`+56 9 1234 5678`) o chileno de 9 dígitos: móvil (`912345678`, `9 1234 5678`), fijo con
 * código de área (`22 123 4567`, `(22) 123 4567`) y fijo de Santiago (`2 2123 4567`).
 */
const TELEFONO = new RegExp(
  SIN_LETRA_NI_DIGITO_ANTES +
    "(?:" +
    [
      String.raw`\+\d{1,3}(?:[\s.-]?\d){7,12}`,
      String.raw`9[\s.-]?\d{4}[\s.-]?\d{4}`,
      String.raw`\(?[2-7]\d\)?[\s.-]?\d{3}[\s.-]?\d{4}`,
      String.raw`2[\s.-]?\d{4}[\s.-]?\d{4}`,
    ].join("|") +
    ")" +
    SIN_LETRA_NI_DIGITO_DESPUES,
  "gu",
);

/** Dirección con esquema dentro de un texto: se conserva hasta antes de la consulta o el fragmento. */
// La consulta es opcional para que el recorrido no vuelva a empezar en cada dirección sin consulta (costo cuadrático).
const DIRECCION_EN_TEXTO = /(?<![a-z0-9+.-])([a-z][a-z0-9+.-]*:\/\/[^\s?#]*)(?:[?#]\S*)?/gi;

/** Ruta que ocupa todo el texto (`/clientes?q=Ana`): se conserva hasta antes de la consulta o el fragmento. */
const RUTA_CON_CONSULTA = /^(\/[^\s?#]*)[?#]\S*$/;

/** Ruta con consulta dentro de un texto (`GET /correo/baja?token=…`): parte al inicio o tras un espacio, comilla o paréntesis. */
const RUTA_EN_TEXTO = /(?<![^\s"'(])(\/[^\s?#"']*)[?#][^\s"']*/g;

/**
 * Rutas cuyo segmento siguiente es un token que sirve a quien lo tenga: la invitación, la aprobación de una orden, su «Ahora no», el pedido del proveedor y
 * el restablecimiento de Better Auth. También con las barras codificadas (`%2F`). `/entrar/proveedor/google` no lleva token.
 */
const RUTA_CON_TOKEN =
  /(?<!\/entrar|%2Fentrar)((?:\/|%2F)(?:invitacion|aprobar|ahora-no|ajustar|proveedor|reset-password)(?:\/|%2F))(?!\[)(?:(?!%2F|%3F|%26)[^\s/?#"'&<>()])+/gi;

/** `token=…` en una consulta suelta o codificada. */
const CONSULTA_CON_TOKEN = /(token(?:=|%3D))(?!\[)(?:(?!%26)[^\s&#"'<>])+/gi;

/** Los enlaces con token, sin el token. */
function ocultarTokens(texto: string): string {
  return texto.replace(RUTA_CON_TOKEN, "$1[token]").replace(CONSULTA_CON_TOKEN, "$1[token]");
}

/**
 * Texto sin datos personales ni tokens: corta la consulta y el fragmento de las direcciones y reemplaza por `[correo]`,
 * `[rut]` o `[telefono]` todo valor con esa forma. Los números no se tocan (marcas de tiempo, contadores).
 */
export function enmascararTexto(texto: string): string {
  const sinConsultas = texto.replace(DIRECCION_EN_TEXTO, "$1").replace(RUTA_CON_CONSULTA, "$1").replace(RUTA_EN_TEXTO, "$1");
  return ocultarTokens(sinConsultas)
    .replace(CORREO, "[correo]")
    .replace(RUT, "[rut]")
    .replace(TELEFONO, "[telefono]");
}

function esObjeto(valor: unknown): valor is Objeto {
  return typeof valor === "object" && valor !== null && !Array.isArray(valor);
}

/** Copia de `valor` con todo texto enmascarado y sin las claves prohibidas; respeta las referencias circulares. */
function limpiarValor(valor: unknown, vistos: Vistos): unknown {
  if (typeof valor === "string") return enmascararTexto(valor);
  if (typeof valor !== "object" || valor === null) return valor;
  const yaLimpio = vistos.get(valor);
  if (yaLimpio !== undefined) return yaLimpio;
  if (Array.isArray(valor)) {
    const lista: unknown[] = [];
    vistos.set(valor, lista);
    for (const elemento of valor) lista.push(limpiarValor(elemento, vistos));
    return lista;
  }
  const copia: Objeto = {};
  vistos.set(valor, copia);
  for (const [clave, contenido] of Object.entries(valor)) {
    if (!CLAVES_PROHIBIDAS.has(clave.toLowerCase())) copia[clave] = limpiarValor(contenido, vistos);
  }
  return copia;
}

function soloCampos(objeto: Objeto, permitidos: ReadonlySet<string>): Objeto {
  return Object.fromEntries(Object.entries(objeto).filter(([campo]) => permitidos.has(campo)));
}

/** De la solicitud quedan `url` y `method`, sin consulta ni fragmento: las cookies, las cabeceras y el cuerpo salen. */
function limpiarSolicitud(solicitud: unknown, vistos: Vistos): unknown {
  return limpiarValor(esObjeto(solicitud) ? soloCampos(solicitud, CAMPOS_DE_SOLICITUD) : solicitud, vistos);
}

/** Del usuario solo queda su id, y solo si es un UUID: el correo, el nombre y la IP salen. */
function limpiarUsuario(usuario: unknown): unknown {
  const id = esObjeto(usuario) ? usuario.id : undefined;
  return typeof id === "string" && FORMA_UUID.test(id) ? { id } : undefined;
}

/** De las etiquetas quedan las permitidas; `usuario_id` solo si es un UUID. */
function limpiarEtiquetas(etiquetas: unknown, vistos: Vistos): unknown {
  if (!esObjeto(etiquetas)) return undefined;
  const permitidas = soloCampos(etiquetas, ETIQUETAS_PERMITIDAS);
  const usuario = permitidas.usuario_id;
  if (usuario !== undefined && !(typeof usuario === "string" && FORMA_UUID.test(usuario))) delete permitidas.usuario_id;
  return Object.keys(permitidas).length > 0 ? limpiarValor(permitidas, vistos) : undefined;
}

/** Código de la excepción: `codigo` o `code` en `mechanism.data`, si tiene la forma de un código. */
function codigoDeExcepcion(excepcion: Objeto): string | null {
  const datos = esObjeto(excepcion.mechanism) && esObjeto(excepcion.mechanism.data) ? excepcion.mechanism.data : {};
  const codigo = [datos.codigo, datos.code].find((candidato) => typeof candidato === "string" && FORMA_CODIGO.test(candidato));
  return typeof codigo === "string" ? codigo : null;
}

/** Un archivo de código, sin consulta ni fragmento. Sus carpetas se llaman como las rutas (`…/invitacion/acciones.ts`) y no llevan token. */
const ARCHIVO_DE_CODIGO = /^[^?#]*\.(?:[cm]?js|jsx|tsx?)$/i;

/**
 * La traza no cambia, salvo el token que traiga la dirección de un marco (un guion en línea lleva la de la página). La ruta de un archivo
 * de código queda entera: con ella Sentry encuentra su mapa.
 */
function limpiarTraza(traza: unknown): unknown {
  if (!esObjeto(traza) || !Array.isArray(traza.frames)) return traza;
  const limpiarMarco = (marco: unknown) =>
    esObjeto(marco) ? Object.fromEntries(Object.entries(marco).map(([campo, v]) => [campo, typeof v === "string" && !ARCHIVO_DE_CODIGO.test(v) ? ocultarTokens(v) : v])) : marco;
  return { ...traza, frames: traza.frames.map(limpiarMarco) };
}

/** Una excepción con el texto reemplazado por su tipo y su código (`TypeError`, `Error [ACCESO_DENEGADO]`); la traza se conserva. */
function limpiarExcepcion(excepcion: unknown, vistos: Vistos): unknown {
  if (!esObjeto(excepcion)) return limpiarValor(excepcion, vistos);
  const { stacktrace, ...resto } = excepcion;
  const tipo = typeof resto.type === "string" && resto.type !== "" ? enmascararTexto(resto.type) : "Error";
  const codigo = codigoDeExcepcion(resto);
  const texto = typeof resto.value === "string" ? { value: codigo ? `${tipo} [${codigo}]` : tipo } : {};
  return { ...(limpiarValor({ ...resto, ...texto }, vistos) as Objeto), ...(stacktrace !== undefined && { stacktrace: limpiarTraza(stacktrace) }) };
}

function limpiarExcepciones(excepciones: unknown, vistos: Vistos): unknown {
  if (!esObjeto(excepciones) || !Array.isArray(excepciones.values)) return limpiarValor(excepciones, vistos);
  const { values, ...resto } = excepciones;
  return { ...(limpiarValor(resto, vistos) as Objeto), values: values.map((excepcion: unknown) => limpiarExcepcion(excepcion, vistos)) };
}

const LIMPIEZA_POR_CLAVE: ReadonlyMap<string, (valor: unknown, vistos: Vistos) => unknown> = new Map([
  ["request", limpiarSolicitud],
  ["user", limpiarUsuario],
  ["tags", limpiarEtiquetas],
  ["exception", limpiarExcepciones],
]);

/**
 * Filtro de datos personales del monitoreo de la web (06 RF-OPS-003.CA2): devuelve una copia del evento en que
 *
 * - los enlaces con token (invitación, aprobación, proveedor, restablecimiento) salen sin el token;
 * - la solicitud conserva solo `url` y `method`, y la consulta y el fragmento de toda dirección salen (también las
 *   claves de cookies y de autorización);
 * - todo texto (mensaje, migas de pan, extra, contextos, etiquetas) sale con los correos, RUT y teléfonos enmascarados;
 * - el texto de cada excepción es su tipo y, si existe, su código; la traza de pila se conserva;
 * - `user` solo lleva `id` (UUID) y las etiquetas solo `empresa_id`, `usuario_id`, `solicitud_id` y `ruta`.
 *
 * No modifica el evento recibido.
 */
export function limpiarEventoWeb<T extends ErrorEvent | TransactionEvent>(evento: T): T {
  const vistos: Vistos = new WeakMap();
  const limpio: Objeto = {};
  for (const [clave, contenido] of Object.entries(evento)) {
    const valor = CLAVES_SIN_TOCAR.has(clave) ? contenido : (LIMPIEZA_POR_CLAVE.get(clave) ?? limpiarValor)(contenido, vistos);
    if (valor !== undefined) limpio[clave] = valor;
  }
  return limpio as unknown as T;
}

/** Claves de un tramo que identifican la traza y el tiempo, no a una persona: pasan sin tocarse. */
const CLAVES_DE_TRAMO_SIN_TOCAR: ReadonlySet<string> = new Set([
  "trace_id",
  "span_id",
  "parent_span_id",
  "start_timestamp",
  "end_timestamp",
  "status",
  "is_segment",
]);

/**
 * `beforeSendSpan` de la web (tramos sueltos del SDK 11): enmascara el nombre y los atributos, que pueden traer
 * rutas, direcciones y textos con datos personales, y quita las claves prohibidas. No modifica el tramo recibido.
 */
export function limpiarTramoWeb<T extends object>(tramo: T): T {
  const vistos: Vistos = new WeakMap();
  const limpio: Objeto = {};
  for (const [clave, contenido] of Object.entries(tramo)) {
    limpio[clave] = CLAVES_DE_TRAMO_SIN_TOCAR.has(clave) ? contenido : limpiarValor(contenido, vistos);
  }
  return limpio as T;
}

type PeticionConError = { path: string; method: string; headers: Record<string, string | string[] | undefined> };

/**
 * La petición de `onRequestError` antes de dársela al SDK: la ruta sin consulta ni token y, de las cabeceras, solo el código de la solicitud
 * (el referer, las cookies y el estado del enrutador de Next.js traen la ruta completa).
 */
export function peticionSinDatos<T extends PeticionConError>(peticion: T): T {
  const nombre = CABECERA_SOLICITUD.toLowerCase();
  const solicitud = peticion.headers[nombre];
  return { ...peticion, path: enmascararTexto(peticion.path), headers: solicitud === undefined ? {} : { [nombre]: solicitud } };
}

/** `beforeSend` de la web: etiqueta el evento con el código de la solicitud y, al final, le quita los datos personales. */
export function antesDeEnviarWeb(evento: ErrorEvent, pista?: unknown): ErrorEvent {
  return limpiarEventoWeb(etiquetarSolicitud(evento, pista));
}

/**
 * `beforeBreadcrumb` de la web: descarta las migas de la consola (`console`) y de los clics y teclas (`ui.*`). La consola
 * puede traer el nombre de un producto, un proveedor o una empresa, y el selector de un clic trae `aria-label`, `title` o
 * `name`: el filtro del evento reconoce correos, RUT y teléfonos, pero no un nombre comercial (06 RF-OPS-003.CA2). Quedan
 * las de navegación y de peticiones, que `limpiarEventoWeb` deja sin consulta ni token.
 */
export function migaPermitida(miga: Breadcrumb): Breadcrumb | null {
  const categoria = miga.category ?? "";
  return categoria === "console" || categoria === "ui" || categoria.startsWith("ui.") ? null : miga;
}

/** Origen al que el SDK envía los eventos de un DSN, que `connect-src` debe permitir. `null` si el DSN falta o no es válido. */
export function origenDeEnvio(dsn: string | null | undefined): string | null {
  if (!dsn) return null;
  try {
    const direccion = new URL(dsn);
    return ["http:", "https:"].includes(direccion.protocol) ? direccion.origin : null;
  } catch {
    return null;
  }
}

/**
 * Opciones de `Sentry.init` para la web: las del SDK, de modo que `tsc` revisa cada clave (también las de
 * `dataCollection`) y quien llama a `init` no necesita convertirlas. `sendDefaultPii` ya no es una opción de la
 * versión 11 del SDK, pero se declara porque la ficha lo exige y las versiones anteriores sí lo leen.
 */
export type OpcionesSentryWeb = Parameters<typeof init>[0] & { sendDefaultPii: false };

/**
 * Opciones de `Sentry.init` para la web, o `null` si no hay DSN (en local y en CI no se envía nada).
 *
 * Sin datos personales ni comerciales (06 RF-OPS-003.CA2): `sendDefaultPii` apaga el envío en las versiones del SDK
 * que lo leen, y `dataCollection` hace lo mismo en la 11, donde `sendDefaultPii` ya no existe y el SDK recoge
 * cookies, cabeceras, cuerpos y variables locales si no se le dice lo contrario. Sin grabación de sesiones
 * (RF-OPS-003.CA3): las tasas de `replays*` van en 0 y la web no incluye la integración de grabación.
 */
export function opcionesSentryWeb(ambiente: Ambiente, dsn: string | null, version: string): OpcionesSentryWeb | null {
  if (dsn === null) return null;
  return {
    dsn,
    environment: ambiente,
    release: version,
    sendDefaultPii: false,
    dataCollection: {
      userInfo: false,
      cookies: false,
      httpHeaders: false,
      httpBodies: [],
      urlQueryParams: false,
      graphQL: { document: false, variables: false },
      genAI: { inputs: false, outputs: false },
      // Sentry 11.12 recoge por defecto el contenido de las peticiones y respuestas MCP; la web no tiene servidor MCP, pero
      // si una dependencia lo instrumenta, el contenido no sale (06 RF-OPS-003.CA2).
      mcp: { inputs: false, outputs: false },
      databaseQueryData: false,
      queues: false,
      stackFrameVariables: false,
    },
    tracesSampleRate: ambiente === "produccion" ? TASA_TRAZAS_PRODUCCION : TASA_TRAZAS_OTROS_AMBIENTES,
    replaysSessionSampleRate: 0,
    replaysOnErrorSampleRate: 0,
    beforeSend: antesDeEnviarWeb,
    beforeBreadcrumb: migaPermitida,
    // Las trazas salen por otro camino que los errores: sin esto, la transacción y sus tramos llevarían rutas y
    // textos sin limpiar. `beforeSendSpan` cubre el modo por defecto del SDK 11 (tramos sueltos) y
    // `beforeSendTransaction` el modo estático, que arma la transacción con sus tramos adentro.
    beforeSendSpan: limpiarTramoWeb,
    beforeSendTransaction: limpiarEventoWeb,
  };
}
