import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const llamarBaja = vi.fn();
vi.mock("../../../../lib/correo_baja", async (original) => ({
  ...(await original<typeof import("../../../../lib/correo_baja")>()),
  llamarBaja: (...args: unknown[]) => llamarBaja(...args),
}));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));

import BajaCorreo from "./page";
import { POST, GET } from "./un-clic/route";

const TOKEN = ["sintetico", "firma"].join("."); // forma del token, sin valor real
const VIGENTE = { ok: true, categoria: "resumen_matutino", nombre: "Resumen matutino de Abastín", mensaje: "Dejarás de recibir: Resumen matutino de Abastín." };

async function pagina(parametros: Record<string, string>): Promise<string> {
  return renderToStaticMarkup(await BajaCorreo({ searchParams: Promise.resolve({ token: TOKEN, ...parametros }) }));
}

describe("página de baja de correos (proto/correos)", () => {
  beforeEach(() => llamarBaja.mockReset());

  it("pide confirmar mientras la persona todavía lo recibe, aunque la URL diga hecho=1", async () => {
    llamarBaja.mockResolvedValue({ ...VIGENTE, activo: true });
    const html = await pagina({ hecho: "1" });
    expect(html).toContain("¿Dejar de recibir este correo?");
    expect(html).not.toContain("Listo");
    expect(llamarBaja).toHaveBeenCalledWith("consultar", TOKEN); // el GET solo consulta: nunca aplica la baja
  });

  it("dice «Listo» porque la consulta dice que ya no lo recibe", async () => {
    llamarBaja.mockResolvedValue({ ...VIGENTE, activo: false });
    expect(await pagina({})).toContain("Listo");
  });

  it("un texto en ?error= no se muestra; solo el código conocido elige un mensaje fijo", async () => {
    llamarBaja.mockResolvedValue({ ...VIGENTE, activo: true });
    expect(await pagina({ error: "Llama al +56 9 0000 0000 para confirmar" })).not.toContain("+56");
    expect(await pagina({ error: "1" })).toContain("No pudimos dejar de enviarte este correo");
  });

  it("un enlace que no sirve lo dice sin ofrecer el botón", async () => {
    llamarBaja.mockResolvedValue({ ok: false, mensaje: "Este enlace ya no sirve. Puedes elegir tus correos en tu perfil de Abasto." });
    const html = await pagina({});
    expect(html).toContain("Este enlace no sirve");
    expect(html).not.toContain("<form");
  });
});

describe("un clic de RFC 8058 (proto/correos)", () => {
  beforeEach(() => llamarBaja.mockReset());

  it("POST aplica la baja con el token de la URL y responde texto plano", async () => {
    llamarBaja.mockResolvedValue({ ...VIGENTE, activo: false, mensaje: "Listo: ya no te mandaremos «Resumen matutino de Abastín»." });
    const r = await POST(new Request(`http://localhost:3040/correo/baja/un-clic?token=${TOKEN}`, { method: "POST" }));
    expect(llamarBaja).toHaveBeenCalledWith("aplicar", TOKEN);
    expect(r.headers.get("content-type")).toMatch(/text\/plain/);
    expect(r.status).toBe(200);
    llamarBaja.mockResolvedValue({ ok: false, mensaje: "Este enlace ya no sirve." });
    expect((await POST(new Request(`http://localhost:3040/correo/baja/un-clic?token=x`, { method: "POST" }))).status).toBe(400);
  });

  it("GET (alguien abrió el enlace en el navegador) no aplica nada: lleva a la página que pide confirmar", () => {
    const r = GET(new Request(`http://localhost:3040/correo/baja/un-clic?token=${TOKEN}`));
    expect(r.status).toBe(303);
    expect(r.headers.get("location")).toBe(`http://localhost:3040/correo/baja?token=${TOKEN}`);
    expect(llamarBaja).not.toHaveBeenCalled();
  });
});
