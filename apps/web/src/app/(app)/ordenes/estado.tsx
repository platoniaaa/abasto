// El estado de la OC (00 §6.1) como chip: el color acompaña al texto, nunca lo reemplaza. Los colores del semáforo son del stock:
// aquí solo se destaca en ámbar lo que espera a la persona (por aprobar); lo demás va neutro.
const COLOR: Record<string, string> = {
  borrador: "neutro",
  por_aprobar: "ambar",
  aprobada: "neutro",
  enviada: "neutro",
  recepcion_parcial: "neutro",
  cerrada: "neutro",
  cerrada_con_faltante: "gris",
  anulada: "gris",
};

export function ChipEstado({ estado, texto }: { estado: string; texto: string }) {
  return <span className={`chip ${COLOR[estado] ?? "neutro"}`}>{texto}</span>;
}
