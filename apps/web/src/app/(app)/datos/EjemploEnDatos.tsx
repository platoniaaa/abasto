import { BotonEjemplo } from "../../../componentes/ejemplo/BotonEjemplo";
import { ElegirEjemplo } from "../../../componentes/ejemplo/ElegirEjemplo";
import { QuitarEjemplo } from "../../../componentes/ejemplo/QuitarEjemplo";
import type { SituacionDeDatos } from "../../../lib/ejemplo/cargar";
import { RUBRO_EN_FRASE, type RubroEjemplo } from "../../../lib/ejemplo/marca";
import { QUITAR_EJEMPLO_DISPONIBLE, TEXTO_SIN_QUITAR } from "../../../lib/ejemplo/quitar";

type Props = {
  situacion: SituacionDeDatos;
  /** El rubro que la persona dijo en la configuración inicial, si es uno de los dos que tienen ejemplo. */
  rubro: RubroEjemplo | null;
  /** Puede cargar proveedores (el Administrador): sin eso no puede cargar ni quitar el ejemplo. */
  administra: boolean;
  puedeQuitar?: boolean;
};

function Abastin() {
  return (
    <span className="datos-abastin" aria-hidden="true">
      {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
      <img src="/marca/abasto-logo-simbolo-transparente.png" alt="" width={40} height={40} />
    </span>
  );
}

/**
 * El ejemplo dentro de Cargas, junto al aviso del piloto: lo ofrece a una empresa sin datos, deja terminarlo si quedó a medias
 * y, cuando está cargado, avisa que lo que se ve es de ejemplo y qué pasa si se suben planillas propias encima.
 */
export function EjemploEnDatos({ situacion, rubro, administra, puedeQuitar = QUITAR_EJEMPLO_DISPONIBLE }: Props) {
  if (situacion.tipo === "propios" || situacion.tipo === "sin_respuesta") return null;

  if (situacion.tipo === "vacia" || (situacion.tipo === "ejemplo" && !situacion.completo)) {
    if (!administra) return null;
    const aMedias = situacion.tipo === "ejemplo";
    const elegido = aMedias ? (situacion.rubro ?? rubro) : rubro;
    return (
      <section className="datos-ejemplo" aria-labelledby="t-ejemplo">
        <Abastin />
        <div className="datos-ejemplo__cuerpo">
          <h2 id="t-ejemplo">{aMedias ? "El ejemplo quedó a medias" : "¿No tienes tus planillas a mano?"}</h2>
          <p>
            {aMedias
              ? "Se alcanzó a cargar una parte. Termina de cargarlo para verlo completo: no se duplica nada."
              : `Mira Abasto funcionando con un ejemplo ${elegido ? "de tu rubro" : "de ferretería o de repuestos"}: 120 productos, 7 proveedores y 6 meses de ventas inventados. En un minuto ves qué comprar, cuánto y cuándo.`}
          </p>
          {elegido ? <BotonEjemplo rubro={elegido} retomar={aMedias} /> : <ElegirEjemplo />}
        </div>
      </section>
    );
  }

  const mezcla = situacion.tipo === "mezcla";
  return (
    <section className="datos-ejemplo" aria-labelledby="t-ejemplo">
      <Abastin />
      <div className="datos-ejemplo__cuerpo">
        <h2 id="t-ejemplo">
          <span className="etiqueta-ejemplo">Ejemplo</span> {mezcla ? "Tienes datos de ejemplo mezclados con los tuyos" : `Estás viendo el ejemplo${situacion.rubro ? ` de ${RUBRO_EN_FRASE[situacion.rubro]}` : ""}`}
        </h2>
        <p>
          {mezcla
            ? "Los productos y proveedores cuyo código empieza con EJEMPLO- no son de tu negocio."
            : "Los productos, proveedores, ventas y stock que ves son inventados. Si subes tus planillas ahora, se suman a los del ejemplo."}
        </p>
        {puedeQuitar && administra ? <QuitarEjemplo /> : <p className="datos-ejemplo__nota">{puedeQuitar ? "Un administrador de tu empresa puede quitarlo." : TEXTO_SIN_QUITAR}</p>}
      </div>
    </section>
  );
}
