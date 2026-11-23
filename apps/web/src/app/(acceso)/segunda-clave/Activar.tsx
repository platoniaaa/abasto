"use client";

import { useActionState } from "react";

import { confirmarActivacion, type EstadoActivacion, iniciarActivacion } from "./acciones";

const INICIAL: EstadoActivacion = { paso: "contrasena" };

async function avanzar(previo: EstadoActivacion, datos: FormData): Promise<EstadoActivacion> {
  return previo.paso === "contrasena" ? iniciarActivacion(previo, datos) : confirmarActivacion(previo, datos);
}

/** Los dos pasos de la activación en una sola tarjeta. */
export function Activar() {
  const [estado, accion, enviando] = useActionState(avanzar, INICIAL);
  if (estado.paso === "contrasena") {
    return (
      <form className="form-col" action={accion}>
        <div className="campo">
          <label htmlFor="clave">Tu contraseña de Abasto</label>
          <input id="clave" name="clave" type="password" autoComplete="current-password" required />
        </div>
        {estado.error && (
          <div className="error-campo" role="alert">
            {estado.error}
          </div>
        )}
        <button className="btn" type="submit" disabled={enviando}>
          Continuar
        </button>
      </form>
    );
  }
  return (
    <form className="form-col" action={accion}>
      <ol>
        <li>
          Abre tu app de códigos (Google Authenticator, Microsoft Authenticator o Bitwarden) y agrega una cuenta con esta clave:
          <p>
            <code id="secreto-totp" data-uri={estado.uri}>
              {estado.secreto}
            </code>
          </p>
          <p className="sec">
            En el celular también puedes <a href={estado.uri}>abrir el enlace directo</a>.
          </p>
        </li>
        <li>
          Guarda estos códigos de respaldo en tu gestor de contraseñas. Cada uno sirve una vez si pierdes el celular:
          <ul id="codigos-respaldo">
            {estado.respaldo.map((c) => (
              <li key={c}>
                <code>{c}</code>
              </li>
            ))}
          </ul>
        </li>
      </ol>
      <div className="campo">
        <label htmlFor="codigo">Código de 6 dígitos de la app</label>
        <input id="codigo" name="codigo" inputMode="numeric" autoComplete="one-time-code" required />
      </div>
      {estado.error && (
        <div className="error-campo" role="alert">
          {estado.error}
        </div>
      )}
      <button className="btn" type="submit" disabled={enviando}>
        Activar segunda clave
      </button>
    </form>
  );
}
