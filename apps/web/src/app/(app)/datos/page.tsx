import { llamarApi } from "../../../lib/api";
import { AVISO_PILOTO_CARGA } from "../../../lib/piloto";
import { calcular } from "../acciones";
import { fecha } from "../tablero";
import { Subir } from "./Subir";

type Resumen = { proveedores: number; productos: number; ventas: number; ventas_hasta: string | null; stock: number; stock_fecha: string | null };

export default async function Datos({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  const r = await llamarApi<Resumen>("/api/v1/cargas/resumen");
  if (!r.ok) return <div className="aviso error"><p>{r.error.mensaje}</p></div>;
  const d = r.datos;
  const listo = d.proveedores > 0 && d.productos > 0 && d.ventas > 0 && d.stock > 0;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Carga de datos</h1>
          <p className="sec sin-margen">{d.ventas_hasta ? `Ventas hasta el ${fecha(d.ventas_hasta)} · stock del ${fecha(d.stock_fecha)}` : "Sube proveedores, productos, ventas y stock. Puedes elegirlos todos juntos."}</p>
        </div>
      </div>
      {error && <div className="aviso error" role="alert"><p>{error}</p></div>}
      {AVISO_PILOTO_CARGA && <div className="aviso alerta" role="note"><p>{AVISO_PILOTO_CARGA}</p></div>}
      <Subir cargados={{ proveedores: d.proveedores, productos: d.productos, ventas: d.ventas, stock: d.stock }} />
      {listo && (
        <form action={calcular.bind(null, "/inicio")} className="mt">
          <button className="btn" type="submit">Calcular y ver Inicio</button>
        </form>
      )}
    </>
  );
}
