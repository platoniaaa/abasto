import { Boxes, ClipboardList, House, ShoppingCart, Truck } from "lucide-react";

// La app de verdad en el héroe de la portada: una ventana de navegador dibujada con CSS (`portada.css`) con un Inicio de
// ejemplo. Todas las cifras son de ejemplo y sintéticas; la etiqueta «Ejemplo» la pone la portada sobre la ventana. Los
// nombres del menú y del semáforo son los de la app, para que lo que se ve aquí sea lo que se encuentra adentro. No lleva
// botones dibujados: en el teléfono, a tamaño casi real, parecerían de verdad.

type Color = "rojo" | "ambar" | "verde";

const MENU = [
  { texto: "Inicio", Icono: House, actual: true },
  { texto: "Sugerencias", Icono: ShoppingCart, actual: false },
  { texto: "Órdenes de compra", Icono: ClipboardList, actual: false },
  { texto: "Stock", Icono: Boxes, actual: false },
  { texto: "Proveedores", Icono: Truck, actual: false },
];

/** Lo que Abasto calculó para la semana del ejemplo. */
export const COMPRA_EJEMPLO = { monto: "$1.240.000", proveedores: 3 } as const;

/** El semáforo del ejemplo: 168 productos, los mismos que trae la planilla de stock del paso 1 de «Cómo funciona». */
export const SEMAFORO_EJEMPLO: readonly { color: Color; n: number; texto: string }[] = [
  { color: "rojo", n: 12, texto: "en riesgo de quiebre" },
  { color: "ambar", n: 9, texto: "con sobrestock" },
  { color: "verde", n: 147, texto: "en rango" },
];

export const PRODUCTOS_EJEMPLO = SEMAFORO_EJEMPLO.reduce((suma, s) => suma + s.n, 0);

/** Cada tramo de la barra del semáforo con el punto donde parte: la barra se dibuja como en la app, con un SVG a escala. */
const TRAMOS = SEMAFORO_EJEMPLO.map((s, i) => ({ ...s, desde: SEMAFORO_EJEMPLO.slice(0, i).reduce((suma, anterior) => suma + anterior.n, 0) }));

export const PEDIR = [
  { producto: "Cemento 25 kg", queda: "Te quedan 8 días", cantidad: 40, unidad: "sacos" },
  { producto: "Pintura látex 1 galón", queda: "Te quedan 5 días", cantidad: 24, unidad: "galones" },
  { producto: "Tornillo 6 mm", queda: "Te quedan 9 días", cantidad: 12, unidad: "cajas" },
  { producto: "Cable 2,5 mm", queda: "Te quedan 6 días", cantidad: 6, unidad: "rollos" },
];

/** Lo que dice la ventana, para quien no la ve: es una sola imagen con su descripción. */
const DESCRIPCION =
  `Ejemplo de la pantalla de inicio de Abasto. Esta semana compra ${COMPRA_EJEMPLO.monto} a ${COMPRA_EJEMPLO.proveedores} proveedores. ` +
  `Cómo está tu stock hoy: ${SEMAFORO_EJEMPLO.map((s) => `${s.n} productos ${s.texto}`).join(", ")}. ` +
  `Lo primero que pedir: ${PEDIR.map((p) => `${p.producto}, ${p.cantidad} ${p.unidad}`).join("; ")}.`;

/** El ícono del semáforo de stock de la app: cada color con su forma, para que el estado no dependa solo del color. */
function Luz({ color }: { color: Color }) {
  return (
    <svg className="pt-luz" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
      {color === "verde" && (
        <>
          <circle className="pt-luz__verde" cx="7" cy="7" r="6" />
          <path className="pt-luz__trazo" d="M4 7.2l2 2 4-4.2" />
        </>
      )}
      {color === "ambar" && (
        <>
          <path className="pt-luz__ambar pt-luz__ambar--borde" d="M7 1l6.2 11H.8z" />
          <rect className="pt-luz__oscuro" x="6.3" y="5" width="1.4" height="3.6" />
          <rect className="pt-luz__oscuro" x="6.3" y="9.5" width="1.4" height="1.4" />
        </>
      )}
      {color === "rojo" && (
        <>
          <rect className="pt-luz__rojo" x="1" y="1" width="12" height="12" rx="2" />
          <path className="pt-luz__trazo" d="M4.5 4.5l5 5M9.5 4.5l-5 5" />
        </>
      )}
    </svg>
  );
}

export function VentanaEjemplo() {
  return (
    <div className="pt-ventana" role="img" aria-label={DESCRIPCION}>
      <div className="pt-ventana__barra">
        <span className="pt-ventana__puntos">
          <span />
          <span />
          <span />
        </span>
        <span className="pt-ventana__direccion">abastoapp.cl/inicio</span>
      </div>
      <div className="pt-app">
        <div className="pt-app__menu">
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img className="pt-app__logo" src="/marca/abasto-logo-horizontal-crema.png" alt="" width={720} height={152} />
          {MENU.map(({ texto, Icono, actual }) => (
            <span key={texto} className={actual ? "pt-app__item pt-app__item--actual" : "pt-app__item"}>
              <Icono size={16} strokeWidth={1.75} aria-hidden="true" />
              {texto}
            </span>
          ))}
        </div>
        <div className="pt-app__cuerpo">
          <div className="pt-app__barra">
            <span className="pt-app__titulo">Inicio</span>
            <span className="pt-app__empresa">Tu ferretería</span>
          </div>

          <div className="pt-compra">
            <span className="pt-compra__rotulo">Esta semana compra</span>
            <span className="pt-compra__cifra">{COMPRA_EJEMPLO.monto}</span>
            <span>a {COMPRA_EJEMPLO.proveedores} proveedores</span>
          </div>

          <div className="pt-sem">
            <span className="pt-app__rotulo">Cómo está tu stock hoy</span>
            <span className="pt-sem__barra">
              <svg viewBox={`0 0 ${PRODUCTOS_EJEMPLO} 1`} preserveAspectRatio="none">
                {TRAMOS.map((t) => (
                  <rect key={t.color} className={`pt-luz__${t.color}`} x={t.desde} y={0} width={t.n} height={1} />
                ))}
              </svg>
            </span>
            <span className="pt-sem__luces">
              {SEMAFORO_EJEMPLO.map((s) => (
                <span key={s.color} className="pt-sem__luz">
                  <span className="pt-sem__n">
                    <Luz color={s.color} />
                    {s.n}
                  </span>
                  {s.texto.charAt(0).toUpperCase() + s.texto.slice(1)}
                </span>
              ))}
            </span>
          </div>

          <div className="pt-pedir">
            <span className="pt-app__rotulo">Lo primero que pedir</span>
            <span className="pt-pedir__filas">
              {PEDIR.map((p) => (
                <span key={p.producto} className="pt-pedir__fila">
                  <span className="pt-pedir__producto">
                    {p.producto}
                    <small>{p.queda}</small>
                  </span>
                  <span className="pt-pedir__cantidad">
                    <b>{p.cantidad}</b> {p.unidad}
                  </span>
                </span>
              ))}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
