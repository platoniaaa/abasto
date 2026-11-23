// Quién del equipo tiene WhatsApp conectado (sí o no, nunca el número) y la invitación por correo a conectar el suyo (B10).
// Lo ve quien ve a los usuarios; invita el Administrador. Nadie puede conectar el número de otra persona: cada una lo hace con su
// propio teléfono.
import { llamarApi } from "../../../lib/api";
import { puedo } from "../../../lib/rol";

import { InvitarWhatsapp } from "./InvitarWhatsapp";

type Persona = { usuario_id: string; nombre: string; rol: string; aprueba: boolean; whatsapp: boolean; teams: boolean; soy_yo: boolean };

const ROLES: Record<string, string> = { administrador: "Administrador", comprador: "Comprador", encargado_sucursal: "Encargado de sucursal" };

export async function EquipoWhatsapp() {
  const [r, gestiona] = await Promise.all([
    llamarApi<{ personas: Persona[]; plan_con_whatsapp: boolean }>("/api/v1/abastin/equipo/canales"),
    puedo("usuarios.gestionar"),
  ]);
  if (!r.ok || !r.datos.plan_con_whatsapp) return null;
  const faltan = r.datos.personas.filter((p) => p.aprueba && !p.whatsapp && !p.soy_yo).length;
  return (
    <section className="tarjeta mt" id="equipo-whatsapp" aria-labelledby="t-equipo-whatsapp">
      <h2 id="t-equipo-whatsapp">Tu equipo en WhatsApp</h2>
      <p className="sec">Quien aprueba pedidos y conecta su WhatsApp recibe los avisos de Abastín en el celular.</p>
      <table>
        <thead>
          <tr>
            <th scope="col">Persona</th>
            <th scope="col">Rol</th>
            <th scope="col">WhatsApp</th>
            <th scope="col">Teams</th>
          </tr>
        </thead>
        <tbody>
          {r.datos.personas.map((p) => (
            <tr key={p.usuario_id}>
              <td>
                {p.nombre}
                {p.soy_yo ? " (tú)" : ""}
              </td>
              <td>{ROLES[p.rol] ?? p.rol}</td>
              <td>{p.whatsapp ? "Conectado" : p.aprueba ? "Sin conectar" : "—"}</td>
              <td>{p.teams ? "Conectado" : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {gestiona && <InvitarWhatsapp faltan={faltan} />}
    </section>
  );
}
