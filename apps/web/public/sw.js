// Service worker de Abasto (proto/pwa). Propio y simple, sin bibliotecas:
// - Guarda en caché solo recursos estáticos y públicos (los de /_next/static, íconos, logo y la página «sin conexión»).
// - NUNCA guarda respuestas de la API ni páginas: llevan datos de la empresa y tienen que verse frescas. Las páginas van siempre a
//   la red; si no hay red, se muestra /sin-conexion.html.
// - Al cerrar sesión la web le pide «limpiar» y borra todas sus cachés (no hay nada sensible en ellas, pero tampoco queda nada).
// - Muestra las notificaciones push y, al tocarlas, abre la orden o la pantalla del aviso (siempre dentro de Abasto).
// Cambiar VERSION obliga a todos los navegadores a tirar la caché anterior.
const VERSION = "v1";
const CACHE = `abasto-estaticos-${VERSION}`;
const SIN_CONEXION = "/sin-conexion.html";
const PRECARGA = [SIN_CONEXION, "/sin-conexion.css", "/iconos/icono-192.png", "/marca/abasto-logo-simbolo-transparente.png"];
const ICONO = "/iconos/icono-192.png";

/** Si la petición es de un recurso estático y público que se puede guardar. Todo lo demás va directo a la red. */
function esEstatico(url, metodo) {
  if (metodo !== "GET" || url.origin !== self.location.origin) return false;
  if (url.search) return false;
  const ruta = url.pathname;
  if (ruta.startsWith("/api/")) return false;
  return ruta.startsWith("/_next/static/") || /^\/(iconos|marca|landing)\/[\w./-]+\.(png|svg|webp|jpg|ico)$/.test(ruta) || PRECARGA.includes(ruta);
}

async function precargar() {
  const cache = await caches.open(CACHE);
  await cache.addAll(PRECARGA);
}

async function estatico(peticion) {
  const cache = await caches.open(CACHE);
  const guardada = await cache.match(peticion);
  if (guardada) return guardada;
  const respuesta = await fetch(peticion);
  if (respuesta.ok && !/no-store|private/.test(respuesta.headers.get("Cache-Control") || "")) {
    await cache.put(peticion, respuesta.clone());
  }
  return respuesta;
}

async function pagina(peticion) {
  try {
    return await fetch(peticion);
  } catch {
    const cache = await caches.open(CACHE);
    return (await cache.match(SIN_CONEXION)) || new Response("Sin conexión", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  }
}

async function limpiar() {
  for (const nombre of await caches.keys()) await caches.delete(nombre);
  await precargar();
}

function urlSegura(destino) {
  try {
    const url = new URL(destino || "/inicio", self.location.origin);
    return url.origin === self.location.origin ? url.href : new URL("/inicio", self.location.origin).href;
  } catch {
    return new URL("/inicio", self.location.origin).href;
  }
}

function mostrar(datos) {
  const titulo = typeof datos.titulo === "string" && datos.titulo ? datos.titulo.slice(0, 80) : "Abasto";
  return self.registration.showNotification(titulo, {
    body: typeof datos.cuerpo === "string" ? datos.cuerpo.slice(0, 200) : "",
    icon: ICONO,
    badge: ICONO,
    tag: typeof datos.etiqueta === "string" ? datos.etiqueta : undefined,
    lang: "es-CL",
    data: { url: urlSegura(datos.url) },
  });
}

self.addEventListener("install", (evento) => {
  evento.waitUntil(precargar().then(() => self.skipWaiting()));
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches
      .keys()
      .then((nombres) => Promise.all(nombres.filter((n) => n !== CACHE).map((n) => caches.delete(n))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (evento) => {
  const peticion = evento.request;
  const url = new URL(peticion.url);
  if (esEstatico(url, peticion.method)) {
    evento.respondWith(estatico(peticion));
  } else if (peticion.mode === "navigate" && peticion.method === "GET" && url.origin === self.location.origin) {
    evento.respondWith(pagina(peticion));
  }
  // El resto (API, datos de las pantallas, acciones) no se toca: lo resuelve el navegador sin caché del service worker.
});

self.addEventListener("message", (evento) => {
  const datos = evento.data || {};
  if (datos.tipo === "limpiar") evento.waitUntil(limpiar());
  // Solo la página local /dev/push lo usa, para ver la notificación tal como la mostraría un push real.
  if (datos.tipo === "mostrar") evento.waitUntil(mostrar(datos));
});

self.addEventListener("push", (evento) => {
  let datos = {};
  try {
    datos = evento.data ? evento.data.json() : {};
  } catch {
    datos = { cuerpo: evento.data ? evento.data.text() : "" };
  }
  evento.waitUntil(mostrar(datos));
});

self.addEventListener("notificationclick", (evento) => {
  evento.notification.close();
  const destino = urlSegura(evento.notification.data && evento.notification.data.url);
  evento.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((ventanas) => {
      for (const ventana of ventanas) {
        if (new URL(ventana.url).origin === self.location.origin && "focus" in ventana) {
          return ventana.focus().then((v) => (v && "navigate" in v ? v.navigate(destino) : undefined));
        }
      }
      return self.clients.openWindow(destino);
    }),
  );
});

if (typeof module !== "undefined") module.exports = { esEstatico, urlSegura, VERSION, CACHE, PRECARGA };
