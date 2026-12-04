"use client";

// Un proveedor nuevo con los campos de la planilla de proveedores y de su ficha, incluido el costo de pedir. Si la API dice que
// algo está mal, vuelve con lo escrito y el aviso arriba.
import { useActionState } from "react";
import { useFormStatus } from "react-dom";

import type { EstadoCatalogo, Valores } from "../productos/catalogo";
import { DIAS } from "./ficha";

type Accion = (anterior: EstadoCatalogo, datos: FormData) => Promise<EstadoCatalogo>;

function Campo({ id, etiqueta, ayuda, children }: { id: string; etiqueta: string; ayuda?: string; children: React.ReactNode }) {
  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      {children}
      {ayuda && <p className="sec sin-margen">{ayuda}</p>}
    </div>
  );
}

function Dias({ nombre, elegidos }: { nombre: string; elegidos: string[] }) {
  return (
    <div className="acciones-fila" role="group">
      <input type="hidden" name={`${nombre}_presente`} value="1" />
      {DIAS.map(([n, texto]) => (
        <label key={n} className="check">
          <input type="checkbox" name={nombre} value={n} defaultChecked={elegidos.includes(String(n))} /> {texto}
        </label>
      ))}
    </div>
  );
}

function Enviar() {
  const { pending } = useFormStatus();
  return (
    <button className="btn" type="submit" disabled={pending} aria-busy={pending}>
      {pending ? "Guardando…" : "Crear proveedor"}
    </button>
  );
}

export function FormularioProveedorNuevo({
  accion,
  clave,
  portalDisponible,
  ayudaCostoPedir,
}: {
  accion: Accion;
  clave: string;
  portalDisponible: boolean;
  ayudaCostoPedir: string;
}) {
  const [estado, enviar] = useActionState(accion, { error: null, valores: null, clave });
  const v: Valores = estado.valores ?? { canal_pedido: ["correo"], monto_minimo_clp: [], moq_defecto: ["0"], multiplo_defecto: ["1"] };
  const uno = (campo: string) => v[campo]?.[0] ?? "";
  return (
    <form key={JSON.stringify(v)} className="form-col" action={enviar}>
      <input type="hidden" name="clave" value={estado.clave} />
      {estado.error && (
        <div className="aviso error" role="alert">
          <p>{estado.error}</p>
        </div>
      )}
      <section className="tarjeta" aria-labelledby="identidad">
        <h2 id="identidad">Proveedor</h2>
        <Campo id="codigo" etiqueta="Código" ayuda="El mismo de tu sistema o de tu planilla (puede ser su RUT). Después no se cambia.">
          <input id="codigo" name="codigo" required maxLength={120} defaultValue={uno("codigo")} />
        </Campo>
        <Campo id="nombre" etiqueta="Nombre">
          <input id="nombre" name="nombre" required maxLength={200} defaultValue={uno("nombre")} />
        </Campo>
        <Campo id="plazo" etiqueta="Plazo de entrega (días corridos)" ayuda="Desde que le pides hasta que llega.">
          <input id="plazo" name="plazo_declarado_dias_corridos" type="number" min={0} max={365} required defaultValue={uno("plazo_declarado_dias_corridos")} />
        </Campo>
      </section>

      <section className="tarjeta" aria-labelledby="pedidos">
        <h2 id="pedidos">Pedidos y despacho</h2>
        <Campo id="canal_pedido" etiqueta="Por dónde le pides">
          <select id="canal_pedido" name="canal_pedido" defaultValue={uno("canal_pedido") || "correo"}>
            <option value="correo">Correo</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="portal" disabled={!portalDisponible}>
              {portalDisponible ? "Portal B2B" : "Portal B2B (no disponible: planes Premium y Corporativo)"}
            </option>
          </select>
        </Campo>
        <Campo id="correo_pedidos" etiqueta="Correo de pedidos">
          <input id="correo_pedidos" name="correo_pedidos" type="email" maxLength={254} placeholder="pedidos@proveedor.cl" defaultValue={uno("correo_pedidos")} />
        </Campo>
        <Campo id="whatsapp_pedidos" etiqueta="WhatsApp de pedidos">
          <input id="whatsapp_pedidos" name="whatsapp_pedidos" type="tel" maxLength={30} placeholder="+56 9 1234 5678" defaultValue={uno("whatsapp_pedidos")} />
        </Campo>
        <Campo id="portal_url" etiqueta="Portal B2B">
          <input id="portal_url" name="portal_url" type="url" maxLength={500} placeholder="https://b2b.proveedor.cl" defaultValue={uno("portal_url")} />
        </Campo>
        <fieldset>
          <legend>Días en que le pides</legend>
          <Dias nombre="dias_pedido" elegidos={v.dias_pedido ?? []} />
        </fieldset>
        <Campo id="cada" etiqueta="O cada cuántos días hábiles le pides" ayuda="Déjalo vacío si le pides los días de arriba.">
          <input id="cada" name="cada_dias_habiles" inputMode="numeric" defaultValue={uno("cada_dias_habiles")} />
        </Campo>
        <fieldset>
          <legend>Días en que despacha</legend>
          <Dias nombre="dias_despacho" elegidos={v.dias_despacho ?? []} />
        </fieldset>
        <Campo id="forma_envio" etiqueta="Forma de envío">
          <select id="forma_envio" name="forma_envio" defaultValue={uno("forma_envio")}>
            <option value="">Sin definir</option>
            <option value="despacho">Te lo despachan</option>
            <option value="retiro">Lo vas a buscar</option>
          </select>
        </Campo>
      </section>

      <section className="tarjeta" aria-labelledby="condiciones">
        <h2 id="condiciones">Condiciones</h2>
        <Campo id="monto_minimo" etiqueta="Monto mínimo por pedido (sin IVA)" ayuda="0 si no tiene monto mínimo; vacío si no lo sabes.">
          <input id="monto_minimo" name="monto_minimo_clp" inputMode="numeric" defaultValue={uno("monto_minimo_clp")} />
        </Campo>
        <Campo id="moq" etiqueta="Mínimo por producto (unidades)" ayuda="Vale para sus productos que no tienen uno propio.">
          <input id="moq" name="moq_defecto" inputMode="decimal" defaultValue={uno("moq_defecto")} />
        </Campo>
        <Campo id="multiplo" etiqueta="Múltiplo (unidades por caja)">
          <input id="multiplo" name="multiplo_defecto" inputMode="decimal" defaultValue={uno("multiplo_defecto")} />
        </Campo>
        <input type="hidden" name="es_importado_presente" value="1" />
        <label className="check">
          <input type="checkbox" name="es_importado" defaultChecked={v.es_importado?.includes("on") ?? false} /> Es importado
        </label>
      </section>

      <section className="tarjeta" aria-labelledby="costo">
        <h2 id="costo">Costo de pedir</h2>
        <Campo id="costo_pedir" etiqueta="Lo que te cuesta cada pedido (opcional)" ayuda={ayudaCostoPedir}>
          <input id="costo_pedir" name="costo_pedir_clp" inputMode="numeric" placeholder="Por ejemplo 15.000" defaultValue={uno("costo_pedir_clp")} />
        </Campo>
      </section>

      <section className="tarjeta" aria-labelledby="contacto">
        <h2 id="contacto">Contacto</h2>
        <Campo id="contacto_nombre" etiqueta="Nombre de contacto">
          <input id="contacto_nombre" name="contacto_nombre" maxLength={120} defaultValue={uno("contacto_nombre")} />
        </Campo>
        <Campo id="contacto_telefono" etiqueta="Teléfono">
          <input id="contacto_telefono" name="contacto_telefono" type="tel" maxLength={30} placeholder="+56 9 1234 5678" defaultValue={uno("contacto_telefono")} />
        </Campo>
      </section>
      <div>
        <Enviar />
      </div>
    </form>
  );
}
