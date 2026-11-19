import Link from "next/link";

import { PLANES, type Precios, PRUEBA, textoPrecio } from "../../lib/planes";

const PROBLEMAS = [
  {
    titulo: "Quiebres de stock",
    texto: "El cliente pide, la repisa está vacía y la venta se va al local de al lado.",
  },
  {
    titulo: "Sobrestock",
    texto: "Plata parada en la bodega, en productos que rotan lento o que ya casi nadie pide.",
  },
  {
    titulo: "Compras por intuición o en Excel",
    texto: "La planilla la entiende una sola persona y cada pedido vuelve a partir de cero.",
  },
];

const PASOS = [
  {
    titulo: "Subes tus datos",
    texto: "Proveedores, productos, ventas y stock, en planillas Excel. Abasto te da las plantillas y te avisa qué falta.",
  },
  {
    titulo: "El motor calcula",
    texto: "Con tu historia de ventas, el plazo de cada proveedor y sus mínimos de compra, calcula cuánto necesitas y para cuándo.",
  },
  {
    titulo: "Ves qué comprar y por qué",
    texto: "Cada sugerencia trae la cantidad y la razón detrás. Revisas una por una y decides.",
  },
  {
    titulo: "Armas la orden por proveedor",
    texto: "Lo que apruebas queda agrupado en una orden de compra por proveedor, lista para enviar.",
  },
];

const PREGUNTAS = [
  {
    pregunta: "¿Qué datos necesito para empezar?",
    respuesta:
      "Tus proveedores, tus productos, las ventas y el stock actual, en Excel. Si los sacas de tu sistema de ventas o de una planilla propia, sirven igual: Abasto te entrega las plantillas y Abastin te ayuda a completarlas.",
  },
  {
    pregunta: "¿Abasto compra por mí?",
    respuesta:
      "No. Abasto calcula y te muestra qué comprar; tú revisas, apruebas y envías la orden. Ninguna compra sale sin tu decisión.",
  },
  {
    pregunta: "¿Se conecta solo con mi sistema de ventas?",
    respuesta: "Por ahora no. Trabajas con planillas que exportas de tu sistema o que ya llevas a mano.",
  },
  {
    pregunta: "¿Necesito tarjeta para la prueba?",
    respuesta: "No. La prueba de 30 días no pide medio de pago y trae todo. Creas tu cuenta, registras tu empresa y partes.",
  },
  {
    pregunta: "¿Qué pasa cuando termina la prueba?",
    respuesta: "Eliges Premium o Corporativo y lo contratas desde tu cuenta. No pierdes nada: hasta que elijas, puedes ver todo lo que cargaste.",
  },
  {
    pregunta: "¿Quién ve mis datos?",
    respuesta: "Solo las personas de tu empresa que tú invitas. El detalle está en la política de privacidad.",
  },
];

/** La portada pública: qué es Abasto, cómo funciona, Abastin, los planes y el acceso. No lee la sesión. */
export function Portada({ precios = null }: { precios?: Precios | null } = {}) {
  return (
    <div className="pt">
      <a className="saltar" href="#contenido">
        Saltar al contenido
      </a>
      <header className="pt-cabecera">
        <div className="pt-ancho pt-cabecera__fila">
          <Link href="/" className="pt-logo" aria-label="abasto, inicio">
            {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
            <img src="/marca/abasto-logo-horizontal-petroleo.png" alt="" width={720} height={152} />
          </Link>
          <nav className="pt-nav" aria-label="Secciones">
            <a href="#como-funciona">Cómo funciona</a>
            <a href="#abastin">Abastin</a>
            <a href="#planes">Planes</a>
            <a href="#preguntas">Preguntas</a>
          </nav>
          <div className="pt-acceso">
            <Link href="/entrar" className="pt-btn pt-btn--fantasma">
              Entrar
            </Link>
            <Link href="/registro" className="pt-btn">
              Crear cuenta
            </Link>
          </div>
        </div>
      </header>

      <main id="contenido" tabIndex={-1}>
        <section className="pt-heroe" aria-labelledby="pt-titulo">
          <div className="pt-ancho pt-heroe__grilla">
            <div className="pt-heroe__texto">
              <h1 id="pt-titulo">Qué comprar, cuánto y cuándo.</h1>
              <p className="pt-heroe__bajada">
                Abasto revisa tus ventas, tu stock y las condiciones de tus proveedores, y te dice qué pedir en cada compra. Con el porqué de cada número, para
                que la decisión siga siendo tuya.
              </p>
              <div className="pt-heroe__acciones">
                <Link href={PRUEBA.accion.href} className="pt-btn pt-btn--grande">
                  {PRUEBA.accion.texto}
                </Link>
                <a href="#como-funciona" className="pt-btn pt-btn--borde pt-btn--grande">
                  Ver cómo funciona
                </a>
              </div>
              <p className="pt-nota">Hecho para pymes chilenas. La prueba trae todo y no pide medio de pago.</p>
            </div>
            <figure className="pt-heroe__visual">
              {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
              <img
                className="pt-heroe__img"
                src="/landing/heroe.webp"
                width={1100}
                height={829}
                alt="Ilustración de un almacenero en su bodega, revisando una lista entre estantes con cajas, sacos y tarros."
                fetchPriority="high"
              />
              <figcaption className="pt-sugerencia">
                <span className="pt-sugerencia__etiqueta">Ejemplo de sugerencia</span>
                <span className="pt-sugerencia__producto">Cemento 25 kg</span>
                <span className="pt-sugerencia__cifra">Pide 40 sacos antes del jueves</span>
                <span className="pt-sugerencia__porque">
                  Tu stock alcanza para 6 días y el proveedor tarda 5 días hábiles en entregar.
                </span>
              </figcaption>
            </figure>
          </div>
        </section>

        <section className="pt-seccion" aria-labelledby="pt-problema">
          <div className="pt-ancho pt-problema">
            <h2 id="pt-problema" className="pt-titulo">
              Comprar bien no debería depender de la memoria de una persona
            </h2>
            <ul className="pt-problema__lista">
              {PROBLEMAS.map((p) => (
                <li key={p.titulo}>
                  <h3>{p.titulo}</h3>
                  <p>{p.texto}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="como-funciona" className="pt-seccion pt-seccion--suave" aria-labelledby="pt-pasos">
          <div className="pt-ancho">
            <div className="pt-pasos__cabeza">
              <h2 id="pt-pasos" className="pt-titulo">
                Cómo funciona
              </h2>
              <p className="pt-intro">De la planilla a la orden de compra en cuatro pasos. Tú apruebas cada uno.</p>
            </div>
            <ol className="pt-pasos">
              {PASOS.map((p, i) => (
                <li key={p.titulo} className="pt-paso">
                  <span className="pt-paso__numero" aria-hidden="true">
                    {i + 1}
                  </span>
                  <h3>{p.titulo}</h3>
                  <p>{p.texto}</p>
                </li>
              ))}
            </ol>
            <div className="pt-pasos__cierre">
              {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
              <img
                src="/landing/orden.webp"
                width={960}
                height={645}
                loading="lazy"
                alt="Ilustración de una compradora que revisa la orden en una tableta mientras cargan cajas en una camioneta frente a un almacén."
              />
              <p>
                Cada número trae su explicación, que puedes revisar y mostrarle a tu equipo. La próxima compra parte de tus datos, no de lo que alguien
                recordaba.
              </p>
            </div>
          </div>
        </section>

        <section id="abastin" className="pt-seccion pt-abastin" aria-labelledby="pt-abastin">
          <div className="pt-ancho pt-abastin__grilla">
            <div>
              <h2 id="pt-abastin" className="pt-titulo">
                Abastin te explica. Tú decides.
              </h2>
              <p className="pt-intro">
                Abastin es el asesor que viene con Abasto. Te ayuda a dejar listos tus datos el primer día y, después, te explica en palabras simples por qué el
                motor sugiere cada compra.
              </p>
              <ul className="pt-abastin__lista">
                <li>Explica cada sugerencia y te enseña lo que hay detrás: plazo, stock de seguridad, punto de pedido.</li>
                <li>No decide por ti. Propone, y tú eliges.</li>
                <li>No inventa números. Las cantidades salen del motor de cálculo, no de la conversación.</li>
                <li>Nada se guarda hasta que aprietas «Confirmar».</li>
              </ul>
            </div>
            <figure className="pt-chat">
              <p className="pt-chat__yo">¿Por qué me sugiere 40 sacos de cemento?</p>
              <p className="pt-chat__abastin">
                Porque con lo que vendes, tu stock alcanza para 6 días y tu proveedor tarda 5 días hábiles. Con 40 sacos llegas a la próxima compra sin quedarte
                corto.
              </p>
              <div className="pt-chat__propuesta">
                <p>Me contaste que tu proveedor de cemento entrega en una semana. ¿Lo dejo anotado así?</p>
                <p className="pt-chat__cambio">Plazo de entrega del proveedor: 5 días hábiles</p>
                <div className="pt-chat__botones" aria-hidden="true">
                  <span className="pt-chat__confirmar">Confirmar</span>
                  <span className="pt-chat__ahora-no">Saltar</span>
                </div>
              </div>
              <figcaption className="pt-chat__pie">Ejemplo. El dato solo se guarda si lo confirmas.</figcaption>
            </figure>
          </div>
        </section>

        <section id="planes" className="pt-seccion" aria-labelledby="pt-planes">
          <div className="pt-ancho">
            <h2 id="pt-planes" className="pt-titulo">
              Planes
            </h2>
            <p className="pt-intro">
              <strong>{PRUEBA.titulo}.</strong> {PRUEBA.detalle} Al terminar, eliges el plan que te acomoda.
            </p>
            <ul className="pt-planes">
              {PLANES.map((plan) => (
                <li key={plan.codigo} className={plan.codigo === "pago" ? "pt-plan pt-plan--pago" : "pt-plan"}>
                  <h3>{plan.nombre}</h3>
                  <p className="pt-plan__resumen">{plan.resumen}</p>
                  <p className="pt-plan__precio">
                    <strong>{textoPrecio(precios, plan.codigo).precio}</strong> <span>{textoPrecio(precios, plan.codigo).detalle}</span>
                  </p>
                  <ul className="pt-plan__incluye">
                    {plan.incluye.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                  <Link href={plan.accion.href} className={plan.codigo === "pago" ? "pt-btn pt-btn--grande pt-btn--crema" : "pt-btn pt-btn--grande"}>
                    {plan.accion.texto}
                  </Link>
                </li>
              ))}
            </ul>
            <p className="pt-nota">Precios en UF más IVA, por mes. Puedes pagar mes a mes o con contrato anual.</p>
          </div>
        </section>

        <section id="preguntas" className="pt-seccion pt-seccion--suave" aria-labelledby="pt-preguntas">
          <div className="pt-ancho pt-preguntas">
            <h2 id="pt-preguntas" className="pt-titulo">
              Preguntas frecuentes
            </h2>
            <div className="pt-preguntas__lista">
              {PREGUNTAS.map((p) => (
                <details key={p.pregunta}>
                  <summary>{p.pregunta}</summary>
                  <p>{p.respuesta}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section className="pt-cierre" aria-labelledby="pt-cierre">
          <div className="pt-ancho pt-cierre__fila">
            <h2 id="pt-cierre">Prueba con tus propios datos.</h2>
            <div className="pt-heroe__acciones">
              <Link href={PRUEBA.accion.href} className="pt-btn pt-btn--grande pt-btn--crema">
                {PRUEBA.accion.texto}
              </Link>
              <Link href="/entrar" className="pt-btn pt-btn--grande pt-btn--borde-claro">
                Ya tengo cuenta
              </Link>
            </div>
          </div>
        </section>
      </main>

      <div className="pt-pie">
        <div className="pt-ancho pt-pie__fila">
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img src="/marca/abasto-logo-horizontal-petroleo.png" alt="abasto" width={720} height={152} className="pt-pie__logo" />
          <nav aria-label="Legal">
            <Link href="/terminos">Términos de servicio</Link>
            <Link href="/privacidad">Política de privacidad</Link>
            <Link href="/subencargados">Subencargados</Link>
          </nav>
        </div>
      </div>
    </div>
  );
}
