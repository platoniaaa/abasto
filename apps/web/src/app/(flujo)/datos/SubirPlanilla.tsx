"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Aviso } from "../../../componentes/Aviso";

type Resultado = {
  aceptada: boolean;
  filas_guardadas: number;
  total_errores: number;
  errores: { fila: number; columna: string; mensaje: string }[];
  columnas_ignoradas: string[];
};

export function SubirPlanilla({ tipo, titulo }: { tipo: string; titulo: string }) {
  const router = useRouter();
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [falla, setFalla] = useState<string | null>(null);
  const [subiendo, setSubiendo] = useState(false);

  async function subir(archivo: File) {
    setSubiendo(true);
    setResultado(null);
    setFalla(null);
    const respuesta = await fetch(`/flujo/cargas/${tipo}`, { method: "POST", body: archivo });
    const cuerpo = await respuesta.json().catch(() => null);
    if (respuesta.ok) {
      setResultado(cuerpo as Resultado);
      router.refresh();
    } else {
      setFalla(cuerpo?.error?.mensaje ?? "No se pudo subir el archivo.");
    }
    setSubiendo(false);
  }

  return (
    <section className="tarjeta">
      <h2>{titulo}</h2>
      <p>
        <a href={`/flujo/archivo/cargas/plantillas/${tipo}`}>Descargar plantilla</a>
      </p>
      <label className="zona">
        Subir Excel
        <input
          type="file"
          accept=".xlsx"
          disabled={subiendo}
          aria-label={`Subir ${titulo}`}
          onChange={(e) => {
            const archivo = e.target.files?.[0];
            if (archivo) void subir(archivo);
            e.target.value = "";
          }}
        />
      </label>
      {subiendo && <p className="sec">Subiendo…</p>}
      {falla && <Aviso variante="error">{falla}</Aviso>}
      {resultado?.aceptada && (
        <div className="aviso aviso--exito" role="status">
          <span className="aviso__icono" aria-hidden="true" />
          <p>Listo: {resultado.filas_guardadas} filas guardadas.</p>
        </div>
      )}
      {resultado && resultado.columnas_ignoradas.length > 0 && <p className="sec">Columnas que no usamos: {resultado.columnas_ignoradas.join(", ")}.</p>}
      {resultado && !resultado.aceptada && (
        <Aviso variante="error">
          <p>No guardamos nada: el archivo tiene {resultado.total_errores} errores. Corrígelos y súbelo de nuevo.</p>
          <ul>
            {resultado.errores.map((e, i) => (
              <li key={i}>
                {e.fila > 0 ? `Fila ${e.fila}: ` : ""}
                {e.mensaje}
              </li>
            ))}
          </ul>
        </Aviso>
      )}
    </section>
  );
}
