// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const redirect = vi.fn((url: string) => {
  throw new Error(`redirect:${url}`);
});
const aviso = vi.hoisted(() => ({ actual: {} as { ok?: string; error?: string } }));
const dejarAviso = vi.fn();
vi.mock("../../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("../../../../lib/aviso_pagina", () => ({
  tomarAviso: async () => aviso.actual,
  dejarAviso: (...args: unknown[]) => dejarAviso(...args),
}));
vi.mock("next/navigation", () => ({ redirect: (url: string) => redirect(url) }));
vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));

import { ajustarPorEnlace } from "../../abastin/acciones";
import AjustarPorEnlace from "./page";

const TOKEN = "t".repeat(40);
const ENLACE = { orden_id: "o1", numero: 12, proveedor: "Ferretería Sur", texto: "¿Envío la orden a Ferretería Sur por $480.000?" };

describe("05 RF-ABA-152 · «Quiero ajustarla» desde el correo", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    redirect.mockClear();
    dejarAviso.mockClear();
    aviso.actual = {};
  });

  it("abrir la página solo lee la pregunta: no anota la respuesta ni gasta el enlace", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: ENLACE });
    const html = renderToStaticMarkup(await AjustarPorEnlace({ params: Promise.resolve({ token: TOKEN }) }));
    expect(html).toContain("Abrir el borrador para ajustarla");
    expect(html).toContain("OC N° 12 a Ferretería Sur");
    expect(llamarApi).toHaveBeenCalledTimes(1);
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/abastin/ahora_no/enlace", { metodo: "POST", cuerpo: { token: TOKEN } });
    expect(llamarApi).not.toHaveBeenCalledWith("/api/v1/abastin/ajustar/responder", expect.anything());
    expect(redirect).not.toHaveBeenCalled();
  });

  it("el botón anota la respuesta con el enlace de la pregunta y abre el borrador", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: { orden_id: "o1" } });
    await expect(ajustarPorEnlace(TOKEN)).rejects.toThrow("redirect:/ordenes/o1");
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/abastin/ajustar/responder", { metodo: "POST", cuerpo: { token: TOKEN } });
  });

  it("si el botón falla, vuelve al enlace con el motivo en la cookie, no en la dirección", async () => {
    llamarApi.mockResolvedValue({ ok: false, error: { mensaje: "Este enlace ya se usó o venció. Revisa la orden en Abasto." } });
    await expect(ajustarPorEnlace(TOKEN)).rejects.toThrow(`redirect:/ajustar/${TOKEN}`);
    expect(dejarAviso).toHaveBeenCalledWith(`/ajustar/${TOKEN}`, { error: "Este enlace ya se usó o venció. Revisa la orden en Abasto." });
  });

  it("un enlace usado o vencido lo explica y no abre nada", async () => {
    llamarApi.mockResolvedValue({ ok: false, error: { mensaje: "Este enlace ya se usó o venció. Revisa la orden en Abasto." } });
    const html = renderToStaticMarkup(await AjustarPorEnlace({ params: Promise.resolve({ token: TOKEN }) }));
    expect(html).toContain("ya se usó o venció");
    expect(redirect).not.toHaveBeenCalled();
  });
});
