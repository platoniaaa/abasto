"use server";

// Acciones de servidor de la autenticación. `reautenticar` la llaman las pantallas de la Tarea 17 (operación pendiente sellada).
import { headers } from "next/headers";

import { type ResultadoReautenticacion, reautenticarConCabeceras } from "./reautenticacion";
import { avisarBloqueo, obtenerAuth } from "./servidor";

/** La persona vuelve a escribir su contraseña; si es correcta, la sesión queda reautenticada (D15). */
export async function reautenticar(contrasena: string): Promise<ResultadoReautenticacion> {
  const { auth, config, dependencias } = obtenerAuth();
  return reautenticarConCabeceras(auth, dependencias.pool, await headers(), contrasena, {
    alBloquear: (correo) => avisarBloqueo(config, dependencias, correo),
  });
}
