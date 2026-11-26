import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";

const respuesta = vi.hoisted(() => ({ limite: 3 as number | null }));
vi.mock("../../lib/api", () => ({
  llamarApi: async () => ({ ok: true, datos: { empresa_activa: { cupos: [{ clave: "historial_meses", limite: respuesta.limite, usado: 8, alcanzado: true, texto: null }] } } }),
}));

import { PieHistorial } from "./PieHistorial";

it("en Gratis dice que se ven los últimos 3 meses y que se guarda todo; en Premium no dice nada", async () => {
  respuesta.limite = 3;
  expect(renderToStaticMarkup(await PieHistorial())).toContain("Ves los últimos 3 meses. Guardamos todo tu historial; con Premium lo ves completo.");
  respuesta.limite = null;
  expect(await PieHistorial()).toBeNull();
});
