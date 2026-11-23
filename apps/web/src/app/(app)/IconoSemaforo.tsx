/** Icono del semáforo de stock: cada color lleva su forma, para que el estado no dependa solo del color (D36). */
export function IconoSemaforo({ color }: { color: "verde" | "ambar" | "rojo" }) {
  return (
    <svg width="24" height="24" viewBox="0 0 14 14" aria-hidden="true">
      {color === "verde" && (
        <>
          <circle cx="7" cy="7" r="6" fill="#1F7A4D" />
          <path d="M4 7.2l2 2 4-4.2" stroke="#fff" strokeWidth="1.8" fill="none" strokeLinecap="round" />
        </>
      )}
      {color === "ambar" && (
        <>
          <path d="M7 1l6.2 11H.8z" fill="#F2B134" stroke="#12262E" strokeWidth=".8" />
          <rect x="6.3" y="5" width="1.4" height="3.6" fill="#12262E" />
          <rect x="6.3" y="9.5" width="1.4" height="1.4" fill="#12262E" />
        </>
      )}
      {color === "rojo" && (
        <>
          <rect x="1" y="1" width="12" height="12" rx="2" fill="#B3261E" />
          <path d="M4.5 4.5l5 5M9.5 4.5l-5 5" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" />
        </>
      )}
    </svg>
  );
}
