// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { expect, test } from "vitest";

import { AVISO_OTRO_CORREO } from "../../lib/aviso_invitacion";
import { AvisoInvitacion } from "./AvisoInvitacion";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

test("se ve una vez: deja la dirección sin el aviso y con lo demás", () => {
  window.history.replaceState(null, "", `/inicio?aviso=${AVISO_OTRO_CORREO}&ok=1`);
  const contenedor = document.body.appendChild(document.createElement("div"));
  act(() => createRoot(contenedor).render(<AvisoInvitacion aviso={AVISO_OTRO_CORREO} />));
  expect(contenedor.querySelector("[role=status]")!.textContent).toBe("La invitación que abriste es para otro correo. Seguiste con tu cuenta.");
  expect(window.location.search).toBe("?ok=1");
});

test("sin ese aviso no muestra nada", () => {
  const contenedor = document.body.appendChild(document.createElement("div"));
  act(() => createRoot(contenedor).render(<AvisoInvitacion aviso="otro" />));
  expect(contenedor.textContent).toBe("");
});
