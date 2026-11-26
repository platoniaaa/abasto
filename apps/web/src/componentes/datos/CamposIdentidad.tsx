import { CampoCodigo } from "../../app/CampoCodigo";

/** La contraseña, o el código de la segunda clave si la persona la tiene (06 RF-SEG-012). */
export function CamposIdentidad({ id, segundaClave }: { id: string; segundaClave: boolean }) {
  if (segundaClave) return <CampoCodigo id={`${id}-codigo`} ayuda="Confirma que eres tú con el código que muestra tu app." />;
  return (
    <div className="campo">
      <label htmlFor={`${id}-clave`}>Tu contraseña</label>
      <input id={`${id}-clave`} name="contrasena" type="password" autoComplete="current-password" />
      <p className="sec">Si entras con Google o Microsoft, déjala vacía; si te lo pedimos, vuelve a entrar y repite la acción.</p>
    </div>
  );
}
