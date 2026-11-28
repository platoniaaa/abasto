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
  (la decisión es «peak por mes»): Vuelta a clases (marzo), Semana Santa (abril), Día de la Madre (mayo), Día del Padre
  (junio), Vacaciones de invierno (julio), Fiestas Patrias (septiembre), Halloween (octubre), Navidad y Año Nuevo
  (diciembre).
- Cada empresa lo puede editar: cambiar el mes, el nombre, quitar o agregar fechas propias (máximo 30, nombre de 1 a 60
  caracteres, sin repetir nombre). Se guarda la lista completa en `empresa.fechas_especiales` (jsonb); nulo = el de Chile.
  «Volver al de Chile» deja el nulo.
- API: `GET /api/v1/fechas-especiales` (`motor.ver`) y `PUT /api/v1/fechas-especiales` (`motor.editar`: Administrador y
  soporte LE; el Comprador la ve). `PUT` pide `If-Match` con la revisión de la empresa. Cada cambio queda en auditoría
  (`empresa.fechas_especiales_cambiadas`, antes y después).
- Las fechas sirven para nombrar los meses fuertes («septiembre, Fiestas Patrias»), para leer la planilla («Fiestas
  Patrias» = septiembre) y para que Abastín pregunte por la próxima fecha.

## 2. Marca del producto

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
| meses o fechas: «sep», «septiembre, diciembre», «9», «Fiestas Patrias» | se vende todo el año y sube en esos meses |
| con cuánto sube: «sep x2», «Fiestas Patrias x 1,5» | además el factor declarado |

Una palabra que no se entiende es error de esa fila, con un mensaje que dice qué escribir. Los nombres se buscan en el
calendario de la empresa (sin tildes ni mayúsculas). Cada producto cuya marca cambia deja una fila de auditoría
`producto.temporada_cambiada` con antes y después.

## 4. Motor: meses fuertes (`abasto_motor.temporada_alta`)

Solo para productos **no** estacionales y en los Pasos 7 u 8 (reposición con fórmula). Los Pasos 1 a 6 no cambian.

- **Medido (12 meses o más de historia):** para el mes m de los últimos 12 meses cerrados, base = mediana de la demanda
  por día hábil de los otros meses de esos 12 (sin meses censurados ni meses fuertes declarados);
  `k_m = (x_m / H_m) / base`, con la venta sin recortar del mes.
  - Declarado y `k_m ≥ 1,2` → se usa `k_m` (tope 4).
  - Declarado y `k_m < 1,2` → no se usa; bandera `TEMPORADA_ALTA_NO_VALIDADA`.
  - No declarado, `k_m ≥ 1,5` y venta en al menos 8 de los otros 11 meses → bandera `TEMPORADA_ALTA_CANDIDATA` (Abastín
    pregunta; no cambia la cantidad hasta que la persona lo confirme).
- **Declarado (menos de 12 meses, o el mes no se puede medir):** con factor declarado se usa ese factor (tope 4), bandera
  `TEMPORADA_ALTA_DECLARADA`; sin factor no se usa y la bandera `TEMPORADA_ALTA_SIN_FACTOR` pide el dato.
- **No sobrecomprar después:** la DD base saca el alza de los meses fuertes que caen en la ventana de la media (y de la
  σ): ese mes cuenta como `(x_m / H_m) / k_m`.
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
  el botón del detalle del producto o la planilla.

## 6. Decisiones tomadas por Claude (lo más seguro)

- Granularidad mensual para todo (la decisión dice peak por mes); Semana Santa queda en abril y la empresa la cambia.
- Candidato solo con 12 meses y venta regular; nunca se aplica un alza que nadie confirmó.
- Sin factor declarado y sin un año de datos no se inventa un alza: se pregunta.
- Tope del factor en 4 y validación mínima de 1,2 para no sobrecomprar por ruido.
- La columna de la planilla sigue la regla de las otras marcas (no se distingue el rol del que sube; RF-DAT-011.CA8
  sigue pendiente para todas las marcas).
