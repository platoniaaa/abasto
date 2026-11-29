// Quitar el ejemplo. HOY NO SE PUEDE: la API no tiene cómo borrar productos, proveedores ni fotos de stock (no hay ruta que
// lo haga) y las ventas solo se borran al subir otras encima. Por eso el botón «Quitar el ejemplo y subir mis datos» queda
// apagado con esta constante y la franja dice la verdad. No se simula una limpieza a medias (por ejemplo, dejar los
// productos como descontinuados): la empresa no quedaría limpia.
//
// Cambio mínimo que hace falta en la API (propuesto, no hecho): una ruta que, en una sola transacción y con auditoría, borre
// de la empresa de la sesión todo lo que lleva el código del ejemplo. Cuando exista con este contrato, basta poner la
// constante en `true`:
//
//   POST /api/v1/cargas/ejemplo/quitar   (Administrador)   →   204
//   409 con mensaje si una orden de compra enviada o recibida usa un producto del ejemplo.
export const QUITAR_EJEMPLO_DISPONIBLE: boolean = false;
export const RUTA_QUITAR_EJEMPLO = "/api/v1/cargas/ejemplo/quitar";

/** Lo que se le dice a la persona mientras no se pueda quitar desde la pantalla. */
export const TEXTO_SIN_QUITAR = "Todavía no se puede quitar el ejemplo desde aquí. Escríbenos y lo limpiamos antes de que subas tus datos.";
