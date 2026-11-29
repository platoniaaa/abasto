"use client";

import "./ejemplo.css";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { calcularAhora } from "../../app/(app)/datos/acciones";
import { PLANILLAS_DE_EJEMPLO, type PlanillaEjemplo, PREFIJO_EJEMPLO, type RubroEjemplo } from "../../lib/ejemplo/marca";
import { cargarPlanillaDeEjemplo } from "./acciones";

const TOTAL = PLANILLAS_DE_EJEMPLO.length;
const NOMBRE: Record<PlanillaEjemplo, string> = { proveedores: "proveedores", productos: "productos", ventas: "ventas", stock: "stock" };
const SIN_CONEXION = "Se cortó la conexión con Abasto.";

type Estado =
  | { fase: "reposo" }
  /** `paso` de 0 a 3 es la planilla que se está cargando; 4, el cálculo. */
  | { fase: "cargando"; paso: number }
  | { fase: "error"; paso: number; mensaje: string }
  | { fase: "listo" };

/** «proveedores», «proveedores y productos», «proveedores, productos y ventas». */
function enumerar(nombres: string[]): string {
  return nombres.length <= 1 ? nombres.join("") : `${nombres.slice(0, -1).join(", ")} y ${nombres.at(-1)}`;
}

/**
 * «Ver el ejemplo de mi rubro»: carga las cuatro planillas del ejemplo en la empresa, de a una y por el mismo camino que una
 * carga hecha a mano, calcula y lleva a Inicio. Si algo falla a mitad, dice qué quedó guardado y deja reintentar desde ahí:
 * cada planilla se puede volver a cargar sin duplicar nada.
 *
 * Quien lo muestra decide cuándo ofrecerlo (solo a una empresa sin datos); el servidor lo vuelve a revisar antes de cada
 * planilla. La página que lo use debe exportar `maxDuration = 60`: cada planilla es una llamada que espera a la API.
 */
export function BotonEjemplo({ rubro, retomar = false }: { rubro: RubroEjemplo; retomar?: boolean }) {
  const router = useRouter();
  const [estado, setEstado] = useState<Estado>({ fase: "reposo" });

  async function cargar(desde: number) {
    for (let paso = desde; paso < TOTAL; paso++) {
      setEstado({ fase: "cargando", paso });
      const r = await cargarPlanillaDeEjemplo(rubro, PLANILLAS_DE_EJEMPLO[paso]).catch(() => ({ ok: false as const, mensaje: SIN_CONEXION }));
      if (!r.ok) {
        setEstado({ fase: "error", paso, mensaje: r.mensaje });
        return;
      }
    }
    setEstado({ fase: "cargando", paso: TOTAL });
    const calculo = await calcularAhora().catch(() => ({ ok: false as const, mensaje: SIN_CONEXION }));
    if (!calculo.ok) {
      setEstado({ fase: "error", paso: TOTAL, mensaje: calculo.mensaje });
      return;
    }
    setEstado({ fase: "listo" });
    router.push("/inicio");
  }

  if (estado.fase === "cargando" || estado.fase === "listo") {
    const paso = estado.fase === "listo" ? TOTAL : estado.paso;
    const texto =
      estado.fase === "listo" ? "Listo. Te llevo a Inicio." : paso < TOTAL ? `Cargando ${NOMBRE[PLANILLAS_DE_EJEMPLO[paso]]}… ${paso + 1} de ${TOTAL}` : "Calculando qué comprar…";
    return (
      <div className="ejemplo-avance" role="status" aria-live="polite">
        <p className="ejemplo-avance__texto">{texto}</p>
        <progress className="ejemplo-avance__barra" max={TOTAL + 1} value={estado.fase === "listo" ? TOTAL + 1 : paso} aria-label="Avance de la carga del ejemplo" />
        <p className="sec sin-margen">Toma menos de un minuto. No cierres esta página.</p>
      </div>
    );
  }

  if (estado.fase === "error") {
    const cargadas = PLANILLAS_DE_EJEMPLO.slice(0, Math.min(estado.paso, TOTAL)).map((p) => NOMBRE[p]);
    const enCalculo = estado.paso === TOTAL;
    return (
      <div className="ejemplo-falla">
        <div className="aviso error" role="alert">
          <div>
            <p>
              <strong>{enCalculo ? "El ejemplo quedó cargado, pero no pude calcular." : `No pude cargar ${NOMBRE[PLANILLAS_DE_EJEMPLO[estado.paso]]} del ejemplo.`}</strong> {estado.mensaje}
            </p>
            {!enCalculo && cargadas.length > 0 && (
              <p>
                Ya quedaron guardados {enumerar(cargadas)} del ejemplo. No tocan nada tuyo: sus códigos empiezan con {PREFIJO_EJEMPLO}.
              </p>
            )}
            <p>{enCalculo ? "Reintenta el cálculo, o entra a Inicio y aprieta «Calcular»." : "Reintenta: sigo desde donde quedó, sin repetir lo ya cargado."}</p>
          </div>
        </div>
        <div className="ejemplo-falla__acciones">
          <button className="btn" type="button" onClick={() => void cargar(estado.paso)}>
            Reintentar
          </button>
          {enCalculo && (
            <Link className="btn sec2" href="/inicio">
              Ir a Inicio
            </Link>
          )}
        </div>
      </div>
    );
  }

  return (
    <button className="btn" type="button" onClick={() => void cargar(0)}>
      {retomar ? "Terminar de cargar el ejemplo" : "Ver el ejemplo de mi rubro"}
    </button>
  );
}
