"use client";

import { type ReactNode, useActionState, useEffect, useRef } from "react";

import { Aviso } from "../../../componentes/Aviso";
import { cambiarContrasena, cambiarNombre, eliminarCuenta } from "./acciones_cuenta";
import { type EstadoCuenta, PALABRA_ELIMINAR } from "./cuenta";

type PropsFormulario = {
  titulo: string;
  accion: (previo: EstadoCuenta, datos: FormData) => Promise<EstadoCuenta>;
  enviar: string;
  peligro?: boolean;
  children: (estado: EstadoCuenta) => ReactNode;
};

function FormularioCuenta({ titulo, accion, enviar, peligro = false, children }: PropsFormulario) {
  const [estado, ejecutar, enviando] = useActionState(accion, {} as EstadoCuenta);
  const resultado = useRef<HTMLDivElement>(null);
  // Con un error o un resultado, el foco va al mensaje para que se lea.
  useEffect(() => {
    if (estado.error || estado.exito) resultado.current?.focus();
  }, [estado]);
  return (
    <form className="tarjeta mt" action={ejecutar} aria-label={titulo} noValidate>
      <h2>{titulo}</h2>
      <div ref={resultado} tabIndex={-1}>
        {estado.error && <Aviso variante="error">{estado.error}</Aviso>}
        {estado.exito && <Aviso variante="exito">{estado.exito}</Aviso>}
      </div>
      {children(estado)}
      <button className={peligro ? "btn peligro" : "btn"} type="submit" disabled={enviando} aria-busy={enviando}>
        {enviando ? "Un momento…" : enviar}
      </button>
    </form>
  );
}

function Contrasena({ id, etiqueta, nueva = false, ayuda }: { id: string; etiqueta: string; nueva?: boolean; ayuda?: string }) {
  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      <input id={id} name={id} type="password" autoComplete={nueva ? "new-password" : "current-password"} required aria-describedby={ayuda ? `${id}-ayuda` : undefined} />
      {ayuda && (
        <p className="sec" id={`${id}-ayuda`}>
          {ayuda}
        </p>
      )}
    </div>
  );
}

export function CambiarNombre({ nombre, revision }: { nombre: string; revision: number }) {
  return (
    <FormularioCuenta titulo="Tu nombre" accion={cambiarNombre} enviar="Guardar nombre">
      {(estado) => (
        <>
          <input type="hidden" name="revision" value={revision} />
          <div className="campo">
            <label htmlFor="nombre">Nombre</label>
            <input id="nombre" name="nombre" autoComplete="name" defaultValue={estado.nombre ?? nombre} minLength={2} maxLength={80} required />
          </div>
        </>
      )}
    </FormularioCuenta>
  );
}

export function CambiarContrasena({ largoMinimo, segundaClave }: { largoMinimo: number; segundaClave: boolean }) {
  return (
    <FormularioCuenta titulo="Cambiar mi contraseña" accion={cambiarContrasena} enviar="Cambiar contraseña">
      {() => (
        <>
          <p className="sec">
            Al cambiarla se cierran tus sesiones en otros equipos.
            {segundaClave && " Como usas la segunda clave, también tendrás que volver a entrar aquí."}
          </p>
          <Contrasena id="contrasena_actual" etiqueta="Contraseña actual" />
          <Contrasena id="contrasena_nueva" etiqueta="Contraseña nueva" nueva ayuda={`Al menos ${largoMinimo} caracteres. No puede ser tu correo.`} />
          <Contrasena id="contrasena_repetida" etiqueta="Repite la contraseña nueva" nueva />
        </>
      )}
    </FormularioCuenta>
  );
}

export function EliminarCuenta({ metodo, minutos }: { metodo: "codigo" | "contrasena" | "proveedor"; minutos: number }) {
  return (
    <FormularioCuenta titulo="Eliminar mi cuenta" accion={eliminarCuenta} enviar="Eliminar mi cuenta para siempre" peligro>
      {() => (
        <>
          <p>
            Pierdes el acceso a todas tus empresas y cerramos tus sesiones. Borramos tus canales de WhatsApp y Teams, tus notificaciones y el contenido de tus
            conversaciones con Abastín, y reemplazamos tu nombre y tu correo por un valor anónimo. No se puede deshacer y no borra los datos de la empresa.
          </p>
          <p className="sec">
            El registro de auditoría no se puede modificar: ahí quedas como «Usuario eliminado». Un cambio de nombre antiguo, o textos ya escritos como avisos, correos u
            observaciones, pueden conservar tu nombre. <a href="/privacidad#despues_del_borrado">Qué queda después</a>
          </p>
          {metodo === "contrasena" && <Contrasena id="contrasena_baja" etiqueta="Tu contraseña" />}
          {metodo === "codigo" && (
            <div className="campo">
              <label htmlFor="codigo">Código de tu app de segunda clave</label>
              <input id="codigo" name="codigo" autoComplete="one-time-code" required />
            </div>
          )}
          {metodo === "proveedor" && <p className="sec">Tienes que haber entrado con Google o Microsoft hace menos de {minutos} minutos.</p>}
          <div className="campo">
            <label htmlFor="confirmacion">Escribe {PALABRA_ELIMINAR} para confirmar</label>
            <input id="confirmacion" name="confirmacion" autoComplete="off" required />
          </div>
        </>
      )}
    </FormularioCuenta>
  );
}
