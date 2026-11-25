// Los datos del responsable de Abasto en las páginas legales. Hoy no existen: la empresa todavía no está constituida. Los completa
// el fundador con la sociedad constituida (nunca con valores supuestos); completarlos cambia el texto legal y sigue el
// procedimiento de versiones de `modelo.ts`.

export type Responsable = {
  razonSocial: string | null;
  rut: string | null;
  domicilio: string | null;
};

export const RESPONSABLE: Responsable = { razonSocial: null, rut: null, domicilio: null };

/** El responsable en una frase. Con cualquier dato pendiente dice que falta, en vez de mostrar una identidad a medias. */
export function textoResponsable(responsable: Responsable = RESPONSABLE): string {
  const { razonSocial, rut, domicilio } = responsable;
  if (razonSocial && rut && domicilio) return `Responsable: ${razonSocial}, RUT ${rut}, con domicilio en ${domicilio}, Chile.`;
  return "Responsable: pendiente. La empresa que va a operar Abasto todavía no está constituida, así que aquí aún no hay razón social, RUT ni domicilio. Hoy Abasto lo opera su equipo fundador, en un piloto gratuito.";
}

/** El responsable como se escribe en los borradores para el abogado, con corchetes en lo que falta. */
export function responsableDeBorrador(responsable: Responsable = RESPONSABLE): string {
  const { razonSocial, rut, domicilio } = responsable;
  return `${razonSocial ?? "[RAZÓN SOCIAL SpA]"}, RUT ${rut ?? "[RUT]"}, con domicilio en ${domicilio ?? "[DOMICILIO]"}, Chile (en adelante, «Abasto»)`;
}
