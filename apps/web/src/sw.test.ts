// El service worker de public/sw.js, evaluado con un `self` falso: qué guarda, qué nunca toca y qué hace sin conexión (proto/pwa).
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { beforeEach, expect, test } from "vitest";

const CODIGO = readFileSync(join(__dirname, "..", "public", "sw.js"), "utf-8");
const ORIGEN = "https://app.abasto.test";

type Oyente = (evento: Record<string, unknown>) => void;

class CacheFalsa {
  guardadas = new Map<string, Response>();
  async match(p: Request | string) {
    return this.guardadas.get(typeof p === "string" ? new URL(p, ORIGEN).href : p.url)?.clone();
  }
  async put(p: Request, r: Response) {
    this.guardadas.set(p.url, r);
  }
  async addAll(rutas: string[]) {
    for (const r of rutas) this.guardadas.set(new URL(r, ORIGEN).href, new Response(`precarga ${r}`));
  }
}

let oyentes: Record<string, Oyente>;
let cachesFalsas: Map<string, CacheFalsa>;
let red: (p: Request) => Promise<Response>;
let modulo: { esEstatico: (u: URL, m: string) => boolean; urlSegura: (u: string) => string; CACHE: string };
let notificaciones: Array<{ titulo: string; opciones: Record<string, unknown> }>;

beforeEach(() => {
  oyentes = {};
  cachesFalsas = new Map();
  notificaciones = [];
  red = async () => new Response("red", { status: 200 });
  const self = {
    location: new URL(ORIGEN),
    addEventListener: (tipo: string, f: Oyente) => (oyentes[tipo] = f),
    skipWaiting: async () => undefined,
    clients: { claim: async () => undefined, matchAll: async () => [], openWindow: async () => null },
    registration: { showNotification: async (titulo: string, opciones: Record<string, unknown>) => void notificaciones.push({ titulo, opciones }) },
  };
  const caches = {
    open: async (n: string) => cachesFalsas.get(n) ?? (cachesFalsas.set(n, new CacheFalsa()), cachesFalsas.get(n)!),
    keys: async () => [...cachesFalsas.keys()],
    delete: async (n: string) => cachesFalsas.delete(n),
  };
  const contenedor = { exports: {} as typeof modulo };
  new Function("self", "caches", "fetch", "module", CODIGO)(self, caches, (p: Request) => red(p), contenedor);
  modulo = contenedor.exports;
});

/** Despacha un `fetch` y devuelve la respuesta que eligió el service worker, o `null` si no lo tomó (va directo a la red). */
async function pedir(ruta: string, init: RequestInit & { modo?: string } = {}): Promise<Response | null> {
  const peticion = new Request(new URL(ruta, ORIGEN), init);
  Object.defineProperty(peticion, "mode", { value: init.modo ?? "cors" });
  let respuesta: Promise<Response> | null = null;
  oyentes.fetch({ request: peticion, respondWith: (r: Promise<Response>) => (respuesta = r) });
  return respuesta ? await respuesta : null;
}

test("proto/pwa · nunca guarda ni intercepta la API, ni con GET ni con otros métodos", async () => {
  expect(modulo.esEstatico(new URL("/api/v1/ordenes", ORIGEN), "GET")).toBe(false);
  expect(modulo.esEstatico(new URL("/api/auth/get-session", ORIGEN), "GET")).toBe(false);
  expect(await pedir("/api/v1/ordenes")).toBeNull();
  expect(await pedir("/api/v1/ordenes", { method: "POST", body: "{}" })).toBeNull();
  const guardadas = [...cachesFalsas.values()].flatMap((c) => [...c.guardadas.keys()]);
  expect(guardadas.some((u) => u.includes("/api/"))).toBe(false);
});

test("proto/pwa · las páginas van siempre a la red y no quedan guardadas; sin red se ve «sin conexión»", async () => {
  oyentes.install({ waitUntil: () => undefined });
  await new Promise((r) => setTimeout(r, 0));
  const pagina = await pedir("/ordenes/123", { modo: "navigate" });
  expect(await pagina?.text()).toBe("red");
  const guardadas = [...cachesFalsas.values()].flatMap((c) => [...c.guardadas.keys()]);
  expect(guardadas.some((u) => u.includes("/ordenes"))).toBe(false);
  red = async () => {
    throw new TypeError("sin red");
  };
  expect(await (await pedir("/inicio", { modo: "navigate" }))?.text()).toBe("precarga /sin-conexion.html");
  // los datos de las pantallas (RSC, con parámetros) tampoco se tocan
  expect(await pedir("/inicio?_rsc=abc")).toBeNull();
  expect(await pedir("https://otro.test/_next/static/x.js")).toBeNull();
});

test("proto/pwa · los estáticos públicos se guardan y se sirven desde la caché", async () => {
  expect(modulo.esEstatico(new URL("/_next/static/chunks/app.js", ORIGEN), "GET")).toBe(true);
  expect(modulo.esEstatico(new URL("/iconos/icono-192.png", ORIGEN), "GET")).toBe(true);
  expect(modulo.esEstatico(new URL("/marca/abasto-logo-icono.png", ORIGEN), "GET")).toBe(true);
  await pedir("/_next/static/chunks/app.js");
  red = async () => new Response("otra");
  expect(await (await pedir("/_next/static/chunks/app.js"))?.text()).toBe("red");
  red = async () => new Response("privado", { headers: { "Cache-Control": "private" } });
  await pedir("/marca/otro.png");
  expect([...cachesFalsas.get(modulo.CACHE)!.guardadas.keys()].some((u) => u.endsWith("/marca/otro.png"))).toBe(false);
});

test("proto/pwa · «limpiar» al cerrar sesión borra todas las cachés y deja solo la precarga pública", async () => {
  const vieja = new CacheFalsa();
  vieja.guardadas.set(`${ORIGEN}/algo`, new Response("x"));
  cachesFalsas.set("otra-cache", vieja);
  await pedir("/_next/static/chunks/app.js");
  let espera: Promise<unknown> = Promise.resolve();
  oyentes.message({ data: { tipo: "limpiar" }, waitUntil: (p: Promise<unknown>) => (espera = p) });
  await espera;
  expect([...cachesFalsas.keys()]).toEqual([modulo.CACHE]);
  expect([...cachesFalsas.get(modulo.CACHE)!.guardadas.keys()].every((u) => !u.includes("/_next/"))).toBe(true);
});

test("proto/pwa · el push muestra la notificación y al tocarla solo abre rutas de Abasto", async () => {
  let espera: Promise<unknown> = Promise.resolve();
  const datos = { titulo: "Orden lista para aprobar", cuerpo: "La OC N° 7 espera tu aprobación.", url: "/ordenes/abc", etiqueta: "aviso-1" };
  oyentes.push({ data: { json: () => datos }, waitUntil: (p: Promise<unknown>) => (espera = p) });
  await espera;
  expect(notificaciones[0].titulo).toBe("Orden lista para aprobar");
  expect(notificaciones[0].opciones.data).toEqual({ url: `${ORIGEN}/ordenes/abc` });
  expect(modulo.urlSegura("https://malo.test/robar")).toBe(`${ORIGEN}/inicio`);
  expect(modulo.urlSegura("javascript:alert(1)")).toBe(`${ORIGEN}/inicio`);
});
