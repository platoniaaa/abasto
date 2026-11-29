import "./TarjetaEjemplo.css";

import { Etiqueta } from "../Etiqueta";

export type RubroEjemplo = "ferreteria" | "repuestos";

/** El semáforo de stock de la app, con sus mismos nombres: rojo es riesgo de quiebre y verde es en rango. */
type Luz = "rojo" | "verde";

const NOMBRE_LUZ: Record<Luz, string> = { rojo: "Riesgo de quiebre", verde: "En rango" };

type Fila = { producto: string; cantidad: string; luz: Luz; estado: string };

// Datos sintéticos: ningún cliente, proveedor ni marca real. Las cantidades son las de una compra semanal creíble de cada rubro
// y, a costos corrientes, las tres líneas suman el total que dice la tarjeta. Solo se compra lo que está en riesgo o en rango:
// lo que sobra (ámbar en la app) no entra en un pedido, por eso aquí no hay filas ámbar.
// El espacio duro (\u00a0) mantiene cada medida junto a su número: «25 kg» no se parte entre dos líneas.
const EJEMPLOS: Record<RubroEjemplo, Fila[]> = {
  ferreteria: [
    { producto: "Cemento 25\u00a0kg", cantidad: "150\u00a0sacos", luz: "rojo", estado: "Se acaba en 4\u00a0días" },
    { producto: "Tornillo madera 8\u00a0×\u00a02″", cantidad: "30\u00a0cajas", luz: "rojo", estado: "Se acaba en 6\u00a0días" },
    { producto: "Disco de corte 4\u00a0½″", cantidad: "400\u00a0unidades", luz: "verde", estado: "Alcanza para 12\u00a0días" },
  ],
  repuestos: [
    { producto: "Filtro de aceite", cantidad: "100\u00a0unidades", luz: "rojo", estado: "Se acaba en 5\u00a0días" },
    { producto: "Pastillas de freno", cantidad: "25\u00a0juegos", luz: "rojo", estado: "Se acaba en 7\u00a0días" },
    { producto: "Batería 12\u00a0V", cantidad: "10\u00a0unidades", luz: "verde", estado: "Alcanza para 15\u00a0días" },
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
          <span className="tarjeta-ejemplo__rotulo">Esta semana compra</span> <strong className="tarjeta-ejemplo__cifra">$1.240.000</strong>{" "}
          <span className="tarjeta-ejemplo__rotulo">a 3 proveedores</span>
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
