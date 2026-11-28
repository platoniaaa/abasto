# Temporadas y fechas especiales (27-11-2026)

Decisión del fundador del 26-11 (02-DECISIONES): peak por mes en productos de todo el año (ej. pipeño en septiembre);
calendario chileno editable; comprar antes y no sobrecomprar después; Abastín pregunta; dato declarado si hay menos de
12 meses. Va además la columna opcional «Temporada» en la planilla de productos.

Lo que ya existe y no cambia: el producto **puramente estacional** declarado (`es_estacional_declarado`, RF-MOT-045 y
Paso 3, RF-MOT-084: ≥ 60 % de la venta en 4 meses seguidos). Un producto estacional confirmado no usa los meses fuertes.

Regla de siempre: **el motor calcula, Abastín solo conversa**. Abastín no calcula factores ni fechas: repite lo que trae
la fila del motor o la herramienta.

## 1. Calendario de fechas especiales

- El motor trae el calendario de Chile por defecto (`abasto_motor.temporada_alta.FECHAS_ESPECIALES_CHILE`), por **mes**
  (la decisión es «peak por mes»): Vuelta a clases (marzo), Semana Santa (móvil: el mes de su Viernes Santo, abril en 2026 y
  marzo en 2027), Día de la Madre (mayo), Día del Padre
  (junio), Vacaciones de invierno (julio), Fiestas Patrias (septiembre), Halloween (octubre), Navidad y Año Nuevo
  (diciembre).
- Cada empresa lo puede editar: cambiar el mes, el nombre, quitar o agregar fechas propias (máximo 30, nombre de 1 a 60
  caracteres, sin repetir nombre). Se guarda la lista completa en `empresa.fechas_especiales` (jsonb); nulo = el de Chile.
  «Volver al de Chile» deja el nulo.
- API: `GET /api/v1/fechas-especiales` (`motor.ver`) y `PUT /api/v1/fechas-especiales` (`motor.editar`: Administrador y
  soporte LE; el Comprador la ve). `PUT` pide `If-Match` con la revisión de la empresa. Cada cambio queda en auditoría
  (`empresa.fechas_especiales_cambiadas`, antes y después).
- Las fechas sirven para nombrar los meses fuertes («septiembre, Fiestas Patrias»), para marcar productos por fecha y para
  que Abastín pregunte por la próxima fecha. **Un producto marcado con una fecha la guarda por nombre** y sigue a la fecha si
  la empresa le cambia el mes (desde el próximo cálculo); un producto marcado por mes no cambia.
- No se puede quitar ni renombrar (ni volver al de Chile si la deja fuera) una fecha que algún producto tiene marcada: 422
  con qué hacer. Así ningún producto deja de comprarse antes sin que nadie lo decida.
- Semana Santa es la única fecha móvil (`movil: "semana_santa"`); en pantalla dice «marzo o abril, según el año».

## 2. Marca del producto

- `producto.fechas_alta text[]` (revisión d4f6a8c0e2b4): fechas del calendario marcadas, por nombre; el PATCH las valida
  contra el calendario (422 si no está) y las guarda con el nombre del calendario.
- `producto.meses_alta smallint[]` (meses fuertes 1 a 12, vacío por defecto) y `producto.factor_alta_declarado numeric`
  (cuántas veces vende en un mes fuerte respecto de un mes normal; 1,1 a 10; nulo = no lo dijo).
- `PATCH /api/v1/productos/{id}` acepta además `meses_alta` y `factor_alta_declarado` (todos los campos opcionales, al
  menos uno). Mismo permiso que hoy (`productos.editar`) y misma auditoría `producto.temporada_cambiada` con antes y después.

## 3. Planilla de productos: columna opcional «Temporada»

Alias: temporada, de temporada, estacional, es estacional, meses fuertes, temporada alta, peak.

| Celda | Resultado |
|---|---|
| vacía o sin columna | queda lo que tenía |
| «Sí» | se vende solo en una temporada (`es_estacional_declarado`), sin meses fuertes |
| «No» | ni estacional ni meses fuertes |
| meses o fechas: «sep», «septiembre, diciembre», «9», «Fiestas Patrias» | se vende todo el año y sube en esos meses (las fechas quedan por nombre) |
| con cuánto sube: «sep x2», «Fiestas Patrias x 1,5» | además el factor declarado |

Una palabra que no se entiende es error de esa fila, con un mensaje que dice qué escribir. Los nombres se buscan en el
calendario de la empresa (sin tildes ni mayúsculas). Cada producto cuya marca cambia deja una fila de auditoría
`producto.temporada_cambiada` con antes y después.

## 4. Motor: meses fuertes (`abasto_motor.temporada_alta`)

Solo para productos **no** estacionales y en los Pasos 7 u 8 (reposición con fórmula). Los Pasos 1 a 6 no cambian.

- **Medido (12 meses o más de historia):** para el mes m de los últimos 12 meses cerrados, base = mediana de la demanda
  por día hábil de los otros meses de esos 12 (sin meses censurados ni meses fuertes declarados);
  `k_m = (x_m / H_m) / base`, con la venta sin recortar del mes.
  - La probabilidad de ver esa venta sin alza se mide con una binomial negativa BN(base × H_m; φ), con Var = μ + φ μ²: φ
    sale de cuánto varían los otros meses (sin el mes medido ni los marcados) más allá de Poisson, por momentos y por 2
    (con 11 meses φ se queda corta por azar). Sin variación extra es la de Poisson.
  - φ no cuenta los meses altos que ya son un alza clara frente a los de más abajo (hasta 3, cola BN ≤ 0,00001, quedan
    al menos 6): una segunda alza sin marcar (Fiestas Patrias y Navidad) no tapa la primera. Revisión del 28-11: sin esto,
    con septiembre x3 y diciembre x3 ninguno se preguntaba.
  - Tampoco cuenta los meses bajos que ya son una baja clara frente a los de más arriba (hasta 3, cola inferior BN ≤ 0,0001;
    con los altos, quedan al menos 6): la temporada baja (enero y febrero de vacaciones) no tapa las alzas. Las alzas se
    miden primero sin los meses más bajos y luego se repite hasta que no cambia. Revisión del 28-11 (ronda 3): con enero y
    febrero x0,3, septiembre x3 y diciembre x3, septiembre se preguntaba en 0 a 3 de 40 productos; ahora en 33 a 38.
  - Con φ < 1e-8 se usa Poisson (con φ casi cero la binomial negativa pierde la precisión).
  - Marcado, `k_m ≥ 1,2` y P(X ≥ x_m | BN) ≤ 0,05 → se usa `k_m` (tope 4 para comprar antes).
  - Marcado y no se cumple → no se usa; bandera `TEMPORADA_ALTA_NO_VALIDADA` (un alza de puro ruido no compra de más).
  - No marcado, `k_m ≥ 1,5`, venta en al menos 8 de los otros 11 meses, al menos 5 unidades sobre lo normal,
    P(X ≥ x_m | BN) ≤ 0,0002 con la base = máx(mediana, promedio) de los otros meses y, si está, el mismo mes
    del año anterior también ≥ 1,2 × base → bandera `TEMPORADA_ALTA_CANDIDATA` (Abastín pregunta; no cambia la cantidad
    hasta que la persona lo confirme). Con venta plana Poisson de 0,05 a 3 por día salió 1 de 1.200 productos. Con venta
    plana que varía entre meses (lognormal sd 0,3) o entre días (gamma de forma 0,5 o 1), a 1, 3 o 10 por día, salen 0 a 2
    de 60 por caso (con Poisson eran 11 a 23); el precio es menos potencia con esa variación: septiembre x3 a 3 por día se
    pregunta en 12 a 20 de 40 (marcado, se usa en 38 de 40).
- **Declarado (menos de 12 meses, o el mes no se puede medir):** con factor declarado se usa ese factor (tope 4), bandera
  `TEMPORADA_ALTA_DECLARADA`; sin factor no se usa y la bandera `TEMPORADA_ALTA_SIN_FACTOR` pide el dato.
- **No sobrecomprar después:** la DD base saca el alza de los meses fuertes que caen en la ventana de la media (y de la
  σ): ese mes cuenta como `mín(DD_m; (x_m / H_m) / descuento)`. El descuento es `k_m` **sin tope** (medido) o, con lo
  declarado, el alza que se vio ese mes contra los otros (al menos 3); el factor declarado solo si el mes todavía no se vio.
  Marcar un mes nunca deja la DD base por sobre la de no marcarlo.
- **Comprar antes:** la DD del pedido es el promedio, en los días hábiles de [D + 1; D + PI], de `DD base × k` del mes de
  cada día (k = 1 fuera de los meses fuertes). Cuando el intervalo toca el mes fuerte, sube; cuando ya pasó, vuelve a la
  base.
- La fila lleva `temporada_alta` (meses con factor, fuente y nombre de la fecha, DD base, DD del pedido) y un paso de
  explicación «Fechas especiales».

## 5. Abastín pregunta

- Herramienta `ver_preguntas_temporada`: de la última corrida, los productos con `TEMPORADA_ALTA_CANDIDATA`,
  `TEMPORADA_ALTA_SIN_FACTOR` o `TEMPORADA_ALTA_NO_VALIDADA`, con el texto de pregunta que arma el motor, y la próxima
  fecha especial del calendario de la empresa.
- Instrucción: pregunta un producto por mensaje con el texto tal cual; no calcula factores; para marcar, la persona usa
  la tarjeta «Meses fuertes» del detalle de la sugerencia (va en todo producto que no es de temporada, con o sin bandera)
  o la planilla.

## 6. Decisiones tomadas por Claude (lo más seguro)

- Granularidad mensual para todo (la decisión dice peak por mes); Semana Santa es móvil (mes del Viernes Santo).
- Candidato solo con 12 meses, venta regular y una prueba de significancia estricta: preguntar de más cansa y lleva a
  confirmar ruido; perderse un alza chica deja la compra como hoy.
- El tope de 4 limita solo lo que se compra antes; lo que se descuenta después no lleva tope.
- No se puede quitar del calendario una fecha en uso (en vez de dejar productos sin su marca en silencio).
- Sin factor declarado y sin un año de datos no se inventa un alza: se pregunta.
- Tope del factor en 4 y validación mínima de 1,2 para no sobrecomprar por ruido.
- La columna de la planilla sigue la regla de las otras marcas (no se distingue el rol del que sube; RF-DAT-011.CA8
  sigue pendiente para todas las marcas).
