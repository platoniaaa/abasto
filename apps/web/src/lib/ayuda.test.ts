import { afterEach, describe, expect, test, vi } from "vitest";

import { enlaceWhatsApp, MENSAJE_AYUDA } from "./ayuda";

afterEach(() => vi.unstubAllEnvs());

const con = (numero: string) => ({ ABASTO_WHATSAPP_AYUDA: numero });

describe("enlaceWhatsApp · sin la variable no hay enlace", () => {
  test("sin ABASTO_WHATSAPP_AYUDA devuelve null", () => {
    expect(enlaceWhatsApp(undefined, {})).toBeNull();
    expect(enlaceWhatsApp("Hola", {})).toBeNull();
  });

  test("vacía o en blanco es lo mismo que no tenerla", () => {
    expect(enlaceWhatsApp(undefined, con(""))).toBeNull();
    expect(enlaceWhatsApp(undefined, con("   "))).toBeNull();
  });

  test("por defecto lee el entorno del proceso", () => {
    vi.stubEnv("ABASTO_WHATSAPP_AYUDA", "");
    expect(enlaceWhatsApp()).toBeNull();
    vi.stubEnv("ABASTO_WHATSAPP_AYUDA", "56912345678");
    expect(enlaceWhatsApp()).toBe(`https://wa.me/56912345678?text=${encodeURIComponent(MENSAJE_AYUDA)}`);
  });
});

describe("enlaceWhatsApp · con la variable", () => {
  test("arma el enlace wa.me con el mensaje por defecto ya escrito", () => {
    expect(enlaceWhatsApp(undefined, con("56912345678"))).toBe("https://wa.me/56912345678?text=Hola%2C%20necesito%20ayuda%20con%20Abasto.");
  });

  test("el mensaje de la pantalla viaja codificado: tildes, signos, saltos de línea y separadores no rompen la dirección", () => {
    const enlace = enlaceWhatsApp("¿No me llega el correo? Ayuda & más #1\nGracias", con("56912345678"));
    expect(enlace).toBe("https://wa.me/56912345678?text=%C2%BFNo%20me%20llega%20el%20correo%3F%20Ayuda%20%26%20m%C3%A1s%20%231%0AGracias");
    const texto = new URL(enlace as string).searchParams.get("text");
    expect(texto).toBe("¿No me llega el correo? Ayuda & más #1\nGracias");
  });

  test("un mensaje vacío abre la conversación sin texto", () => {
    expect(enlaceWhatsApp("", con("56912345678"))).toBe("https://wa.me/56912345678");
    expect(enlaceWhatsApp("   ", con("56912345678"))).toBe("https://wa.me/56912345678");
  });

  test("tolera el número escrito con «+», espacios, puntos, guiones y paréntesis: al enlace solo van los dígitos", () => {
    for (const escrito of ["+56912345678", "+56 9 1234 5678", " 56-9-1234-5678 ", "56.9.1234.5678", "+56 (9) 1234 5678"]) {
      expect(enlaceWhatsApp("", con(escrito)), escrito).toBe("https://wa.me/56912345678");
    }
  });
});

describe("enlaceWhatsApp · un número que no sirve no produce un enlace a otra persona", () => {
  test.each([
    ["sin código de país (9 dígitos)", "912345678"],
    ["más largo que un número internacional", "5691234567812345"],
    ["con letras", "56912345abc"],
    ["con un cero a la izquierda", "056912345678"],
    ["con el «+» en medio", "569+12345678"],
    ["con una dirección en vez de un número", "https://wa.me/56912345678"],
    ["solo el signo", "+"],
  ])("%s", (_caso, escrito) => {
    expect(enlaceWhatsApp(undefined, con(escrito))).toBeNull();
  });
});
