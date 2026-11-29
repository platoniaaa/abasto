// Adaptador de correo de Better Auth sobre `../correo.ts` (Tarea 7a). `correo.ts` manda un `MensajeDeCuenta` (plantilla, destinatario y
// datos) y devuelve `{ estado, proveedorMensajeId }`; aquí se le da a `servidor.ts` la forma `enviar(mensaje) -> { estado, id }` que
// pueden sustituir las pruebas. Ningún error de aquí lleva una dirección ni un enlace.
import {
  type ConfiguracionCorreo,
  enviarCorreoDeCuenta,
  leerConfiguracionCorreo,
  type MensajeDeCuenta,
} from "../correo";

export type { MensajeDeCuenta };

export interface AdaptadorCorreoWeb {
  enviar(mensaje: MensajeDeCuenta): Promise<{ estado: "enviado" | "suprimido_en_pruebas"; id: string | null }>;
}

export function adaptadorCorreo(config: ConfiguracionCorreo): AdaptadorCorreoWeb {
  return {
    async enviar(mensaje) {
      const resultado = await enviarCorreoDeCuenta(mensaje, config);
      return { estado: resultado.estado, id: resultado.proveedorMensajeId };
    },
  };
}

/** El adaptador del ambiente: en `local` y `ci`, el buzón de archivos de `ABASTO_BUZON_DIR` (D16). */
export function adaptadorCorreoDelEntorno(entorno: Record<string, string | undefined>): AdaptadorCorreoWeb {
  return adaptadorCorreo(leerConfiguracionCorreo(entorno));
}

/** Un buzón de archivos en `carpeta`, con la lista permitida de local (solo `@abasto.test`). */
export function crearBuzonArchivos(carpeta: string): AdaptadorCorreoWeb {
  return adaptadorCorreo(leerConfiguracionCorreo({ ABASTO_AMBIENTE: "local", ABASTO_BUZON_DIR: carpeta }));
}

/** El correo "Confirma tu correo y te mostramos qué comprar esta semana" (plantilla `verificacion`). */
export function correoDeVerificacion(usuario: { email: string; name: string }, url: string, horas: number): MensajeDeCuenta {
  return {
    plantilla: "verificacion",
    destinatario: usuario.email,
    datos: { nombre: usuario.name, enlace: url, vigencia: `${horas} horas` },
  };
}
