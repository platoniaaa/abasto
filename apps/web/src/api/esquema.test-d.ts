import { expectTypeOf, test } from "vitest";

import type { components } from "./esquema";

test("RNF-API-001.CA3 · tipos generados conservan snake_case", () => {
  expectTypeOf<components["schemas"]["RespuestaSalud"]>().toEqualTypeOf<{
    estado: "ok";
    version: string;
    esquema: string;
  }>();
});

test("RF-API-008.CA3 · la sesión trae funciones, límites y uso de C6", () => {
  type Activa = NonNullable<components["schemas"]["RespuestaSesion"]["empresa_activa"]>;
  expectTypeOf<keyof Activa["limites"]>().toEqualTypeOf<"limite_sucursales" | "limite_usuarios" | "limite_productos">();
  expectTypeOf<NonNullable<Activa["uso"]>>().toEqualTypeOf<Activa["limites"]>();
  expectTypeOf<Activa["funciones"]["onboarding_conversacional"]>().toEqualTypeOf<boolean>();
  expectTypeOf<components["schemas"]["RespuestaSesion"]["terminos_pendientes"]>().toEqualTypeOf<boolean>();
});

test("RF-PLAT-032.CA1 · la invitación trae el estado del correo y nunca el token", () => {
  type Invitacion = components["schemas"]["InvitacionSalida"];
  expectTypeOf<Invitacion["correo_estado"]>().toEqualTypeOf<"pendiente" | "enviado" | "fallido">();
  expectTypeOf<Invitacion["estado"]>().toEqualTypeOf<"pendiente" | "aceptada" | "vencida" | "revocada">();
  expectTypeOf<"token_hash" extends keyof Invitacion ? true : false>().toEqualTypeOf<false>();
  expectTypeOf<"tiene_2fa" extends keyof components["schemas"]["UsuarioDeMembresia"] ? true : false>().toEqualTypeOf<false>();
});

test("RF-PLAT-020 · tipos generados de la sucursal", () => {
  expectTypeOf<components["schemas"]["SucursalSalida"]["rol"]>().toEqualTypeOf<"sucursal" | "bodega_central">();
  expectTypeOf<components["schemas"]["RespuestaSucursales"]["uso_sucursales"]>().toEqualTypeOf<number | null>();
});

test("RF-COM-035 · la pregunta de recepción y su respuesta", () => {
  type Pregunta = components["schemas"]["PreguntaRecepcionSalida"];
  expectTypeOf<Pregunta["tipo"]>().toEqualTypeOf<"pregunta" | "confirmar_inferida">();
  expectTypeOf<Pregunta["lineas"][number]["saldo"]>().toEqualTypeOf<number>();
  type Entrada = components["schemas"]["RespuestaRecepcionEntrada"];
  expectTypeOf<Entrada["respuesta"]>().toEqualTypeOf<"completo" | "parcial" | "no_llego">();
  expectTypeOf<components["schemas"]["RespuestaRecepcionSalida"]["seguimiento_disponible"]>().toEqualTypeOf<boolean>();
  expectTypeOf<NonNullable<components["schemas"]["RespuestaAbastin"]["preguntas_recepcion"]>>().toEqualTypeOf<components["schemas"]["PreguntaRecepcionTarjeta"][]>();
});
