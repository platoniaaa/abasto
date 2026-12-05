/**
 * Lo primero que se ve al abrir la app: azul Abasto a pantalla completa con el logo al centro. Es el respaldo del Suspense
 * del layout raíz, así que dura lo que tarda la primera pantalla en llegar del servidor, sin espera agregada: si la pantalla
 * ya está lista cuando sale la respuesta, no se ve. En la app instalada sigue a la pantalla del sistema, que usa el mismo azul
 * (`background_color` del manifiesto).
 */
export function CargaInicial() {
  return (
    <div className="carga-inicial" role="status">
      {/* eslint-disable-next-line @next/next/no-img-element -- next/image pone un style en línea, que la política de seguridad bloquea */}
      <img src="/marca/abasto-logo-vertical-crema.png" alt="" width={560} height={418} fetchPriority="high" />
      <span className="oculto-visual">Abriendo Abasto…</span>
    </div>
  );
}
