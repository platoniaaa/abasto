"use client";

// En las pantallas de entrada no hay sesión: se limpia lo que la app hubiera dejado en este navegador (proto/pwa), por si la
// sesión terminó sin pasar por «Cerrar sesión» (venció o se cerró desde otro dispositivo).
import { useEffect } from "react";

import { limpiarDispositivo } from "./dispositivo";

export function LimpiezaSesion() {
  useEffect(() => {
    void limpiarDispositivo();
  }, []);
  return null;
}
