import { describe, expect, it } from "vitest";

import { codigoDeError, leerBorrador, SEGUNDOS_ENTRE_REENVIOS, segundosParaReenviar, valorBorrador } from "./registro";

describe("lo escrito en /registro vuelve sin la contraseña", () => {
  it("guarda solo nombre y correo, recortados", () => {
    const valor = valorBorrador({ nombre: "  Ana  ", correo: " ana@ejemplo.cl " });
    expect(JSON.parse(valor)).toEqual({ nombre: "Ana", correo: "ana@ejemplo.cl" });
    expect(valor).not.toContain("clave");
    expect(leerBorrador(valor)).toEqual({ nombre: "Ana", correo: "ana@ejemplo.cl" });
  });

  it("no confía en una galleta rara", () => {
    expect(leerBorrador(undefined)).toBeNull();
    expect(leerBorrador("no es json")).toBeNull();
    expect(leerBorrador("null")).toBeNull();
    expect(leerBorrador(JSON.stringify({ nombre: 1, correo: "a" }))).toBeNull();
    expect(leerBorrador(JSON.stringify({ nombre: "x".repeat(500), correo: "a@b.cl" }))?.nombre).toHaveLength(80);
  });
});

describe("«Reenviar el correo» espera su minuto", () => {
  const ahora = 1_000_000_000;
  it("recién mandado, espera", () => {
    expect(segundosParaReenviar(String(ahora - 10_000), ahora)).toBe(SEGUNDOS_ENTRE_REENVIOS - 10);
  });
  it("pasado el minuto, o sin registro, se puede", () => {
    expect(segundosParaReenviar(String(ahora - 61_000), ahora)).toBe(0);
    expect(segundosParaReenviar(undefined, ahora)).toBe(0);
    expect(segundosParaReenviar("basura", ahora)).toBe(0);
    expect(segundosParaReenviar(String(ahora + 99_000), ahora)).toBe(0); // un reloj adelantado no bloquea para siempre
  });
});

it("solo acepta códigos de error con forma de código", () => {
  expect(codigoDeError("INVALID_TOKEN")).toBe("INVALID_TOKEN");
  expect(codigoDeError("<b>")).toBeNull();
  expect(codigoDeError(null)).toBeNull();
});
