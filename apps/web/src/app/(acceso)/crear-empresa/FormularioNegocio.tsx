"use client";

import { Car, Hammer, type LucideIcon, Store, Truck } from "lucide-react";
import { type FormEvent, useActionState, useEffect, useRef, useState } from "react";

import { CargandoAbastin } from "../../../componentes/abastin/CargandoAbastin";
import type { EstadoRegistro } from "./estado";
import { MAX_NOMBRE, MENSAJE_NOMBRE, MENSAJE_RUBRO, MIN_NOMBRE, RUBROS, type Rubro, SISTEMAS } from "./negocio";

type Accion = (previo: EstadoRegistro, datos: FormData) => Promise<EstadoRegistro>;
type Props = {
  /** La clave del primer intento: la acción la devuelve igual o nueva, según cómo le fue. */
  clave: string;
  accion: Accion;
  /** El nombre del plan que la persona eligió en la portada, si eligió uno. */
  plan: string | null;
};
type Errores = { empresa: string | null; rubro: string | null };

const ICONO: Record<Rubro, LucideIcon> = { ferreteria: Hammer, repuestos: Car, distribuidora: Truck, otro: Store };
const SIN_ERRORES: Errores = { empresa: null, rubro: null };

/** La primera opción de rubro: donde queda el foco cuando falta elegirlo (con las flechas se recorren las demás). */
const primerRubro = (grupo: HTMLFieldSetElement | null) => grupo?.querySelector<HTMLInputElement>("input[name=rubro]") ?? null;

/**
 * El alta de la empresa en una sola pantalla: nombre, rubro y, si quiere, dónde registra sus ventas. Nada se crea hasta «Crear mi
 * empresa». Sin JavaScript el formulario funciona igual: la acción revisa el rubro y la API, el nombre.
 */
export function FormularioNegocio({ clave, accion, plan }: Props) {
  const [estado, enviar, creando] = useActionState(accion, { error: null, campo: null, empresa: "", rubro: "", sistema: "", clave });
  const [locales, setLocales] = useState<Errores>(SIN_ERRORES);
  const campoNombre = useRef<HTMLInputElement>(null);
  const grupoRubro = useRef<HTMLFieldSetElement>(null);
  const avisoError = useRef<HTMLDivElement>(null);

  const delServidor = creando ? null : estado.error;
  const errorNombre = locales.empresa ?? (estado.campo === "empresa" ? delServidor : null);
  const errorRubro = locales.rubro ?? (estado.campo === "rubro" ? delServidor : null);
  const errorGeneral = estado.campo === null ? delServidor : null;

  // Si la acción volvió con un error, el foco va a lo que hay que corregir (o al aviso, si no es de un campo).
  useEffect(() => {
    if (!estado.error) return;
    if (estado.campo === "empresa") campoNombre.current?.focus();
    else if (estado.campo === "rubro") primerRubro(grupoRubro.current)?.focus();
    else avisoError.current?.focus();
  }, [estado]);

  function revisar(e: FormEvent<HTMLFormElement>) {
    const datos = new FormData(e.currentTarget);
    const nombre = String(datos.get("empresa") ?? "").trim();
    const errores: Errores = {
      empresa: nombre.length < MIN_NOMBRE || nombre.length > MAX_NOMBRE ? MENSAJE_NOMBRE : null,
      rubro: datos.get("rubro") ? null : MENSAJE_RUBRO,
    };
    setLocales(errores);
    if (errores.empresa === null && errores.rubro === null) return;
    e.preventDefault(); // sin la acción: nada se crea
    (errores.empresa ? campoNombre.current : primerRubro(grupoRubro.current))?.focus();
  }

  function limpiar(e: FormEvent<HTMLFormElement>) {
    const nombre = (e.target as HTMLInputElement).name;
    if (nombre === "empresa" || nombre === "rubro") setLocales((antes) => (antes[nombre] === null ? antes : { ...antes, [nombre]: null }));
  }

  return (
    <form className="negocio" action={enviar} onSubmit={revisar} onChange={limpiar} noValidate>
      <input type="hidden" name="clave" value={estado.clave} />
      <div className="campo">
        <label htmlFor="empresa">Nombre de tu empresa</label>
        <input
          id="empresa"
          name="empresa"
          ref={campoNombre}
          type="text"
          autoComplete="organization"
          required
          minLength={MIN_NOMBRE}
          maxLength={MAX_NOMBRE}
          defaultValue={estado.empresa}
          aria-invalid={errorNombre !== null}
          aria-describedby={errorNombre ? "empresa-ayuda empresa-error" : "empresa-ayuda"}
        />
        <p className="campo__ayuda" id="empresa-ayuda">
          El nombre con que te conocen tus clientes.
        </p>
        {errorNombre && (
          <p className="campo__error" id="empresa-error">
            {errorNombre}
          </p>
        )}
      </div>

      <fieldset className="negocio-rubros" ref={grupoRubro} data-error={errorRubro ? "si" : undefined} aria-describedby={errorRubro ? "rubro-error" : undefined}>
        <legend>¿A qué se dedica tu empresa?</legend>
        <div className="negocio-rubros__grilla" role="radiogroup" aria-label="Rubro" aria-invalid={errorRubro !== null}>
          {RUBROS.map(({ valor, texto }) => {
            const Icono = ICONO[valor];
            return (
              <label key={valor} className="negocio-rubro">
                {/* El error va en cada radio (y el grupo queda inválido): el foco cae en uno y el lector de pantalla lo anuncia. */}
                <input
                  type="radio"
                  name="rubro"
                  value={valor}
                  required
                  defaultChecked={estado.rubro === valor}
                  aria-describedby={errorRubro ? "rubro-error" : undefined}
                />
                <Icono className="negocio-rubro__icono" size={24} strokeWidth={1.75} aria-hidden="true" />
                <span className="negocio-rubro__texto">{texto}</span>
              </label>
            );
          })}
        </div>
        {errorRubro && (
          <p className="campo__error" id="rubro-error">
            {errorRubro}
          </p>
        )}
      </fieldset>

      <fieldset className="negocio-ventas">
        <legend>
          ¿Dónde registras tus ventas? <span className="negocio-ventas__opcional">(opcional)</span>
        </legend>
        <div className="negocio-ventas__opciones">
          {SISTEMAS.map(({ valor, texto }) => (
            <label key={valor} className="negocio-venta">
              <input type="radio" name="sistema" value={valor} defaultChecked={estado.sistema === valor} />
              {texto}
            </label>
          ))}
          {/* Lo opcional sigue siéndolo después de un toque equivocado: vacío no se guarda (`sistemaDe` da null). */}
          <label className="negocio-venta">
            <input type="radio" name="sistema" value="" />
            Prefiero no decir
          </label>
        </div>
      </fieldset>

      {plan && (
        <div className="aviso info" role="status">
          <p>Al crear tu empresa te dejamos pedido el plan {plan}. Tu cuenta es gratis para siempre y, cuando lo conversemos, pasas al plan con todos tus datos.</p>
        </div>
      )}
      {errorGeneral && (
        <div className="aviso error" role="alert" tabIndex={-1} ref={avisoError}>
          <p>{errorGeneral}</p>
        </div>
      )}
      <div className="negocio__enviar">
        <button className="btn" type="submit" disabled={creando}>
          Crear mi empresa
        </button>
        {creando ? <CargandoAbastin texto="Creando tu empresa" /> : plan ? null : <p className="negocio__nota">Tu cuenta es gratis para siempre.</p>}
      </div>
    </form>
  );
}
