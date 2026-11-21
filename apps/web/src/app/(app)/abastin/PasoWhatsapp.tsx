// «Conecta tu WhatsApp para aprobar pedidos desde el celular» (B10): en Configuración siempre que el plan lo incluya, y en Inicio
// como recordatorio suave a quien aprueba y todavía no lo conecta (con «Ahora no», que lo esconde 14 días en este navegador).
import Link from "next/link";
import { cookies } from "next/headers";

import { llamarApi } from "../../../lib/api";

import { ocultarRecordatorioWhatsapp } from "./acciones_canales";
import { ConectarWhatsapp } from "./ConectarWhatsapp";
import type { MisCanalesDatos } from "./MisCanales";
import { COOKIE_RECORDATORIO_WHATSAPP } from "./recordatorio";

export async function PasoWhatsapp({ variante }: { variante: "configuracion" | "recordatorio" }) {
  const r = await llamarApi<MisCanalesDatos>("/api/v1/abastin/mis_canales");
  if (!r.ok || !r.datos.whatsapp_disponible) return null;
  const whatsapp = r.datos.canales.find((c) => c.canal === "whatsapp" && c.verificado);
  if (variante === "recordatorio") {
    if (whatsapp || !r.datos.aprueba || (await cookies()).get(COOKIE_RECORDATORIO_WHATSAPP)) return null;
    return (
      <section className="tarjeta mb recordatorio-whatsapp" aria-labelledby="t-recordatorio-wsp">
        <h2 id="t-recordatorio-wsp">Aprueba pedidos desde el celular</h2>
        <p className="sec">
          Conecta tu WhatsApp y Abastín te avisa ahí cuando tenga una orden lista. Es un toque: se abre WhatsApp con un mensaje y
          lo envías.
        </p>
        <div className="acciones-fila">
          <Link className="btn" href="/abastin?conectar=whatsapp#mis-canales">
            Conectar mi WhatsApp
          </Link>
          <form action={ocultarRecordatorioWhatsapp}>
            <button className="btn fantasma" type="submit">
              Ahora no
            </button>
          </form>
        </div>
      </section>
    );
  }
  return (
    <section className="tarjeta mb" id="whatsapp" aria-labelledby="t-paso-wsp">
      <h2 id="t-paso-wsp">Conecta tu WhatsApp para aprobar pedidos desde el celular</h2>
      {whatsapp ? (
        <p>
          Tu WhatsApp está conectado (<strong>{whatsapp.destino}</strong>). Para desconectarlo, escribe «salir» a Abastín o quítalo en{" "}
          <Link href="/abastin#mis-canales">Abastín</Link>.
        </p>
      ) : (
        <>
          <p className="sec">
            Abastín te avisa por WhatsApp cuando tenga una orden lista y la apruebas con un botón. No necesitas cuenta de Meta: es
            el WhatsApp de Abasto. Es opcional; los avisos siguen en la app.
          </p>
          <ConectarWhatsapp conectado={false} id="cfg-wsp" porConfirmar={r.datos.whatsapp_por_confirmar ?? null} />
        </>
      )}
    </section>
  );
}
