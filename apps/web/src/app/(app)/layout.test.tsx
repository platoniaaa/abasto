import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

import { isValidElement, type ReactElement, type ReactNode, Suspense } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";

const plan = vi.hoisted(() => ({ codigo: "gratis", cupos: [] as unknown[], terminos: false }));
// Como el de Next.js: redirect() interrumpe lo que sigue lanzando.
vi.mock("next/navigation", () => ({
  redirect: (ruta: string) => {
    throw new Error(`REDIRECT:${ruta}`);
  },
}));
const ruta_pedida = vi.hoisted(() => ({ valor: null as string | null }));
vi.mock("next/headers", () => ({ cookies: async () => new Map(), headers: async () => ({ get: () => ruta_pedida.valor }) }));
const sesion = vi.hoisted(() => ({ actual: { nombre: "Ana", esSuperAdmin: false, empresaActivaId: "e1", segundaClave: true } as unknown }));
vi.mock("../../lib/auth/sesion", () => ({ sesionActual: async () => sesion.actual }));
vi.mock("../../lib/api", () => ({
  COOKIE_ACCESO_SOPORTE: "x",
  llamarApi: async (ruta: string) =>
    ruta === "/api/v1/sesion"
      ? { ok: true, datos: { terminos_pendientes: plan.terminos, empresa_activa: { id: "e1", nombre_fantasia: "Los Aromos", rol: "comprador", plan_codigo: plan.codigo, cupos: plan.cupos } } }
      : { ok: false, estado: 404, error: { codigo: "X", mensaje: "x" } },
}));
vi.mock("./MarcoFlujo", () => ({
  MarcoFlujo: ({ persona, cargo, insignia, aviso }: { persona: string; cargo: string; insignia: string; aviso: ReactNode }) => (
    <>
      <p data-persona={persona} data-cargo={cargo} data-insignia={insignia} />
      {aviso}
    </>
  ),
}));
vi.mock("./soporte", () => ({ salirDeSoporte: vi.fn() }));
vi.mock("../../componentes/ejemplo/FranjaEjemplo", () => ({ FranjaEjemplo: () => null }));

import { CargaInicial } from "../../componentes/app/CargaInicial";
import LayoutFlujo, { MarcoApp, verificarAcceso } from "./layout";

const marco = async () => renderToStaticMarkup(await MarcoApp({ children: null, acceso: await verificarAcceso() }));

// El armazón recibe por separado quién es, su rol y la insignia del plan: los presenta sin unirlos con puntos medios.
it.each([
  ["gratis", "Gratis para siempre"],
  ["prueba", "Gratis para siempre"],
  ["pago", "Plan Premium"],
])("el encabezado con el plan %s presenta a Ana como Comprador y su insignia dice «%s»", async (codigo, insignia) => {
  plan.codigo = codigo;
  plan.cupos = [];
  const html = await marco();
  expect(html).toContain(`<p data-persona="Ana" data-cargo="Comprador" data-insignia="${insignia}"></p>`);
  expect(html).not.toMatch(/prueba/i);
});

it("el aviso de límite aparece solo con un cupo que deja algo en pausa, con el texto de la API; nunca por el historial ni la sucursal", async () => {
  plan.codigo = "gratis";
  const cupo = (clave: string, alcanzado: boolean, texto: string | null) => ({ clave, limite: 4, usado: 4, alcanzado, texto });
  plan.cupos = [
    cupo("historial_meses", true, "Ves los últimos 3 meses."),
    cupo("limite_sucursales", true, "Ya tienes todas las sucursales de tu plan."),
    cupo("limite_proveedores", false, null),
  ];
  expect(await marco()).not.toContain('role="status"');
  plan.cupos = [cupo("limite_cargas_mes", true, "Ya usaste tus 4 cargas de este mes.")];
  const html = await marco();
  expect(html).toContain("Ya usaste tus 4 cargas de este mes.");
  expect(html).not.toContain("Ver planes"); // el Comprador no elige plan
});

it("al abrir la app con sesión, la pantalla azul de carga cubre el marco mientras llega la primera pantalla", async () => {
  sesion.actual = { nombre: "Ana", esSuperAdmin: false, empresaActivaId: "e1", segundaClave: true };
  const arbol = (await LayoutFlujo({ children: null })) as ReactElement<{ fallback: ReactNode; children: ReactElement }>;
  expect(arbol.type).toBe(Suspense);
  expect(isValidElement(arbol.props.fallback) && arbol.props.fallback.type).toBe(CargaInicial);
  expect(arbol.props.children.type).toBe(MarcoApp);
});

// Los redirects del marco van antes del Suspense: ahí el código HTTP todavía no se fijó y sale un 307 de verdad (guía de streaming de Next.js 16).
it("con una cookie vieja (sin sesión válida) el layout redirige a /entrar antes de abrir el Suspense: nunca llega a armar la pantalla de carga", async () => {
  sesion.actual = null;
  await expect(LayoutFlujo({ children: null })).rejects.toThrow("REDIRECT:/entrar");
});

it("sin sesión, un enlace del correo guarda su ruta para volver después de entrar; cualquier otra ruta, no", async () => {
  sesion.actual = null;
  const token = "t".repeat(40);
  for (const ruta of ["aprobar", "ahora-no", "ajustar"]) {
    ruta_pedida.valor = `/${ruta}/${token}`;
    await expect(LayoutFlujo({ children: null })).rejects.toThrow(`REDIRECT:/entrar/volver?a=${encodeURIComponent(`/${ruta}/${token}`)}`);
  }
  for (const ajena of ["//malo.example/aprobar/" + token, "/inicio", "/aprobar/../../x", "https://malo.example/aprobar/" + token]) {
    ruta_pedida.valor = ajena;
    await expect(LayoutFlujo({ children: null })).rejects.toThrow("REDIRECT:/entrar");
  }
  ruta_pedida.valor = null;
});

it("sin empresa activa o con términos pendientes, también redirige antes del Suspense", async () => {
  sesion.actual = { nombre: "Ana", esSuperAdmin: false, empresaActivaId: null, segundaClave: true };
  await expect(LayoutFlujo({ children: null })).rejects.toThrow("REDIRECT:/crear-empresa");
  sesion.actual = { nombre: "Ana", esSuperAdmin: false, empresaActivaId: "e1", segundaClave: true };
  plan.terminos = true;
  await expect(LayoutFlujo({ children: null })).rejects.toThrow(/REDIRECT:/);
  plan.terminos = false;
});

it("la pantalla de carga es azul Abasto con el logo al centro y avisa a los lectores de pantalla", () => {
  const html = renderToStaticMarkup(<CargaInicial />);
  expect(html).toContain('<div class="carga-inicial">');
  // La región en vivo existe desde el primer cuadro y su texto es lo que cambia: un lector de pantalla anuncia ese cambio.
  expect(html).toContain('<span class="oculto-visual" role="status"></span>');
  expect(html).toContain('<img src="/marca/abasto-logo-vertical-crema.png" alt="" width="560" height="418"');
  expect(html).not.toContain(" style=");
});

it("la pantalla de carga cubre todo en azul Abasto, el mismo del manifiesto, y su logo existe", () => {
  const css = readFileSync(resolve(__dirname, "../globals.css"), "utf-8");
  const regla = css.match(/\.carga-inicial \{[^}]*\}/)?.[0] ?? "";
  expect(regla).toMatch(/position: fixed;/);
  expect(regla).toMatch(/inset: 0;/);
  expect(regla).toMatch(/background: var\(--petroleo\);/);
  expect(css).toMatch(/--petroleo: #0e5a74;/);
  expect(existsSync(resolve(__dirname, "../../../public/marca/abasto-logo-vertical-crema.png"))).toBe(true);
});
