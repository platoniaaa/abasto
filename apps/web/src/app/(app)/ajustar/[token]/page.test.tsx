// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarApi = vi.fn();
const redirect = vi.fn((url: string) => {
  throw new Error(`redirect:${url}`);
});
vi.mock("../../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));
vi.mock("next/navigation", () => ({ redirect: (url: string) => redirect(url) }));
vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));

import AjustarPorEnlace from "./page";

const TOKEN = "t".repeat(40);

describe("05 RF-ABA-152 · «Quiero ajustarla» desde el correo", () => {
  beforeEach(() => {
    llamarApi.mockReset();
    redirect.mockClear();
  });

  it("anota la respuesta con el enlace de la pregunta y abre el borrador", async () => {
    llamarApi.mockResolvedValue({ ok: true, datos: { orden_id: "o1" } });
    await expect(AjustarPorEnlace({ params: Promise.resolve({ token: TOKEN }) })).rejects.toThrow("redirect:/ordenes/o1");
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/abastin/ajustar/responder", { metodo: "POST", cuerpo: { token: TOKEN } });
  });

  it("un enlace usado o vencido lo explica y no abre nada", async () => {
    llamarApi.mockResolvedValue({ ok: false, error: { mensaje: "Este enlace ya se usó o venció. Revisa la orden en Abasto." } });
    const html = renderToStaticMarkup(await AjustarPorEnlace({ params: Promise.resolve({ token: TOKEN }) }));
    expect(html).toContain("ya se usó o venció");
    expect(redirect).not.toHaveBeenCalled();
  });
});
