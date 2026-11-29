import "./linea-premium.css";

/** Lo que Premium agrega justo donde Gratis se queda corto: la orden queda aprobada y la persona la envía. */
export const TEXTO_PREMIUM_ENVIO = "Con Premium, Abastín se lo envía al proveedor y te pide aprobación por WhatsApp.";

/**
 * Una línea sobria, una vez por pantalla y nunca como ventana emergente, en el punto donde el plan Gratis deja la orden aprobada
 * sin enviar. Sirve en componentes de servidor y de cliente.
 */
export function LineaPremium() {
  return (
    <p className="linea-premium">
      {TEXTO_PREMIUM_ENVIO} <a href="/plan">Ver los planes</a>
    </p>
  );
}
