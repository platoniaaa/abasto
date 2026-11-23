"use client";

import { createContext, useContext } from "react";

export interface EstadoContextoFormulario {
  errores: Record<string, string>;
  valores: Record<string, string>;
}

export const ContextoFormulario = createContext<EstadoContextoFormulario>({ errores: {}, valores: {} });

export interface PropiedadesCampo {
  nombre: string;
  etiqueta: string;
  tipo?: string;
  ayuda?: string;
  requerido?: boolean;
  autoComplete?: string;
  maxLength?: number;
  minLength?: number;
  valorInicial?: string;
  soloLectura?: boolean;
  deshabilitado?: boolean;
}

export function Campo({ nombre, etiqueta, tipo = "text", ayuda, requerido = false, autoComplete, maxLength, minLength, valorInicial, soloLectura, deshabilitado }: PropiedadesCampo) {
  const { errores, valores } = useContext(ContextoFormulario);
  const error = errores[nombre];
  const id = `campo-${nombre}`;
  const describedby = [ayuda ? `${id}-ayuda` : "", error ? `${id}-error` : ""].filter(Boolean).join(" ") || undefined;
  // Una contraseña nunca vuelve a escribirse en el campo.
  const valor = tipo === "password" ? undefined : (valores[nombre] ?? valorInicial);
  return (
    <div className="campo">
      <label htmlFor={id}>
        {etiqueta}
        {requerido ? <span className="campo__obligatorio"> (obligatorio)</span> : null}
      </label>
      <input
        id={id}
        name={nombre}
        type={tipo}
        defaultValue={valor}
        autoComplete={autoComplete}
        maxLength={maxLength}
        minLength={minLength}
        readOnly={soloLectura}
        disabled={deshabilitado}
        aria-required={requerido ? "true" : undefined}
        aria-invalid={error ? "true" : undefined}
        aria-describedby={describedby}
      />
      {ayuda ? (
        <p id={`${id}-ayuda`} className="campo__ayuda">
          {ayuda}
        </p>
      ) : null}
      {error ? (
        <p id={`${id}-error`} className="campo__error">
          {error}
        </p>
      ) : null}
    </div>
  );
}
