import { existsSync } from "node:fs";
import { resolve } from "node:path";

import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { GRATIS, partesPrecio, planElegido, PLANES, PREMIUM_AGREGA, type PrecioPlan, type Precios, textoBotonAprobar, textoPrecio } from "../../lib/planes";
import { LATEX, PEDIDO, pesos, PREGUNTAS_PEDIDO, type ProductoPedido, total } from "./ejemplo";
import { Portada } from "./Portada";

const PREMIUM: PrecioPlan = { mensual_uf: 4, sucursal_adicional_uf: null, puesta_en_marcha_uf: 5, puesta_en_marcha_gratis_anual: true };
const PRECIOS: Precios = {
  moneda: "UF",
  iva_incluido: false,
  planes: {
    una_sucursal: { mensual_uf: 2, sucursal_adicional_uf: null, puesta_en_marcha_uf: 0, puesta_en_marcha_gratis_anual: false },
    pago: PREMIUM,
    corporativo: { mensual_uf: null, sucursal_adicional_uf: null, puesta_en_marcha_uf: 5, puesta_en_marcha_gratis_anual: true },
  },
};
const conPremium = (cambios: Partial<PrecioPlan>): Precios => ({ ...PRECIOS, planes: { ...PRECIOS.planes, pago: { ...PREMIUM, ...cambios } } });

/** Lo que se lee en la página, sin las etiquetas HTML. */
const leer = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
const dibujar = (precios: Precios | null) => renderToStaticMarkup(<Portada precios={precios} />);
const html = dibujar(PRECIOS);
const texto = leer(html);

test("el héroe dice qué es Abasto y parte con el mensaje que Abasto escribe primero", () => {
  expect(html.match(/<h1[ >]/g)).toHaveLength(1);
  expect(leer(html.match(/<h1[^]*?<\/h1>/)?.[0] ?? "").trim()).toBe("Tu empleado digital de compras.");
  expect(texto).toContain("Cuando toca comprar, te escribe por chat con el pedido listo para que lo apruebes.");
  expect(texto).toContain("Ejemplo de chat");
  expect(html).toMatch(/<a class="pt-primer-mensaje" href="#pedido">/);
});

test("la cabecera lleva a entrar y a los planes", () => {
  const cabecera = html.slice(html.indexOf("<header"), html.indexOf("</header>"));
  expect(cabecera).toContain('href="/entrar"');
  expect(cabecera).toMatch(/href="#planes"[^>]*>Ver planes</);
  expect(cabecera).toMatch(/aria-expanded="false" aria-controls="pt-nav" aria-label="Abrir menú"/);
});

test("los tres planes llevan al registro con el plan elegido, y no se ofrece otro", () => {
  const botones = [...html.matchAll(/<a class="pt-boton pt-plan__boton[^"]*" href="([^"]+)">([^<]+)</g)].map((m) => [m[1], m[2]]);
  expect(botones).toEqual([
    ["/registro", "Empezar gratis"],
    ["/registro?plan=pago", "Contratar Premium"],
    ["/registro?plan=corporativo", "Cotizar Corporativo"],
  ]);
  // Nunca una prueba de Premium por días: el plan gratis es la prueba.
  expect(texto).not.toMatch(/\bprueba\b|(14|15|30) días|días gratis/i);
});

test("los precios de los pagados salen de la configuración: la portada no los repite a mano", () => {
  expect(texto).toContain("Premium 4 UF al mes más IVA Puesta en marcha de 5 UF. Sin costo con contrato anual.");
  expect(texto).toContain("Corporativo A conversar Puesta en marcha acompañada.");
  expect(texto).not.toContain("sucursal adicional");
  const otro = leer(dibujar(conPremium({ mensual_uf: 5.5, sucursal_adicional_uf: 1, puesta_en_marcha_uf: 0 })));
  expect(otro).toContain("Premium 5,5 UF al mes más IVA Puesta en marcha sin costo. Más 1 UF por sucursal adicional.");
  expect(otro).not.toContain("4 UF");
  expect(leer(dibujar({ ...PRECIOS, iva_incluido: true }))).toContain("4 UF al mes, IVA incluido");
  // Si la API no responde, se dice; no se inventa un monto.
  const sin = leer(dibujar(null));
  expect(sin).toContain("Premium Precio en UF Consúltanos el valor vigente.");
  expect(sin).not.toMatch(/\d UF/);
});

test("Gratis se cuenta con sus límites y dice que la orden la envía la persona", () => {
  expect(texto).toContain("Gratis $0 al mes Sin tarjeta ni fecha de término.");
  for (const punto of ["Hasta 4 cargas de Excel o CSV al mes.", "100 mensajes al mes con Abasto.", "Hasta 5.000 productos y 10 proveedores.", "Abasto prepara la orden. Tú la apruebas y la envías."]) expect(texto).toContain(punto);
});

test("en los pagados conecta nuestro equipo; las planillas son solo de Gratis, sin nombrar sistemas", () => {
  expect(texto).toContain("En Premium y Corporativo, nuestro equipo conecta Abasto al sistema que ya usas para tus ventas y tu stock.");
  expect(texto).toContain("En Gratis puedes usar Excel o CSV.");
  expect(texto).not.toMatch(/Hoy partes con planillas|Bsale|Defontana/);
});

test("no promete compras sin aprobación ni cantidades decididas por la IA", () => {
  expect(texto).toContain("No. Siempre aprueba una persona.");
  expect(texto).toContain("En Premium y Corporativo, Abasto envía la orden cuando la apruebas. En Gratis, la envías tú.");
  expect(texto).toContain("Las cantidades las calcula el modelo de reposición y tú puedes ajustarlas.");
  expect(texto).not.toMatch(/garantiza|machine learning|aprendizaje automático|predice con IA|Abastín/i);
});

test("la orden de ejemplo cuadra: cada línea, el total y las cuentas del látex", () => {
  for (const monto of ["$462.800", "$62.400", "$84.800", "$40.250", "$650.250"]) expect(texto).toContain(monto);
  expect(total(PEDIDO.map((p) => p.sugerido))).toBe(650_250);
  const latex = PEDIDO[0] as ProductoPedido;
  expect(latex.sugerido).toBe(LATEX.objetivo - LATEX.quedan);
  expect((LATEX.quedan / LATEX.ventaPorDia).toFixed(1)).toBe("1.4");
  const menos = PREGUNTAS_PEDIDO[2]?.respuesta ?? "";
  expect(menos).toContain(`${pesos((latex.sugerido - LATEX.menos) * latex.precio)} menos`);
  expect(menos).toContain(`${LATEX.objetivo - LATEX.quedan - LATEX.menos} galones por debajo`);
  expect([0, 1_234_567].map(pesos)).toEqual(["$0", "$1.234.567"]);
  expect(texto).toContain("Simulación sin envío al proveedor.");
});

test("el video espera a que lo pidan, va en dos formatos y su descripción está en la página", () => {
  const video = html.match(/<video [^>]*>/)?.[0] ?? "";
  expect(video).toContain('preload="none"');
  expect(video).toMatch(/playsinline/i);
  expect(video).not.toMatch(/autoplay/i);
  expect(html).toContain('type="video/webm"');
  expect(html).toContain('type="video/mp4"'); // Safari en iPhone
  expect(html).toContain(`id="${video.match(/aria-describedby="([^"]+)"/)?.[1]}"`);
});

test("los archivos que pide la portada existen y las imágenes tienen texto alternativo", () => {
  const rutas = new Set([...html.matchAll(/(?:src|poster)="(\/[^"]+)"/g)].map((m) => m[1] as string));
  expect(rutas.size).toBeGreaterThanOrEqual(5);
  for (const ruta of rutas) expect(existsSync(resolve(__dirname, "../../../public", `.${ruta}`)), ruta).toBe(true);
  for (const img of html.match(/<img [^>]*>/g) ?? []) expect(img).toMatch(/alt="/);
});

test("el pie enlaza los documentos legales; el <footer> con la versión es del marco de la web", () => {
  for (const ruta of ["/terminos", "/privacidad", "/subencargados"]) expect(html).toContain(`href="${ruta}"`);
  // Un segundo <footer> a nivel de la página sería otro «contentinfo» y rompería el recorrido que busca la versión.
  expect(html).not.toContain("<footer");
});

test("cada sección tiene su título y los enlaces del menú llevan a secciones que existen", () => {
  const todos = [...html.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);
  const ids = new Set(todos);
  expect(todos.length).toBe(ids.size);
  const rotulos = [...html.matchAll(/<section [^>]*aria-labelledby="([^"]+)"/g)].map((m) => m[1]);
  expect(rotulos).toEqual(["pt-titulo", "pt-probar", "pt-proceso", "pt-planes", "pt-preguntas", "pt-cierre"]);
  for (const id of rotulos) expect(ids, id).toContain(id);
  const anclas = new Set([...html.matchAll(/href="#([^"]+)"/g)].map((m) => m[1]));
  expect(anclas).toEqual(new Set(["contenido", "inicio", "demo", "pedido", "como-funciona", "planes", "preguntas", "modelo"]));
  for (const id of anclas) expect(ids, id).toContain(id);
  expect(ids).toContain("rubros"); // enlaces antiguos
});

test("sin estilos en línea, sin emoji, sin flechas ni puntos medios", () => {
  expect(html).not.toMatch(/ style="/); // la política de seguridad solo admite estilos de archivo
  expect(html).not.toMatch(/\p{Extended_Pictographic}|→| · /u);
});

// ── `lib/planes`: lo que siguen usando /plan y el registro ────────────────────────────────────────────────────────────────

test("/plan dice lo mismo que la portada: en Gratis envía la persona y la conexión se coordina", () => {
  expect(GRATIS.titulo).toBe("Gratis para siempre");
  expect(GRATIS.incluye).toContain("Abasto arma el pedido de cada proveedor; tú lo apruebas y lo envías");
  expect(PREMIUM_AGREGA).toContain("archivo listo para cargar en portales B2B"); // la carga en el portal es de Corporativo
  expect(PREMIUM_AGREGA).toContain("conexión con tu sistema de ventas, coordinada en la puesta en marcha");
  expect(PREMIUM_AGREGA).not.toMatch(/Bsale|Defontana/);
  expect(PLANES.map((p) => p.codigo)).toEqual(["pago", "corporativo"]);
  expect(PLANES[0]?.incluye.join(" ")).toMatch(/16 sucursales.*bodega central.*30 usuarios.*50\.000 productos/);
  expect(textoBotonAprobar(false)).toBe("Dale, aprobar");
  expect(textoBotonAprobar(true)).toBe("Dale, aprobar y enviar");
});

test("los precios en texto, para /plan", () => {
  expect(textoPrecio(PRECIOS, "una_sucursal")).toEqual({ precio: "2 UF/mes + IVA", detalle: "sin instalación" });
  expect(textoPrecio(conPremium({ sucursal_adicional_uf: 1 }), "pago")).toEqual({
    precio: "4 UF/mes + IVA",
    detalle: "+ 1 UF por sucursal adicional · puesta en marcha 5 UF (gratis con contrato anual)",
  });
  expect(partesPrecio(PRECIOS, "corporativo")).toEqual({ precio: "A conversar", partes: ["te armamos una propuesta"] });
  expect(partesPrecio(null, "pago")).toEqual({ precio: "Precio en UF", partes: ["consulta el valor vigente"] });
});

test("solo se aceptan planes conocidos desde la dirección", () => {
  expect(["pago", "una_sucursal", "gratis", "premium", undefined].map(planElegido)).toEqual(["pago", "una_sucursal", null, null, null]);
});
