import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";

import { PaginaBorrador } from "../componentes/legal/PaginaBorrador";
import { BORRADORES, MARCA_BORRADOR } from "./borradores";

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
