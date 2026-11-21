// Solo ambiente local con ABASTO_OAUTH_SIMULADO=1: la pantalla del «proveedor» simulado (lib/auth/oauth_simulado.ts). Fuera de eso,
// 404. No pide contraseña: se elige el correo con que se «entra» a Google o Microsoft, y si el proveedor lo daría por verificado.
import { notFound } from "next/navigation";

import { CAMPOS_AUTORIZACION as CAMPOS, validarAutorizacion } from "../../../lib/auth/oauth_simulado";
import { NOMBRE_PROVEEDOR } from "../../../lib/auth/proveedores";
import { obtenerAuth } from "../../../lib/auth/servidor";

type Consulta = Record<string, string | undefined>;

export default async function OAuthSimulado({ searchParams }: { searchParams: Promise<Consulta> }) {
  const { config } = obtenerAuth();
  const consulta = await searchParams;
  const solicitud = validarAutorizacion(config, consulta);
  if (!solicitud) notFound();
  const nombre = NOMBRE_PROVEEDOR[solicitud.proveedor];
  return (
    <>
      <h1>{nombre} simulado</h1>
      <p className="sec">
        <strong>Solo ambiente local.</strong> Esta pantalla hace de {nombre} para probar sin cuentas reales. Elige con qué correo entras.
      </p>
      <form className="form-col" method="get" action="/oauth-simulado/emitir">
        {CAMPOS.map((c) => (
          <input key={c} type="hidden" name={c} value={consulta[c] ?? ""} />
        ))}
        <div className="campo">
          <label htmlFor="correo">Correo de {nombre}</label>
          <input id="correo" name="correo" type="email" required />
        </div>
        <div className="campo">
          <label htmlFor="nombre">Nombre</label>
          <input id="nombre" name="nombre" type="text" maxLength={80} />
        </div>
        <label className="check">
          <input type="checkbox" name="verificado" value="si" defaultChecked />
          <span>{nombre} da este correo por verificado</span>
        </label>
        <button className="btn" type="submit">
          Continuar como esta persona
        </button>
      </form>
    </>
  );
}
