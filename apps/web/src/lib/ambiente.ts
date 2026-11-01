// Ambientes de Abasto y los textos que la web muestra según el ambiente (06 RF-ARQ-011.CA5).

export const AMBIENTES = ["local", "ci", "pruebas", "produccion"] as const;

export type Ambiente = (typeof AMBIENTES)[number];

export function esAmbiente(valor: string): valor is Ambiente {
  return (AMBIENTES as readonly string[]).includes(valor);
}

/** Largo del identificador del commit que se muestra en el pie: los 7 primeros caracteres, como `git log --abbrev-commit`. */
const LARGO_VERSION_VISIBLE = 7;

/** Texto del pie de cada pantalla: la versión publicada, es decir, el identificador corto del commit. */
export function textoPie(version: string): string {
  return `Versión ${version.slice(0, LARGO_VERSION_VISIBLE)}`;
}

const FRANJAS: Record<Ambiente, string | null> = {
  local: "Ambiente local",
  ci: "Ambiente de CI",
  pruebas: "Ambiente de pruebas",
  produccion: null,
};

/** Texto de la franja que identifica el ambiente. En producción no hay franja. */
export function textoFranja(ambiente: Ambiente): string | null {
  return FRANJAS[ambiente];
}
