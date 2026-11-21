import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./auth/servidor", () => ({ obtenerAuth: () => ({ config: { urlApi: "http://127.0.0.1:8040" } }) }));

import { BAJA_NO_SIRVE, BAJA_SIN_RED, errorDeBaja, llamarBaja } from "./correo_baja";

const TOKEN = ["sintetico", "firma"].join("."); // forma del token, sin valor real
const respuesta = (cuerpo: unknown, status = 200) => new Response(JSON.stringify(cuerpo), { status });

describe("baja de correos opcionales: llamada a la API (proto/correos)", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  it("un token sin forma no llama a la API", async () => {
    expect(await llamarBaja("consultar", "<script>")).toEqual({ ok: false, mensaje: BAJA_NO_SIRVE });
    expect(fetch).not.toHaveBeenCalled();
  });

  it("el token va en el cuerpo, nunca en la URL, y la respuesta trae si todavía recibe la categoría", async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta({ categoria: "resumen_matutino", nombre: "Resumen", mensaje: "m", activo: false }));
    expect(await llamarBaja("consultar", TOKEN)).toEqual({ ok: true, categoria: "resumen_matutino", nombre: "Resumen", mensaje: "m", activo: false });
    const [url, init] = vi.mocked(fetch).mock.calls[0]!;
    expect(url).toBe("http://127.0.0.1:8040/api/v1/correo/baja/consultar");
    expect(String(url)).not.toContain(TOKEN);
    expect(JSON.parse((init as RequestInit).body as string)).toEqual({ token: TOKEN });
    vi.mocked(fetch).mockResolvedValue(respuesta({ categoria: "renovacion", nombre: "R", mensaje: "m" }));
    expect(await llamarBaja("aplicar", TOKEN)).toMatchObject({ ok: true, activo: true });
    expect(vi.mocked(fetch).mock.calls[1]![0]).toBe("http://127.0.0.1:8040/api/v1/correo/baja");
  });

  it("los errores son textos fijos: no se repite lo que venga en la respuesta", async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta({ error: { mensaje: "Llama al +56 9 0000 0000" } }, 404));
    expect(await llamarBaja("aplicar", TOKEN)).toEqual({ ok: false, mensaje: BAJA_NO_SIRVE });
    vi.mocked(fetch).mockResolvedValue(respuesta({}, 503));
    expect(await llamarBaja("aplicar", TOKEN)).toEqual({ ok: false, mensaje: BAJA_SIN_RED });
    vi.mocked(fetch).mockRejectedValue(new TypeError("fetch failed"));
    expect(await llamarBaja("consultar", TOKEN)).toEqual({ ok: false, mensaje: BAJA_SIN_RED });
  });

  it("el error de la página es un código: un texto inventado en la URL no se muestra", () => {
    expect(errorDeBaja("1")).toMatch(/No pudimos/);
    expect(errorDeBaja("Llama al +56 9 0000 0000")).toBeNull();
    expect(errorDeBaja("constructor")).toBeNull();
    expect(errorDeBaja(undefined)).toBeNull();
  });
});
