/** Lo que responde el proxy cuando no logra hablar con la API: la web lo trata como pasajero (§1.5 de la robustez). */
export const TEXTO_SIN_API = "Abasto no responde en este momento; puede estar reiniciándose. Espera un minuto e inténtalo de nuevo.";

/** La respuesta de la API tal cual (JSON), 401 si la sesión terminó, o 503 con mensaje si no se pudo hablar con la API.
 *
 * Recibe la llamada sin esperar: si la API se cae a mitad de la respuesta (conexión cortada) o rechaza la conexión mientras
 * arranca, `fetch` lanza en el servidor de Next y, sin esto, la ruta respondía 500 sin JSON, que la web no reconoce como pasajero.
 */
export async function reenviar(llamada: Promise<Response | null>): Promise<Response> {
  let respuesta: Response | null;
  let cuerpo: string;
  try {
    respuesta = await llamada;
    if (respuesta === null) return Response.json({ error: { mensaje: "Tu sesión terminó. Vuelve a entrar." } }, { status: 401 });
    if (respuesta.status === 204) return new Response(null, { status: 204 });
    cuerpo = await respuesta.text();
  } catch {
    return Response.json({ error: { mensaje: TEXTO_SIN_API } }, { status: 503 });
  }
  return new Response(cuerpo, { status: respuesta.status, headers: { "Content-Type": "application/json" } });
}
