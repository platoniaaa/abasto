"use client";

import { Check } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { type DragEvent, useState } from "react";

import { calcular } from "../acciones";
import { calcularAhora } from "./acciones";
import { type Analisis, DETALLE, type EstadoCarga, NOMBRE, type Opciones, type Resultado, TIPOS, type Tipo, enumerar, mapeoInicial, ordenarPorTipo, partes, problemaDeArchivo, tipoDe } from "./carga";
import { Revision } from "./Revision";

type Fase = "inicio" | "tipo" | "subiendo" | "revisando" | "revision" | "interrumpida" | "resultado";
type Final = { archivo: string; aceptada: boolean; texto: string; resultado?: Resultado | null; esperando?: boolean; tipo?: Tipo };
/** El cálculo que corre solo cuando, al terminar una tanda de cargas, ya están las cuatro planillas. */
type Calculo = { fase: "no" } | { fase: "calculando" } | { fase: "listo" } | { fase: "error"; mensaje: string };
type ConError = { error?: { mensaje?: string } };

const ESPERA_MS = 800;
const ESPERA_MAX_MS = 10_000;
/** Mientras el servidor se reinicia (red cortada, 502, 503, 504 o un 500 sin mensaje), se sigue consultando hasta este tiempo. */
const SIN_CONEXION_MAX_MS = 180_000;
const PASAJERAS = new Set([502, 503, 504]);
const SIN_CONEXION =
  "Perdimos la conexión con Abasto por varios minutos y no sabemos cómo terminó. Revisa en unos minutos lo que tienes cargado antes de subirlo de nuevo.";

async function json<T>(r: Response): Promise<T & ConError> {
  return (await r.json().catch(() => ({}))) as T & ConError;
}

const dormir = (ms: number) => new Promise((listo) => setTimeout(listo, ms));

/** Consulta la carga hasta que deja de estar analizando o confirmando (archivos grandes, en segundo plano).
 *
 * Si el servidor se reinicia a mitad, la consulta falla un rato: se sigue consultando, cada vez más espaciado, y cuando vuelve
 * la API ya dio la carga por interrumpida (con su mensaje) o la terminó. */
async function esperar(id: string, alAvanzar: (n: number) => void): Promise<EstadoCarga> {
  let sinConexionDesde: number | null = null;
  let espera = ESPERA_MS;
  for (;;) {
    const r = await fetch(`/flujo/cargas/previas/${id}`).catch(() => null);
    const datos = r === null ? null : await json<EstadoCarga & { progreso?: number }>(r);
    // Un 500 sin mensaje no viene de la API (que siempre explica sus errores): es Next o el proxy que no logró hablar con ella.
    if (r === null || datos === null || PASAJERAS.has(r.status) || (r.status === 500 && !datos.error?.mensaje)) {
      sinConexionDesde ??= Date.now();
      if (Date.now() - sinConexionDesde > SIN_CONEXION_MAX_MS) throw new Error(SIN_CONEXION);
      espera = Math.min(espera * 2, ESPERA_MAX_MS);
      await dormir(espera);
      continue;
    }
    sinConexionDesde = null;
    espera = ESPERA_MS;
    if (!r.ok) throw new Error(datos.error?.mensaje ?? "No pudimos ver cómo va el archivo.");
    if (datos.estado !== "analizando" && datos.estado !== "confirmando") return datos;
    alAvanzar(datos.progreso ?? 0);
    await dormir(ESPERA_MS);
  }
}

async function paso(id: string, accion: "analizar" | "confirmar", cuerpo: Opciones, alAvanzar: (n: number) => void): Promise<EstadoCarga> {
  // `elige_reemplazo` y `elige_fecha_stock`: esta pantalla sabe preguntar cómo reemplazar las ventas y de qué fecha es el stock,
  // así que la API no decide por la persona.
  const r = await fetch(`/flujo/cargas/previas/${id}/${accion}`, { method: "POST", body: JSON.stringify({ ...cuerpo, elige_reemplazo: true, elige_fecha_stock: true }) });
  const datos = await json<EstadoCarga>(r);
  if (!r.ok) throw new Error(datos.error?.mensaje ?? "No pudimos revisar el archivo.");
  // El plan gratis ya usó sus cargas del mes: la carga queda guardada esperando, sin errores que revisar.
  if (accion === "confirmar" && datos.confirmada === false && datos.aviso) return datos;
  // 202: corre en segundo plano. Una confirmación con errores deja el análisis nuevo en la carga.
  if (r.status === 202 || (accion === "confirmar" && datos.estado === "lista")) return esperar(id, alAvanzar);
  return datos;
}

export function Subir({ cargados }: { cargados: Record<Tipo, number> }) {
  const router = useRouter();
  const [fase, setFase] = useState<Fase>("inicio");
  const [cola, setCola] = useState<File[]>([]);
  const [tipo, setTipo] = useState<Tipo | "">("");
  const [avance, setAvance] = useState(0);
  const [cargaId, setCargaId] = useState<string | null>(null);
  const [analisis, setAnalisis] = useState<Analisis | null>(null);
  const [opciones, setOpciones] = useState<Opciones>({ mapeo: {}, fusiones: [] });
  const [finales, setFinales] = useState<Final[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [activa, setActiva] = useState(false);
  const [calculo, setCalculo] = useState<Calculo>({ fase: "no" });
  const archivo = cola.at(0);
  const completo = TIPOS.every((t) => cargados[t] > 0);
  const hechas = TIPOS.filter((t) => cargados[t] > 0).length;
  const faltan = TIPOS.filter((t) => cargados[t] === 0);

  async function calcularSolo() {
    setCalculo({ fase: "calculando" });
    const r = await calcularAhora().catch(() => ({ ok: false as const, mensaje: "Se cortó la conexión con Abasto." }));
    setCalculo(r.ok ? { fase: "listo" } : { fase: "error", mensaje: r.mensaje });
  }

  function siguiente(lista: File[]) {
    setCola(lista);
    setError(null);
    setAnalisis(null);
    setCargaId(null);
    // Las opciones son de cada archivo: la hoja, el encabezado y el mapeo del anterior no valen para el siguiente.
    setOpciones({ mapeo: {}, fusiones: [] });
    if (!lista.length) {
      setFase("resultado");
      router.refresh();
      return;
    }
    setTipo(tipoDe(lista[0].name) ?? "");
    setFase("tipo");
  }

  function empezar(lista: File[]) {
    if (!lista.length) return;
    setFinales([]);
    setCalculo({ fase: "no" });
    // Los productos nombran a su proveedor, y las ventas y el stock, a su producto: se cargan en ese orden aunque se elijan juntos.
    siguiente(ordenarPorTipo(lista));
  }

  function terminar(final: Final) {
    const todos = [...finales, final];
    setFinales(todos);
    const resto = cola.slice(1);
    siguiente(resto);
    // Lo guardado se ve de inmediato en la lista de planillas (el avance), sin esperar a que termine la tanda.
    if (final.aceptada && resto.length > 0) router.refresh();
    // Al terminar la tanda, si se guardó algo y ya están las cuatro planillas, se calcula sin que nadie lo pida.
    const guardadas = todos.filter((f) => f.aceptada);
    if (resto.length === 0 && guardadas.length > 0 && TIPOS.every((t) => cargados[t] > 0 || guardadas.some((f) => f.tipo === t))) void calcularSolo();
  }

  /** Libera en Abasto lo subido de una carga que no sigue (revisión 12-12-2026 #13): si no, ocupa el espacio de la empresa y el
   * reintento del mismo archivo da «sin espacio». Si falla, la API la borra sola en unas horas. */
  function soltarCarga(id: string | null) {
    if (id) void fetch(`/flujo/cargas/previas/${id}/descartar`, { method: "POST" }).catch(() => undefined);
  }

  async function revisar(id: string, nombre: string, cuerpo: Opciones) {
    setFase("revisando");
    setAvance(0);
    setError(null);
    const estado = await paso(id, "analizar", cuerpo, setAvance);
    if (estado.estado === "rechazada" && estado.interrumpida) {
      // Se cortó mientras revisaba: el archivo sigue guardado en Abasto y se revisa de nuevo sin subirlo, con lo mismo que se
      // pidió esta vez (nada, si es la primera revisión de este archivo).
      setOpciones(cuerpo);
      setError(estado.mensaje_error ?? "Se interrumpió la revisión del archivo. Vuelve a revisarlo.");
      setFase("interrumpida");
      return;
    }
    if (estado.estado === "rechazada" || !estado.analisis) {
      soltarCarga(id);
      terminar({ archivo: nombre, aceptada: false, texto: estado.mensaje_error ?? "No pudimos leer el archivo." });
      return;
    }
    const a = estado.analisis;
    setAnalisis(a);
    // La elección de las ventas sin Cantidad sigue puesta: con ella se revisó.
    setOpciones({ hoja: a.hoja, fila_encabezado: a.fila_encabezado, mapeo: { ...mapeoInicial(a.columnas), ...cuerpo.mapeo }, fusiones: cuerpo.fusiones, ...(cuerpo.sin_cantidad ? { sin_cantidad: cuerpo.sin_cantidad } : {}) });
    setFase("revision");
  }

  async function subir(actual: File, elegido: Tipo) {
    const problema = problemaDeArchivo(actual.name, actual.size);
    if (problema) {
      terminar({ archivo: actual.name, aceptada: false, texto: problema });
      return;
    }
    setFase("subiendo");
    setAvance(0);
    let creadaId: string | null = null;
    try {
      const r = await fetch("/flujo/cargas/previas", { method: "POST", body: JSON.stringify({ tipo: elegido, nombre_archivo: actual.name, tamano_bytes: actual.size }) });
      const creada = await json<{ id: string; partes: number; parte_max_bytes: number }>(r);
      if (!r.ok) throw new Error(creada.error?.mensaje ?? "No pudimos empezar a subir el archivo.");
      creadaId = creada.id;
      const trozos = partes(actual.size, creada.parte_max_bytes);
      for (const trozo of trozos) {
        const parte = await fetch(`/flujo/cargas/previas/${creada.id}/partes/${trozo.numero}`, { method: "POST", body: actual.slice(trozo.desde, trozo.hasta) });
        if (!parte.ok) throw new Error((await json(parte)).error?.mensaje ?? "Se cortó la subida. Inténtalo de nuevo.");
        setAvance(Math.round(((trozo.numero + 1) / trozos.length) * 100));
      }
      setCargaId(creada.id);
      creadaId = null; // desde aquí la carga sigue en la revisión, que decide si se suelta
      await revisar(creada.id, actual.name, { mapeo: {}, fusiones: [] });
    } catch (e) {
      soltarCarga(creadaId);
      terminar({ archivo: actual.name, aceptada: false, texto: e instanceof Error ? e.message : "No pudimos subir el archivo." });
    }
  }

  async function confirmar(actual: File, cuerpo: Opciones) {
    if (!cargaId) return;
    setFase("revisando");
    setAvance(0);
    try {
      const estado = await paso(cargaId, "confirmar", cuerpo, setAvance);
      if (estado.confirmada === false && estado.aviso) {
        terminar({ archivo: actual.name, aceptada: false, esperando: true, texto: estado.aviso });
        return;
      }
      if (estado.estado === "confirmada") {
        terminar({ archivo: actual.name, aceptada: true, texto: `Guardé ${(estado.resultado?.filas_guardadas ?? 0).toLocaleString("es-CL")} filas.`, resultado: estado.resultado, tipo: analisis?.tipo ?? (tipo || undefined) });
        return;
      }
      if (estado.analisis) setAnalisis(estado.analisis);
      if (estado.mensaje_error) {
        // La API no pudo terminar (o ya no puede leer el archivo): se dice por qué, con su texto.
        setError(estado.mensaje_error);
        setFase("revision");
        return;
      }
      if (estado.analisis?.reemplazo_pendiente || estado.analisis?.fecha_stock_pendiente) {
        // No es un error: la API pide elegir (otra vez) antes de guardar. La elección anterior de reemplazo no vale.
        setOpciones({ ...cuerpo, reemplazar: undefined });
        setError(null);
        setFase("revision");
        return;
      }
      setError(`Encontré ${(estado.resultado?.total_errores ?? 0).toLocaleString("es-CL")} errores, así que no guardé ninguna fila. Corrige el archivo o el mapeo.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "No pudimos guardar.");
    }
    setFase("revision");
  }

  async function descartar(actual: File) {
    if (cargaId) await fetch(`/flujo/cargas/previas/${cargaId}/descartar`, { method: "POST" });
    terminar({ archivo: actual.name, aceptada: false, texto: "Lo descartaste: no guardé nada." });
  }

  function soltar(e: DragEvent) {
    e.preventDefault();
    setActiva(false);
    if (e.dataTransfer.files.length) empezar([...e.dataTransfer.files]);
  }

  return (
    <>
      <section className="tarjeta mb datos-planillas" aria-labelledby="t-planillas">
        <div className="datos-planillas__cabeza">
          <h2 id="t-planillas">Las 4 planillas que necesita Abasto</h2>
          <span className="datos-cuenta">{hechas} de {TIPOS.length}</span>
        </div>
        <progress className="datos-planillas__barra" max={TIPOS.length} value={hechas} aria-label={`${hechas} de ${TIPOS.length} planillas cargadas`} />
        <p className="sec">Van en este orden, porque cada una se apoya en la anterior. Si eliges varias juntas, las ordeno yo.</p>
        <ol className="datos-lista">
          {TIPOS.map((t, i) => {
            const hecha = cargados[t] > 0;
            const sigue = !hecha && faltan[0] === t;
            return (
              <li key={t} className={hecha ? "hecha" : sigue ? "sigue" : undefined} aria-current={sigue ? "step" : undefined}>
                <span className="datos-lista__numero" aria-hidden="true">{hecha ? <Check size={20} strokeWidth={1.75} /> : i + 1}</span>
                <div className="datos-lista__texto">
                  <strong>{NOMBRE[t]}</strong>
                  <span className="sec">{DETALLE[t]}</span>
                </div>
                <div className="datos-lista__estado">
                  <span className="datos-lista__filas">{hecha ? `${cargados[t].toLocaleString("es-CL")} filas` : sigue ? "Sigue esta" : "Falta"}</span>
                  <a href={`/flujo/archivo/cargas/plantillas/${t}`} aria-label={`Bajar la plantilla de ${NOMBRE[t]}`}>Bajar plantilla</a>
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      {(fase === "inicio" || fase === "resultado") && (
        <section className="tarjeta mb" aria-labelledby="t-subir">
          <h2 id="t-subir">{completo ? "Sube la carga del día" : "Sube tus planillas"}</h2>
          <div className={activa ? "zona activa" : "zona"} onDragOver={(e) => { e.preventDefault(); setActiva(true); }} onDragLeave={() => setActiva(false)} onDrop={soltar}>
            <p><strong>Suelta aquí uno o varios archivos</strong></p>
            <p className="sec">{faltan.length > 0 ? `${faltan.length === 1 ? "Te falta" : "Te faltan"} ${enumerar(faltan.map((t) => NOMBRE[t]))}. ` : ""}Excel (.xlsx) o CSV, hasta 100 MB. Antes de guardar te muestro cómo los leí.</p>
            {/* Con las cuatro planillas arriba, la acción principal es «Calcular y ver Inicio»: elegir más archivos queda secundario. */}
            <label className={completo ? "btn sec2" : "btn"} htmlFor="archivo">Elegir archivos</label>
            <input className="oculto-visual" id="archivo" type="file" multiple accept=".xlsx,.xlsm,.xls,.csv,.txt" onChange={(e) => { if (e.target.files?.length) empezar([...e.target.files]); e.target.value = ""; }} />
          </div>
        </section>
      )}

      {fase === "tipo" && archivo && (
        <section className="tarjeta mb" aria-labelledby="t-tipo">
          <h2 id="t-tipo">¿Qué trae «{archivo.name}»?</h2>
          <div className="campo">
            <label htmlFor="tipo-archivo">Tipo de archivo</label>
            <select id="tipo-archivo" value={tipo} onChange={(e) => setTipo(e.target.value as Tipo)}>
              <option value="">Elige uno</option>
              {TIPOS.map((t) => <option key={t} value={t}>{NOMBRE[t]}</option>)}
            </select>
          </div>
          <div className="mt">
            <button className="btn" type="button" disabled={!tipo} onClick={() => { if (tipo) void subir(archivo, tipo); }}>Subir y revisar</button>{" "}
            <button className="btn sec" type="button" onClick={() => terminar({ archivo: archivo.name, aceptada: false, texto: "Lo saltaste." })}>Saltar este archivo</button>
          </div>
        </section>
      )}

      {(fase === "subiendo" || fase === "revisando") && (
        <section className="tarjeta mb" aria-busy="true" aria-labelledby="t-avance">
          <h2 id="t-avance">{fase === "subiendo" ? `Subiendo «${archivo?.name ?? ""}»` : "Revisando fila por fila"}</h2>
          <progress max={100} value={avance} aria-label="Avance">{avance}%</progress>
          <p className="sec sin-margen">{avance}%{fase === "revisando" ? ". Los archivos grandes tardan un poco; no cierres esta página." : ""}</p>
        </section>
      )}

      {fase === "interrumpida" && archivo && cargaId && (
        <section className="tarjeta mb" aria-labelledby="t-interrumpida">
          <h2 id="t-interrumpida">No se terminó de revisar «{archivo.name}»</h2>
          <div className="aviso error" role="alert">
            <p>{error}</p>
          </div>
          <div className="mt">
            <button className="btn" type="button" onClick={() => { revisar(cargaId, archivo.name, opciones).catch((e: unknown) => terminar({ archivo: archivo.name, aceptada: false, texto: e instanceof Error ? e.message : "No pudimos revisar el archivo." })); }}>Revisar de nuevo</button>{" "}
            <button className="btn sec" type="button" onClick={() => { soltarCarga(cargaId); terminar({ archivo: archivo.name, aceptada: false, texto: "Lo saltaste: no guardé nada." }); }}>Saltar este archivo</button>
          </div>
        </section>
      )}

      {fase === "revision" && analisis && archivo && cargaId && (
        <Revision
          archivo={archivo.name}
          analisis={analisis}
          opciones={opciones}
          error={error}
          alCambiar={setOpciones}
          alRevisar={(o) => { revisar(cargaId, archivo.name, o).catch((e: unknown) => { setError(e instanceof Error ? e.message : "No pudimos revisar."); setFase("revision"); }); }}
          alConfirmar={(o) => void confirmar(archivo, o)}
          alDescartar={() => void descartar(archivo)}
        />
      )}

      {finales.map((r, i) => (
        <div key={`${r.archivo}-${i}`} className={r.aceptada ? "aviso exito" : r.esperando ? "aviso info" : "aviso error"} role={r.aceptada || r.esperando ? "status" : "alert"}>
          <div>
            <p><strong>{r.aceptada ? "Aceptado" : r.esperando ? "Guardado, en espera" : "Sin guardar"}: «{r.archivo}».</strong> {r.texto}</p>
            {r.resultado?.resumen.length ? <ul>{r.resultado.resumen.map((frase) => <li key={frase}>{frase}</li>)}</ul> : null}
          </div>
        </div>
      ))}

      {completo && (
        <section className="tarjeta datos-calculo" aria-labelledby="t-calculo" aria-busy={calculo.fase === "calculando"}>
          <h2 id="t-calculo">{calculo.fase === "calculando" ? "Calculando qué comprar…" : calculo.fase === "listo" ? "Listo: ya calculé con estos datos" : "Tus 4 planillas están cargadas"}</h2>
          {calculo.fase === "calculando" && <p className="sec" role="status">Estoy usando lo que acabas de subir. No cierres esta página.</p>}
          {calculo.fase === "listo" && <p className="sec" role="status">Tus sugerencias de compra están al día.</p>}
          {calculo.fase === "no" && <p className="sec">Si subiste o cambiaste algo, vuelve a calcular para ver tus sugerencias al día.</p>}
          {calculo.fase === "error" && (
            <div className="aviso error" role="alert">
              <p><strong>No pude calcular solo.</strong> {calculo.mensaje} Tus planillas quedaron guardadas: inténtalo con el botón.</p>
            </div>
          )}
          <div className="datos-calculo__acciones">
            {calculo.fase === "listo" && <Link className="btn" href="/inicio">Ver qué comprar</Link>}
            <form action={calcular.bind(null, "/inicio")}>
              <button className={calculo.fase === "listo" ? "btn sec2" : "btn"} type="submit" disabled={calculo.fase === "calculando"}>Calcular y ver Inicio</button>
            </form>
          </div>
        </section>
      )}
    </>
  );
}
