import { describe, expect, it } from "vitest";

import { sinAvisosAjenos } from "./avisos_ajenos";

const deAfuera = new Headers({ "sec-fetch-site": "cross-site" });
const limpia = (url: string) => sinAvisosAjenos(new URL(url, "https://web.test"), deAfuera)?.toString() ?? null;

describe("sinAvisosAjenos", () => {
  it("deja un código de afuera solo en las páginas que lo traducen (revisión 12-12-2026 #6)", () => {
    expect(limpia("/entrar?error=sesion")).toBeNull();
    expect(limpia("/entrar/continuar?error=token_vencido")).toBeNull();
    expect(limpia("/inicio?error=Tu_cuenta_fue_bloqueada")).toBe("https://web.test/inicio");
    expect(limpia("/entrarx?error=sesion")).toBe("https://web.test/entrarx");
  });

  it("quita canal_error de afuera, que /perfil muestra tal cual", () => {
    expect(limpia("/perfil?canal_error=Llama_al_600")).toBe("https://web.test/perfil");
  });

  it("no toca lo que viene del propio sitio", () => {
    expect(sinAvisosAjenos(new URL("https://web.test/inicio?ok=Guardé"), new Headers({ "sec-fetch-site": "same-origin" }))).toBeNull();
  });
});
