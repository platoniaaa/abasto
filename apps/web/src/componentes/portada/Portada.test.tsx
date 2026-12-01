import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { GRATIS, partesPrecio, planElegido, PLANES, PREMIUM_AGREGA, type Precios, textoBotonAprobar, textoPrecio } from "../../lib/planes";
import { Portada } from "./Portada";
import { COMPRA_EJEMPLO, PRODUCTOS_EJEMPLO, SEMAFORO_EJEMPLO } from "./VentanaEjemplo";

const html = renderToStaticMarkup(<Portada />);
/** Lo que se lee en la página, sin las etiquetas HTML. */
const texto = html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
const cuantas = (patron: RegExp) => html.match(patron)?.length ?? 0;

test("la portada lleva a entrar y a crear cuenta desde la cabecera", () => {
  expect(html).toContain('href="/entrar"');
  expect(html).toContain('href="/registro"');
  expect(html).toContain("Crear cuenta");
});

test("el héroe dice en un titular qué hace Abasto y su botón principal crea la cuenta gratis", () => {
  expect(cuantas(/<h1[ >]/g)).toBe(1);
  expect(html).toContain('<h1 id="pt-titulo">Tus compras en piloto automático.</h1>');
  // Abasto automatiza el proceso de compra, pero ninguna orden sale sin la aprobación de una persona (01-12-2026).
  expect(texto).toContain(
    "Abasto lee tus ventas y tu stock, calcula la reposición y genera las órdenes de compra de cada proveedor. Con Premium, también las envía al proveedor, y sigues cada una hasta que llega. Abasto automatiza todo y tú solo apruebas.",
  );
  expect(texto).not.toContain("te dice qué comprar");
  expect(texto).not.toMatch(/sin (tu )?aprobación/);
  expect(texto).not.toContain("Tu comprador digital calcula");
  const principal = html.match(/<a [^>]*pt-btn--ambar[^>]*>([^<]*)<\/a>/);
  expect(principal?.[0]).toContain('href="/registro"');
  expect(principal?.[1]).toBe("Crear cuenta gratis");
  expect(html).toMatch(/<a [^>]*href="#como-funciona"[^>]*>Ver cómo funciona<\/a>/);
  expect(texto).toContain("Gratis para siempre, sin tarjeta.");
});

test("el héroe muestra la app con cifras de ejemplo, marcadas con la etiqueta «Ejemplo»", () => {
  // La etiqueta es la pieza compartida (`componentes/Etiqueta`), no una copia de la portada.
  const etiqueta = html.indexOf('<span class="etiqueta etiqueta--ambar">Ejemplo</span>');
  const ventana = html.indexOf('class="pt-ventana"');
  expect(etiqueta).toBeGreaterThan(-1);
  expect(ventana).toBeGreaterThan(etiqueta);
  // La ventana se lee como una sola imagen, con todo lo que muestra en su descripción.
  expect(html).toMatch(/class="pt-ventana" role="img" aria-label="Ejemplo de la pantalla de inicio de Abasto\. Esta semana compra \$1\.240\.000 a 3 proveedores\./);
  expect(COMPRA_EJEMPLO).toEqual({ monto: "$1.240.000", proveedores: 3 });
  expect(texto).toContain("Esta semana compra $1.240.000 a 3 proveedores");
  expect(texto).toContain("Cómo está tu stock hoy");
  expect(SEMAFORO_EJEMPLO.map((s) => s.color)).toEqual(["rojo", "ambar", "verde"]);
  expect(PRODUCTOS_EJEMPLO).toBe(168);
  expect(cuantas(/class="pt-pedir__fila"/g)).toBe(4);
  // Abasto habla con el globo compartido: su avatar lleva su nombre y va antes de lo que dice.
  const voz = html.slice(html.indexOf('class="pt-heroe__voz"'), html.indexOf("</section>"));
  expect(voz).toMatch(/class="globo-abastin">[^]*<img [^>]*alt="Abasto"[^>]*>[^]*class="globo-abastin__texto">Ya te armé los 3 pedidos de esta semana\. ¿Los revisamos\?</);
  expect(html).not.toMatch(/pt-globo|pt-etiqueta/);
  // La app es la imagen: ya no hay ilustraciones.
  expect(html).not.toContain("/landing/");
});

test("cómo funciona son tres pasos en orden, cada uno con un trozo de la app marcado como ejemplo", () => {
  const pasos = html.slice(html.indexOf('<ol class="pt-pasos">'), html.indexOf("</ol>", html.indexOf('<ol class="pt-pasos">')));
  expect(pasos.match(/<li class="pt-paso">/g)).toHaveLength(3);
  expect([...pasos.matchAll(/<h3>([^<]+)<\/h3>/g)].map((m) => m[1])).toEqual([
    "Abasto lee tus ventas y tu stock",
    "Abasto calcula la reposición",
    "Abasto genera las órdenes de compra y tú das el «dale»",
  ]);
  expect(pasos.match(/<p class="pt-frag__pie">Ejemplo<\/p>/g)).toHaveLength(3);
  expect(pasos.match(/class="pt-frag__dibujo" role="img" aria-label="[^"]+"/g)).toHaveLength(3);
  expect(pasos).toContain("Excel o CSV");
  expect(pasos).toContain(`${PRODUCTOS_EJEMPLO} productos`); // la misma planilla de stock que muestra el héroe
});

test("cómo funciona sirve para todos los planes: cada paso dice en líneas cortas lo que suma el plan pagado", () => {
  const pasos = html.slice(html.indexOf('<ol class="pt-pasos">'), html.indexOf("</ol>", html.indexOf('<ol class="pt-pasos">')));
  expect(pasos.match(/<ul class="pt-paso__suma"/g)).toHaveLength(3);
  const sumas = [...pasos.matchAll(/<span class="pt-sello pt-sello--([a-z]+)">([^<]+)<\/span>([^<]+)/g)].map((m) => [m[1], m[2], m[3]]);
  expect(sumas).toEqual([
    ["premium", "Premium", "Abasto se conecta con tu sistema de ventas y stock; la conexión la coordinamos contigo en la puesta en marcha."],
    ["premium", "Premium", "Calcula para todas tus sucursales, con bodega central y traslados entre ellas."],
    ["premium", "Premium", "Te manda cada mañana un resumen con lo urgente, por el canal que elijas: correo, WhatsApp o Teams."],
    ["premium", "Premium", "Abasto envía la orden al proveedor cuando das el «dale», también desde WhatsApp o Teams."],
    ["corporativo", "Corporativo", "Para proveedores con portal B2B, te deja el archivo listo y te avisa que lo cargues."],
  ]);
  expect(texto).toContain("Así funciona en todos los planes; los pagados suman lo que ves marcado.");
});

test("cómo funciona muestra el proceso completo, de los datos a la recepción, y solo el envío es de Premium", () => {
  const flujo = html.slice(html.indexOf('<ol class="pt-flujo"'), html.indexOf('<ol class="pt-pasos">'));
  expect([...flujo.matchAll(/<li class="pt-flujo__etapa"><b>([^<]+)/g)].map((m) => m[1])).toEqual([
    "Datos",
    "Cálculo",
    "Orden de compra lista",
    "Envío",
    "Seguimiento",
    "Recepción",
  ]);
  expect(flujo.match(/class="pt-sello pt-sello--premium">Premium</g)).toHaveLength(1);
  expect(flujo).toContain("Tú la revisas y das el «dale».");
  expect(html).toContain("Abasto automatiza todo y tú solo apruebas. Calcula y genera la orden de compra");
  expect(html).toContain("Ninguna orden sale sin la aprobación de una persona.");
});

test("cómo calcula Abasto: el modelo decide las cantidades y la IA solo conversa, con cada término explicado", () => {
  const modelo = html.slice(html.indexOf('aria-labelledby="como-calcula"'), html.indexOf('aria-labelledby="rubros"'));
  expect(modelo).toContain(">Cómo calcula Abasto</h2>");
  expect(modelo).toContain("Lo que compras lo decide un modelo de reposición");
  expect(modelo).toContain("No lo decide una IA.");
  expect([...modelo.matchAll(/<h3>([^<]+)<\/h3>/g)].map((m) => m[1])).toEqual(["El modelo calcula", "La IA solo conversa"]);
  expect(modelo).toContain("Nunca decide cantidades.");
  expect([...modelo.matchAll(/<dt>([^<]+)<\/dt>/g)].map((m) => m[1])).toEqual([
    "Demanda depurada",
    "Clasificación ABC",
    "Nivel de servicio por segmento",
    "Stock de seguridad y punto de reorden",
    "Plazo de entrega medido",
    "Temporadas altas",
    "Reglas para casos especiales",
    "Cada número con su porqué",
  ]);
  for (const palabra of ["regular", "errático", "esporádico", "grumoso", "(s,S)", "mín-máx", "Poisson", "críticos", "plata mueven", "por proveedor y por sucursal"]) {
    expect(modelo, palabra).toContain(palabra);
  }
  expect(texto).not.toMatch(/Abast[ií]n/);
});

test("en Gratis nada promete que Abasto envía el pedido: el botón solo aprueba", () => {
  expect(html).not.toMatch(/aprobación y lo envía/);
  expect(html).toContain("Sin tu «dale» no sale nada.");
  expect(GRATIS.incluye).toContain("Abasto arma el pedido de cada proveedor; tú lo apruebas y lo envías");
  expect(PREMIUM_AGREGA).not.toContain("portales"); // el portal B2B es de Corporativo
  // /plan dice lo mismo que la portada: la conexión se coordina, no se promete con un sistema en particular.
  expect(PREMIUM_AGREGA).toContain("conexión con tu sistema de ventas, coordinada en la puesta en marcha");
  expect(PREMIUM_AGREGA).not.toMatch(/Bsale|Defontana/);
  expect(textoBotonAprobar(false)).toBe("Dale, aprobar");
  expect(textoBotonAprobar(true)).toBe("Dale, aprobar y enviar");
  // El paso 3 dibuja el botón de Gratis, con el mismo texto que la app.
  expect(html).toContain('<span class="pt-boton-falso">Dale, aprobar</span>');
  expect(html).not.toContain("Dale, aprobar y enviar");
});

test("dice para quién está hecho, con una frase por rubro, y de dónde viene sin nombres ni cifras", () => {
  expect(html).toMatch(/<h2 id="rubros"[^>]*>Hecho para ferreterías y repuestos<\/h2>/);
  const rubros = html.slice(html.indexOf('<ul class="pt-rubros__lista">'), html.indexOf('aria-labelledby="pt-resuelve"'));
  expect([...rubros.matchAll(/<h3>([^<]+)<\/h3>/g)].map((m) => m[1])).toEqual(["Ferreterías", "Repuestos automotrices", "Distribuidoras"]);
  expect(rubros.match(/<svg [^>]*class="lucide /g)).toHaveLength(3);
  expect(texto).toContain(
    "De dónde viene. Abasto lo creó alguien que trabajó en compras de una automotora. Por eso parte de lo que pasa en el mesón: el repuesto que falta cuando lo piden y el que lleva meses en la repisa.",
  );
});

test("lo que resuelve va en palabras del dueño", () => {
  const dolores = html.slice(html.indexOf('<dl class="pt-dolores">'), html.indexOf("</dl>", html.indexOf('<dl class="pt-dolores">')));
  expect([...dolores.matchAll(/<dt>([^<]+)<\/dt>/g)].map((m) => m[1])).toEqual(["Quedarte sin stock", "Plata parada en la bodega", "Pedidos armados a mano"]);
});

test("la portada ofrece Gratis, Premium y Corporativo, sin «1 sucursal» (decisión del fundador, 18-11-2026)", () => {
  expect(PLANES.map((p) => p.codigo)).toEqual(["pago", "corporativo"]);
  const multi = PLANES.find((p) => p.codigo === "pago");
  expect(multi?.nombre).toBe("Premium");
  expect(PLANES.find((p) => p.codigo === "corporativo")?.incluye.join(" ")).toMatch(/portales B2B/);
  expect(multi?.incluye.join(" ")).toMatch(/16 sucursales.*bodega central.*30 usuarios.*50\.000 productos/);
  expect(html).not.toContain("A conversar");
  expect(html).toContain("Crear cuenta gratis");
  expect(html).toContain('href="/registro?plan=pago"');
  expect(html).toContain('href="/registro?plan=corporativo"');
  expect(html).not.toContain('href="/registro?plan=una_sucursal"');
  expect(html).not.toContain("Gratis</h3>");
});

test("son tres planes y nada más: Gratis va primero, Premium destacado como recomendado, y no hay prueba por días", () => {
  const planes = html.slice(html.indexOf('<ul class="pt-planes">'), html.indexOf('aria-labelledby="preguntas"'));
  expect(planes.match(/<li class="pt-plan[ "]/g)).toHaveLength(3);
  expect([...planes.matchAll(/<h3>(?:<span class="([^"]+)">)?([^<]+)/g)].map((m) => [m[2], m[1]])).toEqual([
    ["Gratis para siempre", undefined],
    ["Premium", undefined],
    ["Corporativo", undefined],
  ]);
  expect(planes).toContain('<li class="pt-plan pt-plan--gratis">');
  for (const item of GRATIS.incluye) expect(planes).toContain(item);
  expect(planes).toMatch(/<a [^>]*href="\/registro"[^>]*>Crear cuenta gratis<\/a>/);
  expect(planes).toMatch(/<li class="pt-plan pt-plan--pago"><p class="pt-plan__marca"><span class="etiqueta etiqueta--ambar">Recomendado<\/span><\/p><h3>Premium<\/h3>/);
  expect(planes).toContain('<p class="pt-plan__base">Todo lo de Gratis, más:</p>');
  expect(planes).toContain('<p class="pt-plan__base">Todo lo de Premium, más:</p>');
  // El botón lleno es el de Premium; Gratis y Corporativo van con borde.
  expect(planes).toMatch(/<a class="pt-btn pt-btn--grande" href="\/registro\?plan=pago">Contratar<\/a>/);
  // La etiqueta ámbar se usa dos veces en toda la página: «Ejemplo» en el héroe y «Recomendado» en Premium.
  expect(cuantas(/class="etiqueta[ "]/g)).toBe(2);
  // Nunca una prueba de Premium por días: el plan gratis es la prueba.
  expect(texto).not.toMatch(/\bprueba\b/i);
  expect(texto).not.toMatch(/(14|15|30) días|días gratis/);
});

test("Gratis para siempre: sin fecha de término, y Premium dice punto por punto lo que agrega (25-11-2026)", () => {
  expect(GRATIS).toEqual({
    titulo: "Gratis para siempre",
    detalle: "1 sucursal, 2 usuarios, 5.000 productos, 10 proveedores. Sin tarjeta y sin fecha de término.",
    incluye: [
      "Qué comprar, cuánto y cuándo, con el porqué de cada número",
      "El semáforo de tu stock: qué se te acaba y qué te sobra",
      "Abasto arma el pedido de cada proveedor; tú lo apruebas y lo envías",
      "Tus órdenes de compra, desde el borrador hasta que llega el pedido",
    ],
    accion: { texto: "Crear cuenta gratis", href: "/registro" },
  });
  expect(PLANES.map((p) => p.accion.texto)).toEqual(["Contratar", "Hablemos"]);
  expect(PLANES.map((p) => p.base)).toEqual(["Todo lo de Gratis, más:", "Todo lo de Premium, más:"]);
  expect(PLANES.find((p) => p.codigo === "pago")?.incluye).toEqual([
    "Abasto envía tus pedidos al proveedor: te ahorras los correos y las llamadas",
    "Apruebas desde WhatsApp o Teams, sin entrar a la app",
    "Te enteras a tiempo, con avisos por correo y WhatsApp",
    "Todas tus sucursales en un lugar: hasta 16 sucursales, con bodega central y traslados entre ellas",
    "Todo tu equipo adentro: 30 usuarios y hasta 50.000 productos",
    "Sin topes de proveedores, cargas ni historial, y muchas más conversaciones con Abasto",
    "Conexión con tu sistema de ventas y stock, coordinada en la puesta en marcha",
  ]);
  expect(html).toContain("¿Es gratis de verdad?");
  expect(html).toContain("Sí. El plan Gratis no vence. Pagas solo si quieres que Abasto envíe tus pedidos, use WhatsApp o se conecte con tu sistema.");
  expect(html).toContain("¿Qué pasa si llego a un límite?");
  expect(html).toContain(
    "No se borra nada y lo esencial sigue funcionando: tus sugerencias, órdenes y stock. Abasto te avisa qué queda en pausa hasta el mes siguiente.",
  );
  expect(html).not.toContain("nada se bloquea");
});

test("la conexión con el sistema de ventas no se contradice: hoy planillas, y con Premium se coordina en la puesta en marcha", () => {
  expect(html).toContain("¿Se conecta solo con mi sistema de ventas?");
  expect(html).toContain(
    "Hoy partes con planillas: subes tus ventas y tu stock en Excel o CSV, exportados de tu sistema o como ya los llevas. La conexión con tu sistema de ventas es parte de Premium y la coordinamos contigo en la puesta en marcha.",
  );
  expect(html).not.toContain("Por ahora no.");
  // No se promete ninguna integración concreta como si ya funcionara.
  expect(html).not.toMatch(/Bsale|Defontana/);
});

const PRECIOS: Precios = {
  moneda: "UF",
  iva_incluido: false,
  planes: {
    una_sucursal: { mensual_uf: 2, sucursal_adicional_uf: null, puesta_en_marcha_uf: 0, puesta_en_marcha_gratis_anual: false },
    pago: { mensual_uf: 4, sucursal_adicional_uf: 1, puesta_en_marcha_uf: 5, puesta_en_marcha_gratis_anual: true },
    corporativo: { mensual_uf: null, sucursal_adicional_uf: null, puesta_en_marcha_uf: 5, puesta_en_marcha_gratis_anual: true },
  },
};

test("los precios visibles salen de la configuración, en UF + IVA (decisión del fundador, 18-11-2026)", () => {
  expect(textoPrecio(PRECIOS, "una_sucursal")).toEqual({ precio: "2 UF/mes + IVA", detalle: "sin instalación" });
  expect(textoPrecio(PRECIOS, "pago")).toEqual({
    precio: "4 UF/mes + IVA",
    detalle: "+ 1 UF por sucursal adicional · puesta en marcha 5 UF (gratis con contrato anual)",
  });
  const conPrecios = renderToStaticMarkup(<Portada precios={PRECIOS} />);
  expect(textoPrecio(PRECIOS, "corporativo").precio).toBe("A conversar");
  expect(conPrecios).toContain("A conversar");
  expect(conPrecios).toContain("4 UF/mes + IVA");
});

test("en la portada cada parte del precio va en su línea, sin puntos medios", () => {
  expect(partesPrecio(PRECIOS, "pago")).toEqual({
    precio: "4 UF/mes + IVA",
    partes: ["+ 1 UF por sucursal adicional", "puesta en marcha 5 UF (gratis con contrato anual)"],
  });
  expect(partesPrecio(PRECIOS, "corporativo")).toEqual({ precio: "A conversar", partes: ["te armamos una propuesta"] });
  expect(partesPrecio(null, "pago")).toEqual({ precio: "Precio en UF", partes: ["consulta el valor vigente"] });
  const conPrecios = renderToStaticMarkup(<Portada precios={PRECIOS} />);
  expect(conPrecios).toContain("<strong>4 UF/mes + IVA</strong><span>+ 1 UF por sucursal adicional</span><span>puesta en marcha 5 UF (gratis con contrato anual)</span>");
  expect(conPrecios).not.toContain(" · ");
  expect(html).toContain("<strong>Precio en UF</strong><span>consulta el valor vigente</span>");
});

test("el pie enlaza los términos y la privacidad, y las imágenes tienen texto alternativo", () => {
  expect(html).toContain('href="/terminos"');
  expect(html).toContain('href="/privacidad"');
  expect(html).toContain('href="/subencargados"');
  for (const img of html.match(/<img [^>]*>/g) ?? []) expect(img).toMatch(/alt="/);
});

test("el pie con la versión es del marco de la web: la portada no pinta otro", () => {
  // Un segundo <footer> a nivel de la página sería otro «contentinfo» y rompería el recorrido que busca la versión.
  expect(html).not.toContain("<footer");
});

test("cada sección tiene su título y los enlaces del menú llevan a secciones que existen", () => {
  const ids = new Set([...html.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]));
  const rotulos = [...html.matchAll(/<section [^>]*aria-labelledby="([^"]+)"/g)].map((m) => m[1]);
  expect(rotulos).toEqual(["pt-titulo", "como-funciona", "como-calcula", "rubros", "pt-resuelve", "planes", "preguntas", "pt-cierre"]);
  for (const id of rotulos) expect(ids, id).toContain(id);
  const anclas = [...html.matchAll(/href="#([^"]+)"/g)].map((m) => m[1]);
  expect(new Set(anclas)).toEqual(new Set(["contenido", "como-funciona", "como-calcula", "rubros", "planes", "preguntas"]));
  for (const id of anclas) expect(ids, id).toContain(id);
});

test("sigue las reglas del rediseño: sin estilos en línea, sin emoji, sin flechas ni puntos medios", () => {
  expect(html).not.toMatch(/ style="/); // la política de seguridad solo admite estilos de archivo
  expect(html).not.toMatch(/\p{Extended_Pictographic}/u);
  expect(html).not.toContain("→");
  expect(html).not.toContain(" · ");
  // Los botones dibujados dentro de los ejemplos no son enlaces ni botones: no se pueden enfocar ni apretar.
  expect(html).not.toContain("<button");
  expect(html).not.toMatch(/<a [^>]*pt-boton-falso/);
});

test("solo se aceptan planes conocidos desde la dirección", () => {
  expect(planElegido("pago")).toBe("pago");
  expect(planElegido("una_sucursal")).toBe("una_sucursal");
  expect(planElegido("gratis")).toBeNull();
  expect(planElegido("premium")).toBeNull();
  expect(planElegido(undefined)).toBeNull();
});
