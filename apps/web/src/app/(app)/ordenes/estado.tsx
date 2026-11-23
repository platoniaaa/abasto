// El estado de la OC (00 §6.1) como chip: el color acompaña al texto, nunca lo reemplaza.
const COLOR: Record<string, string> = {
  borrador: "neutro",
  por_aprobar: "amarillo",
  aprobada: "neutro",
  enviada: "verde",
  recepcion_parcial: "amarillo",
  cerrada: "verde",
  cerrada_con_faltante: "gris",
  anulada: "gris",
};

export function ChipEstado({ estado, texto }: { estado: string; texto: string }) {
  return <span className={`chip ${COLOR[estado] ?? "neutro"}`}>{texto}</span>;
}
