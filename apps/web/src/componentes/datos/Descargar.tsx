import { CamposIdentidad } from "./CamposIdentidad";

/** "Descargar todos los datos de la empresa" (06 RF-SEG-032; 01 RF-PLAT-081.CA6). El formulario va a la ruta que entrega el ZIP. */
export function Descargar({ segundaClave, volver }: { segundaClave: boolean; volver: "/configuracion/datos" | "/empresa-por-eliminar" | "/descargar-datos" }) {
  return (
    <section className="tarjeta mb" aria-labelledby="t-descargar">
      <h2 id="t-descargar">Descargar todos los datos de la empresa</h2>
      <p>
        Un archivo ZIP con una planilla CSV por tema: productos, proveedores, ventas, stock, órdenes de compra, recepciones, traslados,
        cálculos, configuración, equipo y auditoría. No trae contraseñas, credenciales ni las conversaciones de otras personas.
      </p>
      <form className="form-grid" method="post" action="/flujo/empresa/exportar">
        <input type="hidden" name="volver" value={volver} />
        <CamposIdentidad id="descargar" segundaClave={segundaClave} />
        <div>
          <button className="btn" type="submit">
            Descargar los datos
          </button>
        </div>
      </form>
      <p className="sec">Puede tardar hasta un minuto. Si no alcanza, o el archivo queda incompleto, intenta de nuevo; si se repite, escríbenos. La descarga queda en la auditoría de tu empresa.</p>
    </section>
  );
}
