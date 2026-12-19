"use client";

import { useEffect, useRef, useState } from "react";

/** Lo que queda detrás del video ampliado: no se puede tocar ni enfocar mientras tanto. */
const DETRAS = ".pt > .pt-saltar, .pt > .pt-barra, .pt .pt-intro, .pt main > section:not(.pt-heroe), .pt > .pt-pie, body > footer";

/**
 * La demo de 46 segundos dentro de un notebook dibujado con CSS y SVG. El video se baja solo cuando la persona lo pide: en
 * celular, la portada no gasta sus datos. Va en dos formatos porque algunos iPhone no reproducen WebM.
 */
export function Demo() {
  const [iniciada, setIniciada] = useState(false);
  const [vista, setVista] = useState(false);
  const [ampliada, setAmpliada] = useState(false);
  const [falla, setFalla] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  const ampliar = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!ampliada) return;
    const detras = document.querySelectorAll<HTMLElement>(DETRAS);
    const boton = ampliar.current;
    const tecla = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !document.fullscreenElement) setAmpliada(false);
    };
    document.documentElement.classList.add("pt-viendo");
    for (const el of detras) el.inert = true;
    document.addEventListener("keydown", tecla);
    return () => {
      document.documentElement.classList.remove("pt-viendo");
      for (const el of detras) el.inert = false;
      document.removeEventListener("keydown", tecla);
      boton?.focus({ preventScroll: true });
    };
  }, [ampliada]);

  function fallar() {
    setAmpliada(false);
    setIniciada(true);
    setFalla(true);
  }

  function reproducir() {
    const v = video.current;
    if (!v) return;
    setIniciada(true);
    v.play().catch(() => {
      if (v.error || v.networkState === HTMLMediaElement.NETWORK_NO_SOURCE) fallar();
    });
    v.focus({ preventScroll: true });
    const caja = v.getBoundingClientRect();
    if (caja.bottom > window.innerHeight || caja.top < 76) v.scrollIntoView({ block: "center" });
  }

  return (
    <div className={`pt-demo${iniciada ? "" : " pt-demo--portada"}${ampliada ? " pt-demo--ampliada" : ""}`} id="demo" role="region" aria-label="Demo de Abasto">
      <div className="pt-notebook">
        <div className="pt-pantalla">
          <div className="pt-reproductor">
            <video
              ref={video}
              id="pt-video"
              playsInline
              controls={iniciada}
              tabIndex={iniciada ? 0 : -1}
              preload="none"
              width={1280}
              height={800}
              poster="/portada/recorrido-poster.webp"
              aria-label="Abasto en 46 segundos, video sin audio"
              aria-describedby="pt-video-texto"
              onPlaying={() => {
                setFalla(false);
                setVista(true);
              }}
              onError={(e) => {
                // React también trae aquí el error de cada <source>: si falla el primero, el navegador sigue con el otro.
                if (e.target === e.currentTarget) fallar();
              }}
            >
              <source src="/portada/recorrido.webm" type="video/webm" />
              <source src="/portada/recorrido.mp4" type="video/mp4" onError={fallar} />
            </video>
            {!iniciada && (
              <button className="pt-tapa" type="button" aria-label="Ver demo de Abasto, 46 segundos" aria-controls="pt-video" onClick={reproducir}>
                <span className="pt-tapa__rotulo">
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path
                      fill="currentColor"
                      d="M5.9 4.5a1.65 1.65 0 0 1 2.46-1.44l13 7.5a1.65 1.65 0 0 1 0 2.88l-13 7.5A1.65 1.65 0 0 1 5.9 19.5z"
                    />
                  </svg>
                  <strong>Ver demo</strong>
                  <span>0:46</span>
                </span>
              </button>
            )}
          </div>
        </div>
        <BaseNotebook />
      </div>
      {vista && !falla && (
        <button ref={ampliar} className="pt-ampliar" type="button" aria-controls="pt-video" aria-expanded={ampliada} onClick={() => setAmpliada(!ampliada)}>
          <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M3 9V4h5m8 0h5v5m0 6v5h-5m-8 0H3v-5" />
          </svg>
          <span>{ampliada ? "Volver a la página" : "Ampliar video"}</span>
        </button>
      )}
      <p className="pt-demo__gira">Gira el teléfono para verlo más grande.</p>
      {falla && (
        <p className="pt-demo__error" role="status">
          El video no se pudo reproducir.{" "}
          <a href="/portada/recorrido.mp4" download="Abasto.mp4">
            Descargar la demo
          </a>
        </p>
      )}
      <noscript>
        <p className="pt-demo__error">
          <a href="/portada/recorrido.mp4">Ver la demo en video</a>
        </p>
      </noscript>
    </div>
  );
}

function BaseNotebook() {
  return (
    <svg className="pt-notebook__base" viewBox="0 0 1000 30" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="pt-metal">
          <stop stopColor="#545456" />
          <stop offset=".006" stopColor="#b9babc" />
          <stop offset=".013" stopColor="#f0f0f1" />
          <stop offset=".028" stopColor="#acadb0" />
          <stop offset=".075" stopColor="#d4d5d7" />
          <stop offset=".49" stopColor="#e4e4e5" />
          <stop offset=".92" stopColor="#c4c5c7" />
          <stop offset=".976" stopColor="#97989a" />
          <stop offset=".992" stopColor="#dbdbdd" />
          <stop offset="1" stopColor="#545456" />
        </linearGradient>
        <linearGradient id="pt-canto" x2="0" y2="1">
          <stop stopColor="#c8c8cb" />
          <stop offset=".52" stopColor="#848588" />
          <stop offset="1" stopColor="#414144" />
        </linearGradient>
        <linearGradient id="pt-muesca">
          <stop stopColor="#6d6e70" />
          <stop offset=".065" stopColor="#b8b9bc" />
          <stop offset=".52" stopColor="#c4c5c6" />
          <stop offset=".94" stopColor="#b2b3b4" />
          <stop offset="1" stopColor="#747578" />
        </linearGradient>
      </defs>
      <path d="M1 13L999 13Q992 26 962 27H38Q8 26 1 13Z" fill="url(#pt-canto)" />
      <path d="M1 13V3Q1 1 4 1H996Q999 1 999 3V13Z" fill="url(#pt-metal)" stroke="#777" strokeWidth=".5" />
      <path d="M419 1H581Q580 11 568 11H432Q420 11 419 1Z" fill="url(#pt-muesca)" />
    </svg>
  );
}
