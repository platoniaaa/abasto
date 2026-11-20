import { notFound } from "next/navigation";

import { correosDelBuzon, esAmbienteLocal } from "../../../lib/auth/buzon_local";

export const dynamic = "force-dynamic";

/** Solo ambiente local: los últimos correos del buzón de archivos con sus enlaces. Fuera de local es 404. */
export default async function CorreosLocales() {
  if (!esAmbienteLocal()) notFound();
  const correos = await correosDelBuzon(50);
  return (
    <main>
      <h1>Buzón local</h1>
      <p>Solo ambiente local. Nada de esto sale por correo real.</p>
      {correos.length === 0 && <p>No hay correos en el buzón.</p>}
      <ul>
        {correos.map((c, i) => (
          <li key={i}>
            <strong>{c.asunto}</strong> · {c.tipo} · {c.destinatario} · {c.creadoEn}
            {c.enlaces.map((e) => (
              <div key={e}>
                <a href={e}>{c.tipo === "verificacion" ? "Confirmar mi correo" : "Abrir enlace"}</a>
              </div>
            ))}
          </li>
        ))}
      </ul>
    </main>
  );
}
