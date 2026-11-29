import { FERRETERIA } from "./catalogo_ferreteria";
import { REPUESTOS } from "./catalogo_repuestos";
import type { RubroEjemplo } from "./marca";
import type { CatalogoEjemplo } from "./tipos";

export function catalogoDe(rubro: RubroEjemplo): CatalogoEjemplo {
  return rubro === "ferreteria" ? FERRETERIA : REPUESTOS;
}
