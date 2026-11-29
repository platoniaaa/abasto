import type { Metadata } from "next";
import Link from "next/link";

import { Aviso } from "../../../componentes/Aviso";
import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { llamarApi } from "../../../lib/api";
import { type AvisoBandeja, idDeAviso, rutaDeAviso, textoDeError } from "../../../lib/avisos";
import { abrirAviso, marcarTodos } from "./acciones";

export const metadata: Metadata = { title: "Avisos" };

type Lista = { datos: AvisoBandeja[]; pagina: { siguiente_cursor: string | null } };
type Parametros = { aviso?: string; no_leidas?: string; cursor?: string; error?: string };

const fecha = (iso: string) =>
  new Date(iso).toLocaleString("es-CL", { timeZone: "America/Santiago", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });

function Tarjeta({ aviso, destacado }: { aviso: AvisoBandeja; destacado: boolean }) {
  const leido = aviso.leida_en !== null;
  const ruta = rutaDeAviso(aviso);
  return (
    <li className="tarjeta mt" aria-current={destacado ? "true" : undefined}>
      {!leido && <span className="chip amarillo">No leído</span>}{" "}
      {destacado && <span className="chip neutro">El aviso de tu correo</span>}
      <p id={`aviso-${aviso.id}`}>{aviso.texto}</p>
      <p className="sec">
        <time dateTime={aviso.creado_en}>{fecha(aviso.creado_en)}</time>
      </p>
      {(!leido || ruta) && (
        <form action={abrirAviso}>
          <input type="hidden" name="id" value={aviso.id} />
          <button className="btn sec2 peq" type="submit" aria-describedby={`aviso-${aviso.id}`}>
            {ruta ? "Abrir" : "Marcar como leído"}
          </button>
        </form>
      )}
    </li>
  );
}

/** La bandeja de la persona en su empresa activa. El enlace de un correo (`?aviso=`) destaca ese aviso; abrirlo lo marca leído. */
export default async function Avisos({ searchParams }: { searchParams: Promise<Parametros> }) {
  const { aviso, no_leidas, cursor, error } = await searchParams;
  const textoError = textoDeError(error);
  const soloNoLeidos = no_leidas === "1";
  const consulta = new URLSearchParams();
  if (soloNoLeidos) consulta.set("no_leidas", "true");
  if (cursor) consulta.set("cursor", cursor);
  const r = await llamarApi<Lista>(`/api/v1/notificaciones?${consulta}`);
  const avisos = r.ok ? r.datos.datos : [];
  const pedido = idDeAviso(aviso);
  const esta = avisos.some((a) => a.id === pedido);
  const siguiente = r.ok ? r.datos.pagina.siguiente_cursor : null;
  const masAntiguos = new URLSearchParams({ ...(soloNoLeidos ? { no_leidas: "1" } : {}), ...(siguiente ? { cursor: siguiente } : {}) });
  return (
    <>
      <h1>Avisos</h1>
      {textoError && <Aviso variante="error">{textoError}</Aviso>}
      {!r.ok && <Aviso variante="error">{r.error.mensaje}</Aviso>}
      {r.ok && pedido && !esta && (
        <Aviso variante="atencion">El aviso de tu correo no está en esta lista: puede ser más antiguo o de otra de tus empresas.</Aviso>
      )}
      <div className="acciones-fila">
        <Link className="btn sec2 peq" href={soloNoLeidos ? "/avisos" : "/avisos?no_leidas=1"}>
          {soloNoLeidos ? "Ver todos" : "Solo no leídos"}
        </Link>
        <form action={marcarTodos}>
          <button className="btn sec2 peq" type="submit">
            Marcar todo como leído
          </button>
        </form>
        <Link href="/perfil/avisos">Preferencias de avisos</Link>
      </div>
      {r.ok && avisos.length === 0 && (
        <div className="mt">
          <EstadoVacio
            titulo={soloNoLeidos ? "No tienes avisos sin leer." : "Todavía no tienes avisos."}
            mensaje="Aquí te aviso cuando algo necesita tu atención: una orden por aprobar, un pedido que llegó o datos que faltan."
            accion={soloNoLeidos ? { texto: "Ver todos los avisos", href: "/avisos" } : undefined}
          />
        </div>
      )}
      {avisos.length > 0 && (
        <ul className="lista-limpia" aria-label="Avisos">
          {avisos.map((a) => (
            <Tarjeta key={a.id} aviso={a} destacado={a.id === pedido} />
          ))}
        </ul>
      )}
      {siguiente && (
        <p className="mt">
          <Link href={`/avisos?${masAntiguos}`}>Ver más antiguos</Link>
        </p>
      )}
    </>
  );
}
