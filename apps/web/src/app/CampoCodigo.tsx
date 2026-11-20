// El código de la app de segunda clave para confirmar una acción delicada (B10; 06 RF-SEG-012). Vacío no verifica nada: la API
// lo pide solo si la acción lo necesita (por ejemplo, cambiar el canal o el monto máximo) y entonces muestra su mensaje.
export function CampoCodigo({ id, ayuda }: { id: string; ayuda: string }) {
  return (
    <div className="campo">
      <label htmlFor={id}>Código de tu app de segunda clave</label>
      <input id={id} name="codigo_2fa" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9 ]{6,7}|[A-Za-z0-9-]{8,24}" placeholder="123456" />
      <p className="sec">{ayuda}</p>
    </div>
  );
}
