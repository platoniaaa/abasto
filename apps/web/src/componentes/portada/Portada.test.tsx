import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { GRATIS, partesPrecio, planElegido, PLANES, PREMIUM_AGREGA, type Precios, textoBotonAprobar, textoPrecio } from "../../lib/planes";
import { DESCRIPCION, DIAS_ENTRE_PEDIDOS, NIVEL_OBJETIVO, PEDIDOS, PLAZO_DIAS, simular, STOCK_DE_SEGURIDAD, STOCK_MINIMO, VENTA_DIARIA } from "./DienteDeSierra";
import { Portada } from "./Portada";
import { MODELO } from "./SeccionModelo";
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
  expect(html).toContain('<h1 id="pt-titulo">Automatiza las compras de tu empresa. Tú das el «dale».</h1>');
  // Abasto automatiza el proceso de compra: calcula, genera las órdenes y las envía, pero ninguna orden sale sin la aprobación
  // de una persona (01-12-2026 y 04-12-2026). El envío es de Premium y el héroe lo dice ahí mismo.
  expect(texto).toContain(
    "Abasto calcula qué comprar, cuánto y cuándo con un modelo de reposición, y te deja armada la orden de compra de cada proveedor para que la apruebes.",
  );
  expect(html).toContain(
    '<p class="pt-heroe__nota">Premium envía la orden al proveedor cuando la apruebas; si le compras por su portal B2B, te deja el archivo listo para cargar, y Corporativo la carga con tu revisión. En Gratis, Abasto te deja cada orden lista para que tú la mandes.</p>',
  );
  const heroe = html.slice(html.indexOf('aria-labelledby="pt-titulo"'), html.indexOf('aria-labelledby="pt-recorrido"'));
  expect(heroe).not.toMatch(/autom[aá]tic|sol[ao]s? (compra|envía)|sin intervención/i);
  expect(texto).not.toContain("te dice qué comprar");
  expect(texto).not.toMatch(/sin (tu )?aprobación/);
  expect(texto).not.toContain("Tu comprador digital calcula");
  const principal = html.match(/<a [^>]*pt-btn--ambar[^>]*>([^<]*)<\/a>/);
  expect(principal?.[0]).toContain('href="/registro"');
  expect(principal?.[1]).toBe("Crear cuenta gratis");
  expect(html).toMatch(/<a [^>]*href="#como-funciona"[^>]*>Ver cómo funciona<\/a>/);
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

test("el video del recorrido va entre el héroe y «Cómo funciona», parte solo y sin sonido, y se describe en texto", () => {
  const seccion = html.slice(html.indexOf('aria-labelledby="pt-recorrido"'), html.indexOf('aria-labelledby="como-funciona"'));
  expect(seccion).toMatch(/<h2 id="pt-recorrido" class="pt-titulo">Mira cómo trabaja<\/h2>/);
  const video = seccion.match(/<video [^>]*>/)?.[0] ?? "";
  for (const atributo of ["controls", "autoPlay", "muted", "loop", "playsInline"]) expect(video, atributo).toMatch(new RegExp(` ${atributo}=""`, "i"));
  expect(video).toContain('preload="metadata"');
  expect(video).toContain('poster="/portada/recorrido-poster.jpg"');
  expect(video).toMatch(/aria-label="[^"]+"/);
  expect(video).toContain('aria-describedby="pt-recorrido-texto"');
  // Del mismo origen (la política es default-src 'self') y los archivos existen en public/.
  expect(seccion).toContain('<source src="/portada/recorrido.webm" type="video/webm"/>');
  for (const archivo of ["recorrido.webm", "recorrido-poster.jpg"]) expect(existsSync(resolve(__dirname, "../../../public/portada", archivo)), archivo).toBe(true);
  for (const escena of ["qué está en riesgo", "cuánto comprar", "revisa y aprueba", "sabes si se atrasa", "Con tu aprobación"]) expect(seccion, escena).toContain(escena);
  expect(seccion).toContain('<p class="pt-nota">Envío y conexión con tu sistema incluidos en Premium</p>');
});

const guia = html.slice(html.indexOf('<fieldset class="pt-guia">'), html.indexOf("</fieldset>"));

test("cómo funciona son cuatro pestañas en orden, con la primera abierta y un ejemplo en cada panel", () => {
  expect([...guia.matchAll(/<label [^>]*class="pt-guia__paso [^"]+"><span aria-hidden="true">\d<\/span>([^<]+)<\/label>/g)].map((m) => m[1])).toEqual([
    "Conectas tus datos",
    "El modelo calcula",
    "Tú apruebas",
    "Envío y control",
  ]);
  expect(guia.match(/<input type="radio"/g)).toHaveLength(4);
  expect(guia.match(/<input [^>]*checked=""/g)).toHaveLength(1);
  expect(guia.match(/<p class="pt-frag__pie">Ejemplo<\/p>/g)).toHaveLength(4);
  expect(guia.match(/class="pt-frag__dibujo" role="img" aria-label="[^"]+"/g)).toHaveLength(4);
  expect(guia).toContain("Excel o CSV");
  expect(guia).toContain(`${PRODUCTOS_EJEMPLO} productos`); // la misma planilla de stock que muestra el héroe
});

test("cómo funciona marca lo que suma cada plan pagado y no promete compras sin aprobación", () => {
  const sumas = [...guia.matchAll(/<span class="pt-sello pt-sello--([a-z]+)">[^<]+<\/span>([^<]+)/g)].map((m) => [m[1], m[2]]);
  expect(sumas).toEqual([
    ["premium", "Conexión con tu sistema de ventas y stock. La coordinamos contigo en la puesta en marcha."],
    ["premium", "Todas tus sucursales, con bodega central y traslados entre ellas."],
    ["premium", "Apruebas también desde WhatsApp o Teams."],
    ["premium", "Abasto envía la orden al proveedor cuando das el «dale». Si a tu proveedor le compras por su portal B2B, te deja el archivo listo para cargar."],
    ["corporativo", "Abasto carga la orden en el portal de tu proveedor, y justo antes del «enviar» tú revisas que todo quedó bien y das el envío final. La carga la coordinamos contigo, portal por portal, en la puesta en marcha."],
  ]);
  expect(guia).toContain("Sin tu aprobación no sale nada.");
  expect(html).toContain("Abasto automatiza todo y tú solo apruebas. Calcula y genera la orden de compra");
  expect(html).toContain("Ninguna orden sale sin la aprobación de una persona.");
});

test("el paso 2 dice que el modelo decide las cantidades y la IA solo conversa, y lleva a la sección del modelo", () => {
  const modelo = guia.slice(guia.indexOf('<div class="pt-modelo">'), guia.indexOf("pt-panel--3"));
  expect(modelo).toContain("El modelo calcula, la IA solo conversa.");
  expect(modelo).toContain("nunca las decide");
  expect(modelo).toContain('<a href="#modelo">Así calcula el modelo</a>');
  expect(modelo).not.toContain("<details");
});

const reposicion = html.slice(html.indexOf('aria-labelledby="modelo"'), html.indexOf('aria-labelledby="rubros"'));

test("la sección del modelo, para quien lleva el abastecimiento: las cantidades salen del modelo y no de una IA", () => {
  expect(reposicion).toContain('<h2 id="modelo" class="pt-titulo pt-reposicion__titulo">Las cantidades salen de un modelo de reposición, no de una IA</h2>');
  expect(reposicion).toContain("La IA conversa contigo y te explica los números, pero no los calcula ni los cambia.");
  // Una sola fórmula, en palabras: la de la revisión periódica por defecto, S = d·(E + R + L) + SS (explicacion.py, FORMULA_POR_MODO).
  expect(reposicion).toContain(
    '<p class="pt-cuenta__formula"><span>Nivel objetivo</span><span><span class="pt-cuenta__signo">=</span> venta esperada hasta que llegue el próximo pedido</span><span><span class="pt-cuenta__signo">+</span> stock de seguridad</span></p>',
  );
  // El punto de pedido solo aparece como la variante de algunos productos, nunca como la regla general.
  expect(reposicion).not.toContain("<span>Punto de pedido</span>");
  expect(reposicion).not.toMatch(/Tiempo de entrega|tiempo de entrega/);
  expect(reposicion.match(/class="pt-cuenta__formula"/g)).toHaveLength(1);
  expect([...reposicion.matchAll(/<summary>([^<]+)</g)].map((m) => m[1])).toEqual(MODELO.map((m) => m.termino));
  expect(MODELO.map((m) => m.termino)).toEqual([
    "Posición de inventario",
    "Stock de seguridad",
    "Nivel de servicio por segmento",
    "Cuándo pedir y hasta dónde llenar",
    "Plazo de entrega medido",
    "Demanda depurada",
    "Clasificación ABC y patrón de venta",
    "Temporadas y casos especiales",
  ]);
  expect(reposicion.match(/<details name="pt-modelo"/g)).toHaveLength(8);
  // Lo que el motor hace de verdad (packages/engine/src/abasto_motor), con sus nombres de siempre.
  for (const palabra of [
    "lo que ya viene en camino y resta lo comprometido",
    "la espera hasta tu próximo pedido, el tiempo entre pedidos y el plazo de entrega",
    "Poisson",
    "Con el ajuste estándar va de 85 % a 98 %",
    "Tú eliges cuánto colchón quieres",
    "revisión periódica",
    "pide lo que falta para llegar al nivel objetivo",
    "(s,S), con punto de pedido, si el producto es importado, si el plazo es de 60 días hábiles o más o si el lote mínimo dura más",
    "mín-máx",
    "mínimo y al múltiplo de compra",
    "por proveedor y por sucursal",
    "regular",
    "errático",
    "esporádico",
    "grumoso",
    "la regla que la produjo y los datos que usó",
  ]) {
    expect(reposicion, palabra).toContain(palabra);
  }
  // Lo que el motor no garantiza: el nivel de servicio más alto para los críticos solo vale con el ajuste estándar.
  expect(reposicion).not.toMatch(/críticos tienen el más alto/);
  // Nada que el motor no haga: ni pronósticos con IA ni aprendizaje automático.
  expect(reposicion).not.toMatch(/inteligencia artificial calcula|machine learning|aprendizaje automático|predice con IA/i);
});

test("el diente de sierra: un gráfico accesible con la política real (revisión periódica) y cifras que cumplen la fórmula", () => {
  // S = d·(E + R + L) + SS, con la espera hasta el pedido E = 0.
  expect(NIVEL_OBJETIVO).toBe(VENTA_DIARIA * (DIAS_ENTRE_PEDIDOS + PLAZO_DIAS) + STOCK_DE_SEGURIDAD);
  expect(PEDIDOS.length).toBeGreaterThanOrEqual(5);
  for (const p of PEDIDOS) {
    // Cada orden llena hasta el nivel objetivo (con lo que ya viene en camino), a intervalos fijos y con el plazo del proveedor.
    const enCamino = PEDIDOS.filter((q) => q.pide < p.pide && q.llega > p.pide).reduce((suma, q) => suma + q.cantidad, 0);
    expect(p.stock + enCamino + p.cantidad).toBeCloseTo(NIVEL_OBJETIVO);
    expect(p.llega - p.pide).toBe(PLAZO_DIAS);
  }
  expect(PEDIDOS.slice(1).map((p, i) => p.pide - (PEDIDOS[i] as { pide: number }).pide)).toEqual(PEDIDOS.slice(1).map(() => DIAS_ENTRE_PEDIDOS));
  // En régimen se pide lo vendido en un intervalo y el stock baja justo al de seguridad antes de la entrega.
  expect(PEDIDOS[0]?.cantidad).toBe(VENTA_DIARIA * DIAS_ENTRE_PEDIDOS);
  // La semana de más venta se come parte del stock de seguridad, sin llegar a cero.
  expect(STOCK_MINIMO).toBeGreaterThan(0);
  expect(STOCK_MINIMO).toBeLessThan(STOCK_DE_SEGURIDAD);
  expect(Math.max(...PEDIDOS.map((p) => p.cantidad))).toBeGreaterThan(VENTA_DIARIA * DIAS_ENTRE_PEDIDOS);
  expect(simular(24).pedidos.map((p) => p.pide)).toEqual([2, 9, 16, 23]);

  const svgs = [...reposicion.matchAll(/<svg class="pt-sierra__svg[^]*?<\/svg>/g)].map((m) => m[0]);
  expect(svgs).toHaveLength(2); // ancho y angosto: el CSS muestra uno
  for (const svg of svgs) {
    // Nombre corto (título) y descripción aparte: la descripción larga no es el nombre accesible.
    expect(svg).toMatch(/^<svg class="pt-sierra__svg pt-sierra__svg--(ancho|angosto)" viewBox="0 0 \d+ \d+" role="img" aria-labelledby="(pt-sierra-[a-z]+-titulo)" aria-describedby="(pt-sierra-[a-z]+-desc)"/);
    expect(svg).toContain("<title id=");
    expect(svg).toContain(`<desc id=`);
    expect(svg).toContain(DESCRIPCION);
    expect(svg).toContain("tú la apruebas con tu «dale»");
    for (const rotulo of ["Nivel", "objetivo", "Stock de", "seguridad", "Plazo de entrega del proveedor", "Día de revisión", "Stock en bodega", "Tiempo", "Semana de más", "seguridad evita"]) expect(svg, rotulo).toContain(rotulo);
    expect(svg).toContain('class="pt-sierra__stock"');
    expect(svg).toContain('class="pt-sierra__colchon"');
    expect(svg).toContain('class="pt-sierra__objetivo"');
    // Ni una línea de punto de pedido ni una orden que «sale» sola.
    expect(svg).not.toMatch(/Punto de|pt-sierra__pedido|Sale la|Tiempo de entrega/);
  }
  expect(svgs[0]).toContain("Llega la");
  expect(reposicion).toContain(
    "<figcaption>Esquema con cifras ilustrativas. Abasto calcula el stock de seguridad y el nivel objetivo de cada producto en cada sucursal, con la regla que le toca.</figcaption>",
  );
});

test("la letra del gráfico se ve a 11 px o más: el dibujo ancho solo desde 900 px y el angosto con su ancho acotado", () => {
  const css = readFileSync(resolve(__dirname, "../../app/portada.css"), "utf-8");
  const ancho = (id: string) => Number(svgViewBoxAncho(id));
  function svgViewBoxAncho(id: string) {
    return reposicion.match(new RegExp(`pt-sierra__svg--${id}" viewBox="0 0 (\\d+)`))?.[1] ?? "0";
  }
  const pxLetra = (regla: RegExp) => Number(css.match(regla)?.[1]);
  const angostoPx = pxLetra(/\.pt-sierra__svg text \{[^}]*?font-size: ([\d.]+)px/);
  const anchoPx = pxLetra(/@media \(min-width: 900px\) \{[^]*?\.pt-sierra__svg text \{\s*font-size: ([\d.]+)px/);
  // Ancho útil más chico de cada dibujo: teléfono de 320 px (menos márgenes, relleno y borde) y pantalla de 900 px.
  expect((angostoPx * (320 - 32 - 16 - 2)) / ancho("angosto")).toBeGreaterThanOrEqual(11);
  expect((anchoPx * (900 - 64 - 32 - 2)) / ancho("ancho")).toBeGreaterThanOrEqual(11);
  expect(css).toMatch(/@media \(min-width: 900px\) \{\s*\.pt-sierra__svg--ancho \{\s*display: block;/);
  expect(css).not.toMatch(/@media \(min-width: 640px\) \{[^@]*pt-sierra__svg--ancho/);
});

test("en Gratis nada promete que Abasto envía el pedido: el botón solo aprueba", () => {
  expect(html).not.toMatch(/aprobación y lo envía/);
  expect(html).toContain("Sin tu aprobación no sale nada.");
  expect(GRATIS.incluye).toContain("Abasto arma el pedido de cada proveedor; tú lo apruebas y lo envías");
  expect(PREMIUM_AGREGA).toContain("archivo listo para cargar en portales B2B"); // Premium entrega el archivo; la carga automática es de Corporativo
  // /plan dice lo mismo que la portada: la conexión se coordina, no se promete con un sistema en particular.
  expect(PREMIUM_AGREGA).toContain("conexión con tu sistema de ventas, coordinada en la puesta en marcha");
  expect(PREMIUM_AGREGA).not.toMatch(/Bsale|Defontana/);
  expect(textoBotonAprobar(false)).toBe("Dale, aprobar");
  expect(textoBotonAprobar(true)).toBe("Dale, aprobar y enviar");
  // El paso 3 dibuja el botón de Gratis, con el mismo texto que la app.
  expect(html).toContain('<span class="pt-boton-falso">Dale, aprobar</span>');
  expect(html).not.toContain("Dale, aprobar y enviar");
});

test("dice para quién es sin nombrar rubros, y de dónde viene sin nombres ni cifras", () => {
  expect(html).toMatch(/<h2 id="rubros"[^>]*>Para empresas que viven de su inventario<\/h2>/);
  const rubros = html.slice(html.indexOf('<ul class="pt-rubros__lista">'), html.indexOf('aria-labelledby="pt-resuelve"'));
  expect([...rubros.matchAll(/<h3>([^<]+)<\/h3>/g)].map((m) => m[1])).toEqual(["Dueños y gerentes generales", "Equipos de abastecimiento", "Empresas con varias sucursales"]);
  expect(rubros.match(/<svg [^>]*class="lucide /g)).toHaveLength(3);
  expect(texto).toContain(
    "De dónde viene. Abasto lo creó alguien que trabajó en compras de una gran empresa. Por eso parte de un problema conocido: el producto que falta cuando lo piden y el que lleva meses sin venderse.",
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
  expect(PLANES.find((p) => p.codigo === "corporativo")?.incluye.join(" ")).toMatch(/Carga en portales B2B.*revisas y das el «enviar» final/);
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
    "Si a tu proveedor le compras por su portal B2B, te deja el archivo listo para cargar",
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
  expect(rotulos).toEqual(["pt-titulo", "pt-recorrido", "como-funciona", "modelo", "rubros", "pt-resuelve", "planes", "preguntas", "pt-cierre"]);
  for (const id of rotulos) expect(ids, id).toContain(id);
  const anclas = [...html.matchAll(/href="#([^"]+)"/g)].map((m) => m[1]);
  expect(new Set(anclas)).toEqual(new Set(["contenido", "como-funciona", "modelo", "rubros", "planes", "preguntas"]));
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
