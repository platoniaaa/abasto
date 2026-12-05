// Los textos y cuerpos de «Pedidos» (bloque 4): compras calzadas para clientes y pedidos de sucursal. Funciones puras, para
// probarlas sin la API.

export type EstadoFormulario = { error: string | null; valores: Record<string, string>; clave: string; ok?: string | null };

export const TEXTOS = {
  advertenciaCalzada: "Si tu sistema ya descuenta este pedido como comprometido, no lo registres aquí.",
  referencia: "Referencia del cliente (ej. N° de cotización; no pongas datos personales)",
  necesitaPara: "Lo necesita el",
  guardarCalzada: "Guardar y agregar a la orden",
  vacioCalzadas: "No tienes compras calzadas. Úsalas cuando compras algo para un pedido confirmado de un cliente.",
  pedirProducto: "Pedir un producto",
  fueraDeCatalogo: "No está en el catálogo: descríbelo",
  paraQue: "¿Para qué lo necesitas?",
  pedidoEnviado: "Listo, le avisamos al comprador. Te contaremos qué decide.",
  vacioEncargado: "Aún no has pedido productos. Si en tu sucursal falta algo que Abasto no está pidiendo, pídelo aquí.",
  vacioComprador: "No hay pedidos de sucursal por revisar.",
  porQueNo: "¿Por qué no se compra? Se lo contamos a la sucursal.",
  diaEntrega: "Día en que el cliente se la llevó",
  cantidadAceptada: "Cantidad a comprar (vacía: la que dice la orden)",
} as const;

export const ESTADO_CALZADA: Record<string, string> = {
  pendiente: "Por agregar",
  en_orden: "En orden",
  entregada: "Entregada",
  anulada: "Anulada",
};

export function estadoPedido(estado: string, respuesta: string | null): string {
  if (estado === "pendiente") return "Esperando al comprador";
  if (estado === "aceptada") return "Aceptado";
  return respuesta ? `Rechazado: ${respuesta}` : "Rechazado";
}

const texto = (datos: FormData, campo: string) => String(datos.get(campo) ?? "").trim();

export function valoresDe(datos: FormData): Record<string, string> {
  const valores: Record<string, string> = {};
  for (const [k, v] of datos.entries()) if (typeof v === "string" && k !== "clave") valores[k] = v;
  return valores;
}

export function cuerpoCalzada(datos: FormData) {
  return {
    producto_id: texto(datos, "producto_id"),
    sucursal_id: texto(datos, "sucursal_id"),
    cantidad: texto(datos, "cantidad"),
    referencia_cliente: texto(datos, "referencia_cliente"),
    necesita_para: texto(datos, "necesita_para"),
    nota: texto(datos, "nota") || null,
  };
}

/** Del catálogo o descrito con sus palabras: si eligió un producto, no se manda el texto. */
export function cuerpoPedido(datos: FormData) {
  const producto = texto(datos, "producto_id");
  return {
    sucursal_id: texto(datos, "sucursal_id"),
    producto_id: producto || null,
    texto_producto: producto ? null : texto(datos, "texto_producto") || null,
    cantidad: texto(datos, "cantidad"),
    motivo: texto(datos, "motivo"),
  };
}

export function textoDeError(error: { mensaje: string; campos?: { mensaje: string }[] }): string {
  return error.campos?.[0]?.mensaje ?? error.mensaje;
}
