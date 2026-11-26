import Link from "next/link";

import { GRATIS, PLANES, type Precios, textoPrecio } from "../../lib/planes";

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
    titulo: "Abasto calcula",
    texto: "Con tu historia de ventas, el plazo de cada proveedor y sus mínimos de compra, Abasto calcula qué, cuánto y cuándo comprar.",
  },
  {
    titulo: "Abastín arma el pedido",
    texto: "Tu comprador digital junta lo calculado en una orden por proveedor y te la trae con el porqué de cada número.",
  },
  {
    titulo: "Dices «dale» y se envía",
    texto: "Si te parece bien, apruebas con un «dale» y Abastín la envía al proveedor. Sin tu aprobación no sale nada.",
  },
];

const PREGUNTAS = [
  {
    pregunta: "¿Qué datos necesito para empezar?",
    respuesta:
      "Tus proveedores, tus productos, las ventas y el stock actual, en Excel. Si los sacas de tu sistema de ventas o de una planilla propia, sirven igual: Abasto te entrega las plantillas y Abastín te ayuda a completarlas.",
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
    pregunta: "¿Es gratis de verdad?",
    respuesta: "Sí. El plan Gratis no vence. Pagas solo si quieres que Abastín envíe tus pedidos, use WhatsApp o se conecte con tu sistema.",
  },
  {
    pregunta: "¿Qué pasa si llego a un límite?",
    respuesta: "No se borra nada y lo esencial sigue funcionando: tus sugerencias, órdenes y stock. Abastín te avisa qué queda en pausa hasta el mes siguiente.",
  },
  {
    pregunta: "¿Quién ve mis datos?",
    respuesta: "Solo las personas de tu empresa que tú invitas. El detalle está en la política de privacidad.",
  },
];

/** La portada pública: qué es Abasto, cómo funciona, Abastín, los planes y el acceso. No lee la sesión. */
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
            <a href="#abastin">Abastín</a>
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
              <h1 id="pt-titulo">Abasto, tu comprador digital.</h1>
              <p className="pt-heroe__subtitulo">Qué comprar, cuánto y cuándo.</p>
              <p className="pt-heroe__bajada">
                Abastín es como un empleado más que compra por ti: Abasto calcula qué, cuánto y cuándo con tus ventas, tu stock y tus proveedores; Abastín
                arma el pedido y te pide aprobación; con Premium, cuando dices «dale», lo envía al proveedor. La decisión sigue siendo tuya.
              </p>
              <div className="pt-heroe__acciones">
                <Link href={GRATIS.accion.href} className="pt-btn pt-btn--grande">
                  {GRATIS.accion.texto}
                </Link>
                <a href="#como-funciona" className="pt-btn pt-btn--borde pt-btn--grande">
                  Ver cómo funciona
                </a>
              </div>
              <p className="pt-nota">Hecho para pymes chilenas. Gratis para siempre, sin medio de pago.</p>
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
                <span className="pt-sugerencia__etiqueta">Abastín te pide aprobación</span>
                <span className="pt-sugerencia__producto">Cemento 25 kg</span>
                <span className="pt-sugerencia__cifra">Abasto calculó 40 sacos antes del jueves. ¿Le doy «dale»?</span>
                <span className="pt-sugerencia__porque">
                  Tu stock alcanza para 6 días y el proveedor tarda 5 días hábiles en entregar. Sin tu «dale» no se envía.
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
              <p className="pt-intro">De la planilla al pedido enviado en cuatro pasos. Abasto calcula, Abastín compra y tú apruebas.</p>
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
                Abastín compra por ti. Tú decides.
              </h2>
              <p className="pt-intro">
                Abastín es tu comprador digital: un empleado más que te ayuda a dejar listos tus datos el primer día y, después, arma cada pedido con lo que
                Abasto calculó, te lo explica en palabras simples y te pide aprobación antes de enviarlo.
              </p>
              <ul className="pt-abastin__lista">
                <li>Explica cada sugerencia y te enseña lo que hay detrás: plazo, stock de seguridad, punto de pedido.</li>
                <li>Arma el pedido y te pide «dale». En Gratis tú lo envías desde la orden; con Premium Abastín lo envía por ti. Sin tu aprobación no sale nada.</li>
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
              <strong>{GRATIS.titulo}.</strong> {GRATIS.detalle} Cuando quieras que Abastín envíe tus pedidos, pasas a Premium.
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
            <h2 id="pt-cierre">Empieza gratis con tus propios datos.</h2>
            <div className="pt-heroe__acciones">
              <Link href={GRATIS.accion.href} className="pt-btn pt-btn--grande pt-btn--crema">
                {GRATIS.accion.texto}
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
