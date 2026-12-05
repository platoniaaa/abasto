import type { components } from "../../../../api/esquema";

export type Formato = components["schemas"]["FormatoOC"];
export type Plantillas = components["schemas"]["Plantillas"];
export type Clave = components["schemas"]["ColumnaFormatoOC"]["clave"];

/** N° OC, Código producto y Cantidad siempre van en el archivo. */
export const OBLIGATORIAS: ReadonlySet<string> = new Set(["numero_oc", "producto_codigo", "cantidad"]);

/** El formato que arma la pantalla: el orden viene en los `orden` ocultos; «Subir» y «Bajar» mueven una columna antes de guardar. */
export function formatoDelFormulario(datos: FormData, actual: Formato, plantillas: Plantillas): Formato {
  const plantilla = datos.get("plantilla") === "generica" ? "generica" : "chile";
  // Cambiar de plantilla parte de cero con esa plantilla: columnas, fechas y decimales.
  if (plantilla !== actual.plantilla) return plantillas[plantilla];
  const orden = datos.getAll("orden").map(String) as Clave[];
  const [movida, direccion] = String(datos.get("mover") ?? "").split(":");
  const i = orden.indexOf(movida as Clave);
  const j = direccion === "arriba" ? i - 1 : i + 1;
  if (i >= 0 && j >= 0 && j < orden.length) [orden[i], orden[j]] = [orden[j], orden[i]];
  const incluidas = new Set(datos.getAll("incluir").map(String));
  const columnas = orden
    .filter((clave) => incluidas.has(clave) || OBLIGATORIAS.has(clave))
    .map((clave) => ({ clave, nombre: String(datos.get(`nombre_${clave}`) ?? "").trim() || clave }));
  return {
    plantilla,
    columnas,
    separador: datos.get("separador") === "," ? "," : ";",
    formato_fecha: datos.get("formato_fecha") === "aaaa-mm-dd" ? "aaaa-mm-dd" : "dd-mm-aaaa",
    separador_decimal: datos.get("separador_decimal") === "." ? "." : ",",
    encabezado: datos.get("encabezado") === "si",
  };
}
