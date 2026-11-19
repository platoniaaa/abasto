// El estado del traslado (00 §6.2) como chip: el color acompaña al texto, nunca lo reemplaza.
const COLOR: Record<string, string> = {
  borrador: "neutro",
  aprobado: "amarillo",
  en_preparacion: "amarillo",
  enviado: "verde",
  recibido_parcial: "amarillo",
  recibido: "verde",
  anulado: "gris",
};

export function ChipTraslado({ estado, texto }: { estado: string; texto: string }) {
  return <span className={`chip ${COLOR[estado] ?? "neutro"}`}>{texto}</span>;
}
