import "./ejemplo.css";

import { llamarApi } from "../../lib/api";
import { ejemploCargado } from "../../lib/ejemplo/cargar";
import { RUBRO_EN_FRASE } from "../../lib/ejemplo/marca";
import { QUITAR_EJEMPLO_DISPONIBLE } from "../../lib/ejemplo/quitar";
import { puedo } from "../../lib/rol";
import { QuitarEjemplo } from "./QuitarEjemplo";

/**
 * La franja «Estás viendo datos de ejemplo», para ponerla sobre el contenido de toda la app. No pinta nada si la empresa no
 * tiene productos del ejemplo (se sabe por su código, con una sola consulta a la API). El botón para quitarlo lo ve solo
 * quien puede cambiar proveedores (el Administrador), y solo cuando la API lo permita (`QUITAR_EJEMPLO_DISPONIBLE`).
 */
export async function FranjaEjemplo({ puedeQuitar = QUITAR_EJEMPLO_DISPONIBLE }: { puedeQuitar?: boolean } = {}) {
  const ejemplo = await ejemploCargado(llamarApi);
  if (!ejemplo) return null;
  // Con planillas propias encima del ejemplo, «nada de esto es de tu negocio» ya no es cierto.
  const resumen = await llamarApi<{ productos: number }>("/api/v1/cargas/resumen");
  const mezcla = resumen.ok && resumen.datos.productos > ejemplo.productos;
  // Si el resumen no respondió no se sabe si hay datos propios: no se afirma que nada es del negocio.
  const soloEjemplo = resumen.ok && !mezcla;
  const administra = puedeQuitar && (await puedo("proveedores.editar"));
  return (
    <aside className="franja-ejemplo" aria-label="Datos de ejemplo">
      <div className="franja-ejemplo__texto">
        <span className="etiqueta-ejemplo">Ejemplo</span>
        <p>
          {mezcla ? (
            <>
              <strong>Tienes datos de ejemplo mezclados con los tuyos.</strong> Los productos y proveedores con código EJEMPLO- son
              inventados.
            </>
          ) : (
            <>
              <strong>Estás viendo datos de ejemplo</strong>
              {ejemplo.rubro ? ` de ${RUBRO_EN_FRASE[ejemplo.rubro]}` : ""}.{soloEjemplo && " Nada de esto es de tu negocio."}
            </>
          )}
          {!puedeQuitar && " Cuando quieras partir con tus datos, escríbenos y lo limpiamos."}
        </p>
      </div>
      {administra && <QuitarEjemplo />}
    </aside>
  );
}
