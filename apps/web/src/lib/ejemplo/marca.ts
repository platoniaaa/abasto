// El ejemplo de cada rubro: cómo se reconoce y cómo se llaman sus archivos. Sin dependencias: lo usan el servidor y el navegador.
//
// La marca del ejemplo es el código: todos sus productos y proveedores empiezan con `EJEMPLO-`. Se eligió el código, y no el
// nombre del archivo de la carga, porque es lo único que la API deja leer después sin cambios: `GET /api/v1/productos?q=`
// busca por código, mientras que el nombre de archivo de una carga solo se ve con el id de esa carga (no hay lista de
// cargas). El nombre del archivo igual lleva la marca (`ejemplo-abasto-<rubro>-<tipo>.csv`) para quien revise las cargas.

export const RUBROS_DE_EJEMPLO = ["ferreteria", "repuestos"] as const;
export type RubroEjemplo = (typeof RUBROS_DE_EJEMPLO)[number];

/** Las cuatro planillas, en el orden en que se cargan: los productos nombran a su proveedor; las ventas y el stock, a su producto. */
export const PLANILLAS_DE_EJEMPLO = ["proveedores", "productos", "ventas", "stock"] as const;
export type PlanillaEjemplo = (typeof PLANILLAS_DE_EJEMPLO)[number];

export const PREFIJO_EJEMPLO = "EJEMPLO-";

const LETRA: Record<RubroEjemplo, string> = { ferreteria: "F", repuestos: "R" };

/** Cómo se nombra el rubro dentro de una frase: «el ejemplo de una ferretería». */
export const RUBRO_EN_FRASE: Record<RubroEjemplo, string> = { ferreteria: "una ferretería", repuestos: "una tienda de repuestos" };
export const NOMBRE_RUBRO: Record<RubroEjemplo, string> = { ferreteria: "Ferretería", repuestos: "Repuestos" };

export function esRubroDeEjemplo(valor: unknown): valor is RubroEjemplo {
  return RUBROS_DE_EJEMPLO.includes(valor as RubroEjemplo);
}

export function esPlanillaDeEjemplo(valor: unknown): valor is PlanillaEjemplo {
  return PLANILLAS_DE_EJEMPLO.includes(valor as PlanillaEjemplo);
}

/** `EJEMPLO-F001`: el producto 1 del ejemplo de ferretería. */
export function codigoDeProducto(rubro: RubroEjemplo, numero: number): string {
  return `${PREFIJO_EJEMPLO}${LETRA[rubro]}${String(numero).padStart(3, "0")}`;
}

/** `EJEMPLO-FP1`: el proveedor 1 del ejemplo de ferretería. */
export function codigoDeProveedor(rubro: RubroEjemplo, numero: number): string {
  return `${PREFIJO_EJEMPLO}${LETRA[rubro]}P${numero}`;
}

export function esCodigoDeEjemplo(codigo: string): boolean {
  return codigo.toUpperCase().startsWith(PREFIJO_EJEMPLO);
}

/** El rubro del ejemplo al que pertenece un código, o `null` si el código no es del ejemplo. */
export function rubroDeCodigo(codigo: string): RubroEjemplo | null {
  if (!esCodigoDeEjemplo(codigo)) return null;
  const letra = codigo.charAt(PREFIJO_EJEMPLO.length).toUpperCase();
  return RUBROS_DE_EJEMPLO.find((r) => LETRA[r] === letra) ?? null;
}

/** `ejemplo-abasto-ferreteria-ventas.csv`: el nombre con que queda registrada cada carga del ejemplo. */
export function nombreDeArchivo(rubro: RubroEjemplo, planilla: PlanillaEjemplo): string {
  return `ejemplo-abasto-${rubro}-${planilla}.csv`;
}

/** El rubro del ejemplo que corresponde a lo que la persona respondió en la configuración inicial (OB01), si es uno de los dos. */
export function rubroParaEjemplo(rubroDeLaEmpresa: unknown): RubroEjemplo | null {
  return esRubroDeEjemplo(rubroDeLaEmpresa) ? rubroDeLaEmpresa : null;
}
