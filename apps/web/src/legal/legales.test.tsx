import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { PaginaLegal } from "../componentes/legal/PaginaLegal";
import { PaginaVersion } from "../componentes/legal/PaginaVersion";
import { CLAVES_WEB, clavesDeRetencion } from "../lib/claves_web";
import { AVISO_TEXTO_DE_PRUEBA, CAMBIOS_DE_LA_VERSION, CORREO_PRIVACIDAD, FECHA_VIGENCIA, fechaLarga, VERSION_LEGAL } from "./modelo";
import { huellaDe, HUELLAS, VERSIONES, VERSIONES_ANTERIORES } from "./versiones";
import { DATO_DE_RETENCION, PRIVACIDAD, textoDePlazo } from "./privacidad";
import { RESPONSABLE, textoResponsable } from "./responsable";
import { AVISO_CAMBIO_SUBENCARGADOS, COMPROMISO_ACUERDOS, SUBENCARGADOS, SUBENCARGADOS_DOCUMENTO } from "./subencargados";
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
  expect(VERSION_LEGAL).toBe("2");
  for (const [documento, titulo] of [
    [TERMINOS, "Términos de servicio"],
    [PRIVACIDAD, "Política de privacidad"],
    [SUBENCARGADOS_DOCUMENTO, "Subencargados"],
  ] as const) {
    const salida = html(documento);
    expect(salida).toContain(`<h1>${titulo}</h1>`);
    expect(salida).toContain("Versión 2 · Vigente desde el 26 de noviembre de 2026");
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
    "Transferencia a otros países",
    "Tus derechos",
    "Cómo protegemos tus datos",
    "Si hay una vulneración de seguridad",
    "Qué queda fuera de Abasto después de un borrado",
    "Cómo te avisamos de los cambios",
  ]);
});

test("RF-SEG-026.CA2 · la política dice quién es el responsable y su correo de contacto de privacidad", () => {
  expect(CORREO_PRIVACIDAD).toBe("contacto@abastoapp.cl");
  expect(html(PRIVACIDAD)).toContain("Correo de contacto de privacidad: contacto@abastoapp.cl");
});

test("RF-SEG-026.CA2 · la política lista las categorías de datos de 06 RF-SEG-025 que B1 guarda", () => {
  const salida = html(PRIVACIDAD);
  for (const dato of [
    "Correo y nombre",
    "Contraseña (solo su huella cifrada) y vínculo con Google o Microsoft",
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

test("RF-SEG-026.CA2 · /subencargados lista a los proveedores, dice cuáles son condicionales, lo que procesan y su país", () => {
  expect(SUBENCARGADOS.map(([proveedor]) => proveedor)).toEqual(["Supabase", "Render", "Vercel", "Resend", "Cloudflare", "Sentry", "Anthropic", "Google (Gemini)", "AWS (respaldo)"]);
  const salida = html(SUBENCARGADOS_DOCUMENTO);
  for (const [, , , pais] of SUBENCARGADOS) expect(salida).toContain(pais);
  expect(salida).toContain("Brasil (São Paulo)");
  expect(salida).toContain("Códigos de error e identificadores, sin datos personales ni de negocio");
});

test("RF-SEG-026.CA2 · los términos dicen que Abasto no vende los datos y el plazo de gracia del borrado", () => {
  const salida = html(TERMINOS);
  expect(salida).toContain("no los vende y no los usa para entrenar modelos");
  expect(salida).toContain("El plazo es de 14 días corridos desde el pedido");
});

test("el responsable es un dato: sin todos los datos dice que está pendiente y nunca muestra una identidad a medias", () => {
  expect(RESPONSABLE).toEqual({ razonSocial: null, rut: null, domicilio: null });
  expect(html(PRIVACIDAD)).toContain("todavía no está constituida");
  const completo = { razonSocial: "Empresa Sintética SpA", rut: "11.111.111-1", domicilio: "Calle Prueba 1" };
  expect(textoResponsable(completo)).toBe("Responsable: Empresa Sintética SpA, RUT 11.111.111-1, con domicilio en Calle Prueba 1, Chile.");
  expect(textoResponsable({ ...completo, rut: null })).not.toContain("Empresa Sintética");
});

test("las páginas vigentes no ofrecen lo que no existe ni dicen cumplir la ley, y avisan que falta la revisión legal", () => {
  expect(AVISO_TEXTO_DE_PRUEBA).toContain("todavía no tiene revisión legal");
  for (const documento of [TERMINOS, PRIVACIDAD, SUBENCARGADOS_DOCUMENTO]) {
    const salida = html(documento);
    expect(salida).not.toMatch(/abasto\.test|plan Pago|plan Gratis|no hay un botón|Hacemos copias de respaldo|Ley N°|21\.719|cumpl/i);
  }
  expect(html(TERMINOS)).toMatch(/Premium y Corporativo/);
});

test("RF-SEG-027 · el aviso dice piloto gratuito y limitado, sin revisión legal, sin oferta comercial y sin datos de clientes reales", () => {
  for (const frase of ["piloto gratuito y limitado", "no tiene revisión legal", "no se ofrece comercialmente", "no es para datos de clientes reales"]) {
    expect(AVISO_TEXTO_DE_PRUEBA).toContain(frase);
  }
});

test("RF-SEG-027.CA3 y CA4 · el compromiso de los acuerdos y el aviso de cambios se dicen igual en las dos páginas", () => {
  for (const documento of [PRIVACIDAD, SUBENCARGADOS_DOCUMENTO]) {
    expect(html(documento)).toContain(COMPROMISO_ACUERDOS);
    expect(html(documento)).toContain(AVISO_CAMBIO_SUBENCARGADOS);
  }
  expect(COMPROMISO_ACUERDOS).toContain("Antes de atender a clientes reales");
  expect(AVISO_CAMBIO_SUBENCARGADOS).toContain("al menos 30 días corridos");
  const condicionales = SUBENCARGADOS.filter(([, paraQue]) => paraQue.includes("solo si")).map(([proveedor]) => proveedor);
  expect(condicionales).toEqual(["Anthropic", "Google (Gemini)", "AWS (respaldo)"]);
  expect(html(SUBENCARGADOS_DOCUMENTO)).toContain("En su nivel gratuito, solo con datos simulados");
});

test("01 RF-PLAT-081 · 06 RF-SEG-032 · los textos nombran las pantallas que existen para descargar los datos y pedir el borrado", () => {
  const configuracion = readFileSync(resolve(__dirname, "../app/(app)/configuracion/page.tsx"), "utf-8");
  expect(configuracion).toContain('href="/configuracion/datos"');
  expect(configuracion).toContain("Descargar los datos o eliminar la empresa");
  expect(html(TERMINOS)).toContain("en Configuración, en «Descargar los datos o eliminar la empresa»");
  expect(existsSync(resolve(__dirname, "../app/(acceso)/descargar-datos/page.tsx"))).toBe(true);
  expect(html(PRIVACIDAD)).toContain("/descargar-datos");
  expect(AVISO_CAMBIO_SUBENCARGADOS).toContain("descargar los datos de su empresa en Configuración");
});

test("la política dice qué queda después de la baja, sin prometer que la auditoría se borra", () => {
  const salida = html(PRIVACIDAD);
  expect(salida).toContain("El registro de auditoría no se puede modificar");
  expect(salida).toContain("tus canales (WhatsApp y Teams), tus suscripciones a notificaciones y el contenido de tus conversaciones");
  expect(salida).toContain("/eliminar-cuenta");
});

// Cada versión aceptada queda guardada con su huella: si esta prueba falla, cambió un texto ya publicado. Se publica una versión nueva
// (ver `VERSION_LEGAL` en modelo.ts); nunca se edita una guardada.
test("RF-PLAT-007 · el texto de cada versión es el de su huella y el vigente es el guardado de su versión", () => {
  expect(Object.keys(VERSIONES)).toEqual(["1", "2"]);
  expect(VERSIONES_ANTERIORES).toEqual(["1"]);
  for (const [version, texto] of Object.entries(VERSIONES)) {
    expect(texto.version).toBe(version);
    expect(huellaDe(texto), version).toBe(HUELLAS[version]);
  }
  const vigente = {
    version: VERSION_LEGAL,
    vigente_desde: FECHA_VIGENCIA,
    aviso: AVISO_TEXTO_DE_PRUEBA,
    cambios: CAMBIOS_DE_LA_VERSION,
    documentos: { terminos: TERMINOS, privacidad: PRIVACIDAD, subencargados: SUBENCARGADOS_DOCUMENTO },
  };
  // Solo para guardar una versión que todavía no se publica: `ABASTO_GUARDAR_VERSION_LEGAL=si`, y después su huella a mano.
  if (process.env.ABASTO_GUARDAR_VERSION_LEGAL === "si") {
    writeFileSync(resolve(__dirname, `versiones/${VERSION_LEGAL}.json`), `${JSON.stringify(vigente, null, 2)}\n`);
  }
  expect(VERSIONES[VERSION_LEGAL]).toEqual(vigente);
  expect(html(TERMINOS)).toContain('Versiones anteriores: <a href="/versiones-legales/1">versión 1</a>.');
});

test("la página de una versión anterior la muestra entera y dice que hay una más nueva", () => {
  const salida = renderToStaticMarkup(<PaginaVersion texto={VERSIONES["1"]} />);
  expect(salida).toContain("Versión 1 · Vigente desde el 2 de noviembre de 2026");
  expect(salida).toContain("privacidad@abasto.test");
  expect(salida).toContain("Hay una versión más nueva");
  expect(salida).toContain(HUELLAS["1"]);
  for (const titulo of ["Términos de servicio", "Política de privacidad", "Subencargados"]) expect(salida).toContain(`<h2>${titulo}</h2>`);
});
