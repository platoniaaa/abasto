import Link from "next/link";
import type { ReactNode } from "react";

import type { Precios } from "../../lib/planes";
import { Barra } from "./Barra";
import { Charla } from "./Charla";
import { Demo } from "./Demo";
import { Modelo } from "./Modelo";
import { OrdenEjemplo } from "./OrdenEjemplo";
import { Planes } from "./Planes";
import { planesPortada } from "./planesPortada";

// La landing V5 (19-12-2026). Una idea: Abasto es el empleado digital de compras que escribe primero, con el trabajo hecho. Ninguna
// orden sale sin la aprobación de una persona, y en Premium y Corporativo nuestro equipo conecta el sistema del cliente.

const PASOS: { titulo: string; texto: string; trazo: string }[] = [
  {
    titulo: "Se anticipa a lo que falta",
    texto: "Revisa cuánto vendes, qué queda en bodega, qué viene en camino y cuánto tarda cada proveedor.",
    trazo: "M18 3H7a2 2 0 0 0-2 2v22a2 2 0 0 0 2 2h18a2 2 0 0 0 2-2V12zm0 0v9h9M10 17h12m-12 6h12m-7-6v6",
  },
  {
    titulo: "Te escribe primero",
    texto: "Calcula qué pedir, cuánto y cuándo. Arma una orden por proveedor y te avisa por chat para que la revises.",
    trazo: "M4 27h24M7 21v-6m9 6V5m9 16V10",
  },
  {
    titulo: "Espera tu aprobación",
    texto: "Tú puedes ajustar las cantidades. En Premium y Corporativo, Abasto envía la orden cuando la apruebas. En Gratis, la envías tú.",
    trazo: "M26.5 14A12 12 0 1 1 20 5M10 15l6 6L29 6",
  },
];

function Pregunta({ pregunta, children }: { pregunta: string; children: ReactNode }) {
  return (
    <details>
      <summary>
        {pregunta}
        <span className="pt-mas" aria-hidden="true" />
      </summary>
      {children}
    </details>
  );
}

/** La portada pública. No lee la sesión. `claseFuente` deja en `--tipo-portada` la letra de los títulos, que carga `page.tsx`. */
export function Portada({ precios = null, claseFuente = "" }: { precios?: Precios | null; claseFuente?: string } = {}) {
  return (
    <div className={`pt ${claseFuente}`.trim()}>
      <a className="pt-saltar" href="#contenido">
        Saltar al contenido
      </a>
      <Barra />

      <main id="contenido" tabIndex={-1}>
        <section className="pt-heroe" id="inicio" aria-labelledby="pt-titulo">
          <div className="pt-ancho pt-heroe__cuerpo">
            <div className="pt-intro">
              <h1 id="pt-titulo">
                Tu empleado digital
                <br /> de compras.
              </h1>
              <p className="pt-bajada">
                Abasto revisa tus ventas y tu stock. Cuando toca comprar, te escribe por chat con el pedido listo para que lo apruebes.
              </p>
              <a className="pt-primer-mensaje" href="#pedido">
                <span className="pt-avatar">
                  {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
                  <img src="/portada/simbolo.webp" alt="" width={128} height={128} />
                </span>
                <span className="pt-primer-mensaje__texto">
                  <span className="pt-firma">
                    <strong>Abasto</strong> <span>Ejemplo de chat</span>
                  </span>
                  <span>Buenos días. Quedan 8 galones de látex. Incluí 52 en el pedido de hoy. ¿Lo revisamos?</span>
                </span>
                <span className="pt-boton">Revisar pedido</span>
              </a>
            </div>
            <Demo />
          </div>
        </section>

        <section id="pedido" className="pt-pedido pt-bloque" aria-labelledby="pt-probar">
          <div className="pt-ancho pt-pedido__grilla">
            <div className="pt-charla">
              <h2 id="pt-probar">Tú das el «dale».</h2>
              <p className="pt-bajada">Abasto ya armó la orden de la ferretería. Antes de aprobarla, puedes preguntarle por cada cantidad.</p>
              <Charla />
              <a className="pt-enlace" href="#modelo">
                Cómo calcula Abasto cada cantidad
              </a>
            </div>
            <OrdenEjemplo />
          </div>
        </section>

        {/* Enlaces antiguos a «Para quién» (#rubros) siguen llegando a una parte de la página. */}
        <div id="rubros" />
        <section className="pt-ancho pt-proceso pt-bloque" id="como-funciona" aria-labelledby="pt-proceso">
          <h2 id="pt-proceso">Qué hace Abasto por ti.</h2>
          <p className="pt-bajada">En Premium y Corporativo, nuestro equipo conecta Abasto al sistema que ya usas para tus ventas y tu stock.</p>
          <ol className="pt-pasos">
            {PASOS.map((p) => (
              <li key={p.titulo}>
                <svg viewBox="0 0 32 32" aria-hidden="true">
                  <path d={p.trazo} />
                </svg>
                <div>
                  <h3>{p.titulo}</h3>
                  <p>{p.texto}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        <section id="planes" className="pt-planes pt-bloque" aria-labelledby="pt-planes">
          <div className="pt-ancho">
            <h2 id="pt-planes">Planes de Abasto.</h2>
            <p className="pt-bajada">Crea tu cuenta gratis. En Premium y Corporativo, coordinamos la contratación contigo.</p>
            <Planes planes={planesPortada(precios)} />
          </div>
        </section>

        <section className="pt-ancho pt-preguntas pt-bloque" id="preguntas" aria-labelledby="pt-preguntas">
          <h2 id="pt-preguntas">Preguntas frecuentes</h2>
          <div className="pt-preguntas__lista">
            <Pregunta pregunta="¿Tengo que pedirle que revise mi stock?">
              <p>
                No. Abasto toma la iniciativa. Con tus ventas y tu stock, identifica qué conviene reponer, prepara una propuesta por proveedor y te escribe por
                chat para que la revises.
              </p>
            </Pregunta>
            <Pregunta pregunta="¿Puede comprar sin mi aprobación?">
              <p>
                No. Siempre aprueba una persona. Puedes revisar la cuenta, cambiar la cantidad y anotar el motivo. En Gratis tú envías el pedido. En Premium y
                Corporativo, Abasto lo envía al proveedor después de tu aprobación.
              </p>
            </Pregunta>
            <Modelo pregunta="¿Cómo sabe cuánto comprar?">
              <p>
                Un modelo de reposición estima cuánto venderás hasta que llegue el siguiente pedido y suma un colchón para cuando vendas más de lo habitual. Así
                obtiene la cantidad que conviene tener.
              </p>
              <p>
                Luego considera lo que queda en bodega, lo que viene en camino y lo que ya comprometiste con clientes. También respeta los mínimos y el tamaño de
                las cajas del proveedor.
              </p>
              <p>La IA te explica la cuenta en el chat. Las cantidades las calcula el modelo de reposición y tú puedes ajustarlas.</p>
            </Modelo>
            <Pregunta pregunta="¿Tengo que cambiar mi sistema o subir planillas?">
              <p>
                En Premium y Corporativo, nuestro equipo revisa tu sistema y conecta tus ventas y tu stock durante la puesta en marcha. En Gratis puedes usar
                Excel o CSV.
              </p>
            </Pregunta>
            <Pregunta pregunta="¿Qué muestra el video?">
              <p id="pt-video-texto">
                En la demo de una ferretería, el equipo revisa qué productos se están agotando, comprueba por qué conviene pedir 52 galones de látex y aprueba la
                orden. La conexión con el sistema y el envío tras la aprobación corresponden a Premium y Corporativo.
              </p>
              <p>
                <a className="pt-enlace" href="#demo">
                  Ver la demo de 46 segundos
                </a>
              </p>
            </Pregunta>
          </div>
        </section>

        <section className="pt-cierre" aria-labelledby="pt-cierre">
          <h2 id="pt-cierre">
            Abasto arma el pedido.
            <br /> Tú das el «dale».
          </h2>
          <a className="pt-boton" href="#planes">
            Ver planes
          </a>
        </section>
      </main>

      {/* No es un <footer>: el de la página, con la versión, lo pone el marco de la web (`layout.tsx`). */}
      <div className="pt-pie pt-ancho">
        <a className="pt-marca" href="#inicio" aria-label="Abasto, volver arriba">
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img src="/marca/abasto-logo-horizontal-petroleo.png" alt="" width={720} height={152} loading="lazy" />
        </a>
        <nav aria-label="Información legal">
          <Link href="/terminos">Términos de servicio</Link>
          <Link href="/privacidad">Política de privacidad</Link>
          <Link href="/subencargados">Subencargados</Link>
        </nav>
      </div>
    </div>
  );
}
