import "../../../maqueta.css";

import type { Metadata } from "next";
import { headers } from "next/headers";
import { redirect } from "next/navigation";

import { Aviso } from "../../../../componentes/Aviso";
import { obtenerAuth } from "../../../../lib/auth/servidor";
import { num } from "../../../../lib/flujo";
import { PLAZO_PAGINA_MS } from "../../../../lib/invitacion";
import { cabecerasDeIp } from "../../../../lib/ip_cliente";

export const metadata: Metadata = { title: "Tu pedido · Abasto", robots: { index: false, follow: false } };

/** Segundos de la función en Vercel: deja esperar a que la API despierte (`PLAZO_PAGINA_MS`). */
export const maxDuration = 60;

type Pedido = {
  numero: number;
  empresa: string;
  sucursal: string;
  fecha_envio: string | null;
  fecha_esperada: string | null;
  fecha_entrega: string | null;
  estado_proveedor: "confirmada" | "en_camino" | null;
  puede_confirmar: boolean;
  puede_despachar: boolean;
  lineas: { codigo: string; descripcion: string; unidad: string; cantidad: number }[];
};

type Respuesta<T> = { ok: true; datos: T } | { ok: false; mensaje: string };

const FORMATO = /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/;
const NO_SIRVE = "Este enlace ya no está disponible. Si lo necesitas, escríbele a tu cliente.";

const fechaCl = (iso: string | null) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "—");
const hoySantiago = () => new Date().toLocaleDateString("sv-SE", { timeZone: "America/Santiago" });

/** Rutas Público (token) de la API: el token va en el cuerpo y es el único control. El proveedor no tiene cuenta. */
async function llamar<T>(accion: "consultar" | "confirmar" | "despachar", cuerpo: Record<string, string>): Promise<Respuesta<T>> {
  try {
    const { config } = obtenerAuth();
    const r = await fetch(`${config.urlApi}/api/v1/proveedor/pedido/${accion}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json", ...cabecerasDeIp(await headers()) },
      body: JSON.stringify(cuerpo),
      cache: "no-store",
      signal: AbortSignal.timeout(PLAZO_PAGINA_MS),
    });
    const datos = (await r.json().catch(() => null)) as (T & { error?: { mensaje?: string } }) | null;
    if (r.ok && datos) return { ok: true, datos };
    return { ok: false, mensaje: datos?.error?.mensaje ?? NO_SIRVE };
  } catch {
    return { ok: false, mensaje: "No pudimos abrir tu pedido. Intenta de nuevo en unos minutos." };
  }
}

function volver(token: string, r: Respuesta<{ mensaje: string }>): never {
  const parametro = r.ok ? `ok=${encodeURIComponent(r.datos.mensaje)}` : `error=${encodeURIComponent(r.mensaje)}`;
  redirect(`/proveedor/${token}?${parametro}`);
}

async function confirmar(token: string, datos: FormData) {
  "use server";
  volver(token, await llamar<{ mensaje: string }>("confirmar", { token, fecha_entrega: String(datos.get("fecha_entrega") ?? "") }));
}

async function despachar(token: string) {
  "use server";
  volver(token, await llamar<{ mensaje: string }>("despachar", { token }));
}

/** La página del proveedor: ve la OC que recibió, confirma la fecha (o propone otra) y después marca «despachado». */
export default async function PedidoProveedor({ params, searchParams }: { params: Promise<{ token: string }>; searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { token } = await params;
  const { error, ok } = await searchParams;
  const r = FORMATO.test(token) ? await llamar<Pedido>("consultar", { token }) : { ok: false as const, mensaje: NO_SIRVE };
  if (!r.ok) {
    return (
      <>
        <h1>Este enlace no sirve</h1>
        <p>{r.mensaje}</p>
        <p className="sec">Si tienes dudas sobre el pedido, responde el correo o el mensaje en que te llegó.</p>
      </>
    );
  }
  const p = r.datos;
  return (
    <>
      <h1>
        Orden de compra N° {p.numero} de {p.empresa}
      </h1>
      <p className="sec">
        Para despachar a {p.sucursal}. Enviada el {fechaCl(p.fecha_envio)}
        {p.fecha_esperada ? `; la esperan el ${fechaCl(p.fecha_esperada)}` : ""}.
      </p>
      {error && <Aviso variante="error">{error}</Aviso>}
      {ok && <Aviso variante="exito">{ok}</Aviso>}
      {p.estado_proveedor === "confirmada" && <Aviso variante="info">Confirmaste la entrega para el {fechaCl(p.fecha_entrega)}.</Aviso>}
      {p.estado_proveedor === "en_camino" && <Aviso variante="exito">Marcaste el pedido como despachado. Gracias.</Aviso>}
      <div className="tabla-cont" role="region" aria-label="Productos del pedido" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Código</th>
              <th scope="col">Producto</th>
              <th scope="col" className="num">Cantidad</th>
              <th scope="col">Unidad</th>
            </tr>
          </thead>
          <tbody>
            {p.lineas.map((l) => (
              <tr key={l.codigo}>
                <td className="cod">{l.codigo}</td>
                <td>{l.descripcion}</td>
                <td className="num">{num(l.cantidad)}</td>
                <td>{l.unidad}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {p.puede_confirmar && (
        <form className="tarjeta mt" action={confirmar.bind(null, token)}>
          <h2>¿Cuándo lo entregas?</h2>
          <div className="campo">
            <label htmlFor="fecha_entrega">Fecha de entrega</label>
            <input id="fecha_entrega" name="fecha_entrega" type="date" required min={hoySantiago()} defaultValue={p.fecha_esperada ?? hoySantiago()} />
          </div>
          <p className="sec">Si no llegas a la fecha que esperan, elige otra: se la mostramos al cliente.</p>
          <button className="btn" type="submit">Confirmar fecha</button>
        </form>
      )}
      {p.puede_despachar && (
        <form className="tarjeta mt" action={despachar.bind(null, token)}>
          <h2>¿Ya lo despachaste?</h2>
          <p className="sec">Avísale al cliente que el pedido va en camino.</p>
          <button className="btn" type="submit">Marcar como despachado</button>
        </form>
      )}
    </>
  );
}
