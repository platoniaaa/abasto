"use client";

// Pantalla de un error en el diseño raíz (`layout.tsx`): reemplaza el documento entero, así que trae su propio `<html>`.
// Sin ella, el error lo atrapa la pantalla por defecto de Next.js y no llega al monitoreo (06 RF-OPS-003.CA1 y CA4).

import "./globals.css";

import ErrorDePantalla from "./error";

export default function ErrorGlobal({ error, retry }: { error: unknown; retry: () => void }) {
  return (
    <html lang="es-CL">
      <body>
        <div className="raiz">
          <ErrorDePantalla error={error} retry={retry} />
        </div>
      </body>
    </html>
  );
}
