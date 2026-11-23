import { expect, test } from "vitest";

import { DIAS_SIN_INVITAR, claveDeServidor, debeInvitar, enModoApp, esIos, navegadorLegible, suscripcionLocal, suscripcionParaApi } from "./pwa";

const DIA = 86_400_000;

test("proto/pwa · la invitación a instalar no vuelve hasta 30 días después de cerrarla", () => {
  const ahora = Date.UTC(2026, 10, 21);
  expect(debeInvitar(null, ahora)).toBe(true);
  expect(debeInvitar(String(ahora - DIA), ahora)).toBe(false);
  expect(debeInvitar(String(ahora - (DIAS_SIN_INVITAR - 1) * DIA), ahora)).toBe(false);
  expect(debeInvitar(String(ahora - DIAS_SIN_INVITAR * DIA), ahora)).toBe(true);
  expect(debeInvitar("basura", ahora)).toBe(true);
});

test("proto/pwa · reconoce iPhone y iPad (también el que se anuncia como Mac táctil) y el modo app", () => {
  expect(esIos("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15")).toBe(true);
  expect(esIos("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15", 5)).toBe(true);
  expect(esIos("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15", 0)).toBe(false);
  expect(esIos("Mozilla/5.0 (Linux; Android 15) Chrome/131.0 Mobile Safari/537.36")).toBe(false);
  expect(enModoApp(false, true)).toBe(true);
  expect(enModoApp(true, undefined)).toBe(true);
  expect(enModoApp(false, undefined)).toBe(false);
});

test("proto/pwa · la clave VAPID base64url pasa a bytes y la suscripción del navegador a la forma de la API", () => {
  expect(Array.from(claveDeServidor("AQID_w"))).toEqual([1, 2, 3, 255]);
  const s = suscripcionParaApi({ endpoint: "https://fcm.googleapis.com/fcm/send/x", expirationTime: null, keys: { p256dh: "p", auth: "a" } }, "Chrome en Android");
  expect(s).toEqual({ endpoint: "https://fcm.googleapis.com/fcm/send/x", claves: { p256dh: "p", auth: "a" }, expira_en: null, navegador: "Chrome en Android" });
  expect(suscripcionParaApi({ endpoint: "https://x" }, null)).toBeNull();
  expect(navegadorLegible("Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36")).toBe("Chrome en Android");
  expect(navegadorLegible("Mozilla/5.0 (Windows NT 10.0) Chrome/130.0 Safari/537.36 Edg/130.0")).toBe("Edge en Windows");
});

test("proto/pwa · la suscripción local es sintética, con el formato que valida la API y un dominio que no existe", () => {
  const s = suscripcionLocal(() => "abc");
  expect(s.endpoint).toBe("https://push.invalid/local/abc");
  expect(s.claves.p256dh).toMatch(/^[A-Za-z0-9_-]{80,100}$/);
  expect(s.claves.auth).toMatch(/^[A-Za-z0-9_-]{16,32}$/);
});
