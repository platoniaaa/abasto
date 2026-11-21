import { NOMBRE_PROVEEDOR, proveedoresActivos } from "../../lib/auth/proveedores";
import { obtenerAuth } from "../../lib/auth/servidor";

/**
 * «Continuar con Google» y «Continuar con Microsoft»: solo los proveedores con sus claves (o el simulado en local). Sin ninguno, no se
 * muestra nada. Son enlaces, no formularios: el inicio va por GET a /entrar/proveedor/<id> (ver ese archivo).
 */
export function BotonesProveedor({ registro = false }: { registro?: boolean }) {
  const activos = proveedoresActivos(obtenerAuth().config);
  if (activos.length === 0) return null;
  return (
    <div className="form-col" data-proveedores>
      {activos.map((p) => (
        <a key={p} className="btn sec2" href={`/entrar/proveedor/${p}`} data-proveedor={p}>
          {registro ? `Crear cuenta con ${NOMBRE_PROVEEDOR[p]}` : `Continuar con ${NOMBRE_PROVEEDOR[p]}`}
        </a>
      ))}
      {registro && <p className="sec sin-margen">Con Google o Microsoft no necesitas contraseña; antes de seguir te pedimos aceptar los términos.</p>}
      <p className="sec sin-margen">o con tu correo</p>
    </div>
  );
}
