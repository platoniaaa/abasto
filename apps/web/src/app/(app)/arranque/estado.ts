import type { Valor } from "./respuestas";

/** Lo que devuelve la bienvenida cuando no pudo seguir a Inicio: qué pasó y lo que la persona había elegido, para no pedírselo de nuevo. */
export type EstadoBienvenida = { error: string | null; dolor: string; rubro?: string };

/** Lo que devuelve «Afinar las sugerencias» al guardar una pregunta: el error, o lo que quedó guardado. */
export type EstadoAfinar = { error: string | null; guardado: Valor | null };
