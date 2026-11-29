// Solo ambiente local: la muestra de las piezas compartidas del rediseño, con sus variantes y estados, para mirarlas a 390 y a
// 1440 px antes de usarlas. Fuera de local es 404. `?vista=alta&paso=1|2|3` muestra el marco del alta a pantalla completa, como
// lo vería quien se registra (`&panel=no` lo deja sin panel).
import "./piezas.css";

import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import { Abastin } from "../../../componentes/abastin/Abastin";
import { CargandoAbastin } from "../../../componentes/abastin/CargandoAbastin";
import { GloboAbastin } from "../../../componentes/abastin/GloboAbastin";
import { MarcoAlta } from "../../../componentes/alta/MarcoAlta";
import { PanelBeneficios } from "../../../componentes/alta/PanelBeneficios";
import { type PasoAlta, PasosAlta } from "../../../componentes/alta/PasosAlta";
import { TarjetaEjemplo } from "../../../componentes/alta/TarjetaEjemplo";
import { AyudaWhatsApp } from "../../../componentes/AyudaWhatsApp";
import { Boton } from "../../../componentes/Boton";
import { Campo } from "../../../componentes/Campo";
import { EstadoVacio } from "../../../componentes/EstadoVacio";
import { Etiqueta } from "../../../componentes/Etiqueta";
import { ListaPasos, type PasoDeLista } from "../../../componentes/ListaPasos";
import { esAmbienteLocal } from "../../../lib/auth/buzon_local";
import { enlaceWhatsApp } from "../../../lib/ayuda";

export const dynamic = "force-dynamic";

const AQUI = "/dev/piezas";

const PASOS: PasoDeLista[] = [
  { titulo: "Crea tu empresa", hecho: false },
  { titulo: "Sube tus productos y proveedores", detalle: "Sirve la planilla que ya usas.", hecho: false, accion: { texto: "Subir mis productos", href: AQUI } },
  { titulo: "Sube tus ventas", detalle: "Abasto las usa para calcular qué comprar.", hecho: false, accion: { texto: "Subir mis ventas", href: AQUI } },
  { titulo: "Sube tu stock de hoy", hecho: false, accion: { texto: "Subir mi stock", href: AQUI } },
  { titulo: "Revisa los plazos de entrega de cada uno de tus proveedores, incluidos los que te despachan desde otra región", hecho: false },
];

const conHechos = (cuantos: number): PasoDeLista[] => PASOS.map((p, i) => ({ ...p, hecho: i < cuantos }));

const LUGARES = ["Casa matriz", "Sucursal Centro", "Sucursal Norte", "Sucursal Sur", "Bodega", "Sala de ventas", "Sucursal Oriente", "Sucursal Poniente", "Sucursal Costa"];

const MUCHOS: PasoDeLista[] = LUGARES.map((lugar, i) => ({
  titulo: `Sube el stock de ${lugar}`,
  hecho: i < 6,
  accion: i < 6 ? undefined : { texto: "Subir el stock", href: AQUI },
}));

const VISTAS: [string, string][] = [
  ["Paso 1: Cuenta", `${AQUI}?vista=alta&paso=1`],
  ["Paso 2: Tu negocio", `${AQUI}?vista=alta&paso=2`],
  ["Paso 3: Listo", `${AQUI}?vista=alta&paso=3`],
  ["Sin panel", `${AQUI}?vista=alta&paso=1&panel=no`],
];

function Seccion({ id, titulo, nota, children }: { id: string; titulo: string; nota?: string; children: ReactNode }) {
  return (
    <section className="muestra__seccion" aria-labelledby={id}>
      <h2 id={id}>{titulo}</h2>
      {nota ? <p className="muestra__nota">{nota}</p> : null}
      {children}
    </section>
  );
}

function Lienzo({ rotulo, tono = "crema", children }: { rotulo: string; tono?: "crema" | "blanco" | "noche"; children: ReactNode }) {
  return (
    <div className="muestra__caso">
      <p className="muestra__rotulo">{rotulo}</p>
      <div className={`muestra__lienzo muestra__lienzo--${tono}`}>{children}</div>
    </div>
  );
}

/** Un formulario de mentira para ver el marco con contenido real. No envía nada: no es un `<form>`. */
function ContenidoDelPaso({ paso }: { paso: PasoAlta }) {
  if (paso === 1) {
    return (
      <>
        <div>
          <h1 className="muestra-alta__titulo">Crea tu cuenta</h1>
          <p className="muestra-alta__bajada">Después registras tu empresa y Abastín te ayuda a dejarla lista.</p>
        </div>
        <div className="formulario" role="group" aria-label="Formulario de muestra">
          <Campo nombre="nombre" etiqueta="Tu nombre" autoComplete="off" />
          <Campo nombre="correo" etiqueta="Correo" tipo="email" autoComplete="off" />
          <Campo nombre="clave" etiqueta="Contraseña" tipo="password" autoComplete="off" ayuda="Mínimo 8 caracteres." />
          <Boton>Crear mi cuenta</Boton>
        </div>
        <AyudaWhatsApp />
      </>
    );
  }
  if (paso === 2) {
    return (
      <>
        <div>
          <h1 className="muestra-alta__titulo">Cuéntanos de tu negocio</h1>
          <p className="muestra-alta__bajada">Con esto Abastín te muestra un ejemplo de tu rubro.</p>
        </div>
        <div className="formulario" role="group" aria-label="Formulario de muestra">
          <Campo nombre="empresa" etiqueta="Nombre de tu empresa" autoComplete="off" />
          <Boton>Crear mi empresa</Boton>
        </div>
        <AyudaWhatsApp mensaje="Hola, estoy creando mi empresa en Abasto y necesito ayuda." />
      </>
    );
  }
  return (
    <>
      <div>
        <h1 className="muestra-alta__titulo">Tu empresa ya está en Abasto</h1>
        <p className="muestra-alta__bajada">Falta que Abasto conozca tus ventas y tu stock para decirte qué comprar.</p>
      </div>
      <ListaPasos pasos={conHechos(1)} />
    </>
  );
}

function panelDelPaso(paso: PasoAlta, sinPanel: boolean): ReactNode | undefined {
  if (sinPanel) return null;
  if (paso === 1) return undefined;
  if (paso === 2) return <PanelBeneficios rubro="repuestos" saludo="Dime a qué te dedicas y te muestro un ejemplo de tu rubro." />;
  return (
    <div className="muestra-alta__panel-propio">
      <GloboAbastin titulo="Ya casi">Sube tus ventas y te digo qué comprar esta semana.</GloboAbastin>
      <div className="marco-alta__extra">
        <TarjetaEjemplo />
      </div>
    </div>
  );
}

function VistaAlta({ paso, sinPanel }: { paso: PasoAlta; sinPanel: boolean }) {
  return (
    <main className="muestra-alta">
      {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
      <img className="muestra-alta__logo" src="/marca/abasto-logo-horizontal-petroleo.png" alt="abasto" width={720} height={152} />
      <MarcoAlta paso={paso} panel={panelDelPaso(paso, sinPanel)}>
        <ContenidoDelPaso paso={paso} />
      </MarcoAlta>
    </main>
  );
}

type Busqueda = { vista?: string; paso?: string; panel?: string };

export default async function MuestraDePiezas({ searchParams }: { searchParams: Promise<Busqueda> }) {
  if (!esAmbienteLocal()) notFound();
  const { vista, paso: pasoPedido, panel } = await searchParams;
  const paso: PasoAlta = pasoPedido === "2" ? 2 : pasoPedido === "3" ? 3 : 1;
  if (vista === "alta") return <VistaAlta paso={paso} sinPanel={panel === "no"} />;
  const conAyuda = enlaceWhatsApp() !== null;
  return (
    <main className="muestra">
      <header className="muestra__cabeza">
        <h1>Piezas del rediseño</h1>
        <p className="muestra__nota">
          <strong>Solo ambiente local.</strong> Cada pieza con sus variantes y estados. El marco del alta se ve a pantalla completa, como lo
          vería quien se registra:
        </p>
        <nav className="muestra__vistas" aria-label="El marco del alta a pantalla completa">
          {VISTAS.map(([texto, href]) => (
            <a key={href} className="boton boton--secundario" href={href}>
              {texto}
            </a>
          ))}
        </nav>
      </header>

      <Seccion id="m-etiqueta" titulo="Etiqueta" nota="La etiqueta de góndola. Máximo dos por pantalla.">
        <div className="muestra__grilla">
          <Lienzo rotulo="Ámbar, sobre crema">
            <div className="muestra__fila">
              <Etiqueta>Gratis para siempre</Etiqueta>
              <Etiqueta>Ejemplo</Etiqueta>
              <Etiqueta>3 por aprobar</Etiqueta>
            </div>
          </Lienzo>
          <Lienzo rotulo="Petróleo y neutra, sobre blanco" tono="blanco">
            <div className="muestra__fila">
              <Etiqueta tono="petroleo">Premium</Etiqueta>
              <Etiqueta tono="neutra">Borrador</Etiqueta>
              <Etiqueta tono="neutra">12</Etiqueta>
            </div>
          </Lienzo>
          <Lienzo rotulo="Sobre petróleo-noche" tono="noche">
            <div className="muestra__fila">
              <Etiqueta>Gratis para siempre</Etiqueta>
              <Etiqueta tono="neutra">Borrador</Etiqueta>
            </div>
          </Lienzo>
          <Lienzo rotulo="Texto largo en poco ancho" tono="blanco">
            <div className="muestra__angosto">
              <Etiqueta>Gratis para siempre, sin tarjeta y sin fecha de término</Etiqueta>
            </div>
          </Lienzo>
          <Lienzo rotulo="Grande, como título de lo destacado" tono="blanco">
            <div className="muestra__fila">
              <Etiqueta tamano="grande">Gratis para siempre</Etiqueta>
            </div>
          </Lienzo>
        </div>
      </Seccion>

      <Seccion id="m-abastin" titulo="Abastin" nota="El avatar en sus tres tamaños: 32, 48 y 72 px.">
        <div className="muestra__grilla">
          <Lienzo rotulo="Sobre crema">
            <div className="muestra__fila">
              <Abastin tamano="s" />
              <Abastin tamano="m" />
              <Abastin tamano="l" />
            </div>
          </Lienzo>
          <Lienzo rotulo="Sobre blanco" tono="blanco">
            <div className="muestra__fila">
              <Abastin tamano="s" />
              <Abastin tamano="m" />
              <Abastin tamano="l" />
            </div>
          </Lienzo>
          <Lienzo rotulo="Sobre petróleo-noche" tono="noche">
            <div className="muestra__fila">
              <Abastin tamano="s" />
              <Abastin tamano="m" />
              <Abastin tamano="l" />
            </div>
          </Lienzo>
        </div>
      </Seccion>

      <Seccion id="m-globo" titulo="GloboAbastin" nota="La voz de Abastín: guía, vacío y carga.">
        <div className="muestra__grilla">
          <Lienzo rotulo="Con título, sobre crema">
            <GloboAbastin titulo="Esta semana compra $1.240.000">Son 3 proveedores. Revisa el pedido y dime «dale».</GloboAbastin>
          </Lienzo>
          <Lienzo rotulo="Sin título, sobre blanco" tono="blanco">
            <GloboAbastin>Sube tus ventas y te muestro qué comprar esta semana.</GloboAbastin>
          </Lienzo>
          <Lienzo rotulo="Texto largo con dos párrafos" tono="blanco">
            <GloboAbastin titulo="Tu planilla de ventas trae 14 productos que no conozco">
              <p>Puede que tengan otro código en tu lista de productos. Revísalos y dime cuáles son los mismos: así no pierdes esas ventas en el cálculo.</p>
              <p>Si son productos nuevos, agrégalos y vuelve a subir la planilla.</p>
            </GloboAbastin>
          </Lienzo>
          <Lienzo rotulo="Sobre petróleo-noche" tono="noche">
            <GloboAbastin titulo="Hola, soy Abastín">Tu comprador digital: te digo qué comprar, cuánto y cuándo.</GloboAbastin>
          </Lienzo>
        </div>
      </Seccion>

      <Seccion id="m-cargando" titulo="CargandoAbastin" nota="Estado de carga. Con «reducir movimiento» los puntos quedan quietos.">
        <div className="muestra__grilla">
          <Lienzo rotulo="Sobre crema">
            <CargandoAbastin texto="Calculando tus compras" />
          </Lienzo>
          <Lienzo rotulo="Texto largo que ya trae puntos suspensivos, sobre blanco" tono="blanco">
            <CargandoAbastin texto={"Leyendo tu planilla de ventas de los últimos doce meses, fila por fila\u2026"} />
          </Lienzo>
          <Lienzo rotulo="Sobre petróleo-noche" tono="noche">
            <CargandoAbastin texto="Armando tu pedido" />
          </Lienzo>
        </div>
      </Seccion>

      <Seccion id="m-vacio" titulo="EstadoVacio" nota="Nunca «0», «—» ni una tabla vacía: Abastín dice qué falta y hay un solo botón.">
        <div className="muestra__grilla">
          <Lienzo rotulo="Con su siguiente paso, sobre crema">
            <EstadoVacio titulo="Todavía no subes tus ventas" mensaje="Con tus ventas Abasto calcula qué comprar, cuánto y cuándo." accion={{ texto: "Subir mis ventas", href: AQUI }} />
          </Lienzo>
          <Lienzo rotulo="Dentro de una tarjeta blanca" tono="blanco">
            <EstadoVacio titulo="No tienes órdenes por aprobar" mensaje="Cuando arme un pedido te lo traigo aquí para que le des el «dale»." accion={{ texto: "Ver sugerencias", href: AQUI }} />
          </Lienzo>
          <Lienzo rotulo="Sin acción: la persona no puede dar el paso" tono="blanco">
            <EstadoVacio titulo="Aún no hay proveedores" mensaje="Solo quien administra la empresa puede agregarlos. Pídele que los suba desde Datos." />
          </Lienzo>
          <Lienzo rotulo="Título, mensaje y botón largos">
            <EstadoVacio
              titulo="Todavía no hay sugerencias de compra para la sucursal de Avenida Circunvalación"
              mensaje="Sube las ventas y el stock de esa sucursal. Con eso Abasto calcula qué comprar, cuánto y cuándo, y yo te lo traigo aquí cada semana."
              accion={{ texto: "Subir las ventas y el stock de la sucursal", href: AQUI }}
            />
          </Lienzo>
        </div>
      </Seccion>

      <Seccion
        id="m-ayuda"
        titulo="AyudaWhatsApp"
        nota={
          conAyuda
            ? "ABASTO_WHATSAPP_AYUDA está definida: se ve el enlace."
            : "ABASTO_WHATSAPP_AYUDA no está definida: la pieza no pinta nada. Ese es su estado sin la variable; los recuadros quedan vacíos."
        }
      >
        <div className="muestra__grilla">
          <Lienzo rotulo="Por defecto, sobre crema">
            <AyudaWhatsApp />
          </Lienzo>
          <Lienzo rotulo="Con su propio texto, sobre blanco" tono="blanco">
            <AyudaWhatsApp texto="¿No te llega el correo? Escríbenos" mensaje="Hola, no me llega el correo para confirmar mi cuenta de Abasto." />
          </Lienzo>
          <Lienzo rotulo="Sobre petróleo-noche" tono="noche">
            <AyudaWhatsApp />
          </Lienzo>
        </div>
      </Seccion>

      <Seccion id="m-lista" titulo="ListaPasos" nota="El avance y el paso que sigue. Solo el paso siguiente lleva botón.">
        <div className="muestra__grilla muestra__grilla--ancha">
          <Lienzo rotulo="Recién partiendo: 0 de 5">
            <ListaPasos pasos={conHechos(0)} />
          </Lienzo>
          <Lienzo rotulo="A medio camino: 2 de 5">
            <ListaPasos pasos={conHechos(2)} />
          </Lienzo>
          <Lienzo rotulo="Falta el último, que no tiene acción: 4 de 5">
            <ListaPasos pasos={conHechos(4)} />
          </Lienzo>
          <Lienzo rotulo="Todo hecho y con otro nombre: 3 de 3">
            <ListaPasos titulo="Prepara tu primer pedido" pasos={conHechos(5).slice(0, 3)} />
          </Lienzo>
          <Lienzo rotulo="Un solo paso, sin detalle: 0 de 1">
            <ListaPasos titulo="Te falta un paso" pasos={[{ titulo: "Sube tu stock de hoy", hecho: false, accion: { texto: "Subir mi stock", href: AQUI } }]} />
          </Lienzo>
          <Lienzo rotulo="Muchos pasos: 6 de 9">
            <ListaPasos titulo="Deja lista cada sucursal" pasos={MUCHOS} />
          </Lienzo>
        </div>
      </Seccion>

      <Seccion id="m-pasos" titulo="PasosAlta" nota="Cuenta, Tu negocio, Listo. Cuando no caben los tres nombres, solo el paso actual muestra el suyo.">
        <div className="muestra__grilla muestra__grilla--ancha">
          <Lienzo rotulo="Paso 1">
            <PasosAlta actual={1} />
          </Lienzo>
          <Lienzo rotulo="Paso 2">
            <PasosAlta actual={2} />
          </Lienzo>
          <Lienzo rotulo="Paso 3" tono="blanco">
            <PasosAlta actual={3} />
          </Lienzo>
          <Lienzo rotulo="En poco ancho solo el paso actual muestra su nombre" tono="blanco">
            <div className="muestra__angosto muestra__angosto--pasos">
              <PasosAlta actual={2} />
            </div>
          </Lienzo>
        </div>
      </Seccion>

      <Seccion id="m-tarjeta" titulo="TarjetaEjemplo" nota="La sugerencia de compra de ejemplo. Las filas llegan una a una; con «reducir movimiento», quietas.">
        <div className="muestra__grilla">
          <Lienzo rotulo="Ferretería, sobre petróleo-noche" tono="noche">
            <TarjetaEjemplo />
          </Lienzo>
          <Lienzo rotulo="Repuestos, sobre petróleo-noche" tono="noche">
            <TarjetaEjemplo rubro="repuestos" />
          </Lienzo>
          <Lienzo rotulo="Ferretería, sobre crema">
            <TarjetaEjemplo rubro="ferreteria" />
          </Lienzo>
          <Lienzo rotulo="En poco ancho">
            <div className="muestra__angosto muestra__angosto--tarjeta">
              <TarjetaEjemplo rubro="repuestos" />
            </div>
          </Lienzo>
        </div>
      </Seccion>

      <Seccion id="m-panel" titulo="PanelBeneficios" nota="El contenido por defecto del panel del alta. Dentro del marco, en 860 px o menos quedan solo Abastín y su frase.">
        <div className="muestra__grilla">
          <Lienzo rotulo="Por defecto" tono="noche">
            <PanelBeneficios />
          </Lienzo>
          <Lienzo rotulo="Repuestos, con otra frase" tono="noche">
            <PanelBeneficios rubro="repuestos" saludo="Dime a qué te dedicas y te muestro un ejemplo de tu rubro." />
          </Lienzo>
        </div>
      </Seccion>

      <Seccion id="m-marco" titulo="MarcoAlta" nota="Las dos mitades del alta, con un formulario de muestra que no envía nada.">
        <div className="muestra__marco">
          <MarcoAlta paso={paso}>
            <ContenidoDelPaso paso={paso} />
          </MarcoAlta>
        </div>
      </Seccion>
    </main>
  );
}
