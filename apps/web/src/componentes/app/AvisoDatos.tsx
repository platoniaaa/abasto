import Link from "next/link";

import { Aviso } from "../Aviso";

type DatoAviso = { codigo: string; texto: string };

/** Los avisos sobre la fecha de los datos, antes de la tabla. El texto lo arma la API; aquí solo se agrega a quién acudir.
 * Van en petróleo: verde, ámbar y rojo quedan para el estado del stock.
 * El enlace a las integraciones solo sale con un aviso de sincronización y el permiso de esa pantalla. */
export function AvisoDatos({ avisos, puedeCargar, verIntegraciones }: { avisos: readonly DatoAviso[]; puedeCargar: boolean; verIntegraciones: boolean }) {
  if (avisos.length === 0) return null;
  const deSincronizacion = avisos.some((a) => a.codigo.startsWith("sincronizacion_"));
  return (
    <>
      {avisos.map((a) => (
        <Aviso key={`${a.codigo}:${a.texto}`} variante="info">
          {a.texto}
        </Aviso>
      ))}
      <p className="acciones-fila mb">
        {puedeCargar ? <Link href="/datos">Ir a Cargas</Link> : <span>Pide a quien carga los datos que los actualice.</span>}
        {deSincronizacion && verIntegraciones && <Link href="/configuracion/integraciones">Ver integraciones</Link>}
      </p>
    </>
  );
}
