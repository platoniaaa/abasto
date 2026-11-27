import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { hace } from "../../../lib/plataforma";

const llamarApi = vi.fn();
vi.mock("../../../lib/api", () => ({ llamarApi: (...args: unknown[]) => llamarApi(...args) }));

import TareasPanel from "./page";

const TAREA = {
  nombre: "conectores.sincronizar",
  texto: "Sincronización de los conectores",
  cada_minutos: 5,
  ultimo_exito_en: new Date(Date.now() - 3 * 60_000).toISOString(),
  ultima_falla_en: null,
  en_curso_desde: null,
  en_cola_desde: null,
};

async function pagina(datos: object): Promise<string> {
  const base = { trabajador: { latido_en: new Date().toISOString(), activo: true }, tareas: [TAREA], alerta: null, anteriores: [] };
  llamarApi.mockResolvedValue({ ok: true, datos: { ...base, ...datos } });
  return renderToStaticMarkup(await TareasPanel());
}

describe("/plataforma/tareas", () => {
  it("con el trabajador activo y todo al día muestra cada tarea con su frecuencia y su último éxito", async () => {
    const html = await pagina({});
    expect(llamarApi).toHaveBeenCalledWith("/api/v1/plataforma/tareas");
    expect(html).toContain("Trabajador activo");
    expect(html).toContain("Sincronización de los conectores");
    expect(html).toContain("cada 5 min");
    expect(html).toContain("Al día");
    expect(html).toContain("hace 3 min");
    expect(html).toContain("No hubo tareas detenidas.");
  });

  it("sin latido avisa que el trabajador no está corriendo", async () => {
    const html = await pagina({ trabajador: { latido_en: null, activo: false } });
    expect(html).toContain('role="alert"');
    expect(html).toContain("El trabajador no está corriendo");
  });

  it("muestra la alerta abierta con cada tarea detenida, su motivo en palabras y la marca en la tabla", async () => {
    const alerta = {
      abierta_en: "2026-11-27T13:00:00Z",
      ultima_ocurrencia_en: "2026-11-27T13:40:00Z",
      ocurrencias: 2,
      revisada_en: "2026-11-27T13:40:00Z",
      detenidas: [
        { tarea: "conectores.sincronizar", texto: "Sincronización de los conectores", motivo: "fallando", motivo_texto: "Corre, pero falla cada vez", desde: "2026-11-27T13:00:00Z", minutos: 40 },
      ],
    };
    const anteriores = [{ abierta_en: "2026-11-26T10:00:00Z", atendida_en: "2026-11-26T10:30:00Z", ocurrencias: 1, nota: "Se resolvió sola", tareas: ["Correos programados del ciclo de la cuenta"] }];
    const html = await pagina({ alerta, anteriores });
    expect(html).toContain("Una tarea detenida");
    expect(html).toContain("Corre, pero falla cada vez");
    expect(html).toContain("40 min");
    expect(html).toContain("2 veces");
    expect(html).toContain("Detenida");
    expect(html).toContain("Se resolvió sola");
    expect(html).toContain("Correos programados del ciclo de la cuenta");
  });
});

describe("hace", () => {
  it("dice el tiempo transcurrido en palabras", () => {
    const ahora = Date.parse("2026-11-27T12:00:00Z");
    expect(hace(null, ahora)).toBe("nunca");
    expect(hace("2026-11-27T11:59:52Z", ahora)).toBe("hace 8 s");
    expect(hace("2026-11-27T11:48:00Z", ahora)).toBe("hace 12 min");
    expect(hace("2026-11-27T09:00:00Z", ahora)).toBe("hace 3 h");
    expect(hace("2026-11-24T12:00:00Z", ahora)).toBe("hace 3 días");
  });
});
