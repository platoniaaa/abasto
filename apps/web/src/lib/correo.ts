// Correo de cuenta de la web: verificación, recuperación y avisos de seguridad de Better Auth (06 RF-ARQ-010; 01 RF-PLAT-114).
// Solo del servidor. En B1 el único destino es el buzón de archivos local (D16, T7-l); el formato y las plantillas son los de la API
// (`abasto_api/correo/`): una prueba compara los casos dorados y otra, la exportación de las plantillas. Ningún error de este módulo
// lleva una dirección, un enlace ni un texto del sistema: solo su código.

import { randomUUID } from "node:crypto";
import { mkdir, rename, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";

import { type Ambiente, esAmbiente } from "./ambiente";
import plantillasGeneradas from "./correo.plantillas.generado.json";

export type PlantillaDeCuenta = "verificacion" | "recuperacion" | "crea_tu_contrasena" | "ya_tienes_cuenta" | "contrasena_cambiada" | "bloqueo_por_intentos";

export type MensajeDeCuenta = {
  plantilla: PlantillaDeCuenta;
  destinatario: string;
  datos: Record<string, string>;
};

export type ResultadoEnvio = {
  estado: "enviado" | "suprimido_en_pruebas";
  proveedorMensajeId: string | null;
};

/** Un envío falló. `codigo` es lo único que dice el mensaje. */
export class ErrorEnvioCorreo extends Error {
  readonly codigo: string;

  constructor(codigo: string) {
    super(codigo);
    this.name = "ErrorEnvioCorreo";
    this.codigo = codigo;
  }
}

export type ConfiguracionCorreo = {
  ambiente: Ambiente;
  carpetaBuzon: string;
  remitente: string;
  /** `ABASTO_CORREO_RESPONDER_A` (por defecto `soporte@abastoapp.cl`): «responder a» de los correos de cuenta, como en la API. */
  responderA: string;
  claveProveedor: string | null;
  /** `ABASTO_CORREO_PROVEEDOR`: `null` (sin proveedor real) o `resend`. En `local` y `ci` no se usa: manda el buzón. */
  proveedor?: "resend" | null;
  /** Solo para las pruebas: reemplaza a `fetch` al llamar a Resend. */
  fetch?: typeof fetch;
};

type Entorno = Record<string, string | undefined>;

const REMITENTE_DEFECTO = "Abasto <no-responder@abasto.test>";
const RESPONDER_A_DEFECTO = "soporte@abastoapp.cl"; // el mismo de `abasto_api/correo/remitentes.py`
const AMBIENTES_CON_LISTA: readonly Ambiente[] = ["local", "ci", "pruebas"];
const AMBIENTES_SIN_PROVEEDOR: readonly Ambiente[] = ["local", "ci"];
const SUFIJOS_PERMITIDOS = ["@abasto.test"];
const VERSION_DEL_FORMATO = 1;
const ZONA_SANTIAGO = "America/Santiago";
const LARGO_DE_LINEA_BASE64 = 76;
const BYTES_POR_PALABRA_CODIFICADA = 45; // 45 bytes son 60 caracteres en base64: la palabra codificada cabe en 75 (RFC 2047)

function valor(entorno: Entorno, nombre: string): string | undefined {
  const texto = entorno[nombre]?.trim();
  return texto ? texto : undefined;
}

/**
 * Lee solo `ABASTO_AMBIENTE`, `ABASTO_BUZON_DIR`, `ABASTO_CORREO_REMITENTE`, `ABASTO_CORREO_RESPONDER_A`, `ABASTO_CORREO_PROVEEDOR` y `CORREO_CLAVE_WEB`. Fuera de `local` y `ci`, la clave es
 * obligatoria y su falta lanza un error que nombra la variable (06 RF-ARQ-001.CA5).
 */
export function leerConfiguracionCorreo(entorno: Entorno): ConfiguracionCorreo {
  const ambiente = valor(entorno, "ABASTO_AMBIENTE");
  if (ambiente === undefined) throw new Error("Falta la variable de entorno ABASTO_AMBIENTE");
  if (!esAmbiente(ambiente)) throw new Error("La variable de entorno ABASTO_AMBIENTE no es válida");
  const claveProveedor = valor(entorno, "CORREO_CLAVE_WEB") ?? null;
  if (claveProveedor === null && !AMBIENTES_SIN_PROVEEDOR.includes(ambiente)) {
    throw new Error(`Falta la variable de entorno CORREO_CLAVE_WEB en el ambiente ${ambiente}`);
  }
  const proveedor = valor(entorno, "ABASTO_CORREO_PROVEEDOR")?.toLowerCase() ?? null;
  if (proveedor !== null && proveedor !== "resend") throw new Error("ABASTO_CORREO_PROVEEDOR solo admite: resend");
  return {
    ambiente,
    proveedor,
    carpetaBuzon: valor(entorno, "ABASTO_BUZON_DIR") ?? join(process.cwd(), "..", "..", ".buzon"),
    remitente: valor(entorno, "ABASTO_CORREO_REMITENTE") ?? REMITENTE_DEFECTO,
    responderA: valor(entorno, "ABASTO_CORREO_RESPONDER_A") ?? RESPONDER_A_DEFECTO,
    claveProveedor,
  };
}

const DIRECCION = /^[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+$/;

/** La dirección recortada y en minúsculas; lanza `ErrorEnvioCorreo("DESTINATARIO_INVALIDO")` si no es una sola dirección simple. */
function validarDestinatario(texto: string): string {
  const direccion = texto.trim().toLowerCase();
  if (!DIRECCION.test(direccion)) throw new ErrorEnvioCorreo("DESTINATARIO_INVALIDO");
  return direccion;
}

/** `true` si se puede entregar a `destinatario` en `ambiente`. La lista rige solo en local, ci y pruebas (06 RF-ARQ-010.CA6). */
export function destinatarioPermitido(destinatario: string, ambiente: Ambiente): boolean {
  if (!AMBIENTES_CON_LISTA.includes(ambiente)) return true;
  const direccion = destinatario.trim().toLowerCase();
  return SUFIJOS_PERMITIDOS.some((sufijo) => direccion.endsWith(sufijo));
}

// ----------------------------------------------------------------------------------------------------------- plantillas

type PlantillaExportada = { asunto: string; texto: string; html: string; campos: string[] };

const PLANTILLAS = plantillasGeneradas as unknown as Record<string, PlantillaExportada>;

// Todo espacio Unicode y todo carácter de control: la misma clase que `_ESPACIOS` de la API.
const ESPACIOS = /[\x00-\x20\x7f-\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+/g;
const CAMPO = /\{([a-z_]+)\}/g;
const ESCAPES_HTML: ReadonlyArray<readonly [string, string]> = [
  ["&", "&amp;"],
  ["<", "&lt;"],
  [">", "&gt;"],
  ['"', "&quot;"],
  ["'", "&#x27;"],
];

function limpiarLinea(texto: string): string {
  return texto.replace(ESPACIOS, " ").replace(/^ +| +$/g, "");
}

function escaparHtml(texto: string): string {
  return ESCAPES_HTML.reduce((acumulado, [caracter, entidad]) => acumulado.replaceAll(caracter, entidad), texto);
}

/** El asunto, el texto y el HTML de la plantilla con `datos`, con las mismas reglas de limpieza y de escape que la API. */
export function renderizarPlantilla(codigo: string, datos: Record<string, string>): { asunto: string; texto: string; html: string } {
  const plantilla = PLANTILLAS[codigo];
  if (plantilla === undefined) throw new Error(`Plantilla desconocida: ${codigo}`);
  const nombres = Object.keys(datos);
  const faltan = plantilla.campos.filter((campo) => !nombres.includes(campo));
  const sobran = nombres.filter((nombre) => !plantilla.campos.includes(nombre));
  if (faltan.length > 0 || sobran.length > 0) {
    throw new Error(`Plantilla ${codigo}: faltan ${JSON.stringify(faltan)} y sobran ${JSON.stringify(sobran)}`);
  }
  const limpios = Object.fromEntries(Object.entries(datos).map(([nombre, texto]) => [nombre, limpiarLinea(texto)]));
  return {
    asunto: plantilla.asunto.replace(CAMPO, (_, nombre: string) => limpios[nombre]),
    texto: plantilla.texto.replace(CAMPO, (_, nombre: string) => limpios[nombre]),
    html: plantilla.html.replace(CAMPO, (_, nombre: string) => escaparHtml(limpios[nombre])),
  };
}

// ---------------------------------------------------------------------------------------------------------------- buzón

function base64EnLineas(texto: string): string {
  const base64 = Buffer.from(texto, "utf8").toString("base64");
  return (base64.match(new RegExp(`.{1,${LARGO_DE_LINEA_BASE64}}`, "g")) ?? []).join("\r\n");
}

/** Un asunto ASCII va tal cual; si no, en palabras codificadas (RFC 2047, base64 UTF-8) que no parten un carácter. */
function cabeceraDeAsunto(asunto: string): string {
  if (/^[\x20-\x7e]*$/.test(asunto)) return asunto;
  const palabras: string[] = [];
  let actual = "";
  for (const caracter of asunto) {
    if (actual !== "" && Buffer.byteLength(actual + caracter, "utf8") > BYTES_POR_PALABRA_CODIFICADA) {
      palabras.push(actual);
      actual = "";
    }
    actual += caracter;
  }
  if (actual !== "") palabras.push(actual);
  return palabras.map((palabra) => `=?UTF-8?B?${Buffer.from(palabra, "utf8").toString("base64")}?=`).join("\r\n ");
}

/** El instante con el desfase de America/Santiago, como `2026-11-05T02:50:00.123-03:00`. */
function instanteEnSantiago(instante: Date): string {
  const formato = new Intl.DateTimeFormat("en-US", {
    timeZone: ZONA_SANTIAGO,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    fractionalSecondDigits: 3,
    hourCycle: "h23",
    timeZoneName: "longOffset",
  });
  const partes = Object.fromEntries(formato.formatToParts(instante).map((parte) => [parte.type, parte.value]));
  const desfase = String(partes.timeZoneName).replace("GMT", "") || "+00:00";
  return `${partes.year}-${partes.month}-${partes.day}T${partes.hour}:${partes.minute}:${partes.second}.${partes.fractionalSecond}${desfase}`;
}

/** `AAAAMMDDTHHMMSSffffffZ` en UTC, igual que el nombre de archivo de la API. */
function marcaDeTiempo(instante: Date): string {
  const [dia, hora] = instante.toISOString().replace(/[-:]/g, "").replace("Z", "").split("T");
  const [segundos, milisegundos] = hora.split(".");
  return `${dia}T${segundos}${milisegundos}000Z`;
}

function armarEml(args: {
  remitente: string;
  responderA: string;
  destinatario: string;
  asunto: string;
  tipo: string;
  texto: string;
  html: string;
  id: string;
  instante: Date;
}): string {
  const frontera = `abasto-${randomUUID()}`;
  const cabeceras = [
    `From: ${args.remitente}`,
    `To: ${args.destinatario}`,
    `Subject: ${cabeceraDeAsunto(args.asunto)}`,
    `Date: ${args.instante.toUTCString().replace("GMT", "+0000")}`,
    `Message-ID: <${args.id}@abasto.test>`,
    "MIME-Version: 1.0",
    `X-Abasto-Tipo: ${args.tipo}`,
    `Reply-To: ${args.responderA}`,
    `Content-Type: multipart/alternative; boundary="${frontera}"`,
  ];
  const parte = (subtipo: string, contenido: string): string[] => [
    `--${frontera}`,
    `Content-Type: text/${subtipo}; charset="utf-8"`,
    "Content-Transfer-Encoding: base64",
    "",
    base64EnLineas(contenido),
  ];
  return [...cabeceras, "", ...parte("plain", args.texto), ...parte("html", args.html), `--${frontera}--`, ""].join("\r\n");
}

/** Escribe `contenido` a un temporal y lo renombra: nadie lee un archivo a medias. */
async function escribirAtomico(ruta: string, contenido: string): Promise<void> {
  const temporal = `${ruta}.tmp`;
  try {
    await writeFile(temporal, contenido, "utf8");
    await rename(temporal, ruta);
  } finally {
    await rm(temporal, { force: true });
  }
}

const URL_RESEND = "https://api.resend.com/emails";

/** Resend (B10). Ningún error lleva la dirección ni el texto de Resend: solo `RESEND_<estado>` (06 RF-API-021.CA6). */
async function enviarPorResend(
  configuracion: ConfiguracionCorreo,
  correo: { remitente: string; responderA: string; destinatario: string; asunto: string; texto: string; html: string; plantilla: string },
): Promise<ResultadoEnvio> {
  const llamar = configuracion.fetch ?? fetch;
  let respuesta: Response;
  try {
    respuesta = await llamar(URL_RESEND, {
      method: "POST",
      headers: { Authorization: `Bearer ${configuracion.claveProveedor ?? ""}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        from: correo.remitente,
        reply_to: correo.responderA,
        to: [correo.destinatario],
        subject: correo.asunto,
        text: correo.texto,
        html: correo.html,
        tags: [{ name: "plantilla", value: correo.plantilla }],
      }),
      signal: AbortSignal.timeout(15_000),
    });
  } catch {
    throw new ErrorEnvioCorreo("RESEND_SIN_RESPUESTA");
  }
  if (!respuesta.ok) throw new ErrorEnvioCorreo(`RESEND_${respuesta.status}`);
  const cuerpo = (await respuesta.json().catch(() => ({}))) as { id?: unknown };
  return { estado: "enviado", proveedorMensajeId: typeof cuerpo.id === "string" ? cuerpo.id : null };
}

/**
 * Manda un correo de cuenta. Valida el destinatario, suprime fuera de la lista permitida (local, ci y pruebas) y escribe en el buzón
 * de archivos el `.eml` y después el `.json`, con el formato de la API (`pieza: "web"`). Fuera de `local` y `ci` usa Resend si
 * `ABASTO_CORREO_PROVEEDOR=resend`; si no, lanza `PROVEEDOR_NO_DISPONIBLE`.
 */
export async function enviarCorreoDeCuenta(mensaje: MensajeDeCuenta, config?: ConfiguracionCorreo): Promise<ResultadoEnvio> {
  const configuracion = config ?? leerConfiguracionCorreo(process.env);
  const destinatario = validarDestinatario(mensaje.destinatario);
  // En `local` el buzón es solo una carpeta del equipo y nunca sale nada: se escribe cualquier destinatario, para que el fundador
  // pueda confirmar una cuenta con su correo real. En `ci` y `pruebas` la lista sigue suprimiendo.
  if (configuracion.ambiente !== "local" && !destinatarioPermitido(destinatario, configuracion.ambiente)) {
    return { estado: "suprimido_en_pruebas", proveedorMensajeId: null };
  }
  const { asunto: asuntoRenderizado, texto, html } = renderizarPlantilla(mensaje.plantilla, mensaje.datos);
  const asunto = limpiarLinea(asuntoRenderizado);
  const remitente = limpiarLinea(configuracion.remitente);
  const responderA = limpiarLinea(configuracion.responderA);
  if (!AMBIENTES_SIN_PROVEEDOR.includes(configuracion.ambiente)) {
    if (configuracion.proveedor !== "resend" || configuracion.claveProveedor === null) throw new ErrorEnvioCorreo("PROVEEDOR_NO_DISPONIBLE");
    return enviarPorResend(configuracion, { remitente, responderA, destinatario, asunto, texto, html, plantilla: mensaje.plantilla });
  }
  const enlaces = Object.entries(mensaje.datos)
    .filter(([nombre]) => nombre.startsWith("enlace"))
    .map(([, enlace]) => limpiarLinea(enlace));
  const id = randomUUID();
  const instante = new Date();
  const nombre = `${marcaDeTiempo(instante)}_${id.replaceAll("-", "").slice(0, 8)}`;
  const registro = {
    v: VERSION_DEL_FORMATO,
    id,
    creado_en: instanteEnSantiago(instante),
    pieza: "web",
    tipo: mensaje.plantilla,
    destinatario,
    remitente,
    asunto,
    enlaces,
    referencia: { entidad: null, entidad_id: null, empresa_id: null },
    archivo: `${nombre}.eml`,
  };
  const eml = armarEml({ remitente, responderA, destinatario, asunto, tipo: mensaje.plantilla, texto, html, id, instante });
  try {
    await mkdir(configuracion.carpetaBuzon, { recursive: true });
    await escribirAtomico(join(configuracion.carpetaBuzon, `${nombre}.eml`), eml);
    await escribirAtomico(join(configuracion.carpetaBuzon, `${nombre}.json`), `${JSON.stringify(registro, null, 2)}\n`);
  } catch {
    throw new ErrorEnvioCorreo("BUZON_NO_ESCRIBIBLE"); // el error del sistema nombra rutas: no se propaga
  }
  return { estado: "enviado", proveedorMensajeId: `buzon-${id}` };
}
