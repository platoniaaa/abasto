import { describe, expect, it } from "vitest";
import { cabecerasDeLlamada, ipDelProxy } from "./ip_proxy";

describe("RF-SEG-017.CA1 · IP del proxy de confianza", () => {
  it("sin ABASTO_WEB_IP_CABECERA, un único x-forwarded-for válido", () => {
    expect(ipDelProxy(new Headers({ "x-forwarded-for": "198.51.100.7" }), {})).toBe("198.51.100.7");
    expect(ipDelProxy(new Headers({ "x-forwarded-for": "203.0.113.9, 198.51.100.7" }), {})).toBe("");
  });

  it("con ABASTO_WEB_IP_CABECERA lee solo esa cabecera e ignora un x-forwarded-for inventado", () => {
    const entorno = { ABASTO_WEB_IP_CABECERA: "X-Vercel-Forwarded-For" };
    const cabeceras = new Headers({ "x-vercel-forwarded-for": "198.51.100.7", "x-forwarded-for": "203.0.113.9" });
    expect(ipDelProxy(cabeceras, entorno)).toBe("198.51.100.7");
    expect(ipDelProxy(new Headers({ "x-forwarded-for": "203.0.113.9" }), entorno)).toBe("");
    expect(ipDelProxy(new Headers({ "x-vercel-forwarded-for": "no-es-ip" }), entorno)).toBe("");
  });

  it("una llamada interna conserva la IP de cada persona: dos personas no comparten el cubo de la tasa", () => {
    const entorno = { ABASTO_WEB_IP_CABECERA: "x-vercel-forwarded-for" };
    const ipTrasLlamada = (ip: string) =>
      ipDelProxy(cabecerasDeLlamada(new Headers({ "x-vercel-forwarded-for": ip, authorization: "no-pasa" }), ["cookie"], entorno), entorno);
    expect(ipTrasLlamada("198.51.100.7")).toBe("198.51.100.7");
    expect(ipTrasLlamada("203.0.113.9")).toBe("203.0.113.9");
    const copia = cabecerasDeLlamada(new Headers({ cookie: "a=1", authorization: "no-pasa" }), ["cookie"], entorno);
    expect([...copia.keys()]).toEqual(["cookie"]);
  });
});
