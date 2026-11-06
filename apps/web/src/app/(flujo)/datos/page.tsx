import { Aviso } from "../../../componentes/Aviso";
import { llamarApi } from "../../../lib/api";
import { num } from "../../../lib/flujo";
import { SubirPlanilla } from "./SubirPlanilla";

type Resumen = {
  empresa: string;
  proveedores: number;
  productos: number;
  ventas: number;
  ventas_desde: string | null;
  ventas_hasta: string | null;
  stock: number;
  stock_fecha: string | null;
};

export default async function Datos() {
  const r = await llamarApi<Resumen>("/api/v1/cargas/resumen");
  if (!r.ok) return <Aviso variante="error">{r.error.mensaje}</Aviso>;
  const d = r.datos;
  return (
    <>
      <div className="encabezado">
        <div>
          <h1>Datos de {d.empresa}</h1>
          <p className="sec">Súbelas en este orden. Un archivo con errores no se guarda.</p>
        </div>
      </div>
      <div className="grilla grilla--4">
        <div className="tarjeta">
          <p className="etq">Proveedores</p>
          <p className="cifra">{num(d.proveedores)}</p>
        </div>
        <div className="tarjeta">
          <p className="etq">Productos</p>
          <p className="cifra">{num(d.productos)}</p>
        </div>
        <div className="tarjeta">
          <p className="etq">Filas de ventas</p>
          <p className="cifra">{num(d.ventas)}</p>
          {d.ventas_desde && <p className="sec">Del {d.ventas_desde} al {d.ventas_hasta}</p>}
        </div>
        <div className="tarjeta">
          <p className="etq">Filas de stock</p>
          <p className="cifra">{num(d.stock)}</p>
          {d.stock_fecha && <p className="sec">Última foto {d.stock_fecha}</p>}
        </div>
      </div>
      <div className="grilla grilla--2">
        <SubirPlanilla tipo="proveedores" titulo="1. Proveedores" />
        <SubirPlanilla tipo="productos" titulo="2. Productos" />
        <SubirPlanilla tipo="ventas" titulo="3. Ventas" />
        <SubirPlanilla tipo="stock" titulo="4. Stock" />
      </div>
    </>
  );
}
