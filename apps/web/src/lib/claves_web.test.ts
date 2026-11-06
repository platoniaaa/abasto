import { expect, test } from "vitest";

import { CLAVES_WEB, clavesDeRetencion } from "./claves_web";

test("D38 · las claves que la web lee de la semilla", () => {
  expect(CLAVES_WEB.avisos_refresco_segundos).toBe(60);
  expect(CLAVES_WEB.terminos_version_vigente).toBe("1");
  expect(CLAVES_WEB.eliminacion_gracia_dias_corridos).toBe(14);
  expect(CLAVES_WEB.derechos_respuesta_dias_corridos).toBe(30);
  expect(CLAVES_WEB.incidente_aviso_empresas_horas).toBe(24);
  expect(CLAVES_WEB.subencargado_aviso_dias_corridos).toBe(30);
  expect(clavesDeRetencion()).toHaveLength(19);
});
