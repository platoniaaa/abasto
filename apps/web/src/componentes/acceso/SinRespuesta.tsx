/** La API no respondió en el plazo (en el plan gratis de Render tarda en despertar): se ofrece reintentar. */
export function SinRespuesta({ ruta }: { ruta: string }) {
  return (
    <>
      <h1>Abasto está tardando en responder</h1>
      <p role="alert">Puede ser algo pasajero. Espera un momento y prueba de nuevo.</p>
      <div className="form-col">
        <a className="btn" href={ruta}>
          Reintentar
        </a>
      </div>
    </>
  );
}
