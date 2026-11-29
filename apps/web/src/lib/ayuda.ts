import "server-only";

// Ayuda por WhatsApp: el número al que escribe quien se queda trabado en el alta o en la app. Sale de `ABASTO_WHATSAPP_AYUDA`:
// solo dígitos, con código de país (56912345678). Sin la variable no hay enlace y `AyudaWhatsApp` no pinta nada. El número no es
// un secreto (queda a la vista en el enlace), pero se lee en el servidor: en el navegador la variable no existe.

type Entorno = Record<string, string | undefined>;

/** Con lo que parte la conversación si la pantalla no dice otra cosa. */
export const MENSAJE_AYUDA = "Hola, necesito ayuda con Abasto.";

// Un celular chileno con su código de país tiene 11 dígitos; el máximo internacional son 15. Con menos de 10 lo más probable es
// que falte el código de país, y ese enlace abriría la conversación con otro número.
const DIGITOS_MINIMOS = 10;
const DIGITOS_MAXIMOS = 15;

/** El número en dígitos, o `null` si falta o no tiene forma de número con código de país. Tolera «+», espacios, puntos, guiones y paréntesis. */
function numeroDeAyuda(entorno: Entorno): string | null {
  const escrito = entorno.ABASTO_WHATSAPP_AYUDA?.trim() ?? "";
  const digitos = escrito.replace(/^\+/, "").replace(/[\s().-]/g, "");
  if (!/^[1-9]\d*$/.test(digitos)) return null;
  if (digitos.length < DIGITOS_MINIMOS || digitos.length > DIGITOS_MAXIMOS) return null;
  return digitos;
}

/**
 * El enlace que abre WhatsApp con el mensaje ya escrito, o `null` si la ayuda por WhatsApp no está configurada. El mensaje es
 * un texto genérico de la pantalla: nunca lleva datos de la persona, porque viaja en la dirección.
 */
export function enlaceWhatsApp(mensaje: string = MENSAJE_AYUDA, entorno: Entorno = process.env): string | null {
  const numero = numeroDeAyuda(entorno);
  if (numero === null) return null;
  const texto = mensaje.trim();
  return texto ? `https://wa.me/${numero}?text=${encodeURIComponent(texto)}` : `https://wa.me/${numero}`;
}
