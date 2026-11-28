// El cobro mensual usa los montos en pesos de la configuración, no la UF que aceptó al contratar quien contrató solo
// (decisión del 27-11-2026, docs/superpowers/specs/2026-11-27-cobro.md §1): el fundador lo ve junto al monto antes de guardarlo.
type CodigoCobrable = "una_sucursal" | "pago" | "corporativo";

/** Empresas sin precio acordado en pesos que aceptaron al contratar un precio en UF del catálogo. */
export type ContratadoEnUf = { plan_codigo: CodigoCobrable; mensual_uf: number | null; iva_incluido: boolean; empresas: number };

const NOMBRE: Record<CodigoCobrable, string> = { pago: "Premium", corporativo: "Corporativo", una_sucursal: "1 sucursal" };

/** Lo que aceptaron al contratar, junto al monto en pesos: el cobro usa el monto de aquí, no la UF contratada. */
export function ContratadosEnUf({ filas }: { filas: ContratadoEnUf[] }) {
  if (filas.length === 0) return null;
  return (
    <div className="aviso alerta" role="note">
      <p>
        Ojo: estas empresas contrataron solas y aceptaron un precio en UF. Si no les fijas un precio acordado en pesos, se les cobra el monto en pesos de su
        plan que pongas aquí, y un cambio de monto se aplica desde el próximo cobro.
      </p>
      <ul>
        {filas.map((f) => (
          <li key={`${f.plan_codigo}-${f.mensual_uf}-${f.iva_incluido}`}>
            {NOMBRE[f.plan_codigo] ?? f.plan_codigo}: {f.empresas} {f.empresas === 1 ? "empresa" : "empresas"} a{" "}
            {f.mensual_uf == null ? "precio a conversar" : `${f.mensual_uf.toLocaleString("es-CL")} UF${f.iva_incluido ? " con IVA incluido" : " + IVA"} al mes`}
          </li>
        ))}
      </ul>
    </div>
  );
}
