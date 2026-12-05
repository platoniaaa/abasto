import { describe, expect, it } from "vitest";

import { entradaPara, rutaDeRegreso } from "./volver_a";

const TOKEN = "AbC-123_".repeat(5);

describe("a qué enlace del correo se vuelve después de entrar", () => {
  it.each(["aprobar", "ahora-no", "ajustar"])("acepta /%s/<token>", (ruta) => {
    expect(rutaDeRegreso(`/${ruta}/${TOKEN}`)).toBe(`/${ruta}/${TOKEN}`);
    expect(entradaPara(`/${ruta}/${TOKEN}`)).toBe(`/entrar/volver?a=${encodeURIComponent(`/${ruta}/${TOKEN}`)}`);
  });

  it.each([
    null,
    undefined,
    "",
    "/inicio",
    "/ordenes/o1",
    `//malo.example/aprobar/${TOKEN}`,
    `https://malo.example/aprobar/${TOKEN}`,
    `/aprobar/${TOKEN}?x=1`,
    `/aprobar/${TOKEN}/otro`,
    "/aprobar/../../x",
    "/aprobar/corto",
    `/aprobar/${TOKEN}\n`,
  ])("no acepta %s: sin redirección abierta", (ruta) => {
    expect(rutaDeRegreso(ruta)).toBeNull();
    expect(entradaPara(ruta)).toBe("/entrar");
  });
});
