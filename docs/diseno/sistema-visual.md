# Sistema visual de Abasto

Resumen de la dirección visual aprobada por el fundador el 28-11-2026 y de lo que el sistema define en el código.
Si una pantalla necesita algo que no está aquí, se agrega al sistema; no se inventa un estilo propio por pantalla.

Dónde vive:

| Archivo | Qué tiene |
|---|---|
| `apps/web/src/app/layout.tsx` | Las dos fuentes (`next/font`, servidas por la propia web) y el título «%s · Abasto» |
| `apps/web/src/app/globals.css` | Tokens, tipografía y componentes base. Se carga en toda la web |
| `apps/web/src/app/maqueta.css` | Armazón de la app, marco de acceso, piezas de las vistas y Abastín |
| `apps/web/src/app/plataforma.css` | Panel del fundador, modo soporte y elección de plan |
| `apps/web/src/app/estilos.test.ts` | Las reglas de este documento que se pueden comprobar solas |

## 1. Concepto: «el mesón de la ferretería»

La interfaz se siente como una bodega bien llevada: estructura firme color petróleo, superficies de papel crema y blanco,
y etiquetas ámbar (como el fleje de precio de una góndola) que marcan lo que importa. Abastín habla en globos de
conversación. Los números clave se ven grandes, como en una etiqueta de precio.

Lo memorable es una cosa por pantalla: la etiqueta ámbar o el globo de Abastín con el número que importa. Todo lo demás,
sobrio y ordenado. Antes de dar por terminada una pantalla, quita un adorno.

## 2. Color

| Token | Valor | Uso |
|---|---|---|
| `--petroleo` | `#0e5a74` | Estructura y acción principal sobre fondos claros |
| `--petroleo-oscuro` | `#0a465c` | Hover del petróleo, canto de los botones |
| `--petroleo-noche` | `#073848` | Fondo profundo: menú lateral, franja del acceso, panel del alta, zócalo de la página |
| `--crema` | `#f7f3ea` | El papel de fondo |
| `--crema-2` | `#efe8d8` | Papel un tono más oscuro: franjas, tarjetas secundarias |
| `--blanco` | `#ffffff` | Las hojas (tarjetas, tablas, campos) |
| `--azul-suave` / `--azul-borde` | `#e3f0f4` / `#c5dde5` | Lavado informativo: avisos, tarjeta destacada, insignia neutra |
| `--ambar` | `#f2b134` | El único acento vivo. Siempre relleno, con `--texto` encima |
| `--ambar-suave` | `#fdf0cf` | Lavado ámbar: paso en curso, etiqueta suave |
| `--texto` / `--texto-2` | `#12262e` / `#5b6b73` | Texto y texto secundario |
| `--texto-2-noche` | `#b5c9d0` | Texto secundario sobre petróleo-noche |
| `--borde` / `--borde-campo` | `#d5dee2` / `#738389` | Borde de hojas / borde de campos (se distingue 3 a 1 del papel) |
| `--error`, `--exito`, `--advertencia` | con su `-fondo` y `-borde` | Estados, siempre con texto o ícono, nunca solo color |
| `--semaforo-verde/-ambar/-rojo` | | Reservado al estado del stock (solo `.luz`) |
| `--radio-s` / `--radio` / `--radio-l` | `8px` / `12px` / `20px` | Controles / hojas / solo superficies grandes |
| `--sombra-alta` | `0 8px 28px rgba(7,56,72,.16)` | Solo UNA pieza elevada por pantalla (diálogo, panel de Abastín, hoja de acceso) |

Reglas:

- El ámbar nunca es texto ni borde sobre claro (no cumple contraste). Sobre petróleo-noche, el botón principal es ámbar
  con texto oscuro (`.btn.destacado`).
- No todo es una tarjeta blanca con borde gris: la jerarquía se marca con tamaño, con la franja petróleo o con una
  etiqueta ámbar. Las tarjetas no llevan sombra.
- El teal nunca indica estado. Verde, ámbar y rojo de semáforo, solo para el stock.
- Todo par de texto cumple AA (4,5 a 1). Los pares están en la prueba de contraste; si agregas uno, agrégalo ahí.
- Otros paquetes usan los tokens nuevos con valor de respaldo: `var(--petroleo-noche, #073848)`.

## 3. Tipografía

- `--fuente-marca`: **Bricolage Grotesque**. Títulos, cifras grandes, la voz de Abastín.
- `--fuente`: **IBM Plex Sans** (400, 500, 600, 700). Interfaz, tablas, datos.
- Nadie más declara familias: se usan esas dos variables.
- Escala: 14 / 16 / 18 / 22 / 28 / 36 / 48 (64 solo en el héroe de la portada en escritorio), en `--tam-14` … `--tam-64`.
  Ningún texto baja de 14 px. `h1` 28, `h2` 22, `h3` 18 (un paso menos en el celular); dentro de una tarjeta, `h2` 18.
- Títulos con peso 700 a 800 y `letter-spacing` de -0,01em a -0,02em. Texto 400/500; negrita 600.
- Líneas de menos de 70 caracteres. Texto alineado a la izquierda. Números de tabla tabulares.
  El sistema ya corta a ese largo (33em) la bajada del título y los párrafos sin clase o `.sec` que van directo en una
  tarjeta o en la pantalla; un párrafo con otra clase decide su ancho.
- No hay cursiva cargada: no la uses.

## 4. Componentes base

Se usan las clases que ya tienen las pantallas. Lo nuevo va marcado.

| Qué | Clases | Notas |
|---|---|---|
| Botón | `.btn` | Primario petróleo, 44 px. Dice lo que pasa: «Crear mi empresa» |
| | `.btn.sec2`, `.btn.fantasma` | Secundario (caja blanca) y sin caja |
| | `.btn.destacado` (nuevo) | Ámbar con texto oscuro. Solo sobre fondos petróleo |
| | `.btn.peligro` | Lo que no se deshace |
| | `.btn.peq` | Compacto (36 px; 44 px al tocar con el dedo) |
| | `.link-boton` | Un botón que se ve como enlace |
| Campo | `.campo` con `label` + `input`/`select`/`textarea` | 44 px, foco de 3 px. Error: `aria-invalid="true"` y `.error-campo` |
| | `.check`, `.opcion` | Casilla u opción con su texto: toda la fila se toca |
| | `.form-col`, `.form-grid`, `.filtros` | Columna, grilla que se acomoda sola, fila de filtros. En una tarjeta ancha, los campos y el botón de una columna no pasan de 30rem y se separan solos |
| Tarjeta | `.tarjeta` | La hoja normal |
| | `.tarjeta.principal` (nuevo) | Franja petróleo arriba: lo primero que hay que mirar. Una por pantalla |
| | `.tarjeta.suave` (nuevo) | Sobre `--crema-2`, sin borde: lo secundario |
| | `.tarjeta.destacada` | El lavado azul de siempre |
| Cifra | `.cifra` con su rótulo `.etq` | El «número de etiqueta»: 36 px en `--fuente-marca` |
| Tabla | `.tabla-cont` > `table` | Cabecera clara con regla petróleo; `th.num`/`td.num` a la derecha. Vacía: `.tabla-vacia` |
| | `.tabla-ancha` + `.tarjetas-movil` | En 860 px o menos la tabla pasa a tarjetas (componente `Tabla` con `tarjetas`) |
| Aviso | `.aviso` + `.info`/`.exito`/`.alerta`/`.error` | El ícono lo pone la hoja de estilos. Componente `Aviso` |
| Insignia | `.chip` + `.verde`/`.amarillo`/`.rojo`/`.neutro`/`.gris` | Un estado en pocas palabras |
| | `.contador` | Número sobre ámbar (avisos sin leer) |
| Pasos | `ol.pasos` con `aria-current="step"` y `.hecho` | Solo para una secuencia real. El paso en curso lleva el lavado ámbar |
| Título de pantalla | `.encabezado` > `div` (`h1` + `p.sec`) + `.der` | Las acciones van a la derecha del título y su bajada; en el celular bajan y parten desde la izquierda |
| Otros | `.fila-dato`, `.pestanas`, `details.ayuda`, `.grid.g2`/`.g3` | Pares rótulo y dato, pestañas, ayuda, grillas |

Todo estado se diseña: vacío (con el siguiente paso), cargando, error con salida, texto largo y pantalla chica.
El foco con teclado es un contorno de 3 px petróleo (crema sobre petróleo-noche) y nada lo quita.

## 5. Armazón y marcos

- **App** (`(app)/MarcoFlujo.tsx`, panel en `plataforma/MarcoPlataforma.tsx`): menú lateral petróleo-noche que se queda
  a la vista, un ícono de lucide por entrada (`componentes/armazon/IconoArmazon.tsx`, se piden por nombre) y marcador
  ámbar en la entrada activa. La cabecera presenta la empresa con la insignia del plan y, aparte, la persona y su rol.
  En 860 px o menos el menú es un panel que se abre con el botón y esos datos van a su pie.
- La columna del contenido es `.app > .principal`; no la confundas con `.tarjeta.principal`.
- **Acceso** (`componentes/armazon/MarcoAcceso.tsx`): fondo, logo y pie legal. Por defecto la página va en una hoja
  angosta (420 px) sobre la franja petróleo-noche. Si la página usa `MarcoAlta` (clase raíz exactamente `marco-alta`),
  el marco suelta la hoja y la franja, y el ancho sube a 1120 px: la página no cambia nada, lo decide `:has(.marco-alta)`.
- **Páginas públicas**: cabecera petróleo-noche con el logo (`componentes/armazon/Marca.tsx`) y texto en `.legal`.

## 6. Piezas con nombre

Están en `apps/web/src/componentes/` (cada una con su CSS al lado) y se miran en local en `/dev/piezas`: **Etiqueta**
(la de góndola, ámbar con texto oscuro; máximo dos por pantalla; `tamano="grande"` cuando hace de título de lo
destacado), **Globo de Abastín** (`abastin/GloboAbastin`: su voz en guía, vacío y carga; no es adorno), **Número de
etiqueta** (cifra clave en `--fuente-marca` con su rótulo) y **Estado vacío** (nunca «0», «—» ni una tabla vacía:
Abastín dice qué falta y hay un botón con el siguiente paso). Una pantalla no copia estas piezas ni pisa su aspecto:
las ubica con un contenedor propio y, sobre una superficie oscura, las adapta con sus variables (`--globo-fondo`,
`--globo-texto`, `--abastin-fondo`). La portada tiene su propio diseño
(`app/portada.css`, todo dentro de `.pt`) y no usa estas piezas.

Íconos: solo `lucide-react`, trazo 1,75, tamaño 20 o 24, con `aria-hidden` cuando acompañan texto. Nunca emoji.

Movimiento: solo CSS y apagado con `prefers-reduced-motion`. Un momento orquestado por superficie; nada de
aparecer-y-subir en cada sección ni transiciones en cada tarjeta.

## 7. Lo que no se hace

Degradados decorativos, vidrio esmerilado, brillos; todo centrado; grillas de tarjetas idénticas ícono-título-frase;
emoji como íconos; rótulos en MAYÚSCULAS espaciadas sobre cada título; una sola palabra del titular en otro color o en
cursiva; flechas pegadas al texto de botones o enlaces; metadatos unidos con puntos medios; sombras grises blandas
bajo todo; números, testimonios, logos de clientes o casos inventados; lorem ipsum.

## 8. Textos

- Español de Chile, simple, de tú. Frases cortas, sin jerga técnica: en palabras del dueño.
- Los botones dicen lo que pasa y la misma acción conserva su nombre en todo el recorrido.
- Abastín es «tu comprador digital», no «asistente de IA». No se muestran topes en dólares ni detalles internos.
- Toda cifra que no sea del cliente lleva la etiqueta «Ejemplo». No se inventan testimonios, clientes ni estadísticas.
- Los errores dicen qué pasó y cómo seguir. Un vacío es una invitación a actuar.
- Hay tres planes y nada más: Gratis para siempre, Premium y Corporativo. Nunca una «prueba de Premium».

## 9. Reglas técnicas

- Sin atributos `style` (la política de seguridad solo admite estilos de archivo). Sin dependencias nuevas.
- `maqueta.css` y `plataforma.css` no vuelven a declarar tokens ni componentes base: `globals.css` es la única fuente.
- Zonas de toque de 44 px, etiquetas en todos los campos, nunca desplazamiento horizontal. Se revisa a 320, 390, 768
  y 1440 px, mirando la pantalla de verdad.
