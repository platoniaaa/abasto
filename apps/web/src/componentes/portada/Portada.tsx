import { Check, Cog, FileSpreadsheet, Hammer, type LucideIcon, Plus, Truck } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { GRATIS, partesPrecio, PLANES, type Precios, textoBotonAprobar } from "../../lib/planes";
import { PRODUCTOS_EJEMPLO, VentanaEjemplo } from "./VentanaEjemplo";

/** Íconos de la portada: solo `lucide-react`, trazo 1.75 y tamaño 20 o 24 (dirección del rediseño, §3). */
const ICONO = { strokeWidth: 1.75, "aria-hidden": true } as const;

/** La etiqueta de góndola. Local a la portada; cuando exista `componentes/Etiqueta` se usa esa y se retira esta. */
function Etiqueta({ children, grande = false }: { children: ReactNode; grande?: boolean }) {
  return <span className={grande ? "pt-etiqueta pt-etiqueta--grande" : "pt-etiqueta"}>{children}</span>;
}

/** Abastín en su círculo con lo que dice. Local a la portada; cuando exista `componentes/abastin/GloboAbastin` se usa ese. */
function GloboAbastin({ children, botones }: { children: ReactNode; botones?: ReactNode }) {
  return (
    <div className="pt-globo">
      <span className="pt-globo__abastin">
        {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
        <img src="/marca/abasto-logo-simbolo-transparente.png" alt="" width={512} height={512} />
      </span>
      <div className="pt-globo__burbuja">
        <p>
          <span className="oculto-visual">Abastín dice: </span>
          {children}
        </p>
        {botones}
      </div>
    </div>
  );
}

/** Un trozo de la app dentro de un paso: se lee como una sola imagen con su descripción y lleva la marca «Ejemplo». */
function Fragmento({ descripcion, children }: { descripcion: string; children: ReactNode }) {
  return (
    <div className="pt-frag">
      <div className="pt-frag__dibujo" role="img" aria-label={descripcion}>
        {children}
      </div>
      <p className="pt-frag__pie">Ejemplo</p>
    </div>
  );
}

const ARCHIVOS = [
  { nombre: "ventas.xlsx", dato: "12 meses de ventas" },
  { nombre: "stock.csv", dato: `${PRODUCTOS_EJEMPLO} productos` },
];

const CALCULO = { que: "Cemento 25 kg", cuanto: "40 sacos", cuando: "Hoy", porque: "Te quedan 8 días de stock y tu proveedor tarda 5 días hábiles en entregar." };

const PEDIDO = "Armé el pedido para tu proveedor de cemento: 3 productos por $486.000. ¿Me das el dale?";

const RUBROS: { nombre: string; frase: string; Icono: LucideIcon }[] = [
  {
    nombre: "Ferreterías",
    frase: "Del saco de cemento al tornillo suelto: Abasto revisa cada producto y te muestra cuál se acaba antes de que llegue el próximo pedido.",
    Icono: Hammer,
  },
  {
    nombre: "Repuestos automotrices",
    frase: "Muchos códigos que se venden de a poco: ves cuáles no pueden faltar y cuáles son plata parada en la repisa.",
    Icono: Cog,
  },
  {
    nombre: "Distribuidoras",
    frase: "Cada proveedor con su plazo, su mínimo de compra y sus cajas cerradas: el pedido sale armado con esas reglas.",
    Icono: Truck,
  },
];

const DOLORES = [
  {
    dolor: "Quedarte sin stock",
    salida: "El cliente pide y la repisa está vacía. Abasto sabe para cuántos días te alcanza cada producto y cuánto tarda tu proveedor, y te lo muestra antes de que se acabe.",
  },
  {
    dolor: "Plata parada en la bodega",
    salida: "Productos que casi no se mueven y que igual se siguen comprando. Ves cuánto te sobra de cada uno y dejas de pedir de más.",
  },
  {
    dolor: "Pedidos armados a mano",
    salida: "La planilla que entiende una sola persona, y cada pedido que parte de cero. Abastín deja listo el pedido de cada proveedor y tú solo lo revisas.",
  },
];

const PREGUNTAS: { pregunta: string; respuesta: ReactNode }[] = [
  {
    pregunta: "¿Qué datos necesito para empezar?",
    respuesta:
      "Tus ventas y tu stock actual, más la lista de tus productos y tus proveedores, en Excel o CSV. Si los sacas de tu sistema de ventas o de una planilla propia, sirven igual: Abasto te entrega las plantillas y Abastín te ayuda a completarlas.",
  },
  {
    pregunta: "¿Abasto compra por mí?",
    respuesta:
      "No. Abasto calcula y Abastín arma el pedido; tú lo revisas y lo apruebas. Con Premium, Abastín lo envía al proveedor cuando le das el «dale». Ninguna compra sale sin tu decisión.",
  },
  {
    pregunta: "¿Se conecta solo con mi sistema de ventas?",
    respuesta:
      "Hoy partes con planillas: subes tus ventas y tu stock en Excel o CSV, exportados de tu sistema o como ya los llevas. La conexión con tu sistema de ventas es parte de Premium y la coordinamos contigo en la puesta en marcha.",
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
    respuesta: (
      <>
        Solo las personas de tu empresa que tú invitas. El detalle está en la <Link href="/privacidad">política de privacidad</Link>.
      </>
    ),
  },
];

/** La portada pública: qué hace Abasto, cómo funciona, para quién es, los planes y el acceso. No lee la sesión. */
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
            <img src="/marca/abasto-logo-horizontal-crema.png" alt="" width={720} height={152} />
          </Link>
          <nav className="pt-nav" aria-label="Secciones">
            <a href="#como-funciona">Cómo funciona</a>
            <a href="#rubros">Para quién</a>
            <a href="#planes">Planes</a>
            <a href="#preguntas">Preguntas</a>
          </nav>
          <div className="pt-acceso">
            <Link href="/entrar" className="pt-btn pt-btn--fantasma-claro">
              Entrar
            </Link>
            <Link href="/registro" className="pt-btn pt-btn--claro">
              Crear cuenta
            </Link>
          </div>
        </div>
      </header>

      <main id="contenido" tabIndex={-1}>
        <section className="pt-heroe" aria-labelledby="pt-titulo">
          <div className="pt-ancho pt-heroe__grilla">
            <div className="pt-heroe__texto">
              <h1 id="pt-titulo">Abasto te dice qué comprar esta semana.</h1>
              <p className="pt-heroe__bajada">
                Tu comprador digital calcula con tus ventas y tu stock qué pedir, cuánto y cuándo, y te deja cada pedido armado. Tú das el «dale».
              </p>
              <div className="pt-acciones">
                <Link href={GRATIS.accion.href} className="pt-btn pt-btn--grande pt-btn--ambar">
                  {GRATIS.accion.texto}
                </Link>
                <a href="#como-funciona" className="pt-btn pt-btn--grande pt-btn--borde-claro">
                  Ver cómo funciona
                </a>
              </div>
              <p className="pt-heroe__nota">Gratis para siempre, sin tarjeta.</p>
            </div>
            <div className="pt-heroe__visual">
              <Etiqueta>Ejemplo</Etiqueta>
              <VentanaEjemplo />
              <GloboAbastin>Ya te armé los 3 pedidos de esta semana. ¿Los revisamos?</GloboAbastin>
            </div>
          </div>
        </section>

        <section className="pt-seccion pt-como" aria-labelledby="como-funciona">
          <div className="pt-ancho">
            <h2 id="como-funciona" className="pt-titulo">
              Cómo funciona
            </h2>
            <p className="pt-intro">De tu planilla al pedido listo, en tres pasos.</p>
            <ol className="pt-pasos">
              <li className="pt-paso">
                <span className="pt-paso__numero" aria-hidden="true">
                  1
                </span>
                <h3>Subes tus ventas y tu stock</h3>
                <p>En Excel o CSV, como los exportas de tu sistema o como ya los llevas. Abasto te avisa si falta algo.</p>
                <Fragmento descripcion={`Dos planillas ya leídas: ${ARCHIVOS.map((a) => `${a.nombre}, ${a.dato}`).join("; ")}.`}>
                  <div className="pt-frag__papel">
                    {ARCHIVOS.map((a) => (
                      <span key={a.nombre} className="pt-archivo">
                        <FileSpreadsheet size={24} {...ICONO} />
                        <span className="pt-archivo__nombre">
                          {a.nombre}
                          <small>{a.dato}</small>
                        </span>
                        <span className="pt-archivo__estado">
                          <Check size={20} {...ICONO} />
                          Leída
                        </span>
                      </span>
                    ))}
                  </div>
                </Fragmento>
              </li>
              <li className="pt-paso">
                <span className="pt-paso__numero" aria-hidden="true">
                  2
                </span>
                <h3>Abasto calcula qué, cuánto y cuándo</h3>
                <p>Con lo que vendes, lo que te queda y lo que tarda cada proveedor. Cada número viene con su porqué.</p>
                <Fragmento descripcion={`Una sugerencia de compra: ${CALCULO.que}, ${CALCULO.cuanto}, pedir ${CALCULO.cuando.toLowerCase()}. Por qué: ${CALCULO.porque}`}>
                  <div className="pt-frag__papel">
                    <span className="pt-calculo">
                      <span>
                        <small>Qué</small>
                        <b>{CALCULO.que}</b>
                      </span>
                      <span>
                        <small>Cuánto</small>
                        <b>{CALCULO.cuanto}</b>
                      </span>
                      <span>
                        <small>Cuándo</small>
                        <b>{CALCULO.cuando}</b>
                      </span>
                    </span>
                    <span className="pt-calculo__porque">
                      <b>Por qué.</b> {CALCULO.porque}
                    </span>
                  </div>
                </Fragmento>
              </li>
              <li className="pt-paso">
                <span className="pt-paso__numero" aria-hidden="true">
                  3
                </span>
                <h3>Abastín arma el pedido y tú lo apruebas</h3>
                <p>Un pedido por proveedor, con el porqué de cada número. Sin tu «dale» no sale nada; con Premium Abastín lo envía por ti.</p>
                <Fragmento descripcion={`Abastín dice: ${PEDIDO} Debajo, el botón «${textoBotonAprobar(false)}».`}>
                  <GloboAbastin
                    botones={
                      <span className="pt-globo__botones">
                        <span className="pt-boton-falso">{textoBotonAprobar(false)}</span>
                        <span className="pt-boton-falso pt-boton-falso--fantasma">Revisar</span>
                      </span>
                    }
                  >
                    {PEDIDO}
                  </GloboAbastin>
                </Fragmento>
              </li>
            </ol>
          </div>
        </section>

        <section className="pt-seccion pt-rubros" aria-labelledby="rubros">
          <div className="pt-ancho pt-rubros__grilla">
            <div>
              <h2 id="rubros" className="pt-titulo">
                Hecho para ferreterías y repuestos
              </h2>
              <p className="pt-intro">Para negocios con tantos productos que nadie alcanza a revisarlos uno por uno.</p>
              <p className="pt-origen">
                <strong>De dónde viene.</strong> Abasto lo creó alguien que trabajó en compras de una automotora. Por eso parte de lo que pasa en el mesón: el
                repuesto que falta cuando lo piden y el que lleva meses en la repisa.
              </p>
            </div>
            <ul className="pt-rubros__lista">
              {RUBROS.map(({ nombre, frase, Icono }) => (
                <li key={nombre} className="pt-rubro">
                  <span className="pt-rubro__icono">
                    <Icono size={24} {...ICONO} />
                  </span>
                  <div>
                    <h3>{nombre}</h3>
                    <p>{frase}</p>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="pt-seccion pt-resuelve" aria-labelledby="pt-resuelve">
          <div className="pt-ancho">
            <h2 id="pt-resuelve" className="pt-titulo">
              Lo que deja de pasarte
            </h2>
            <dl className="pt-dolores">
              {DOLORES.map((d) => (
                <div key={d.dolor} className="pt-dolor">
                  <dt>{d.dolor}</dt>
                  <dd>{d.salida}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section className="pt-seccion pt-precios" aria-labelledby="planes">
          <div className="pt-ancho">
            <h2 id="planes" className="pt-titulo">
              Planes
            </h2>
            <p className="pt-intro">
              Parte gratis y quédate el tiempo que quieras: no vence. Premium es el siguiente paso, cuando quieras que Abastín envíe los pedidos por ti.
            </p>
            <ul className="pt-planes">
              <li className="pt-plan pt-plan--gratis">
                <h3>
                  <Etiqueta grande>{GRATIS.titulo}</Etiqueta>
                </h3>
                <p className="pt-plan__resumen">{GRATIS.detalle}</p>
                <p className="pt-plan__precio">
                  <strong>$0</strong>
                  <span>al mes</span>
                </p>
                <ul className="pt-plan__incluye">
                  {GRATIS.incluye.map((item) => (
                    <li key={item}>
                      <Check size={20} {...ICONO} />
                      {item}
                    </li>
                  ))}
                </ul>
                <Link href={GRATIS.accion.href} className="pt-btn pt-btn--grande">
                  {GRATIS.accion.texto}
                </Link>
              </li>
              {PLANES.map((plan) => {
                const { precio, partes } = partesPrecio(precios, plan.codigo);
                return (
                  <li key={plan.codigo} className={`pt-plan pt-plan--${plan.codigo}`}>
                    <h3>{plan.nombre}</h3>
                    <p className="pt-plan__resumen">{plan.resumen}</p>
                    <p className="pt-plan__precio">
                      <strong>{precio}</strong>
                      {partes.map((parte) => (
                        <span key={parte}>{parte}</span>
                      ))}
                    </p>
                    <ul className="pt-plan__incluye">
                      {plan.incluye.map((item) => (
                        <li key={item}>
                          <Check size={20} {...ICONO} />
                          {item}
                        </li>
                      ))}
                    </ul>
                    <Link href={plan.accion.href} className="pt-btn pt-btn--grande pt-btn--borde">
                      {plan.accion.texto}
                    </Link>
                  </li>
                );
              })}
            </ul>
            <p className="pt-nota">Precios en UF más IVA, por mes. Puedes pagar mes a mes o con contrato anual.</p>
          </div>
        </section>

        <section className="pt-seccion pt-faq" aria-labelledby="preguntas">
          <div className="pt-ancho pt-faq__grilla">
            <h2 id="preguntas" className="pt-titulo">
              Preguntas frecuentes
            </h2>
            <div className="pt-faq__lista">
              {PREGUNTAS.map((p) => (
                <details key={p.pregunta}>
                  <summary>
                    {p.pregunta}
                    <Plus size={20} {...ICONO} />
                  </summary>
                  <p>{p.respuesta}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section className="pt-cierre" aria-labelledby="pt-cierre">
          <div className="pt-ancho pt-cierre__fila">
            <div>
              <h2 id="pt-cierre">Empieza gratis con tus propios datos.</h2>
              <p>Sin tarjeta y sin fecha de término.</p>
            </div>
            <div className="pt-acciones">
              <Link href={GRATIS.accion.href} className="pt-btn pt-btn--grande pt-btn--ambar">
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
