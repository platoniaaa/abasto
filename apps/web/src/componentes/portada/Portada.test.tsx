import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { GRATIS, planElegido, PLANES, PREMIUM_AGREGA, type Precios, textoBotonAprobar, textoPrecio } from "../../lib/planes";
import { Portada } from "./Portada";

const html = renderToStaticMarkup(<Portada />);

test("la portada lleva a entrar y a crear cuenta desde la cabecera", () => {
  expect(html).toContain('href="/entrar"');
  expect(html).toContain('href="/registro"');
  expect(html).toContain("Crear cuenta");
});

test("la portada ofrece Gratis, Premium y Corporativo, sin «1 sucursal» (decisión del fundador, 18-11-2026)", () => {
  expect(PLANES.map((p) => p.codigo)).toEqual(["pago", "corporativo"]);
  const multi = PLANES.find((p) => p.codigo === "pago");
  expect(multi?.nombre).toBe("Premium");
  expect(PLANES.find((p) => p.codigo === "corporativo")?.incluye.join(" ")).toMatch(/portales B2B/);
  expect(multi?.incluye.join(" ")).toMatch(/16 sucursales.*bodega central.*30 usuarios.*50\.000 productos/);
  expect(html).not.toContain("A conversar");
  expect(html).toContain("Crear cuenta gratis");
  expect(html).toContain("Gratis para siempre.");
  expect(html).toContain('href="/registro?plan=pago"');
  expect(html).toContain('href="/registro?plan=corporativo"');
  expect(html).not.toContain('href="/registro?plan=una_sucursal"');
  expect(html).not.toContain("Gratis</h3>");
});

test("el pie enlaza los términos y la privacidad, y las imágenes tienen texto alternativo", () => {
  expect(html).toContain('href="/terminos"');
  expect(html).toContain('href="/privacidad"');
  for (const img of html.match(/<img [^>]*>/g) ?? []) expect(img).toMatch(/alt="/);
});

test("solo se aceptan planes conocidos desde la dirección", () => {
  expect(planElegido("pago")).toBe("pago");
  expect(planElegido("una_sucursal")).toBe("una_sucursal");
  expect(planElegido("gratis")).toBeNull();
  expect(planElegido("premium")).toBeNull();
  expect(planElegido(undefined)).toBeNull();
});

test("Gratis para siempre: sin fecha de término, y Premium agrega lo que necesita integraciones (25-11-2026)", () => {
  expect(GRATIS).toEqual({
    titulo: "Gratis para siempre",
    detalle: "1 sucursal, 2 usuarios, 5.000 productos, 10 proveedores. Sin tarjeta y sin fecha de término.",
    accion: { texto: "Crear cuenta gratis", href: "/registro" },
  });
  expect(PLANES.map((p) => p.accion.texto)).toEqual(["Contratar", "Hablemos"]);
  expect(PLANES.find((p) => p.codigo === "pago")?.incluye).toContain(PREMIUM_AGREGA);
  expect(html).toContain("¿Es gratis de verdad?");
  expect(html).toContain("Sí. El plan Gratis no vence. Pagas solo si quieres que Abastín envíe tus pedidos, use WhatsApp o se conecte con tu sistema.");
  expect(html).toContain("¿Qué pasa si llego a un límite?");
  expect(html).toContain(
    "No se borra nada y lo esencial sigue funcionando: tus sugerencias, órdenes y stock. Abastín te avisa qué queda en pausa hasta el mes siguiente.",
  );
  expect(html).not.toContain("nada se bloquea");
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

test("en Gratis nada promete que Abastín envía el pedido: el botón solo aprueba", () => {
  expect(html).not.toMatch(/aprobación y lo envía/);
  expect(html).toContain("con Premium Abastín lo envía por ti");
  expect(PREMIUM_AGREGA).not.toContain("portales"); // el portal B2B es de Corporativo
  expect(textoBotonAprobar(false)).toBe("Dale, aprobar");
  expect(textoBotonAprobar(true)).toBe("Dale, aprobar y enviar");
});
