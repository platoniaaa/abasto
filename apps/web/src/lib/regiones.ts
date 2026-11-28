// Las 16 regiones de Chile con su código ISO 3166-2:CL (01 RF-PLAT-020.CA2), con los mismos nombres de
// apps/api/src/abasto_api/regiones.py. El tipo sale del contrato de la API: si allá cambia la lista, tsc avisa aquí.
import type { components } from "../api/esquema";

export type CodigoRegion = NonNullable<components["schemas"]["ActualizarSucursal"]["region_codigo"]>;

export const REGIONES: Readonly<Record<CodigoRegion, string>> = {
  "CL-AP": "Arica y Parinacota",
  "CL-TA": "Tarapacá",
  "CL-AN": "Antofagasta",
  "CL-AT": "Atacama",
  "CL-CO": "Coquimbo",
  "CL-VS": "Valparaíso",
  "CL-RM": "Metropolitana de Santiago",
  "CL-LI": "Libertador General Bernardo O'Higgins",
  "CL-ML": "Maule",
  "CL-NB": "Ñuble",
  "CL-BI": "Biobío",
  "CL-AR": "La Araucanía",
  "CL-LR": "Los Ríos",
  "CL-LL": "Los Lagos",
  "CL-AI": "Aysén del General Carlos Ibáñez del Campo",
  "CL-MA": "Magallanes y de la Antártica Chilena",
};

export function esCodigoRegion(valor: string): valor is CodigoRegion {
  return Object.hasOwn(REGIONES, valor);
}
