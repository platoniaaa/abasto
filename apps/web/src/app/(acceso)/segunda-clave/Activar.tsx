"use client";

import { useActionState } from "react";

import { confirmarActivacion, type EstadoActivacion, iniciarActivacion } from "./acciones";

const INICIAL: EstadoActivacion = { paso: "contrasena" };

async function avanzar(previo: EstadoActivacion, datos: FormData): Promise<EstadoActivacion> {
  return previo.paso === "contrasena" ? iniciarActivacion(previo, datos) : confirmarActivacion(previo, datos);
}

/** Los dos momentos de la activación: confirmar la contraseña y, después, los tres pasos con la app del celular. */
export function Activar({ motivo = "" }: { motivo?: string }) {
  const [estado, accion, enviando] = useActionState(avanzar, INICIAL);
  if (estado.paso === "contrasena") {
    return (
      <form className="form-col" action={accion}>
        <div className="campo">
          <label htmlFor="clave">Tu contraseña de Abasto</label>
          <input id="clave" name="clave" type="password" autoComplete="current-password" required aria-describedby="clave-por-que" />
          <p className="campo__ayuda" id="clave-por-que">
            La pedimos para confirmar que eres tú.
          </p>
        </div>
        {estado.error && (
          <div className="error-campo" role="alert">
            {estado.error}
          </div>
        )}
        <button className="btn" type="submit" disabled={enviando}>
          {enviando ? "Preparando…" : "Continuar"}
        </button>
      </form>
    );
  }
  return (
    <form className="form-col" action={accion}>
      <input type="hidden" name="motivo" value={motivo} />
      <ol className="segunda-clave__pasos">
        <li className="segunda-clave__paso">
          <p className="segunda-clave__titulo">Escanea este código con tu app de códigos</p>
          <p className="sec">Sirven Google Authenticator, Microsoft Authenticator o Bitwarden. En la app, toca agregar una cuenta.</p>
          {estado.qr && (
            <svg
              className="segunda-clave__qr"
              viewBox={estado.qr.vista}
              width="176"
              height="176"
              role="img"
              aria-label="Código QR de tu segunda clave"
              shapeRendering="crispEdges"
            >
              <rect width="100%" height="100%" fill="#fff" />
              <path d={estado.qr.trazo} fill="#000" />
            </svg>
          )}
          <p className="sec">{estado.qr ? "¿No puedes escanear? Escribe esta clave en la app:" : "Escribe esta clave en la app:"}</p>
          <p>
            <code className="segunda-clave__secreto" id="secreto-totp" data-uri={estado.uri}>
              {estado.secreto}
            </code>
          </p>
          <p className="sec">
            Si estás en el celular, <a href={estado.uri}>abre la clave directo en tu app</a>.
          </p>
        </li>
        <li className="segunda-clave__paso">
          <p className="segunda-clave__titulo">Guarda tus códigos de respaldo</p>
          <p className="sec">Anótalos en un lugar seguro o en tu gestor de contraseñas. Cada uno sirve una vez si pierdes el celular.</p>
          <ul className="segunda-clave__respaldo" id="codigos-respaldo">
            {estado.respaldo.map((c) => (
              <li key={c}>
                <code>{c}</code>
              </li>
            ))}
          </ul>
        </li>
        <li className="segunda-clave__paso">
          <p className="segunda-clave__titulo">Escribe el código que muestra la app</p>
          <div className="campo segunda-clave__codigo">
            <label htmlFor="codigo">Código de 6 dígitos</label>
            <input id="codigo" name="codigo" inputMode="numeric" autoComplete="one-time-code" required maxLength={7} />
          </div>
          {estado.error && (
            <div className="error-campo" role="alert">
              {estado.error}
            </div>
          )}
        </li>
      </ol>
      <button className="btn" type="submit" disabled={enviando}>
        {enviando ? "Activando…" : "Activar segunda clave"}
      </button>
    </form>
  );
}
