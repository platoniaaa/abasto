"use client";

import { type FormEvent, useActionState, useEffect, useRef, useState, useSyncExternalStore } from "react";

import type { EstadoRegistro } from "./estado";

type Paso = "inicio" | "invitado" | "nombre" | "confirmar";
type Dicho = { de: "aba" | "yo"; texto: string };
type Accion = (previo: EstadoRegistro, datos: FormData) => Promise<EstadoRegistro>;
type Props = { nombre: string; correo: string; clave: string; accion: Accion };

const MIN_NOMBRE = 2;
const MAX_NOMBRE = 80;
/** El nombre del grupo de respuestas de cada paso (el de confirmar lleva el nombre escrito). */
const GRUPO: Partial<Record<Paso, string>> = { inicio: "¿Cómo quieres partir?", invitado: "Te invitaron" };
const sinCambios = () => () => {};
/** Gratis para siempre (decisión del fundador, 25-11-2026): no hay prueba ni fecha de término. */
const GRATIS_PARA_SIEMPRE = "Tu cuenta es gratis para siempre.";

/** La bienvenida con guion (sin IA ni costo): nada se crea hasta «Sí, créala». Sin JavaScript queda el formulario. */
export function Bienvenida({ nombre, correo, clave, accion }: Props) {
  const [estado, enviar, creando] = useActionState(accion, { error: null, empresa: "", desde: null, clave });
  const [paso, setPaso] = useState<Paso>("inicio");
  const [empresa, setEmpresa] = useState("");
  const [intento, setIntento] = useState(0);
  const [corto, setCorto] = useState<string | null>(null);
  const [dichos, setDichos] = useState<Dicho[]>([
    { de: "aba", texto: `¡Hola${nombre ? `, ${nombre}` : ""}! Soy Abastín, tu comprador digital. ¿Cómo quieres partir?` },
  ]);
  const listo = useSyncExternalStore(sinCambios, () => true, () => false);
  const campo = useRef<HTMLInputElement>(null);
  const opciones = useRef<HTMLDivElement>(null);
  const fallo = paso === "confirmar" && !creando && estado.desde === "chat" && estado.empresa === empresa ? estado.error : null;

  // El foco sigue a la conversación: al campo, o al grupo de opciones (no a «Sí, créala», para que un Enter de más no la cree).
  const avanzo = dichos.length > 1;
  useEffect(() => {
    if (avanzo) (paso === "nombre" ? campo : opciones).current?.focus();
  }, [paso, avanzo, fallo]);

  function ir(a: Paso, mio: string, suyo: string) {
    setDichos((d) => [...d, { de: "yo", texto: mio }, { de: "aba", texto: suyo }]);
    setCorto(null);
    setPaso(a);
  }

  function nombrar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const escrito = String(new FormData(e.currentTarget).get("nombre") ?? "").trim();
    if (escrito.length < MIN_NOMBRE || escrito.length > MAX_NOMBRE) {
      setCorto(`El nombre va de ${MIN_NOMBRE} a ${MAX_NOMBRE} caracteres.`);
      campo.current?.focus();
      return;
    }
    setEmpresa(escrito);
    ir("confirmar", escrito, `¿La creo como ${escrito}? ${GRATIS_PARA_SIEMPRE}`);
  }

  return (
    <>
      <div className="bienvenida-cabeza">
        <span className="simbolo" aria-hidden="true">
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
          <img src="/marca/abasto-logo-simbolo-transparente.png" alt="" width={44} height={44} />
        </span>
        <h1>
          Abastín<span className="oculto-visual">: registra tu empresa</span>
        </h1>
      </div>
      <div className="bienvenida">
        <div className="arranque" role="log" aria-live="polite" aria-label="Conversación con Abastín">
          {dichos.map((d, i) =>
            d.de === "aba" ? (
              <div key={i} className="msg aba">
                <span className="quien">Abastín</span>
                <p>{d.texto}</p>
              </div>
            ) : (
              <div key={i} className="msg yo">
                <span className="oculto-visual">Tú: </span>
                {d.texto}
              </div>
            ),
          )}
          {creando && <p className="revisando">Creando tu empresa…</p>}
          {fallo && (
            <div className="msg aba">
              <span className="quien">Abastín</span>
              <p>{fallo}</p>
            </div>
          )}
        </div>
        {paso === "nombre" ? (
          <form className="form-col" onSubmit={nombrar} noValidate>
            <div className="campo">
              <label htmlFor="nombre-empresa">Nombre de tu empresa</label>
              <input
                id="nombre-empresa"
                name="nombre"
                ref={campo}
                type="text"
                autoComplete="organization"
                maxLength={MAX_NOMBRE}
                defaultValue={empresa}
                aria-invalid={corto !== null}
                aria-describedby={corto ? "nombre-empresa-error" : undefined}
              />
            </div>
            {corto && (
              <div className="error-campo" id="nombre-empresa-error" role="alert">
                {corto}
              </div>
            )}
            <button className="btn" type="submit">
              Enviar
            </button>
          </form>
        ) : (
          <div className="acciones-fila solo-con-js" ref={opciones} role="group" aria-label={GRUPO[paso] ?? `¿La creo como ${empresa}?`} tabIndex={-1}>
            {paso === "inicio" && (
              <>
                <button className="btn" type="button" disabled={!listo} onClick={() => ir("nombre", "Registrar mi empresa", "¡Perfecto! ¿Cómo se llama tu empresa?")}>
                  Registrar mi empresa
                </button>
                <button
                  className="btn sec2"
                  type="button"
                  disabled={!listo}
                  onClick={() =>
                    ir(
                      "invitado",
                      "Me invitaron",
                      `Para unirte, abre el enlace que viene en el correo de la invitación. Entraste como ${correo}: si te invitaron a otro correo, entra con ese.`,
                    )
                  }
                >
                  Me invitaron
                </button>
              </>
            )}
            {paso === "invitado" && (
              <button className="btn sec2" type="button" onClick={() => ir("inicio", "Volver", "¿Cómo quieres partir?")}>
                Volver
              </button>
            )}
            {paso === "confirmar" && (
              <form className="acciones-fila" action={enviar}>
                <input type="hidden" name="desde" value="chat" />
                <input type="hidden" name="clave" value={estado.clave} />
                <input type="hidden" name="intento" value={intento} />
                <input type="hidden" name="empresa" value={empresa} />
                <button className="btn" type="submit" disabled={creando}>
                  Sí, créala
                </button>
                <button
                  className="btn sec2"
                  type="button"
                  disabled={creando}
                  onClick={() => {
                    setIntento(intento + 1);
                    ir("nombre", "Corregir", "Sin problema. ¿Cómo se llama tu empresa?");
                  }}
                >
                  Corregir
                </button>
              </form>
            )}
          </div>
        )}
      </div>
      <details className="bienvenida-formulario" open={estado.desde === "formulario"}>
        <summary>Prefiero un formulario</summary>
        <form className="form-col" action={enviar}>
          <input type="hidden" name="desde" value="formulario" />
          <input type="hidden" name="clave" value={estado.clave} />
          <p className="sec sin-margen">{GRATIS_PARA_SIEMPRE} La empresa se crea al apretar el botón.</p>
          <div className="campo">
            <label htmlFor="empresa">Nombre de tu empresa</label>
            <input id="empresa" name="empresa" type="text" required minLength={MIN_NOMBRE} maxLength={MAX_NOMBRE} defaultValue={estado.desde === "formulario" ? estado.empresa : ""} />
          </div>
          {estado.desde === "formulario" && estado.error && (
            <div className="error-campo" role="alert">
              {estado.error}
            </div>
          )}
          <button className="btn" type="submit" disabled={creando}>
            Crear empresa
          </button>
        </form>
      </details>
    </>
  );
}
