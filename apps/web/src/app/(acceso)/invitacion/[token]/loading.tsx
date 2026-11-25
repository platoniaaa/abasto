/** Mientras la API despierta, que puede tardar: la persona ve que su invitación se está abriendo y no una página en blanco. */
export default function Cargando() {
  return (
    <div role="status">
      <h1>Estamos abriendo tu invitación</h1>
      <p>Si Abasto estaba en reposo, puede tardar hasta un minuto. No cierres esta página.</p>
    </div>
  );
}
