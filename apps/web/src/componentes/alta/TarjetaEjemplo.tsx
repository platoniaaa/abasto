import "./TarjetaEjemplo.css";

import { Etiqueta } from "../Etiqueta";
import { COMPRA_EJEMPLO, PEDIR } from "../portada/VentanaEjemplo";

export type RubroEjemplo = "ferreteria" | "repuestos";

/** El semáforo de stock de la app, con sus mismos nombres: rojo es riesgo de quiebre y verde es en rango. */
type Luz = "rojo" | "verde";

const NOMBRE_LUZ: Record<Luz, string> = { rojo: "Riesgo de quiebre", verde: "En rango" };

type Fila = { producto: string; cantidad: string; luz: Luz; estado: string };

/** El espacio duro ( ) mantiene cada medida junto a su número: «25 kg» o «8 días» no se parten entre dos líneas. */
const sinCortes = (texto: string) => texto.replace(/(\d) (?=\S)/g, "$1 ");

// Datos sintéticos: ningún cliente, proveedor ni marca real. La de ferretería es la misma historia de la portada (la ventana de
// ejemplo del héroe): la compra de la semana y las primeras filas de «Lo primero que pedir», importadas de ahí para que nunca se
// separen. Son lo que se acaba antes, por eso van en rojo. Repuestos cuenta lo mismo con productos de su rubro.
const EJEMPLOS: Record<RubroEjemplo, Fila[]> = {
  ferreteria: PEDIR.slice(0, 3).map((p) => ({ producto: sinCortes(p.producto), cantidad: `${p.cantidad} ${p.unidad}`, luz: "rojo", estado: sinCortes(p.queda) })),
  repuestos: [
    { producto: "Filtro de aceite", cantidad: "100 unidades", luz: "rojo", estado: "Te quedan 5 días" },
    { producto: "Pastillas de freno", cantidad: "25 juegos", luz: "rojo", estado: "Te quedan 7 días" },
    { producto: "Batería 12 V", cantidad: "10 unidades", luz: "rojo", estado: "Te quedan 9 días" },
  ],
};

/** La luz del semáforo, con las mismas formas que en la app: el estado nunca depende solo del color. */
function LuzSemaforo({ luz }: { luz: Luz }) {
  return (
    <svg className={`tarjeta-ejemplo__luz tarjeta-ejemplo__luz--${luz}`} width="18" height="18" viewBox="0 0 14 14" aria-hidden="true" focusable="false">
      {luz === "rojo" ? (
        <>
          <rect className="tarjeta-ejemplo__luz-forma" x="1" y="1" width="12" height="12" rx="2" />
          <path className="tarjeta-ejemplo__luz-trazo" d="M4.5 4.5l5 5M9.5 4.5l-5 5" />
        </>
      ) : (
        <>
          <circle className="tarjeta-ejemplo__luz-forma" cx="7" cy="7" r="6" />
          <path className="tarjeta-ejemplo__luz-trazo" d="M4 7.2l2 2 4-4.2" />
        </>
      )}
    </svg>
  );
}

export interface PropiedadesTarjetaEjemplo {
  rubro?: RubroEjemplo;
}

/**
 * Una sugerencia de compra de ejemplo: lo que la persona va a ver cada semana, con productos de su rubro. Toda cifra que no es
 * del cliente lleva la etiqueta «Ejemplo». Es la única pieza con movimiento: las filas llegan una a una, como si Abastín
 * armara el pedido.
 */
export function TarjetaEjemplo({ rubro = "ferreteria" }: PropiedadesTarjetaEjemplo) {
  const filas = EJEMPLOS[rubro] ?? EJEMPLOS.ferreteria;
  return (
    <figure className="tarjeta-ejemplo" aria-label="Ejemplo de lo que Abasto te sugiere comprar">
      <span className="tarjeta-ejemplo__etiqueta">
        <Etiqueta>Ejemplo</Etiqueta>
      </span>
      <div className="tarjeta-ejemplo__hoja">
        <p className="tarjeta-ejemplo__resumen">
          <span className="tarjeta-ejemplo__rotulo">Esta semana compra</span> <strong className="tarjeta-ejemplo__cifra">{COMPRA_EJEMPLO.monto}</strong>{" "}
          <span className="tarjeta-ejemplo__rotulo">a {COMPRA_EJEMPLO.proveedores} proveedores</span>
        </p>
        <ul className="tarjeta-ejemplo__filas">
          {filas.map((fila) => (
            <li key={fila.producto} className="tarjeta-ejemplo__fila">
              <LuzSemaforo luz={fila.luz} />
              <p className="tarjeta-ejemplo__nombre">{fila.producto}</p>
              <p className="tarjeta-ejemplo__estado">
                <span className="oculto-visual">{NOMBRE_LUZ[fila.luz]}: </span>
                {fila.estado}
              </p>
              <p className="tarjeta-ejemplo__cantidad">
                <span className="oculto-visual">Comprar </span>
                {fila.cantidad}
              </p>
            </li>
          ))}
        </ul>
      </div>
    </figure>
  );
}
