import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { PaginaBorrador } from "../componentes/legal/PaginaBorrador";
import { BORRADORES, MARCA_BORRADOR, PLANES_VERSION_3, TERMINOS_VERSION_3 } from "./borradores";
import { TERMINOS } from "./terminos";

test("B10 · los tres borradores existen y cada página dice «BORRADOR — revisar con abogado» en el título, al inicio y al final", () => {
  expect(Object.keys(BORRADORES)).toEqual(["terminos", "privacidad", "tratamiento-de-datos"]);
  for (const documento of Object.values(BORRADORES)) {
    const html = renderToStaticMarkup(<PaginaBorrador documento={documento} />);
    expect(html).toContain(`<h1>${documento.titulo} (${MARCA_BORRADOR})</h1>`);
    expect(html.split(MARCA_BORRADOR).length - 1).toBeGreaterThanOrEqual(4);
  }
});

test("B10 · la política cita la Ley 19.628 con la 21.719, los derechos, la Agencia y la transferencia a Estados Unidos", () => {
  const html = renderToStaticMarkup(<PaginaBorrador documento={BORRADORES.privacidad} />);
  for (const texto of ["Ley N° 19.628", "Ley N° 21.719", "portabilidad", "bloqueo", "Agencia de Protección de Datos Personales", "Estados Unidos"]) {
    expect(html).toContain(texto);
  }
});

test("B10 · el acuerdo de tratamiento cubre instrucciones, subencargados, vulneraciones y borrado", () => {
  const titulos = BORRADORES["tratamiento-de-datos"].secciones.map((s) => s.id);
  for (const id of ["instrucciones", "subencargados", "vulneraciones", "fin", "seguridad"]) expect(titulos).toContain(id);
});

test("la versión 3 de los términos dice Gratis para siempre, sin fecha de término ni «no te deja pasar» (25-11-2026)", () => {
  const texto = JSON.stringify(TERMINOS_VERSION_3);
  for (const frase of ["La prueba tiene fecha de término", "no te deja pasar", "Al terminar la prueba", "versión de prueba"]) expect(texto).not.toContain(frase);
  expect(texto).toContain("El plan Gratis no vence. Tiene límites de uso; al llegar a uno, Abasto te avisa, no borra tus datos y lo esencial sigue funcionando.");
  expect(texto).toContain("versión piloto");
  expect(TERMINOS_VERSION_3.secciones.find((s) => s.id === "planes")?.bloques).toEqual([{ tipo: "parrafo", texto: PLANES_VERSION_3 }]);
  // La versión 2 vigente no cambia: es la que la gente aceptó.
  expect(JSON.stringify(TERMINOS)).toContain("La prueba tiene fecha de término");
  expect(JSON.stringify(BORRADORES.terminos)).not.toContain("queda en solo lectura");
});
