import type { Metadata } from "next";
import Link from "next/link";

import { AvisoInvitacion } from "../../../componentes/acceso/AvisoInvitacion";
import { llamarApi } from "../../../lib/api";
import { sesionActual } from "../../../lib/auth/sesion";
import { ENLACE_SEGUIMIENTO, RUTA_SEGUIMIENTO } from "../../../lib/recepcion";
import { puedo } from "../../../lib/rol";
import { type Ahorro, SeccionAhorro } from "../abastin/Ahorro";
import { MensajeMatutino } from "../abastin/Matutino";
import { PasoWhatsapp } from "../abastin/PasoWhatsapp";
import { AbastinPropone } from "../abastin/Resumen";
import { IconoSemaforo } from "../IconoSemaforo";
import { hora24 } from "../../../lib/formato";
import { type Tablero, TEXTO_SALUD, fecha, motivoSalud } from "../tablero";

import { PreguntasRecepcion } from "./PreguntasRecepcion";
import { PrimerosPasos } from "./PrimerosPasos";
import { CompraSemana, SemaforoStock, TusDatos } from "./Resumen";

export const metadata: Metadata = { title: "Inicio" };

/** El estado de los datos: al día, o el motivo concreto con el enlace para arreglarlo (la carga de planillas). */
function Insignia({ tablero }: { tablero: Tablero }) {
  const color = tablero.salud.color;
  const motivo = motivoSalud(tablero.salud);
  const icono = <IconoSemaforo color={color === "amarillo" ? "ambar" : color} />;
  if (!motivo) {
    return (
      <span className={`chip ${color}`}>
        {icono}
        {TEXTO_SALUD[color]}
      </span>
    );
  }
  return (
    <Link className={`chip chip--enlace ${color}`} href="/datos">
      {icono}
      {motivo.texto}
    </Link>
  );
}

function Avisos({ error, ok, aviso, seguimiento }: { error?: string; ok?: string; aviso?: string; seguimiento?: boolean }) {
  return (
    <>
      <AvisoInvitacion aviso={aviso} />
      {error && (
        <div className="aviso error" role="alert">
          <p>{error}</p>
        </div>
      )}
      {ok && (
        <div className="aviso exito" role="status">
          <p>
            {ok}
            {seguimiento && (
              <>
                {" "}
                <Link href={RUTA_SEGUIMIENTO}>{ENLACE_SEGUIMIENTO}</Link>
              </>
            )}
          </p>
        </div>
      )}
    </>
  );
}

export default async function Inicio({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string; aviso?: string; ahorro?: string; seguimiento?: string }> }) {
  const { error, ok, aviso, ahorro, seguimiento } = await searchParams;
  const conSeguimiento = seguimiento === "1";
  const calcularAhorro = ahorro === "calcular";
  const [r, sesion, rAhorro, puedeCalcular, puedeEjemplo] = await Promise.all([
    llamarApi<Tablero>("/api/v1/indicadores/tablero"),
    sesionActual(),
    llamarApi<Ahorro>(calcularAhorro ? "/api/v1/ahorro" : "/api/v1/ahorro?en_cache=true"),
    puedo("productos.editar"),
    puedo("proveedores.editar"),
  ]);
  if (!r.ok) return <div className="aviso error"><p>{r.error.mensaje}</p></div>;
  const t = r.datos;
  const nombre = sesion?.nombre.split(" ")[0] ?? "";
  const s = t.semaforo;

  // El primer día: sin cálculo no hay números que mostrar, sino lo que falta para tenerlos.
  if (!s) {
    return (
      <>
        <h1 className="oculto-visual">Inicio</h1>
        <Avisos error={error} ok={ok} aviso={aviso} seguimiento={conSeguimiento} />
        <PreguntasRecepcion />
        <PrimerosPasos t={t} nombre={nombre} puedeCalcular={puedeCalcular} puedeEjemplo={puedeEjemplo} />
      </>
    );
  }

  return (
    <>
      <div className="encabezado">
        <div>
          <h1>{nombre ? `Hola, ${nombre}` : "Inicio"}</h1>
          {t.corrida && (
            <p className="sec sin-margen">
              Con tus datos al {fecha(t.corrida.fecha_corte)}. Calculado a las {hora24(t.corrida.creado_en)}.
            </p>
          )}
        </div>
        <div className="der">
          <Insignia tablero={t} />
        </div>
      </div>
      <Avisos error={error} ok={ok} aviso={aviso} seguimiento={conSeguimiento} />
      <div className="inicio">
        <CompraSemana s={s} borradores={t.borradores} />
        <PreguntasRecepcion />
        <SemaforoStock s={s} />
        <SeccionAhorro r={rAhorro} calcular={calcularAhorro} />
        <PasoWhatsapp variante="recordatorio" />
        <MensajeMatutino />
        <AbastinPropone />
        <TusDatos t={t} />
      </div>
    </>
  );
}
