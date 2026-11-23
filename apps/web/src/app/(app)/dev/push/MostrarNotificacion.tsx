"use client";

// Solo local: le pide al service worker que muestre la notificación tal como lo haría al recibir el push.
type Props = { titulo: string; cuerpo: string; url: string; etiqueta: string };

export function MostrarNotificacion(props: Props) {
  async function mostrar() {
    const registro = await navigator.serviceWorker?.ready;
    registro?.active?.postMessage({ tipo: "mostrar", ...props });
  }
  return (
    <button className="btn sec2" type="button" onClick={() => void mostrar()}>
      Mostrar en el teléfono
    </button>
  );
}
