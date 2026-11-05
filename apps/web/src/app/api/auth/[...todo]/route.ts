// Todo `/api/auth/*` pasa por el manejador de la lista cerrada (06 RF-SEG-033.CA1). Se exportan todos los métodos: uno sin exportar
// daría 405 en Next.js, y aquí todo lo que no está en la lista responde 404 con el formato único de error.
import { manejarAuth } from "../../../../lib/auth/manejador";

export const GET = manejarAuth;
export const POST = manejarAuth;
export const PUT = manejarAuth;
export const PATCH = manejarAuth;
export const DELETE = manejarAuth;
export const OPTIONS = manejarAuth;

export const dynamic = "force-dynamic";
export const runtime = "nodejs";
