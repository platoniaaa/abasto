// Las empresas que se pueden llevar antes de aceptar una versión nueva de los términos (07 RF-API-002.CA5; spec 2026-11-27-terminos).
import type { SesionApi } from "../../../lib/entrada";
import { type Actor, puede } from "../../../lib/permisos";

export type EmpresaPropia = SesionApi["empresas"][number];

/** Las empresas donde la persona puede descargar los datos (hoy, donde es Administrador), en el orden que trae la API. */
export function empresasParaLlevarse(empresas: readonly EmpresaPropia[]): EmpresaPropia[] {
  return empresas.filter((e) => e.rol !== undefined && puede("empresa.exportar", e.rol as Actor));
}
