// /inicio el primer día: en vez de ceros y guiones, lo que falta para ver qué comprar. Abastín saluda y dice cuántos pasos
// faltan; la lista «Deja lista tu empresa» lleva el avance. Solo usa lo que el tablero ya trae (cuántas filas hay de cada
// planilla y si ya hay cálculo): no inventa datos.
import "./inicio.css";

import { GloboAbastin } from "../../../componentes/abastin/GloboAbastin";
import { AyudaWhatsApp } from "../../../componentes/AyudaWhatsApp";
import { ListaPasos, type PasoDeLista } from "../../../componentes/ListaPasos";
import { DETALLE_PILOTO_PLANILLAS } from "../../../lib/piloto";
import { calcular } from "../acciones";
import type { Tablero } from "../tablero";

/** Las cuatro planillas, en el orden en que se suben y con el nombre que la persona conoce. */
const PLANILLAS = [
  ["proveedores", "proveedores"],
  ["productos", "productos"],
  ["ventas", "ventas"],
  ["stock", "stock"],
] as const satisfies readonly (readonly [keyof Tablero["datos"], string])[];

export const TEXTO_AYUDA_PLANILLAS = "¿Te ayudo a sacar tus planillas?";
export const MENSAJE_AYUDA_PLANILLAS = "Hola, necesito ayuda para sacar mis planillas para Abasto.";
export const BOTON_CALCULAR_INICIO = "Calcular mis compras";
export const TEXTO_VER_EJEMPLO = "Mira un ejemplo";
export const RUTA_EJEMPLO = "/datos#t-ejemplo";

/** Une «ventas y stock», «productos, ventas y stock». */
function enLista(partes: string[]): string {
  return partes.length <= 1 ? (partes[0] ?? "") : `${partes.slice(0, -1).join(", ")} y ${partes[partes.length - 1]}`;
}

/** Cuántas de las cuatro planillas ya tienen filas y cuáles faltan. */
export function planillas(datos: Tablero["datos"]): { subidas: number; faltan: string[] } {
  const faltan = PLANILLAS.filter(([clave]) => !(Number(datos[clave]) > 0)).map(([, nombre]) => nombre);
  return { subidas: PLANILLAS.length - faltan.length, faltan };
}

/**
 * Los pasos de «Deja lista tu empresa»: siempre cuatro, así el avance no salta. El ejemplo del rubro no es un paso (no cuenta
 * en el avance): va aparte, como enlace a Cargas, donde está el botón que lo carga.
 */
export function pasosDeInicio(t: Pick<Tablero, "datos" | "corrida">): PasoDeLista[] {
  const { subidas, faltan } = planillas(t.datos);
  const listas = faltan.length === 0;
  const pasos: PasoDeLista[] = [
    { titulo: "Crea tu cuenta", hecho: true },
    { titulo: "Registra tu empresa", hecho: true },
  ];
  pasos.push({
    titulo: "Sube tus planillas",
    detalle: listas
      ? "Proveedores, productos, ventas y stock: están todas."
      : subidas === 0
        ? (DETALLE_PILOTO_PLANILLAS ?? "Proveedores, productos, ventas y stock. Sirve el Excel que ya usas.")
        : `Llevas ${subidas} de 4. Te ${faltan.length === 1 ? "falta" : "faltan"} ${enLista(faltan)}.`,
    hecho: listas,
    accion: { texto: listas ? "Ver mis planillas" : "Subir mis planillas", href: "/datos" },
  });
  pasos.push({
    titulo: "Revisa tu primera sugerencia de compra",
    detalle: "Qué comprar, cuánto y a qué proveedor, con tus ventas y tu stock.",
    hecho: t.corrida !== null,
  });
  return pasos;
}

/** El saludo de Abastín: cuántos pasos faltan, o, con las planillas listas, que solo queda calcular. */
export function saludo(nombre: string, pasos: PasoDeLista[], listas: boolean): { titulo: string; texto: string } {
  const hola = nombre ? `Hola, ${nombre}.` : "Hola.";
  if (listas) return { titulo: `${hola} Tus planillas están listas.`, texto: "Calcula y te muestro qué comprar esta semana." };
  const faltan = pasos.filter((p) => !p.hecho).length;
  return {
    titulo: `${hola} Te ${faltan === 1 ? "falta 1 paso" : `faltan ${faltan} pasos`} para ver qué comprar esta semana.`,
    texto: "Sube tus planillas y calculo tus compras.",
  };
}

export function PrimerosPasos({
  t,
  nombre,
  puedeCalcular,
  puedeEjemplo = false,
}: {
  t: Tablero;
  nombre: string;
  puedeCalcular: boolean;
  /** Puede cargar el ejemplo (cambia proveedores: el Administrador); el bloque de Cargas solo se muestra a quien puede. */
  puedeEjemplo?: boolean;
}) {
  const pasos = pasosDeInicio(t);
  const listas = planillas(t.datos).faltan.length === 0;
  const { titulo, texto } = saludo(nombre, pasos, listas);
  return (
    <div className="inicio-vacio">
      <div className="inicio-vacio__saludo">
        <GloboAbastin titulo={titulo}>
          <p>{listas && !puedeCalcular ? "Pídele a un Administrador que calcule tus compras." : texto}</p>
        </GloboAbastin>
        {listas && puedeCalcular && (
          <form className="inicio-vacio__calcular" action={calcular.bind(null, "/inicio")}>
            <button className="btn" type="submit">
              {BOTON_CALCULAR_INICIO}
            </button>
          </form>
        )}
      </div>
      <ListaPasos pasos={pasos} />
      {puedeEjemplo && planillas(t.datos).subidas === 0 && (
        <p className="inicio-vacio__ejemplo sec">
          ¿No tienes tus planillas a mano? <a href={RUTA_EJEMPLO}>{TEXTO_VER_EJEMPLO}</a>: en un minuto ves qué comprar con datos inventados.
        </p>
      )}
      {!listas && (
        <div className="inicio-vacio__ayuda">
          <AyudaWhatsApp texto={TEXTO_AYUDA_PLANILLAS} mensaje={MENSAJE_AYUDA_PLANILLAS} />
        </div>
      )}
    </div>
  );
}
