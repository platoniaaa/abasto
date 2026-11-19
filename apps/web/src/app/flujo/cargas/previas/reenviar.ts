/** La respuesta de la API tal cual (JSON), o 401 si la sesión terminó. */
export async function reenviar(respuesta: Response | null): Promise<Response> {
  if (respuesta === null) return Response.json({ error: { mensaje: "Tu sesión terminó. Vuelve a entrar." } }, { status: 401 });
  if (respuesta.status === 204) return new Response(null, { status: 204 });
  return new Response(await respuesta.text(), { status: respuesta.status, headers: { "Content-Type": "application/json" } });
}
