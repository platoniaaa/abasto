"use client";

// El formulario del producto, para crearlo o cambiarlo: los mismos campos de la planilla de productos, en secciones. Si la API
// dice que algo está mal, vuelve con lo escrito y el aviso arriba.
import { useActionState } from "react";
import { useFormStatus } from "react-dom";

import { ESTADOS, type EstadoCatalogo, type ProveedorDeLista, type Valores } from "./catalogo";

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

function Enviar({ texto }: { texto: string }) {
  const { pending } = useFormStatus();
  return (
    <button className="btn" type="submit" disabled={pending} aria-busy={pending}>
      {pending ? "Guardando…" : texto}
    </button>
  );
}

export function FormularioProducto({
  accion,
  valores,
  clave,
  proveedores,
  nuevo,
  editar,
  conProveedor,
}: {
  accion: Accion;
  valores: Valores;
  clave: string;
  proveedores: ProveedorDeLista[];
  nuevo: boolean;
  editar: boolean;
  /** Si ya tiene proveedor principal: no se puede dejar sin él desde aquí. */
  conProveedor: boolean;
}) {
  const [estado, enviar] = useActionState(accion, { error: null, valores: null, clave });
  const v = estado.valores ?? valores;
  const uno = (campo: string) => v[campo]?.[0] ?? "";
  const marcado = (campo: string) => v[campo]?.includes("on") ?? false;
  return (
    // La clave vuelve a montar los campos con lo que la persona escribió cuando la API devuelve un error.
    <form key={JSON.stringify(v)} className="form-col" action={enviar}>
      <input type="hidden" name="clave" value={estado.clave} />
      {estado.error && (
        <div className="aviso error" role="alert">
          <p>{estado.error}</p>
        </div>
      )}
      <section className="tarjeta" aria-labelledby="datos">
        <h2 id="datos">Datos del producto</h2>
        {nuevo && (
          <Campo id="codigo" etiqueta="Código" ayuda="El mismo de tu sistema o de tu planilla. Después no se cambia.">
            <input id="codigo" name="codigo" required maxLength={120} defaultValue={uno("codigo")} disabled={!editar} />
          </Campo>
        )}
        <Campo id="descripcion" etiqueta="Descripción">
          <input id="descripcion" name="descripcion" required maxLength={500} defaultValue={uno("descripcion")} disabled={!editar} />
        </Campo>
        <Campo id="costo" etiqueta="Costo unitario (sin IVA)" ayuda="En pesos, por unidad.">
          <input id="costo" name="costo_unitario_clp" inputMode="decimal" required placeholder="Por ejemplo 1.200" defaultValue={uno("costo_unitario_clp")} disabled={!editar} />
        </Campo>
        <Campo id="unidad" etiqueta="Unidad" ayuda="Cómo lo vendes: unidad, metro, kilo, litro.">
          <input id="unidad" name="unidad_base" maxLength={40} defaultValue={uno("unidad_base")} disabled={!editar} />
        </Campo>
        <Campo id="estado" etiqueta="Estado">
          <select id="estado" name="estado_ciclo_vida" defaultValue={uno("estado_ciclo_vida") || "activo"} disabled={!editar}>
            {ESTADOS.map(([valor, texto]) => (
              <option key={valor} value={valor}>
                {texto}
              </option>
            ))}
          </select>
        </Campo>
        <Campo id="vida" etiqueta="Vida útil (días corridos)" ayuda="Déjala vacía si no vence.">
          <input id="vida" name="vida_util_dias_corridos" inputMode="numeric" defaultValue={uno("vida_util_dias_corridos")} disabled={!editar} />
        </Campo>
        <label className="check">
          <input type="checkbox" name="es_critico" defaultChecked={marcado("es_critico")} disabled={!editar} /> Crítico: no me puede faltar nunca
        </label>
        <label className="check">
          <input type="checkbox" name="es_fraccionable" defaultChecked={marcado("es_fraccionable")} disabled={!editar} /> Se vende fraccionado (metro, kilo, litro)
        </label>
        <label className="check">
          <input type="checkbox" name="es_estacional_declarado" defaultChecked={marcado("es_estacional_declarado")} disabled={!editar} /> Es de temporada
        </label>
      </section>

      <section className="tarjeta" aria-labelledby="compra">
        <h2 id="compra">Cómo lo compras</h2>
        <Campo id="proveedor" etiqueta="Proveedor principal" ayuda="A quién Abasto te sugiere pedírselo.">
          <select id="proveedor" name="proveedor_id" defaultValue={uno("proveedor_id")} disabled={!editar}>
            {!conProveedor && <option value="">Sin proveedor</option>}
            {proveedores.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nombre} ({p.codigo})
              </option>
            ))}
          </select>
        </Campo>
        <Campo id="moq" etiqueta="Mínimo de compra (unidades)" ayuda="Si lo dejas vacío, vale el del proveedor.">
          <input id="moq" name="moq" inputMode="decimal" defaultValue={uno("moq")} disabled={!editar} />
        </Campo>
        <Campo id="multiplo" etiqueta="Múltiplo (unidades)" ayuda="Si lo dejas vacío, vale el del proveedor.">
          <input id="multiplo" name="multiplo" inputMode="decimal" defaultValue={uno("multiplo")} disabled={!editar} />
        </Campo>
        <Campo id="unidad-compra" etiqueta="Unidad de compra" ayuda="Caja, rollo, saco. Si la dejas vacía, se compra en la unidad.">
          <input id="unidad-compra" name="unidad_compra" maxLength={40} defaultValue={uno("unidad_compra")} disabled={!editar} />
        </Campo>
        <Campo id="factor" etiqueta="Unidades por unidad de compra" ayuda="Cuántas unidades trae (1 si lo dejas vacío).">
          <input id="factor" name="factor" inputMode="decimal" defaultValue={uno("factor")} disabled={!editar} />
        </Campo>
      </section>
      {editar && (
        <div>
          <Enviar texto={nuevo ? "Crear producto" : "Guardar cambios"} />
        </div>
      )}
    </form>
  );
}
