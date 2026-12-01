import { Check, Cog, FileSpreadsheet, Hammer, type LucideIcon, Plus, Truck } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { GRATIS, partesPrecio, PLANES, type Precios, textoBotonAprobar } from "../../lib/planes";
import { GloboAbastin } from "../abastin/GloboAbastin";
import { Etiqueta } from "../Etiqueta";
import { PRODUCTOS_EJEMPLO, VentanaEjemplo } from "./VentanaEjemplo";

/** Íconos de la portada: solo `lucide-react`, trazo 1.75 y tamaño 20 o 24 (dirección del rediseño, §3). */
const ICONO = { strokeWidth: 1.75, "aria-hidden": true } as const;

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

/** Lo que el plan pagado suma a un paso. Solo funciones que los planes ofrecen de verdad (`lib/planes`). */
type Suma = { plan: "Premium" | "Corporativo"; texto: string };

function Sumas({ items }: { items: Suma[] }) {
  return (
    <ul className="pt-paso__suma" aria-label="Con un plan pagado">
      {items.map((s) => (
        <li key={s.texto}>
          <span className={`pt-sello pt-sello--${s.plan === "Premium" ? "premium" : "corporativo"}`}>{s.plan}</span>
          {s.texto}
        </li>
      ))}
    </ul>
  );
}

const SUMA_SUBIR: Suma[] = [{ plan: "Premium", texto: "Abasto se conecta con tu sistema de ventas y stock; la conexión la coordinamos contigo en la puesta en marcha." }];

const SUMA_CALCULAR: Suma[] = [
  { plan: "Premium", texto: "Calcula para todas tus sucursales, con bodega central y traslados entre ellas." },
  { plan: "Premium", texto: "Te manda cada mañana un resumen con lo urgente, por el canal que elijas: correo, WhatsApp o Teams." },
];

const SUMA_PEDIR: Suma[] = [
  { plan: "Premium", texto: "Abasto envía la orden al proveedor cuando das el «dale», también desde WhatsApp o Teams." },
  { plan: "Corporativo", texto: "Para proveedores con portal B2B, te deja el archivo listo y te avisa que lo cargues." },
];

/** El proceso de compra completo, de punta a punta. Solo el envío depende del plan; ninguna orden sale sin tu «dale». */
const FLUJO: { etapa: string; detalle: string; plan?: "Premium" }[] = [
  { etapa: "Datos", detalle: "Lee tus ventas y tu stock." },
  { etapa: "Cálculo", detalle: "Calcula cuánto reponer de cada producto." },
  { etapa: "Orden de compra lista", detalle: "Una por proveedor. Tú la revisas y das el «dale»." },
  { etapa: "Envío", detalle: "La orden le llega al proveedor.", plan: "Premium" },
  { etapa: "Seguimiento", detalle: "Ves en qué va cada orden." },
  { etapa: "Recepción", detalle: "Registras lo que llegó y el stock queda al día." },
];

/** Cómo calcula Abasto: solo lo que hace el motor (packages/engine/src/abasto_motor). Cada término con su explicación corta. */
const MODELO: { termino: string; explicacion: string }[] = [
  {
    termino: "Demanda depurada",
    explicacion:
      "Antes de calcular, Abasto limpia tu historia: recorta los meses fuera de lo normal para que una venta rara no infle la compra y, con tu stock diario, corrige los días sin producto, porque ahí vendiste poco por falta de stock y no de clientes.",
  },
  {
    termino: "Clasificación ABC",
    explicacion:
      "Ordena tus productos por cuánta plata mueven (A, B o C), por cuántos meses se venden y por su patrón: regular (se vende parejo), errático (seguido, pero en cantidades muy distintas), esporádico (de vez en cuando) o grumoso (pocas veces y en cantidades muy distintas).",
  },
  {
    termino: "Nivel de servicio por segmento",
    explicacion:
      "Es la probabilidad de no quedarte sin stock entre una compra y la siguiente. Se fija según cuánto se vende cada producto y cuánta plata mueve, y los productos críticos tienen el más alto.",
  },
  {
    termino: "Stock de seguridad y punto de reorden",
    explicacion:
      "El stock de seguridad es el colchón para cuando vendes más de lo normal o el proveedor se atrasa. El punto de reorden es el nivel en que toca comprar. Se calculan con política (s,S) o mín-máx, que dicen cuándo pedir y hasta dónde llenar, y con la distribución de Poisson en los productos de venta baja, donde un promedio simple se equivoca.",
  },
  {
    termino: "Plazo de entrega medido",
    explicacion:
      "Lo que de verdad tarda cada proveedor, medido con tus órdenes pasadas, por proveedor y por sucursal. Si todavía no hay historia, usa el plazo que declaraste.",
  },
  {
    termino: "Temporadas altas",
    explicacion: "Si un producto vende más en ciertos meses, Abasto compra antes del mes fuerte y no sobrecompra cuando la temporada termina.",
  },
  {
    termino: "Reglas para casos especiales",
    explicacion: "Los productos nuevos, los que llevan meses sin moverse y los que vendes solo a pedido tienen sus propias reglas, en vez de la fórmula general.",
  },
  {
    termino: "Cada número con su porqué",
    explicacion: "Cada cantidad viene con la regla que la produjo y los datos que usó, para que la revises y la discutas con números.",
  },
];

const ARCHIVOS = [
  { nombre: "ventas.xlsx", dato: "12 meses de ventas" },
  { nombre: "stock.csv", dato: `${PRODUCTOS_EJEMPLO} productos` },
];

const CALCULO = { que: "Cemento 25 kg", cuanto: "40 sacos", cuando: "Hoy", porque: "Te quedan 8 días de stock y tu proveedor tarda 5 días hábiles en entregar." };

const PEDIDO = "Generé la orden de compra para tu proveedor de cemento: 3 productos por $486.000. ¿Me das el dale?";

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
    salida: "La planilla que entiende una sola persona, y cada pedido que parte de cero. Abasto deja listo el pedido de cada proveedor y tú solo lo revisas.",
  },
];

const PREGUNTAS: { pregunta: string; respuesta: ReactNode }[] = [
  {
    pregunta: "¿Qué datos necesito para empezar?",
    respuesta:
      "Tus ventas y tu stock actual, más la lista de tus productos y tus proveedores, en Excel o CSV. Si los sacas de tu sistema de ventas o de una planilla propia, sirven igual: Abasto te entrega las plantillas y te ayuda a completarlas.",
  },
  {
    pregunta: "¿Abasto compra por mí?",
    respuesta:
      "Abasto automatiza todo y tú solo apruebas. Calcula y genera la orden de compra; tú la revisas y das el «dale». Con Premium, Abasto la envía al proveedor. En todos los planes sigues cada orden hasta la recepción. Ninguna orden sale sin la aprobación de una persona.",
  },
  {
    pregunta: "¿Se conecta solo con mi sistema de ventas?",
    respuesta:
      "Hoy partes con planillas: subes tus ventas y tu stock en Excel o CSV, exportados de tu sistema o como ya los llevas. La conexión con tu sistema de ventas es parte de Premium y la coordinamos contigo en la puesta en marcha.",
  },
  {
    pregunta: "¿Es gratis de verdad?",
    respuesta: "Sí. El plan Gratis no vence. Pagas solo si quieres que Abasto envíe tus pedidos, use WhatsApp o se conecte con tu sistema.",
  },
  {
    pregunta: "¿Qué pasa si llego a un límite?",
    respuesta: "No se borra nada y lo esencial sigue funcionando: tus sugerencias, órdenes y stock. Abasto te avisa qué queda en pausa hasta el mes siguiente.",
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
            <a href="#como-calcula">Cómo calcula</a>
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
              <h1 id="pt-titulo">Tus compras en piloto automático.</h1>
              <p className="pt-heroe__bajada">
                Abasto lee tus ventas y tu stock, calcula la reposición y genera las órdenes de compra de cada proveedor. Con Premium, también las envía al proveedor,
                y sigues cada una hasta que llega. Abasto automatiza todo y tú solo apruebas.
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
              <span className="pt-heroe__marca">
                <Etiqueta>Ejemplo</Etiqueta>
              </span>
              <VentanaEjemplo />
              <div className="pt-heroe__voz">
                <GloboAbastin>Ya te armé los 3 pedidos de esta semana. ¿Los revisamos?</GloboAbastin>
              </div>
            </div>
          </div>
        </section>

        <section className="pt-seccion pt-como" aria-labelledby="como-funciona">
          <div className="pt-ancho">
            <h2 id="como-funciona" className="pt-titulo">
              Cómo funciona
            </h2>
            <p className="pt-intro">
              De tus datos a la mercadería en la bodega, sin armar nada a mano. Así funciona en todos los planes; los pagados suman lo que ves marcado.
            </p>
            <ol className="pt-flujo" aria-label="El proceso de compra completo">
              {FLUJO.map((f) => (
                <li key={f.etapa} className="pt-flujo__etapa">
                  <b>
                    {f.etapa}
                    {f.plan ? <span className="pt-sello pt-sello--premium">{f.plan}</span> : null}
                  </b>
                  <span>{f.detalle}</span>
                </li>
              ))}
            </ol>
            <ol className="pt-pasos">
              <li className="pt-paso">
                <span className="pt-paso__numero" aria-hidden="true">
                  1
                </span>
                <h3>Abasto lee tus ventas y tu stock</h3>
                <p>Subes tus planillas en Excel o CSV, como las exportas de tu sistema o como ya las llevas. Abasto te avisa si falta algo.</p>
                <Sumas items={SUMA_SUBIR} />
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
                <h3>Abasto calcula la reposición</h3>
                <p>Qué comprar, cuánto y cuándo, con lo que vendes, lo que te queda y lo que tarda cada proveedor. Cada número viene con su porqué.</p>
                <Sumas items={SUMA_CALCULAR} />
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
                <h3>Abasto genera las órdenes de compra y tú das el «dale»</h3>
                <p>Una orden por proveedor, lista para revisar. Después sigues cada una hasta la recepción. Sin tu «dale» no sale nada.</p>
                <Sumas items={SUMA_PEDIR} />
                <Fragmento descripcion={`Abasto dice: ${PEDIDO} Debajo, el botón «${textoBotonAprobar(false)}».`}>
                  <GloboAbastin>
                    <p>{PEDIDO}</p>
                    <span className="pt-frag__botones">
                      <span className="pt-boton-falso">{textoBotonAprobar(false)}</span>
                      <span className="pt-boton-falso pt-boton-falso--fantasma">Revisar</span>
                    </span>
                  </GloboAbastin>
                </Fragmento>
              </li>
            </ol>
          </div>
        </section>

        <section className="pt-seccion pt-modelo" aria-labelledby="como-calcula">
          <div className="pt-ancho">
            <h2 id="como-calcula" className="pt-titulo">
              Cómo calcula Abasto
            </h2>
            <p className="pt-intro">
              Lo que compras lo decide un modelo de reposición, el mismo tipo de cálculo que usa un buen equipo de abastecimiento. No lo decide una IA.
            </p>
            <div className="pt-roles">
              <div className="pt-rol">
                <h3>El modelo calcula</h3>
                <p>Fórmulas de reposición con tus datos: cuánto comprar, cuándo y a qué proveedor. Con los mismos datos, da el mismo resultado.</p>
              </div>
              <div className="pt-rol">
                <h3>La IA solo conversa</h3>
                <p>Te explica cada número, te avisa lo urgente y redacta los mensajes. Nunca decide cantidades.</p>
              </div>
            </div>
            <dl className="pt-modelo__lista">
              {MODELO.map((m) => (
                <div key={m.termino} className="pt-modelo__punto">
                  <dt>{m.termino}</dt>
                  <dd>{m.explicacion}</dd>
                </div>
              ))}
            </dl>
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
              Gratis te muestra qué comprar y te deja el pedido listo, para siempre. Premium te quita el resto del trabajo: Abasto envía los pedidos y te avisa a tiempo.
            </p>
            <ul className="pt-planes">
              <li className="pt-plan pt-plan--gratis">
                <h3>{GRATIS.titulo}</h3>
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
                <Link href={GRATIS.accion.href} className="pt-btn pt-btn--grande pt-btn--borde">
                  {GRATIS.accion.texto}
                </Link>
              </li>
              {PLANES.map((plan) => {
                const { precio, partes } = partesPrecio(precios, plan.codigo);
                const recomendado = plan.codigo === "pago";
                return (
                  <li key={plan.codigo} className={`pt-plan pt-plan--${plan.codigo}`}>
                    {recomendado ? (
                      <p className="pt-plan__marca">
                        <Etiqueta>Recomendado</Etiqueta>
                      </p>
                    ) : null}
                    <h3>{plan.nombre}</h3>
                    <p className="pt-plan__resumen">{plan.resumen}</p>
                    <p className="pt-plan__precio">
                      <strong>{precio}</strong>
                      {partes.map((parte) => (
                        <span key={parte}>{parte}</span>
                      ))}
                    </p>
                    <p className="pt-plan__base">{plan.base}</p>
                    <ul className="pt-plan__incluye">
                      {plan.incluye.map((item) => (
                        <li key={item}>
                          <Check size={20} {...ICONO} />
                          {item}
                        </li>
                      ))}
                    </ul>
                    <Link href={plan.accion.href} className={recomendado ? "pt-btn pt-btn--grande" : "pt-btn pt-btn--grande pt-btn--borde"}>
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
              <h2 id="pt-cierre">Empieza gratis hoy.</h2>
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
