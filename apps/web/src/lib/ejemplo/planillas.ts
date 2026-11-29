// Las cuatro planillas del ejemplo como CSV, con los mismos encabezados de las plantillas de Abasto: así la carga las reconoce
// sola, sin que nadie tenga que decir qué es cada columna. Separadas por punto y coma y en UTF-8, como las exporta un Excel
// chileno; fechas `dd-mm-aaaa`; números sin puntos de miles.
import { comoPlanilla } from "./fechas";
import { type Ejemplo, generarEjemplo } from "./generar";
import { nombreDeArchivo, PLANILLAS_DE_EJEMPLO, type PlanillaEjemplo, type RubroEjemplo } from "./marca";

/** Los encabezados de cada planilla, tal como están en las plantillas de la API (`compras/planillas.py`). */
export const ENCABEZADOS: Record<PlanillaEjemplo, readonly string[]> = {
  proveedores: ["Código proveedor", "Nombre", "Plazo (días)", "Monto mínimo de pedido", "Días de pedido", "Costo de pedir", "Forma de envío"],
  productos: ["Código producto", "Descripción", "Costo unitario", "Unidad", "Proveedor", "Múltiplo", "Crítico"],
  ventas: ["Código producto", "Fecha", "Cantidad"],
  stock: ["Código producto", "Stock", "Fecha"],
};

type Celda = string | number | undefined;

function celda(valor: Celda): string {
  if (valor === undefined) return "";
  const texto = String(valor);
  return /[";\r\n]/.test(texto) ? `"${texto.replaceAll('"', '""')}"` : texto;
}

export function aCsv(encabezados: readonly string[], filas: Celda[][]): string {
  return [encabezados, ...filas].map((fila) => fila.map(celda).join(";")).join("\n") + "\n";
}

function filasDe(ejemplo: Ejemplo, planilla: PlanillaEjemplo): Celda[][] {
  if (planilla === "proveedores") return ejemplo.proveedores.map((p) => [p.codigo, p.nombre, p.plazoDias, p.montoMinimo, p.diasPedido, p.costoPedir, p.formaEnvio]);
  if (planilla === "productos") return ejemplo.productos.map((p) => [p.codigo, p.descripcion, p.costo, p.unidad, p.proveedor, p.multiplo, p.critico ? "Sí" : "No"]);
  if (planilla === "ventas") return ejemplo.ventas.map((v) => [v.codigo, comoPlanilla(v.fecha), v.cantidad]);
  return ejemplo.stock.map((s) => [s.codigo, s.stock, comoPlanilla(ejemplo.hoy)]);
}

export type PlanillaLista = { planilla: PlanillaEjemplo; nombre: string; contenido: string; filas: number };

/** Una planilla del ejemplo, lista para subir. */
export function planillaDeEjemplo(ejemplo: Ejemplo, planilla: PlanillaEjemplo): PlanillaLista {
  const filas = filasDe(ejemplo, planilla);
  return { planilla, nombre: nombreDeArchivo(ejemplo.rubro, planilla), contenido: aCsv(ENCABEZADOS[planilla], filas), filas: filas.length };
}

/** Las cuatro planillas del ejemplo de `rubro` para el día `hoy`, en el orden en que se cargan. */
export function planillasDeEjemplo(rubro: RubroEjemplo, hoy: string): PlanillaLista[] {
  const ejemplo = generarEjemplo(rubro, hoy);
  return PLANILLAS_DE_EJEMPLO.map((planilla) => planillaDeEjemplo(ejemplo, planilla));
}
