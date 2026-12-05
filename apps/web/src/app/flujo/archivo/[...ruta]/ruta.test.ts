import { beforeEach, describe, expect, it, vi } from "vitest";

const dobles = vi.hoisted(() => ({ cruda: vi.fn() }));
vi.mock("../../../../lib/flujo", () => ({ llamarApiCruda: dobles.cruda }));

import { GET } from "./route";

const ID = "0f8fad5b-d9cb-469f-a165-70867728950e";
const SUC = "7c9e6679-7425-40de-944b-e07fc1f90ae7";

function pedir(ruta: string, consulta = "") {
  return GET(new Request(`http://localhost:3000/flujo/archivo/${ruta}${consulta}`), {
    params: Promise.resolve({ ruta: ruta.split("/") }),
  });
}

function archivo(tipo = "text/csv; charset=utf-8") {
  return new Response("a;b\r\n", {
    headers: { "Content-Type": tipo, "Content-Disposition": 'attachment; filename="x.csv"', "Cache-Control": "no-store" },
  });
}

describe("descargas por el servidor de la web", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    dobles.cruda.mockResolvedValue(archivo());
  });

  it("solo deja pasar las rutas de la lista blanca", async () => {
    expect((await pedir("ordenes/otra/cosa")).status).toBe(404);
    expect((await pedir(`ordenes/${ID}/sistemas`)).status).toBe(404);
    expect(dobles.cruda).not.toHaveBeenCalled();
    expect((await pedir(`ordenes/${ID}/sistema`)).status).toBe(200);
    expect((await pedir("ordenes/sistema")).status).toBe(200);
  });

  it("la OC para tu sistema reenvía solo el formato válido y deja pasar no-store", async () => {
    const r = await pedir(`ordenes/${ID}/sistema`, "?formato=xlsx&token=robado&desde=2026-12-01");
    expect(dobles.cruda).toHaveBeenCalledWith(`ordenes/${ID}/sistema?formato=xlsx&desde=2026-12-01`);
    expect(r.headers.get("Cache-Control")).toBe("no-store");
    expect(r.headers.get("Content-Disposition")).toBe('attachment; filename="x.csv"');
  });

  it("el lote reenvía fechas, sucursal y proveedor válidos y descarta lo raro", async () => {
    await pedir(
      "ordenes/sistema",
      `?formato=csv&desde=2026-12-01&hasta=2026-12-31&sucursal_id=${SUC}&proveedor_id=no-es-uuid&otra=1&formato_extra=json`,
    );
    expect(dobles.cruda).toHaveBeenCalledWith(`ordenes/sistema?formato=csv&desde=2026-12-01&hasta=2026-12-31&sucursal_id=${SUC}`);
    await pedir("ordenes/sistema", "?formato=exe&desde=1-12-2026&hasta=2026-12-31%27");
    expect(dobles.cruda).toHaveBeenLastCalledWith("ordenes/sistema");
  });

  it("las demás descargas no reenvían parámetros", async () => {
    await pedir(`ordenes/${ID}/excel`, "?formato=csv&desde=2026-12-01");
    expect(dobles.cruda).toHaveBeenCalledWith(`ordenes/${ID}/excel`);
  });

  async function errorDelLote(respuesta: Response) {
    dobles.cruda.mockResolvedValue(respuesta);
    const r = await pedir("ordenes/sistema", "?desde=2026-01-01&hasta=2026-12-31");
    expect(r.status).toBe(303);
    const destino = new URL(r.headers.get("Location") ?? "", "http://localhost:3000");
    expect(destino.pathname).toBe("/ordenes/descargar");
    return destino.searchParams.get("error");
  }

  it("un error del lote vuelve al formulario con el código del motivo, nunca con el texto de la API", async () => {
    const cuerpo = (motivo: unknown, mensaje: string) =>
      JSON.stringify({ error: { codigo: "VALIDACION", mensaje, detalle: { motivo } } });
    expect(await errorDelLote(new Response(cuerpo("rango_largo", "El rango máximo es de 3 meses."), { status: 422 }))).toBe(
      "rango_largo",
    );
    expect(await errorDelLote(new Response(cuerpo("sin_ordenes_sucursales", "x"), { status: 404 }))).toBe("sin_ordenes_sucursales");
    expect(await errorDelLote(new Response(cuerpo("Llama al +56 9", "Llama al +56 9"), { status: 422 }))).toBe("general");
    expect(await errorDelLote(new Response("no es json", { status: 500 }))).toBe("general");
    expect(await errorDelLote(new Response(null, { status: 429 }))).toBe("limite");
  });

  it("un error de una sola OC vuelve a su orden con el código de lo que pasó, no a una página en blanco", async () => {
    const volver = async (estado: number) => {
      dobles.cruda.mockResolvedValue(new Response(null, { status: estado }));
      const r = await pedir(`ordenes/${ID}/sistema`, "?formato=csv");
      expect(r.status).toBe(303);
      const destino = new URL(r.headers.get("Location") ?? "", "http://localhost:3000");
      expect(destino.pathname).toBe(`/ordenes/${ID}`);
      return destino.searchParams.get("descarga");
    };
    expect(await volver(429)).toBe("limite");
    expect(await volver(403)).toBe("sin_permiso");
    expect(await volver(404)).toBe("no_encontrada");
    expect(await volver(500)).toBe("general");
  });

  it("una descarga que no es del formato para tu sistema devuelve su estado, sin redirigir", async () => {
    dobles.cruda.mockResolvedValue(new Response(null, { status: 409 }));
    expect((await pedir(`ordenes/${ID}/pdf`)).status).toBe(409);
  });

  it("sin sesión responde 401", async () => {
    dobles.cruda.mockResolvedValue(null);
    expect((await pedir("ordenes/sistema")).status).toBe(401);
  });
});
