// Fechas del ejemplo como texto `aaaa-mm-dd`, calculadas en UTC para que no dependan de la zona horaria del servidor.

const DIA_MS = 86_400_000;

function aInstante(iso: string): number {
  const [anio, mes, dia] = iso.split("-").map(Number);
  return Date.UTC(anio, mes - 1, dia);
}

function aIso(instante: number): string {
  return new Date(instante).toISOString().slice(0, 10);
}

export function esFechaIso(valor: string): boolean {
  return /^\d{4}-\d{2}-\d{2}$/.test(valor) && aIso(aInstante(valor)) === valor;
}

export function sumarDias(iso: string, dias: number): string {
  return aIso(aInstante(iso) + dias * DIA_MS);
}

/** El mismo día de `meses` meses antes; si ese mes es más corto, su último día (31 de agosto → 28 de febrero). */
export function restarMeses(iso: string, meses: number): string {
  const [anio, mes, dia] = iso.split("-").map(Number);
  const total = anio * 12 + (mes - 1) - meses;
  const anioNuevo = Math.floor(total / 12);
  const mesNuevo = total - anioNuevo * 12;
  const ultimo = new Date(Date.UTC(anioNuevo, mesNuevo + 1, 0)).getUTCDate();
  return aIso(Date.UTC(anioNuevo, mesNuevo, Math.min(dia, ultimo)));
}

/** 0 = domingo … 6 = sábado. */
export function diaDeLaSemana(iso: string): number {
  return new Date(aInstante(iso)).getUTCDay();
}

export function diasEntre(desde: string, hasta: string): number {
  return Math.round((aInstante(hasta) - aInstante(desde)) / DIA_MS);
}

/** Cada día de `desde` a `hasta`, ambos incluidos. */
export function rango(desde: string, hasta: string): string[] {
  const dias: string[] = [];
  for (let d = desde; d <= hasta; d = sumarDias(d, 1)) dias.push(d);
  return dias;
}

/** `2026-11-27` como `27-11-2026`, el formato de las planillas chilenas. */
export function comoPlanilla(iso: string): string {
  return iso.split("-").reverse().join("-");
}

/** El día de hoy en Chile continental: el mismo que usa la API para decidir si una fecha es futura. */
export function hoyEnSantiago(ahora: Date = new Date()): string {
  return ahora.toLocaleDateString("en-CA", { timeZone: "America/Santiago" });
}
