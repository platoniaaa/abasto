# Abasto · Requerimientos 00: convenciones, glosario y contratos comunes

> Versión 2 · 01-11-2026 · Estado: vigente. Conciliada con los pedidos de los capítulos 01 a 07 (entidades, campos, estados, claves, eventos y tipos de propuesta). Donde un capítulo usa otro nombre para lo mismo, rige el nombre de este archivo y el capítulo lo cambia.
> Dueño: editor jefe. Este archivo es un contrato: un autor que necesite cambiarlo lo pide al editor jefe y no lo resuelve por su cuenta en su capítulo.

## 0. Reglas de oro

1. **Un concepto, un dueño.** Cada tema se especifica en un solo archivo (§1.2). Los demás lo citan por ID y no lo repiten.
2. **Las decisiones del fundador son vinculantes** ([ESP]). Si la investigación sugiere otra cosa, se anota en "Decisiones abiertas" del capítulo y no se cambia la decisión.
3. **Ningún número suelto.** Todo umbral o valor por defecto se nombra por su clave de §8. Si falta uno, se pide su alta en §8.
4. **Todo plazo y ciclo va en días hábiles** del calendario de la empresa y de la sucursal. Una duración en días corridos lo dice en su nombre.
5. **Dinero en CLP sin IVA y cantidades en unidades base**, salvo que el nombre diga lo contrario (§3).
6. **Nombres de dominio en español snake_case sin tildes** (`empresa_id`). En el texto, los términos técnicos van en español; el inglés queda solo para nombres de código, bibliotecas y servicios (§3).
7. **Criterios de aceptación en EARS** (§2.3), cada uno comprobable por una prueba o en una demo.
8. **No inventar decisiones.** Lo que no decidió el fundador va marcado [PROPUESTA], usa el valor de §8 o §11 y se lista en "Decisiones abiertas".
9. **Nada del prototipo salvo su conocimiento.** Nunca se escriben el nombre de su empresa ficticia, sus marcas ni sus personas, ni secretos, credenciales o datos de clientes.
10. **Toda afirmación técnica lleva fuente** (§1.5).

---

## 1. Cómo leer los documentos

### 1.1 Jerarquía de fuentes

| Orden | Fuente | Rol |
|---|---|---|
| 1 | Spec maestro [ESP] | Decisiones aprobadas por el fundador. Prevalece sobre todo |
| 2 | Este archivo (00) | Nombres, entidades, estados, umbrales, permisos, propiedad e interfaces. Prevalece sobre los capítulos |
| 3 | Capítulo dueño del tema | Requisitos con ID |
| 4 | Referencias | [EXP] y [PMC] están verificadas. [PIF] y [PMD] no fueron revisadas: un detalle tomado de ellas se comprueba en el código del prototipo y se cita también la ruta `A:` o `B:` |

Si un capítulo contradice a una fuente de orden superior, se corrige el capítulo.

### 1.2 Mapa de archivos y propiedad

Todos los capítulos están en `docs/requerimientos/`. El spec maestro está en `docs/superpowers/specs/2026-10-31-abasto-requerimientos-design.md` (creado por el editor jefe el 01-11-2026 con las decisiones aprobadas del fundador). Sus secciones llevan los nombres que usan las citas [ESP …]: Producto, Planes, Roles, Recorrido, Motor, Arquitectura, Etapas, Método e Índice.

| Archivo | Prefijos | Es dueño de | No incluye (lo remite a) |
|---|---|---|---|
| Spec maestro | — | Decisiones del fundador, visión de conjunto e índice de capítulos. No lleva requisitos con ID | Todo detalle (capítulos) |
| `00-convenciones-y-glosario.md` | — | Formato de requisitos, nombres y unidades, glosario, lista canónica de entidades, máquinas de estado, matriz plan × función, umbrales por defecto, matriz de roles, interfaces | Reglas de negocio detalladas, columnas físicas y rutas finales |
| `01-plataforma-y-planes.md` | PLAT, ADM | Registro e inicio de sesión (flujo), empresa y sus estados, sucursales y rol de bodega central, usuarios, invitaciones, roles y permisos detallados, 2FA (cuándo se exige), planes, límites y su verificación, cambio de plan, solicitud de plan de pago, panel del fundador, alertas de plataforma, suspensión y borrado (flujo), acceso de soporte (flujo), mecanismo de avisos, cobro en línea y factura (E4) | Técnica de autenticación, RLS y borrado (06) |
| `02-datos-y-cargas.md` | DAT | Maestros (producto, proveedor, producto × proveedor, códigos equivalentes, calendario, feriados, días de pedido, rutas de traslado), tipos de archivo y campos canónicos, carga inicial y diaria, reconocimiento y confirmación de columnas, validación por fila y catálogo de errores de carga, controles de archivo y cuarentena, mapeo de documentos, comprometido, carga de OC y recepciones externas, conectores (E2) | Cálculos sobre los datos (03); herramienta de Abastin (05) |
| `03-motor-de-calculo.md` | MOT | Orden del cálculo, depuración de demanda, censura, winsorización, días hábiles, plazos, posición de inventario, segmentación (tres ejes, crítico, histéresis, cortes y vista previa), catálogo de modos y fórmulas, jerarquía de políticas, árbol Pasos 0 a 15 (16 en E4), nivel de servicio, Poisson, redondeo, relleno del monto mínimo, red (escalón, reparto, traslados sugeridos), semáforo de confianza, catálogo de motivos y banderas, estructura y plantillas de la explicación, configuración versionada, corrida (disparo, reintento, último cálculo bueno), detección de recepciones inferidas, ventas especiales, estacionales y reemplazos, equivalencia con el prototipo y casos dorados, mejoras del motor (E4) | Pantallas (04), conversación (05), tiempos de cómputo (06) |
| `04-sugerencias-compras-e-indicadores.md` | SUG, COM, TRA, IND | Pantallas y reglas de sugerencias (resumen, lista, filtros, detalle), ajuste manual y regla recurrente, armado de OC por proveedor, aprobación, envío (PDF, Excel, correo), recepción, cierre, anulación y atraso, documento de traslado, tablero de 7 indicadores e insignia de salud, línea base, modo sombra, adherencia | Cálculo del sugerido, del reparto y de las recepciones inferidas (03) |
| `05-abastin.md` | ABA | Reglas de conducta de Abastin, onboarding conversacional y formulario común equivalente, preguntas, enseñanza con datos propios, catálogo de herramientas (lectura y propuesta), mecanismo de propuestas y confirmación, asesor permanente y sus avisos (Pago), medición de consumo y comportamiento al llegar al tope, canales WhatsApp y Teams (E3) | Reglas de recomendación y números (03); valores de los topes (01) |
| `06-arquitectura-seguridad-y-rnf.md` | ARQ, SEG, OPS, PRU | Piezas y despliegue, monorepo y versiones, RLS y usuario de base sin bypass, contexto de empresa en el servidor, Better Auth, almacenamiento privado, cola y trabajador, reintentos técnicos, correo transaccional, monitoreo, respaldos, privacidad y Ley 21.719, registro de auditoría, seguridad de Abastin, rendimiento y capacidad, costos, ambientes, pruebas de aislamiento y recorridos completos, puertas de publicación | Qué se audita y qué se avisa (cada capítulo); método de trabajo (08) |
| `07-modelo-de-datos-y-api.md` | BD, API | Modelo físico de todas las entidades de §5 (tablas, columnas, tipos, claves, unicidad, índices, política RLS por tabla), migraciones, contrato de la API (rutas, métodos, esquemas, errores, paginación, idempotencia), contratos de los trabajos en cola, correspondencia Better Auth ↔ dominio | Reglas de negocio (capítulos 01 a 05) |
| `08-etapas-y-construccion.md` | ETP, MET | Alcance por etapa (lista de IDs), bloques y orden de construcción, criterios de cierre y demo, método (agentes en paralelo, TDD, revisión, unión en verde), uso de los ambientes en el proceso, cuentas que crea el fundador, validación de mercado | Contenido de los requisitos (sus dueños) |

**Fronteras que suelen confundirse** (resueltas aquí):

| Tema | Dueño | Los demás |
|---|---|---|
| Árbol Pasos 0 a 15 | 03 (reglas y números) | 05 conversa y pregunta; 04 muestra |
| Explicación de cada número | 03 (estructura y plantillas por paso) | 04 la muestra en pantalla; 05 la usa en el chat |
| Comparación de opciones del onboarding | 03 (simulación por opción) | 05 la presenta |
| Reconocimiento de columnas | 02 (flujo, campos canónicos, reglas deterministas, confirmación) | 05 (herramienta que propone el mapeo) |
| Recepción inferida | 03 (detección) | 04 (confirmación y efecto en la OC) |
| Venta especial, estacional, reemplazo de código | 03 (detección), 02 (dato y marca) | 05 (propuesta y confirmación) |
| Calendario y feriados | 02 (datos y edición) | 03 (cálculo en días hábiles) |
| Sucursal y bodega central | 01 (alta y rol) | 02 (parámetros de ruta), 03 (uso en la red) |
| Límites del plan | 01 (valores y verificación) | 02 (al exceder productos), 05 (al llegar al tope de IA) |
| Pantallas de configuración | Dueño de la entidad: 01 (empresa, sucursales, usuarios), 02 (maestros, calendario), 03 (motor, políticas, cortes y su vista previa) | 05 explica y propone cambios |
| Auditoría | 06 (mecanismo y retención) | Cada capítulo lista sus acciones auditadas |
| Avisos | 01 (mecanismo, bandeja, correo, preferencias) | Cada capítulo define su evento (§10.3) |
| Tiempos, volúmenes y capacidad | 06 | Nadie más fija tiempos |
| Correo de la OC al proveedor | 04 (contenido y flujo) | 06 (envío técnico) |
| Borrado de la empresa | 01 (flujo y estados) | 06 (exigencias legales, técnica, respaldos) |
| Acceso de soporte | 01 (flujo y estados) | 06 (aplicación en RLS y auditoría) |
| Pruebas | 03 (casos dorados y equivalencia con el prototipo) | 06 (aislamiento, recorridos, puertas); 08 (TDD) |
| Ambientes | 06 (definición) | 08 (cuándo se promueve) |

### 1.3 Plantilla de capítulo

```
# NN · Título
> Versión · fecha · dueño · estado
## 1. Alcance (qué cubre y qué no, con remisión al dueño)
## 2. Decisiones que aplica (citas [ESP])
## 3. Requisitos funcionales (RF-…, agrupados por tema)
## 4. Requisitos no funcionales propios (RNF-…, solo los específicos del módulo)
## 5. Datos que usa y produce (entidades de §5 de 00; campos funcionales nuevos)
## 6. Interfaces (qué define y qué consume, con IDs)
## 7. Auditoría y avisos (acciones auditadas; eventos emitidos)
## 8. Decisiones abiertas y propuestas
## 9. Trazabilidad (decisión del fundador → IDs que la cumplen)
```

### 1.4 Marcas en el texto

| Marca | Uso |
|---|---|
| **debe** | Obligatorio. Es el único verbo modal de los criterios |
| **puede** | Permitido u opcional |
| [PROPUESTA] | Valor o comportamiento que no decidió el fundador; va también en "Decisiones abiertas" |
| [PENDIENTE: …] | Falta un dato o una decisión; dice a quién se le pregunta |
| [E2], [E3], [E4] | Parte de un texto que llega en una etapa posterior a la del requisito |

### 1.5 Códigos de fuentes

| Código | Documento | Forma de cita |
|---|---|---|
| ESP | Spec maestro | [ESP Planes], [ESP Motor] (por nombre de sección: Producto, Planes, Roles, Recorrido, Motor, Arquitectura, Etapas, Método, Índice) |
| EXP | `docs/referencia/reposicion-experto.md` (investigación verificada) | [EXP §2.10 Paso 7], [EXP Convenciones] |
| PMC | `docs/referencia/motor-calculo.md` (motor del prototipo, verificado) | [PMC §3.4] |
| PIF | `docs/referencia/inventario-funcional.md` (no revisado) | [PIF §n] + ruta de código comprobada |
| PMD | `docs/referencia/modelo-datos.md` (no revisado) | [PMD §n] + ruta de código comprobada |
| A:, B: | Código del prototipo, bajo `apps/api/src/` de cada repositorio, o desde la raíz del repositorio si la ruta empieza con `apps/web/` | [B:motor/lead_time.py:203-226], [A:apps/web/src/…] |
| CLA | Referencia de la API de Claude (skill claude-api), con fecha de consulta. Los precios y modelos citados así se verifican contra la página vigente antes de usarlos en producción | [CLA] |
| DOC | Documentación pública de un proveedor, con identificador listado en 06 §1.1, que es la lista única de códigos DOC: DOC-SUPA-… (precios, conexión, respaldos, regiones, Data API, archivos, PG17, subida, pgaudit), DOC-VERCEL-…, DOC-RENDER-…, DOC-BA-… (JWT, 2FA, admin, organización, sesión, tasa), DOC-ANT-PRECIOS, DOC-RESEND-PRECIOS, DOC-SENTRY-PRECIOS, DOC-SENTRY-PY, DOC-GH-PRECIOS, DOC-PROC, DOC-XLSXWRITER, DOC-REPORTLAB, DOC-RFC6266 y DOC-AWS-S3. Un código nuevo se da de alta en 06 §1.1 | [DOC-BA-JWT] |
| REG | Registros de paquetes y de versiones (npm, PyPI, endoflife.date), con fecha de consulta | [REG] |
| LEY | Norma legal | [LEY 21.719 art. n] |
| ID | Otro requisito | RF-MOT-012, RF-COM-020.CA3 |

---

## 2. Formato de requisitos

### 2.1 IDs y prefijos

- Funcional: `RF-<MOD>-NNN`. No funcional: `RNF-<MOD>-NNN`.
- NNN tiene tres dígitos, parte en 001 y es correlativo por prefijo y tipo. Se permiten saltos. Un ID nunca se reutiliza: un requisito eliminado queda con su ID y la marca "Retirado".
- Un criterio se cita como `<ID>.CA<n>` (por ejemplo, RF-COM-020.CA3).
- Cada prefijo pertenece a un solo archivo, así que los autores en paralelo no chocan.

| Prefijo | Ámbito | Archivo |
|---|---|---|
| PLAT | Registro, empresa, sucursales, usuarios, invitaciones, roles, planes, límites, avisos, cobro (E4) | 01 |
| ADM | Panel del fundador, solicitudes de plan de pago, activación, suspensión, alertas de plataforma, acceso de soporte | 01 |
| DAT | Maestros, calendario, cargas, mapeo, validación, cuarentena, documentos, conectores (E2) | 02 |
| MOT | Motor de cálculo | 03 |
| SUG | Sugerencias, ajustes manuales, reglas recurrentes | 04 |
| COM | Órdenes de compra y recepciones | 04 |
| TRA | Traslados | 04 |
| IND | Indicadores, línea base, modo sombra, adherencia | 04 |
| ABA | Abastin | 05 |
| ARQ | Arquitectura, piezas, despliegue | 06 |
| SEG | Seguridad, aislamiento, privacidad, auditoría | 06 |
| OPS | Operación: monitoreo, respaldos, fallas, rendimiento, costos, ambientes | 06 |
| PRU | Pruebas transversales y puertas de publicación | 06 |
| BD | Modelo de datos | 07 |
| API | API y contratos de trabajos | 07 |
| ETP | Entregables por etapa | 08 |
| MET | Método de construcción, cuentas, validación de mercado | 08 |

Un requisito no funcional va en el capítulo del módulo solo si es específico de él (por ejemplo, determinismo del motor: RNF-MOT). Lo transversal (tiempos, disponibilidad, seguridad) va solo en 06.

### 2.2 Campos

| Campo | Obligatorio | Contenido |
|---|---|---|
| ID | Sí | Según §2.1 |
| Título | Sí | Hasta 10 palabras, sustantivo y acción |
| Etapa | Sí | 1, 2, 3 o 4: etapa en que se entrega. Es la fuente para 08 |
| Plan | Sí | Gratis, Pago o Ambos. Para requisitos de plataforma (panel del fundador, infraestructura) se usa Ambos. Si la función se comporta distinto por plan, va Ambos y la diferencia se escribe con "Donde" |
| Descripción | Sí | 2 a 5 líneas: qué hace y para qué. No repite los criterios |
| Criterios de aceptación | Sí | Lista numerada CA1, CA2… en EARS (§2.3). Máximo 8; si hay más, se divide el requisito |
| Fuentes | Sí | Al menos una, con los códigos de §1.5 |
| Relacionados | No | IDs, entidades (§5), estados (§6), claves de umbral (§8), eventos (§10.3) |

### 2.3 EARS en español

El sujeto es siempre el sistema: **Abasto** (la plataforma vista por el usuario), **el motor**, **Abastin**, **la API**, **el trabajador** o **el panel de plataforma**. Lo que hace una persona es un disparador, nunca el sujeto obligado ("el usuario debe…" no se usa).

| Patrón | Plantilla | Ejemplo |
|---|---|---|
| Ubicuo | `<sistema> debe <respuesta>.` | Abasto debe mostrar todo monto en CLP sin IVA. |
| Por evento | `Cuando <disparador>, <sistema> debe <respuesta>.` | Cuando termina un envío con al menos una carga aceptada, el trabajador debe encolar una corrida del motor de la empresa. |
| Por estado | `Mientras <estado>, <sistema> debe <respuesta>.` | Mientras una empresa esté suspendida, Abasto debe rechazar el inicio de sesión de sus usuarios con un aviso de contacto. |
| No deseado | `Si <condición no deseada>, entonces <sistema> debe <respuesta>.` | Si una corrida falla, entonces Abasto debe seguir mostrando el último cálculo bueno con su fecha. |
| Opcional | `Donde <función, plan o configuración>, <sistema> debe <respuesta>.` | Donde la empresa tenga bodega central, el motor debe calcular la compra de la central por escalón. |
| Compuesto | `Donde …, mientras …, cuando …, <sistema> debe …` (en ese orden) o `Mientras …, si …, entonces …` | Donde la empresa tenga plan Pago, cuando un proveedor demore más de lo declarado, Abastin debe avisar al Comprador. |

### 2.4 Reglas de redacción

1. Un requisito es una capacidad. Un criterio es una conducta observable con entrada, acción y resultado.
2. Los números salen de §8 por su clave, con el valor por defecto entre paréntesis si ayuda: "máx(`oc_gracia_min_dias_habiles` (3); `oc_gracia_fraccion_plazo` (0,2) × L)".
3. Prohibidos los adjetivos sin medida (rápido, fácil, intuitivo, robusto). Los tiempos los fija solo 06.
4. Las fórmulas llevan unidades entre corchetes y usan los símbolos de [EXP Convenciones].
5. Si la regla es de otro capítulo, se cita su ID. Si el ID aún no existe, se cita "[03, plazo vigente]" y se anota en la sección de interfaces del capítulo.
6. Todo requisito que carga, calcula, envía o cobra trae al menos un criterio "Si … entonces" para la falla.
7. Los roles se nombran como en §9. El detalle de permisos lo tiene 01.
8. Los textos para el usuario que importan (avisos, explicaciones) se escriben entre comillas y cumplen §3.7.

### 2.5 Ejemplo completo (normativo)

Este requisito es real: 04 lo incluye tal cual, con este ID.

#### RF-COM-020 · Marca de atraso en líneas de orden de compra

- **Etapa:** 1 · **Plan:** Ambos
- **Descripción:** una línea de OC con saldo pendiente que pasó su fecha esperada más la gracia queda marcada como atrasada. La marca no cambia el estado de la OC ni saca el saldo del tránsito: avisa para que el Comprador confirme una fecha nueva con el proveedor o cierre el saldo. Así una OC atrasada nunca deja de contar en silencio (doble compra) ni sigue contando sin que nadie lo sepa (stock fantasma).
- **Criterios de aceptación:**
  1. **CA1 (ubicuo).** Abasto debe calcular la fecha esperada de cada línea de una OC en estado `enviada` o `recepcion_parcial` como la fecha confirmada por el proveedor, si existe, o si no como la fecha de envío más el plazo L vigente del proveedor para la sucursal de destino [03, plazo vigente], contando días hábiles del calendario de esa sucursal.
  2. **CA2 (por evento).** Cuando termina con éxito una corrida del motor, Abasto debe marcar como atrasada toda línea con saldo > 0 cuya fecha esperada más máx(`oc_gracia_min_dias_habiles`; `oc_gracia_fraccion_plazo` × L) días hábiles sea anterior a la fecha de datos de la corrida, y debe marcar la OC como atrasada si al menos una de sus líneas lo está.
  3. **CA3 (por estado).** Mientras una línea esté atrasada y su OC no esté `cerrada`, `cerrada_con_faltante` ni `anulada`, el motor debe seguir contando su saldo como tránsito en la posición de inventario.
  4. **CA4 (por evento).** Cuando una línea pasa a atrasada, Abasto debe emitir el evento `oc.atrasada` una sola vez por línea y avisar a los Compradores y Administradores de la empresa y a los Encargados de la sucursal de destino.
  5. **CA5 (no deseado).** Si el Comprador registra una fecha confirmada posterior a la fecha de datos, entonces Abasto debe recalcular la fecha esperada con ella y quitar la marca de atraso de la línea en la misma operación.
  6. **CA6 (no deseado).** Si la línea recibe su saldo completo o se cierra con faltante, entonces Abasto debe quitar la marca y no volver a emitir `oc.atrasada` para esa línea.
  7. **CA7 (opcional).** Donde la empresa tenga Abastin permanente (plan Pago), Abastin debe crear para el Comprador una propuesta pendiente de confirmación (registrar la fecha confirmada o cerrar el saldo), y no debe cambiar la OC sin esa confirmación.
- **Fuentes:** [ESP Motor] ("órdenes atrasadas avisan"); [EXP Convenciones] (umbral "OC atrasada"); [EXP §7.1]; [EXP §7.2]; [EXP §13.2 punto 12]; [PMC §4] (`transito_nacional_dias` y `transito_importado_dias`: ventanas fijas del prototipo).
- **Relacionados:** máquina de estados de la OC (§6.1); claves `oc_gracia_min_dias_habiles` y `oc_gracia_fraccion_plazo` (§8.1); entidades `orden_compra_linea` y `propuesta` (§5); evento `oc.atrasada` (§10.3). El uso de una línea atrasada como observación censurada al medir el plazo lo define 03.

---

## 3. Nombres, unidades y formatos

### 3.1 Nombres de dominio

Español, snake_case, solo ASCII: sin tildes ni ñ (ñ se escribe n: `dueno`; "año" se escribe `anio`).

| Elemento | Regla | Ejemplo |
|---|---|---|
| Tabla | Sustantivo en singular; la hija lleva el nombre del padre | `orden_compra`, `orden_compra_linea` |
| Clave primaria | `id`, UUID generado en el servidor | `id` |
| Clave foránea | `<tabla>_id`; si hay dos roles, sufijo de rol | `proveedor_id`, `sucursal_origen_id` |
| Empresa | `empresa_id` en toda tabla de negocio. Nunca `tenant_id` | `empresa_id` |
| Código del cliente | `codigo`, texto, único por empresa, nunca clave primaria | `codigo` |
| Booleano | `es_`, `tiene_`, `permite_` | `es_critico`, `es_bodega_central` |
| Fecha de negocio (DATE) | `fecha_<hecho>` | `fecha_envio`, `fecha_datos` |
| Instante (TIMESTAMPTZ) | `<hecho>_en` | `creado_en`, `aprobada_en`, `vence_en` |
| Autor | `<hecho>_por` (usuario_id) | `aprobada_por` |
| Duración en días | Sufijo obligatorio `_dias_habiles` o `_dias_corridos`. Prohibido `_dias` solo | `plazo_dias_habiles`, `sin_movimiento_dias_corridos` |
| Otras duraciones | `_segundos`, `_minutos`, `_horas`, `_semanas`, `_meses`, `_anios` | `soporte_duracion_defecto_horas` |
| Monto | `monto_`, `costo_`, `precio_` con sufijo `_clp`; si incluye IVA, `_con_iva` | `costo_unitario_clp` |
| Cantidad | `cantidad` en unidades base; en unidades de compra, sufijo `_unidades_compra` | `cantidad`, `cantidad_unidades_compra` |
| Fracción | Valor entre 0 y 1; sufijo `_fraccion` si el nombre no lo deja claro | `csl_objetivo` = 0.95 |
| Estado y enumeración | Columna `estado` (o el nombre del eje); valores snake_case en minúscula | `recepcion_parcial` |
| Clases | Excepción: letra mayúscula `A` a `D`; en pantalla F-A…F-D (frecuencia) y V-A…V-C (valor) | `clase_frecuencia = 'B'` |
| Motivo, bandera, error | MAYÚSCULAS_CON_GUION_BAJO | `MOQ_EXCESIVO`, `NO_COMPRAR_CICLO_VIDA` |
| Clave de configuración | snake_case con la unidad en el nombre (§8) | `oc_gracia_min_dias_habiles` |
| Evento de dominio | `<entidad>.<hecho>` | `carga.en_cuarentena`, `corrida.fallida` |
| Acción auditada | `<entidad>.<hecho>` con el hecho en participio (`auditoria.accion`) | `orden_compra.aprobada`, `usuario.2fa_restablecida`, `empresa.eliminada` |
| Ruta de la API | `/api/v1/<recurso_en_plural>`; acciones como subrecurso en infinitivo con POST. La empresa nunca va en la ruta ni en el cuerpo: la fija el servidor desde la sesión. El panel del fundador va bajo `/api/v1/plataforma/` | `POST /api/v1/ordenes_compra/{id}/aprobar` |
| Ruta de página web | kebab-case en español (la ve el usuario) | `/ordenes-compra/123` |
| JSON | Campos snake_case, iguales a la columna canónica | `"fecha_envio": "2026-10-31"` |
| Python (API, motor) | Módulos, funciones y variables snake_case en español; clases PascalCase en español; constantes en mayúsculas | `calcular_posicion_inventario`, `OrdenCompra` |
| TypeScript (web) | Componentes PascalCase y variables camelCase, en español; los campos que vienen de la API conservan snake_case (sin capa de conversión) | `TablaSugerencias`, `totalSugerido`, `linea.cantidad_unidades_compra` |

Excepciones aceptadas a la regla de tipos (nombres ya usados por todos los capítulos): `plan_asignado.desde` y `plan_asignado.hasta` son instantes; `regla_recurrente.proxima_ejecucion` es fecha; `consumo_ia.instante` y `auditoria.instante` son instantes.

**Esquemas y roles de la base (nombres únicos para 06 y 07).** Esquemas: `abasto` (tablas de dominio), `app` (funciones de contexto y de puerta), `better_auth` (tablas de Better Auth) y `procrastinate` (cola de trabajos). Roles: `abasto_owner` (dueño de las tablas), `abasto_migraciones` (`BYPASSRLS`, solo para Alembic, con `SET ROLE abasto_owner`), `abasto_puerta` (`NOLOGIN`, `BYPASSRLS`, dueño solo de las funciones `SECURITY DEFINER` de 07 §3.3.4; hace falta porque, con RLS forzada, `abasto_owner` no ve filas), `abasto_api` (la API), `abasto_worker` (el trabajador), `abasto_auth` (Better Auth) y `abasto_respaldo` (respaldo lógico). `abasto_api` y `abasto_worker` no tienen `BYPASSRLS`. Ya no se usan los nombres `autenticacion`, `cola` ni `abasto_app`. La técnica es de 06 (RF-SEG-002) y la matriz de permisos, de 07 (RF-BD-003).

### 3.2 Términos técnicos en español

En el texto se usa el término en español. El inglés queda solo para nombres de código, bibliotecas y servicios (Procrastinate, Better Auth, Supabase), y para identificadores técnicos que se escriben entre comillas invertidas.

| En el texto | No se escribe |
|---|---|
| trabajador (en segundo plano) | worker |
| cola, trabajo | queue, job |
| reintento, espera entre reintentos | retry, backoff |
| programación (tarea programada) | schedule, cron (salvo el nombre de la herramienta) |
| publicación, publicar | deploy |
| ambiente de pruebas | staging |
| datos iniciales, datos de prueba | seed, fixture |
| migración | migration |
| política RLS, rol de base de datos | policy, role |
| caché, límite de tasa | cache, rate limit |
| registro de errores, trazas | logging, tracing |
| contenedor de archivos, dirección de la API, aviso por web | bucket, endpoint, webhook |
| interruptor de función, chequeo de salud | feature flag, health check |
| integración continua (IC) | CI |

Un término en inglés de uso común en la investigación se escribe una sola vez entre paréntesis, junto al término en español (por ejemplo, "plazo de entrega (lead time)"). "Tenant" no se usa: en el dominio es "empresa".

Las bibliotecas conservan sus nombres. Las tablas de Better Auth (`user`, `session`, `account`, `organization`, `member`, `invitation`, `verification`, `jwks`, `rateLimit` y las de 2FA, como `twoFactor`) no se renombran ni son entidades de dominio: no van en §5. Las crea Better Auth; su clasificación para RLS es de 06 y su correspondencia con el dominio, de 07. Correspondencia fija: `organization` ↔ `empresa` (1 a 1), `member` ↔ `membresia`, `invitation` ↔ `invitacion`, `user` ↔ `usuario`. Si la entidad de dominio es la misma tabla extendida o una tabla enlazada lo decide 07; el significado lo fija este archivo.

### 3.3 Dinero

- Moneda única: CLP. Todo monto es **sin IVA** salvo que su nombre diga `_con_iva`. Los importados se cargan con su costo en CLP (la pyme convierte).
- El IVA solo se calcula para mostrarlo (por ejemplo, el total de la OC al proveedor) con `iva_tasa` (§8.6).
- En pantalla: `$1.234.567`, sin decimales. Un costo unitario menor a $100 puede mostrar hasta 2 decimales. La precisión de almacenamiento la fija 07.
- La demanda se aprende en unidades, nunca en pesos. Las métricas en pesos se recalculan con el costo vigente [EXP §9.17].

### 3.4 Fechas, horas y tiempo

- Zona horaria de negocio: **America/Santiago** para toda la plataforma. Los instantes se guardan en UTC (TIMESTAMPTZ) y se muestran en America/Santiago.
- **Día de negocio**: fecha en America/Santiago. Una foto de stock con `fecha_datos` = D es el stock al cierre de D.
- **Día hábil**: día de atención de la sucursal según su calendario, que no es feriado ni cierre propio. Todo plazo y ciclo se cuenta así. El plazo de un proveedor se cuenta con el calendario de la sucursal de destino.
- **Excepciones en días corridos** (siempre con sufijo `_dias_corridos`): antigüedad sin venta, vigencias, vencimientos y plazos administrativos (invitaciones, accesos de soporte, borrado).
- H_m y H_año salen del calendario. Los valores 22 y 264 se usan solo como aproximación documentada cuando falta el calendario, y nunca se mezcla 365 o 30,4 con una demanda por día hábil [EXP Convenciones].
- **Mes cerrado**: mes calendario terminado. Las series mensuales usan solo meses cerrados.
- **"Hoy" para el motor** es la `fecha_datos` de la corrida, no el reloj.
- Formatos: en pantalla `dd-mm-aaaa` y `HH:MM` (24 h); en la API, ISO 8601 (`2026-10-31`, `2026-10-31T14:05:00-03:00`). La semana parte el lunes.

### 3.5 Cantidades y unidades

- Toda cantidad está en la **unidad base** del producto (la de venta y stock). La unidad base puede ser fraccionable (metro, kilo); 03 define el redondeo en ese caso.
- La unidad de compra solo aparece en `producto_proveedor` y en las líneas de OC, siempre junto a su equivalente en unidades base.
- **Factor f** = unidades base por unidad de compra. MOQ y múltiplo se guardan en unidades base.
- El stock negativo se guarda tal como llega y se marca. El motor lo usa como 0 [EXP §9.3].

### 3.6 Porcentajes

- Se guardan como fracción (0,95) y se muestran como porcentaje con coma decimal (95%, 97,5%).
- Un cambio relativo (%) y un cambio en puntos (pp) se informan siempre por separado [EXP §8.14].

### 3.7 Textos para el usuario

- Español de Chile, tuteo, frases cortas y sin jerga. Un término técnico se explica con palabras simples la primera vez (glosario §4).
- Todo número va con su unidad (unidades, días hábiles, $) y, si es una sugerencia, con su porqué.
- Formato numérico es-CL: miles con punto y decimales con coma.
- Ni Abasto ni Abastin prometen un porcentaje de ahorro. El ahorro se mide contra la línea base [EXP §8.14].

---

## 4. Glosario

Las definiciones precisas (fórmulas) son de 03. Aquí va el significado común que usan todos.

### 4.1 Estructura y plataforma

| Término | Definición |
|---|---|
| Empresa | La pyme cliente. Es la unidad de aislamiento de datos (`empresa_id`) |
| Sucursal | Lugar con stock propio que vende o abastece. Incluye la bodega central |
| Bodega central | Sucursal con rol `bodega_central` que compra para la red y reparte a las sucursales; puede vender directo. Solo plan Pago |
| Red | Las sucursales de una empresa con bodega central. La lógica de red (escalón, reparto, traslados) está apagada en el plan Gratis |
| Ruta de traslado | Par origen → destino con plazo, días de despacho y costo |
| Plan | Gratis o Pago. Define límites y funciones habilitadas |
| Plan asignado | Plan vigente de una empresa, con sus límites propios si el fundador los cambió |
| Límite | Tope configurable de un plan (sucursales, usuarios, productos, uso de IA) |
| Solicitud de plan de pago | Pedido de una empresa para pasar a Pago; el fundador la sigue hasta activar el plan |
| Super-admin de plataforma | El fundador. Ve todas las empresas en resumen, sin datos comerciales salvo con acceso de soporte |
| Acceso de soporte | Permiso temporal que la empresa da al super-admin para ver (o cambiar) sus datos, con registro |
| Membresía | Relación usuario × empresa con un rol |
| Aviso | Notificación a un usuario en la bandeja de Abasto y, según preferencia, por correo |
| Alerta de plataforma | Aviso al super-admin sobre una empresa (por ejemplo, dejó de cargar datos) |

### 4.2 Tiempo y calendario

| Término | Definición |
|---|---|
| Día hábil | Día de atención de la sucursal que no es feriado ni cierre. Base de todos los plazos |
| Calendario | Días de atención por semana de la empresa o de una sucursal, más feriados de Chile y cierres propios |
| H_m, H_año | Días hábiles del mes y del año según el calendario. H_año es la suma de los H_m de los 12 meses cerrados móviles que terminan en el último mes cerrado antes de la fecha de datos, no el año calendario (03 §3.2; 02 RF-DAT-023.CA2) |
| Mes cerrado | Mes calendario ya terminado |
| Fecha de datos | Día de negocio que representan una carga o una corrida |
| Días de pedido del proveedor | Días en que el proveedor toma pedidos (o "cada N días hábiles"), con hora de corte |
| Hora de corte | Pasada esa hora, el pedido cuenta como del día hábil siguiente |

### 4.3 Inventario y posición

| Término | Símbolo | Definición |
|---|---|---|
| Stock físico | F | Unidades en la sucursal según la foto diaria. Negativo se usa como 0 y se marca |
| Foto diaria de stock | — | Stock por producto × sucursal al cierre de un día, cargado por la pyme |
| Comprometido | C | Unidades en bodega ya vendidas o reservadas que no se pueden vender (por retirar, notas de venta). Suma lo cargado del sistema de la pyme y lo reservado para compras calzadas enviadas y aún no entregadas (decisión del fundador, bloque 4) |
| No reponer | — | Regla `no_comprar` de alcance producto (en toda la empresa o en una sucursal) con `motivo_codigo` y `vigente_desde`: el motor sugiere 0 desde esa fecha aunque el producto tenga piso o sea crítico, y la historia de ventas se mantiene. Se deshace con un borrado lógico (decisión del fundador, bloque 4) |
| Compra calzada | — | Compra para el pedido confirmado de un cliente: va como línea `calzada` en el borrador del proveedor principal. Desde que la OC se envía hasta que se marca entregada suma al comprometido; su venta (buscada en los días cercanos a la entrega) se separa como venta especial. La referencia del cliente nunca va al proveedor |
| Pedido de sucursal | — | Lo que pide el Encargado para su sucursal (del catálogo o descrito con sus palabras). Con proveedor principal entra como línea `pedido_sucursal` al borrador de su sucursal (si no hay, entra cuando el Comprador arma las órdenes); el Comprador lo acepta (puede ajustar la cantidad) o lo rechaza con respuesta, y la sucursal recibe el aviso |
| Tipo de línea de OC | — | `reposicion` (sale del motor), `calzada` o `pedido_sucursal`. «Armar órdenes» y Abasto solo rehacen las líneas `reposicion` |
| Tránsito | T | Saldo de las líneas de OC enviadas o en recepción parcial, más el saldo de los traslados aprobados, en preparación, enviados o en recepción parcial hacia la sucursal (decisión del fundador del 18-11-2026). Un borrador no es tránsito |
| Saldo de línea | — | Cantidad pedida − recibida − cancelada |
| Pedido pendiente de cliente (backorder) | B | Pedido de cliente aceptado sin stock. En la etapa 1 se trata dentro del comprometido |
| Posición de inventario | IP | Lo que tienes, más lo que viene, menos lo prometido: IP = máx(0, F) − C + T. Toda decisión de compra usa IP, nunca el físico solo |
| Ya en borrador | — | Marca de un producto que está en una OC no enviada; evita sugerirlo dos veces sin contarlo como tránsito |
| Stock de escalón | — | Posición de la bodega central sumando lo que hay aguas abajo (tránsito a sucursales y su stock). Base de la compra de la central |
| Cobertura | — | Días hábiles que alcanza un stock al ritmo de venta: IP / DD |
| Quiebre | — | Día en que un producto activo cierra con stock disponible ≤ 0 |
| Exceso (sobrestock) | — | Posición de inventario por sobre el máximo: Exceso = máx(0, IP − (S + máx(MOQ, múltiplo))) [u], con 1 u en lugar de máx(MOQ, múltiplo) si el producto no tiene MOQ ni múltiplo (04 RF-IND-005). Lo ya vendido que falta entregar (comprometido) no es exceso. No confundir con el excedente para traslado de la red (03 RF-MOT-115) |
| Sin movimiento | — | Producto con stock que no se vende hace ≥ `sin_movimiento_dias_corridos` sin haber estado en quiebre |
| Stock muerto valorizado | — | Stock sin movimiento × costo, por tramos de 180, 270 y 360 o más días |

### 4.4 Plazo y revisión

| Término | Símbolo | Definición |
|---|---|---|
| Plazo de entrega (lead time) | L | Días hábiles desde que se envía la OC hasta que el producto queda disponible. Se mide por mediana con ≥ `plazo_min_recepciones` recepciones |
| Fuente del plazo | — | Medido (proveedor × sucursal o proveedor), declarado o por defecto. Se muestra siempre, con el número de recepciones |
| Variabilidad del plazo | σ_L | Desviación del plazo. Se guarda desde la etapa 1 y entra al cálculo en la etapa 4 |
| Plazo de traslado | — | Días hábiles de la bodega central a una sucursal |
| Período de revisión | R | Días hábiles entre dos oportunidades reales de pedir a un proveedor (o de despachar en una ruta). Sale de los días de pedido, no de la frecuencia de carga |
| Espera hasta el próximo día de pedido | E | Días hábiles desde la fecha de datos hasta el próximo día en que el proveedor toma pedidos, sin contar ese día. Con pedido al día hábil siguiente, E = 0 (03 RF-MOT-013) |
| Intervalo de protección | PI | Tiempo que tiene que cubrir un pedido, hasta que llegue el siguiente: PI = E + R + L [días hábiles] en el modo periódico (03 RF-MOT-013). Con E = 0, PI = R + L. El punto de pedido de (R,s,S) y de mínimo-máximo usa su propio intervalo (03 §3.8) |

### 4.5 Demanda

| Término | Símbolo | Definición |
|---|---|---|
| Venta y demanda | — | Venta es lo facturado; demanda es lo que los clientes quisieron. Difieren cuando hubo quiebre |
| Documento mapeado | — | Tipo de documento de la pyme con su efecto en la demanda: venta, devolución, nota de crédito solo de monto, traslado, consignación, interno, excluido |
| Día censurado | — | Día sin stock (o que se agotó) en que la venta subestima la demanda |
| Mes censurado | — | Mes con ≥ `mes_censurado_fraccion_quiebre` de días hábiles en quiebre. No cuenta para σ ni para la clase de frecuencia |
| Demanda censurada | — | Demanda que no se vio porque no había stock |
| Factor de corrección | c | Cuánto de la demanda no vista se suma: 0 si el cliente espera, 1 si se va |
| Demanda corregida | D_m | Venta de documentos mapeados, con días censurados reconstruidos, ventas especiales separadas, winsorizada y con piso 0 |
| Demanda diaria | DD | Demanda corregida media por día hábil [u/día hábil] |
| Desviación mensual | σ_m | Desviación de la demanda mensual corregida [u/mes] |
| Winsorización | — | Recorte de meses atípicos calculado solo con los meses con venta (regla corregida del prototipo) |
| Venta especial | — | Venta excepcional confirmada por la pyme (obra, licitación, cliente de una vez) que se separa de la demanda base |
| Producto estacional | — | Producto que concentra su venta en una temporada (IC ≥ `estacional_ic_min` en los 2 últimos años, o declarado y validado) |
| Producto nuevo | — | Producto con < `producto_nuevo_meses` meses con disponibilidad desde su primera recepción o primer día con stock |
| Códigos equivalentes | — | Relación código antiguo → nuevo con factor; la historia pasa al sucesor |

### 4.6 Servicio y cantidades

| Término | Símbolo | Definición |
|---|---|---|
| Nivel de servicio por ciclo | CSL | Probabilidad de no quebrar en un ciclo de reposición. Es lo que fija el motor |
| Quiebres al año | — | Forma de explicar el CSL: (1 − CSL) × H_año / R en el modo periódico (R,S); en (R,s,S) y mínimo-máximo, (1 − CSL) × DD × H_año / Q_lote (03 §3.7) |
| Tasa de atención por unidades (fill rate) | β | Fracción de las unidades pedidas que se atiende desde stock. Se muestra como resultado; no es el CSL |
| Factor de seguridad | k o Z | Número de desviaciones que cubre el stock de seguridad; sale del CSL |
| Stock de seguridad | SS | Colchón para cuando se vende más de lo normal durante el intervalo de protección |
| Punto de pedido | s | Nivel de IP bajo el cual se pide |
| Nivel objetivo (máximo) | S | Nivel hasta el que se completa la IP al pedir (completar hasta S) |
| Stock de ciclo | — | Stock promedio que deja el tamaño de los pedidos, ≈ DD × R / 2 |
| Lote | Q | Cantidad por pedido |
| Venta esperada en el intervalo de protección | λ | λ = DD × PI (en mínimo-máximo, DD × (L + 1)). Si λ < `poisson_lambda_max` y el producto no es fraccionable, se calcula con Poisson en enteros (03 RF-MOT-063) |
| Sugerido | — | Cantidad que propone el motor para un producto × sucursal, en unidades base y de compra |
| Sugerencia | — | El sugerido visto por el usuario, con su explicación, motivos y banderas |
| Costo de mantener | h | Porcentaje anual del valor del stock que cuesta tenerlo |

### 4.7 Segmentación

| Término | Definición |
|---|---|
| Clase de frecuencia (F-A a F-D) | Según los meses con venta en los últimos 3, 6 y 12 meses (m3, m6, m12), por sucursal: F-A si m6 ≥ 5; F-B si m6 = 4; F-C si m6 = 3 y (m3 ≥ 2 o m12 > 6); F-D el resto. Regla del prototipo [B:motor/parametros.py:84-95], con meses censurados excluidos (clave `frecuencia_umbrales`, §8.2) |
| Clase de valor (V-A a V-C) | ABC por dinero anual (costo × unidades) con cortes `valor_corte_a` y `valor_corte_b`, a nivel de red. Alternativas: margen, frecuencia de pedido (líneas) y piezas |
| Patrón de demanda | Según ADI y CV²: `regular`, `erratico`, `esporadico` (ADI ≥ 1,32 y CV² < 0,49), `grumoso`. `insuficiente` si hay menos de `venta_escasa_meses_min` meses con venta |
| ADI, CV² | ADI: intervalo medio entre meses con venta. CV²: cuánto varía el tamaño de la venta cuando hay venta |
| Venta escasa | Condición del Paso 5: menos de `venta_escasa_meses_min` meses con venta en los últimos 12 con disponibilidad. No confundir con el patrón `esporadico` |
| Producto crítico | Marca del dueño: "debe estar siempre". Fuerza un piso y CSL de crítico |
| Piso (mínimo de exhibición) | Cantidad bajo la cual nunca baja el nivel objetivo; lleva fecha de revisión |
| Segmento | Combinación de ejes (frecuencia, valor, patrón, crítico) a la que se asigna una política. El usuario ve la política y su porqué, no la celda |
| Histéresis | Un cambio de clase se aplica solo si se repite en `histeresis_meses` cálculos mensuales seguidos |

### 4.8 Políticas y resultado

| Término | Definición |
|---|---|
| Modo de reposición | Uno de cuatro en la etapa 1: `periodico` (R,S), que pasa solo a (R,s,S) cuando el lote cubre más que R; `minimo_maximo` revisado a diario (hace de revisión continua); `contra_pedido`; `minimo_fijo` |
| No comprar | Decisión explícita con motivo (descontinuado, liquidación, sin movimiento). No es un modo |
| Política | Modo más sus parámetros (CSL, piso, mínimo fijo) |
| Política asignada | Política fijada para un alcance: empresa, segmento, proveedor o producto, los dos últimos con o sin sucursal |
| Política efectiva | La que rige a un producto × sucursal: la del alcance más específico. Orden: producto × sucursal → producto → proveedor × sucursal → proveedor → segmento → empresa [EXP §2.9]. Cómo se combina con los Pasos del árbol lo define 03 |
| Árbol de decisión | Reglas deterministas Pasos 0 a 15 que recomiendan la política [EXP §2.10]. El Paso 16 (pedido conjunto) llega en la etapa 4 |
| Motivo | Código que explica por qué el sugerido es ese (`NO_COMPRAR_CICLO_VIDA`) |
| Bandera | Alerta sobre un resultado (`MOQ_EXCESIVO`, `QUIEBRE_ANTES_DE_ETA`) |
| Explicación paso a paso | Cadena de reglas y números que llevó al sugerido, en palabras |
| Semáforo de confianza | Verde, amarillo o rojo por producto × sucursal según historia, quiebres, plazo y unidad. En rojo, la sugerencia es "referencial" |
| Corrida del motor | Una ejecución del cálculo para una empresa y una fecha de datos |
| Último cálculo bueno | Resultado de la última corrida exitosa; se sigue mostrando si la siguiente falla |
| Configuración versionada | Conjunto de parámetros del motor de una empresa; cada cambio crea una versión nueva |
| Vista previa | Corrida que muestra el efecto de un cambio de configuración sin volverse vigente |
| Ajuste manual | Cambio humano a una sugerencia, con motivo obligatorio. No altera el resultado del motor |
| Regla recurrente | Ajuste que se repite cada N días hasta una fecha de término |

### 4.9 Compras y traslados

| Término | Definición |
|---|---|
| Orden de compra (OC) | Pedido a un proveedor para una sucursal de destino |
| Formato para tu sistema | Columnas, separadores y fechas con que Abasto entrega las OC aprobadas para cargarlas en el sistema de compras o contabilidad de la pyme (04 RF-COM-038) |
| Unidad de compra y factor | Unidad en que vende el proveedor (por ejemplo, caja de 12) y cuántas unidades base trae |
| MOQ | Mínimo de compra por producto, en unidades base |
| Múltiplo | Cantidad por caja o empaque en que hay que pedir, en unidades base |
| Redondeo | Llevar el sugerido a MOQ y múltiplo según la clase (A y críticos siempre hacia arriba) |
| Monto mínimo | Monto por pedido que exige el proveedor, o umbral de flete gratis |
| Relleno del monto mínimo | Completar el mínimo adelantando productos A/B regulares que igual se iban a pedir, solo si cuesta menos que el flete evitado |
| Recepción | Llegada de mercadería contra una OC, total o parcial. Marcada por el usuario, cargada, o inferida del salto de stock y confirmada |
| OC atrasada | OC con al menos una línea con saldo cuya fecha esperada más la gracia ya pasó (RF-COM-020) |
| Pregunta de recepción | Pregunta diaria "¿Llegó el pedido…?" que Abasto hace por una OC en camino cuya fecha esperada ya llegó, hasta que alguien responda (04 RF-COM-035) |
| Traslado | Documento que mueve stock entre sucursales: borrador, enviado, recibido |
| Reparto | Asignación del stock de la bodega central entre sucursales, igualando días de cobertura |
| Orden de cobertura de la necesidad (neteo) | Orden en que se cubre una necesidad: stock propio → tránsito → bodega central → exceso real de otra sucursal → compra |

### 4.10 Datos y cargas

| Término | Definición |
|---|---|
| Carga | Un archivo subido (o recibido por conector) con un tipo de dato y su estado |
| Mapeo de columnas | Correspondencia confirmada entre los encabezados del archivo y los campos canónicos |
| Error por fila | Problema bloqueante de una fila (fila, columna, valor, código). Con uno solo, la carga no se usa |
| Advertencia | Problema no bloqueante que se informa y no impide usar la carga |
| Cuarentena | Estado de una carga válida fila por fila pero sospechosa como archivo (parcial, repetida, sucursal faltante). No se usa hasta que alguien la libera |
| Carga inicial | Primera carga: mínimo `historia_minima_meses` meses de ventas (ideal `historia_ideal_meses`) y stock actual |

### 4.11 Indicadores y ahorro

| Término | Definición |
|---|---|
| Indicador | Uno de los 7 del tablero de la etapa 1: disponibilidad A/B ponderada, venta y margen perdidos, días de inventario, exceso, stock sin movimiento, costo de mantener, adherencia. Más la insignia de salud de datos [EXP §8.15] |
| Línea base | Foto congelada de los indicadores antes de usar las sugerencias, con panel fijo y costos constantes. No cambia |
| Modo sombra | Período de `modo_sombra_semanas_min` a `modo_sombra_semanas_max` semanas en que Abasto calcula, pero la pyme compra como siempre, para medir la línea base |
| Panel fijo | Mismo conjunto de productos activos en los dos períodos que se comparan |
| Días de inventario (DOI) | Inventario promedio a costo / costo de ventas diario |
| Disponibilidad ponderada | 1 − tasa de quiebre ponderada por venta esperada, solo productos activos |
| Venta perdida estimada | Unidades no atendidas × precio × factor de pérdida f_p, siempre como rango |
| Adherencia | Parte de lo sugerido que se compró dentro de ±`adherencia_tolerancia_fraccion` |
| Episodio de sugerencia | Una oportunidad de compra de un par (desde que el motor sugiere hasta s + R) con la que se mide la adherencia: seguido, ajustado o no comprado |

### 4.12 Abastin

| Término | Definición |
|---|---|
| Abastin | Asistente de IA de Abasto. Conversa, explica y enseña; no inventa números ni guarda nada sin confirmación |
| Onboarding | Conversación inicial en que Abastin pregunta y recomienda la configuración. Siempre hay un formulario común equivalente |
| Pregunta de caso | Pregunta que aparece como tarjeta, sin IA, cuando surge el caso después del onboarding (por ejemplo, una carga con documentos sin mapear) |
| Herramienta | Función del servidor que Abastin puede llamar: de lectura (datos de la empresa del usuario) o de propuesta |
| Propuesta | Cambio que el sistema prepara (Abastin o el motor) y que una persona confirma o rechaza |
| Consumo de IA | Tokens y costo estimado de cada llamada al modelo, por empresa |
| Tope de IA | Consumo máximo mensual de la empresa según su plan |
| Asesor permanente | Abastin en el plan Pago: responde consultas y avisa cambios (por ejemplo, un proveedor que demora más de lo declarado) |
| Encargado de compras | Persona activa con rol Administrador o Comprador a la que Abasto le habla primero: el mensaje de la mañana, las preguntas por orden y los atrasos (05 RF-ABA-150). La elige el Administrador; por defecto, quien creó la empresa. No es un rol ni da permisos; es distinto del rol «Encargado de sucursal» |
| Reemplazo (de compras) | Segunda persona, opcional, a la que Abasto también le escribe si el encargado de compras no respondió en el día (05 RF-ABA-150 y 153) |
| Ahora no | Respuesta a una pregunta de Abasto que deja una orden para otro día, con un motivo corto opcional, sin anularla: Abasto no vuelve a preguntar por ella ese día (05 RF-ABA-152) |

---

## 5. Entidades canónicas

Los capítulos 01 a 05 definen el significado y las reglas de cada entidad. Solo 07 escribe tipos, restricciones, índices y políticas RLS, y debe cubrir todas las entidades de esta lista. Los "campos clave" son nombres canónicos que todos usan; 07 completa el resto. Si 07 necesita una entidad o un campo nuevo, lo agrega y lo informa al dueño.

Columna `empresa_id`: **Sí** = toda fila pertenece a una empresa y tiene RLS; **No** = tabla de plataforma; **Ref** = referencia a la empresa en una tabla que solo ve el super-admin.

Toda tabla editable lleva además `creado_en`, `creado_por`, `actualizado_en`, `actualizado_por`; los maestros y entidades de operación llevan `eliminado_en`. Las tablas de hechos (venta, foto de stock, resultado) no se borran: se versionan por `carga_id` o `corrida_id`. El autor de un registro es `creado_por`. Un campo `<hecho>_por` se agrega solo para un hecho distinto de la creación (`aprobada_por`, `terminado_por`). Los canónicos `acceso_soporte.solicitado_por`, `carga_archivo.subida_por` y `recepcion.registrada_por` se conservan y valen lo mismo que `creado_por`; por eso `solicitud_plan_pago` y `propuesta` no llevan `solicitada_por`.

Los campos marcados como nuevos en esta versión vienen de los pedidos de 01 a 07. Cuando dos capítulos usaban nombres distintos, el nombre de esta lista es el canónico y el otro capítulo lo cambia. Los campos que un capítulo dueño lista en su propia sección de datos y que no chocan con otro capítulo se aceptan tal como están ahí aunque no se repitan aquí; 07 los modela.

**Tablas técnicas de 07** (sin significado de negocio, no tienen dueño funcional): `clave_idempotencia` (respuestas guardadas por clave de idempotencia; `empresa_id` Sí, nulo en plataforma), `correlativo` (último número de OC y de traslado por empresa; Sí) y `transicion_permitida` (las transiciones de §6 como datos; No). Las entidades `exportacion` y `solicitud_privacidad` (§5.1), `resultado_motor_explicacion` (§5.4) y `linea_base_panel` (§5.6) tienen dueño funcional y van en su sección. Las tablas de Better Auth no son entidades de dominio (§3.2).

### 5.1 Empresa, usuarios y plataforma

| Entidad | Propósito | Campos clave | empresa_id | Dueño |
|---|---|---|---|---|
| `empresa` | La pyme cliente | `id` (es el empresa_id), `razon_social`, `nombre_fantasia`, `rut`, `rubro` (`distribuidora`, `ferreteria`, `repuestos`, `otro`), `estado`, `sistema_ventas` (`bsale`, `defontana`, `nubox`, `laudus`, `softland`, `random`, `manager`, `odoo`, `otro`, `solo_excel`), `sistema_ventas_detalle` (texto si es `otro`), `corrida_vigente_id`, `ultima_actividad_en`. Nuevos: `origen_alta` (`autoservicio`, `asistida`); `motivo_suspension` (`falta_de_pago`, `pedido_del_cliente`, `uso_indebido`, `otro`) y `motivo_suspension_texto`; `suspendida_en`; `eliminacion_programada_en`, `eliminacion_pedida_en`, `eliminacion_pedida_por`, `eliminacion_pedida_por_tipo` (`administrador`, `super_admin`; es lo que queda en el registro mínimo, §6.7), `estado_antes_de_eliminar`, `eliminada_en`; `correo_oc_pausado_en` (pausa del envío de OC por correo, 04 RF-COM-024.CA4; nulo = activo); `dolor_principal` (`quiebres`, `sobrestock`, `tiempo_pedidos`; lo llena 05, lo usa 04); `contrato_encargo_version`, `contrato_encargo_aceptado_en`, `contrato_encargo_aceptado_por` (06). El estado del onboarding no va aquí: va en `onboarding` (§5.5) | Es la raíz | 01 |
| `sucursal` | Lugar con stock propio | `codigo`, `nombre`, `rol` (`sucursal`, `bodega_central`), `vende_al_publico`, `activa`, `prioridad_reparto`. Nuevos: `region_codigo` (código ISO 3166-2:CL, por ejemplo `CL-RM`; opcional; lo usa 02 para los feriados regionales), `comuna`, `fecha_apertura`, `direccion` (despacho, para el PDF y el correo de la OC) | Sí | 01 (parámetros de red: 02 y 03) |
| `usuario` | Persona que entra a Abasto | `correo`, `nombre`, `es_super_admin`, `tiene_2fa`, `ultimo_acceso_en`. Nuevos: `auth_user_id` (enlace con `user` de Better Auth), `terminos_version`, `terminos_aceptados_en`, `ultima_empresa_id`, `eliminado_en`, `correo_cambiado_en` (último cambio de correo asistido, 01 RF-ADM-044), `segundo_factor_restablecido_en` (último restablecimiento de la 2FA, 01 RF-ADM-043). Al borrar una cuenta o una empresa, el usuario sin otra membresía se anonimiza y conserva su `id` (01 RF-PLAT-008; 06 RF-SEG-028 y RF-SEG-029) | No | 01 (técnica: 06) |
| `membresia` | Usuario × empresa con rol | `usuario_id`, `rol` (`administrador`, `comprador`, `encargado_sucursal`), `estado`. Las preferencias de aviso no van aquí: van en `preferencia_aviso` | Sí | 01 |
| `membresia_sucursal` | Sucursales de un Encargado | `membresia_id`, `sucursal_id` | Sí | 01 |
| `invitacion` | Invitación a una empresa | `correo`, `rol`, `sucursal_ids`, `estado`, `vence_en`. Nuevos: `token_hash`, `invitada_por`, `aceptada_en`, `aceptada_por`, `revocada_en`, `revocada_por`, `correo_enviado_en`, `correo_error` | Sí | 01 |
| `plan` | Catálogo de planes | `codigo` (`gratis`, `pago`), `nombre`, límites (§7.2), funciones habilitadas (§7.1, incluida `onboarding_conversacional`), `precio_mensual_clp`, `vigente_desde`. De solo inserción: cada cambio es una versión nueva, con único (`codigo`, `vigente_desde`); C6 resuelve la versión vigente por `codigo` | No | 01 |
| `plan_asignado` | Plan vigente de una empresa (suscripción) | `plan_id` (la versión de `plan` vigente al crear la fila), `desde`, `hasta`, `limites_propios`, `precio_acordado_clp`, `forma_cobro` (`transferencia`, `factura`, `en_linea` [E4]), `activado_por`, `solicitud_plan_pago_id`. Nuevo: `motivo` (del cambio que lo creó) | Sí | 01 |
| `solicitud_plan_pago` | Pedido de paso a Pago y su seguimiento | `estado`, `origen` (`desde_abasto`, `contacto_directo`), `contacto_nombre`, `contacto_correo`, `contacto_telefono`, `sucursales_estimadas`, `fecha_llamada`, `notas` (internas del fundador), `motivo_descarte` (`no_responde`, `no_califica`, `precio`, `prefiere_gratis`, `retirada_por_cliente`, `otro`). Nuevos: `estado_cambiado_en`, `notas_cliente` (las que escribe el Administrador al pedirla, aparte de las `notas` internas), `motivo_descarte_texto`. Quien la pidió es `creado_por` | Sí | 01 |
| `cobro` (nueva) | Cobro mensual del plan de pago, por transferencia (spec 2026-11-27-cobro) | `plan_asignado_id`, `periodo`, `plan_codigo`, `monto_lista_clp`, `descuento_pct`, `monto_clp`, `vence_el`, `estado`, `pagado_en`, `pagado_por`, `anulado_en`, `anulado_por`, `motivo_anulacion` | Sí | 01 |
| `acceso_soporte` | Autorización temporal al super-admin | `estado`, `alcance` (`lectura`, `lectura_escritura`), `motivo`, `solicitado_por`, `autorizado_por`, `vence_en`. Nuevos: `duracion_horas` (pedida o fijada), `solicitud_vence_en` (creación + `soporte_solicitud_vigencia_horas`), `autorizado_en`, `terminado_en` y `terminado_por` (instante y autor del paso a `rechazado`, `revocado` o `vencido`; autor nulo si lo hizo el sistema) | Sí | 01 (aplicación técnica: 06) |
| `auditoria` | Registro inmutable de acciones importantes | `instante`, `actor_usuario_id`, `actor_tipo` (`usuario`, `super_admin`, `sistema`, `abastin`), `acceso_soporte_id`, `accion`, `entidad`, `entidad_id`, `antes`, `despues` | Sí (nulo en acciones de plataforma) | 06 (cada capítulo lista sus acciones) |
| `notificacion` | Aviso a un usuario | `usuario_id`, `evento`, `entidad`, `entidad_id`, `texto`, `leida_en`, `enviada_por_correo_en`. Nuevos: `cantidad_agrupada`, `agrupacion_clave` (identificador del proceso que lo originó, 01 RF-PLAT-112), `requiere_correo` | Sí | 01 |
| `preferencia_aviso` (nueva) | Si un usuario recibe por correo un evento | `usuario_id`, `evento`, `por_correo`. Vale para todas las empresas del usuario | No | 01 |
| `alerta_plataforma` | Alerta al super-admin | `empresa_id` (Ref; nulo en las alertas que no son de una empresa: `feriados_faltantes`, `precio_ia_faltante`, `cola_atrasada`, `respaldo_fallido`, `disco_alto`, `ia_sin_saldo`, `gasto_ia_alto`), `tipo`, `detalle`, `estado`, `atendida_por`. Nuevos: `abierta_en`, `ultima_ocurrencia_en`, `ocurrencias`, `atendida_en`, `nota`. Tipos: `sin_carga`, `corrida_fallida`, `tope_ia`, `limite_alcanzado`, `borrado_solicitado`, `borrado_fallido` (01); `feriados_faltantes` (02); `precio_ia_faltante` (05); `cola_atrasada`, `respaldo_fallido`, `disco_alto`, `ia_sin_saldo`, `gasto_ia_alto`, `tarea_detenida` (06); `correo_oc_pausado` (04 RF-COM-024.CA4; el super-admin la atiende con la acción auditada "Reanudar el envío de OC por correo") | Ref | 01 |
| `configuracion_plataforma` | Valores de plataforma sin tocar código | `clave`, `valor`, `vigente_desde` (precios de modelos de IA, `iva_tasa`, enlace de agenda externa, umbrales de alertas) | No | 01 |
| `resumen_empresa` (nueva) | Resumen por empresa para el panel del fundador y para `uso(empresa, clave)` de C6. Única fuente del panel; sin datos comerciales. Reemplaza a `uso_empresa` de 07 | Una fila por empresa con los conteos, fechas, estados y USD de IA del mes de RF-SEG-006.CA3 | Ref | 06 decide qué guarda y cómo se actualiza; 01 decide qué muestra |
| `envio_correo` (nueva) | Cada correo transaccional y su resultado | `plantilla`, `entidad`, `entidad_id`, `destinatario`, `estado` (§6.8), `proveedor_mensaje_id`, `intentos`, `ultimo_error` | Sí (nulo en correos de plataforma) | 06 |
| `respaldo_ejecucion` (nueva) | Cada respaldo y simulacro de restauración | `tipo` (`dump_bd`, `archivos`, `simulacro`), `estado`, `iniciado_en`, `terminado_en`, `tamano_bytes`, `sha256`, `ubicacion`, `detalle` | No | 06 |
| `incidente_seguridad` (nueva) | Registro de incidentes de datos (Ley 21.719) | `detectado_en`, `descripcion`, `empresas_afectadas`, `categorias_datos`, `periodo`, `medidas`, `notificado_agencia_en`, `notificado_empresas_en`, `cerrado_en` | No | 06 |
| `cambio_correo` (nueva) | Cambio de correo asistido de una cuenta (01 RF-ADM-044) | `usuario_id`, `correo_nuevo`, `motivo`, `estado` (§6.8), `confirmado_nuevo_en`, `confirmaciones` (por empresa: Administrador, decisión e instante), `causa_cancelacion` (`no_fui_yo`, `rechazado_administrador`, `enlace_vencido`, `cancelado_super_admin`), `aplicado_en`; quien lo pidió es `creado_por`. Los tokens de sus enlaces se guardan solo como hash | No | 01 |
| `exportacion` (nueva) | Exportación de una pantalla o de la empresa completa (06 RF-SEG-016, RF-SEG-032) | `tipo` (`pantalla`, `empresa_completa`), `pantalla`, `filtros`, `estado` (§6.8), `ruta_almacenamiento`, `vence_en`; quien la pidió es `creado_por` | Sí | 06 (pantallas que exportan: 04) |
| `solicitud_privacidad` (nueva) | Pedido de un titular de datos (Ley 21.719) que atiende el fundador | `recibida_en`, `derecho` (`acceso`, `rectificacion`, `supresion`, `oposicion`, `portabilidad`, `otro`), `descripcion`, `derivada_a_empresa_en`, `respondida_en`, `vence_en` | Ref (opcional) | 06 (RF-SEG-029) |

La evaluación de Abastin antes de publicar (`evaluacion_abastin`) también es de plataforma (sin `empresa_id`); va en §5.5 con las demás entidades de Abastin.

### 5.2 Maestros

| Entidad | Propósito | Campos clave | empresa_id | Dueño |
|---|---|---|---|---|
| `producto` | Producto de la pyme | `codigo`, `descripcion`, `unidad_base`, `familia`, `marca`, `estado_ciclo_vida` (`activo`, `descontinuado`, `liquidacion`, `solo_a_pedido`, `reemplazado`), `es_critico`, `es_estacional_declarado`, `es_importado`, `costo_unitario_clp`, `precio_venta_clp`, `proveedor_principal_id`. Nuevos: `es_fraccionable` (se vende en fracciones: metro, kilo; 03 deja de usar `permite_decimales`); `estado_unidad`, `senales_unidad`, `unidad_confirmada_por`, `unidad_confirmada_en` (confirmación de la unidad y del factor, 02 RF-DAT-015; 03 deja de pedir `producto_proveedor.factor_confirmado_*`); `es_kit_virtual`; `vida_util_dias_corridos` (dato; lógica en E4); `historia_desde` (corte por código reutilizado); `origen_alta` (`maestro`, `archivo`, `pantalla`); `codigo_normalizado`; `codigo_barras`; `venta_mensual_esperada` [u/mes] (Paso 2, producto nuevo) | Sí | 02 (significado para el cálculo: 03) |
| `producto_equivalencia` | Códigos equivalentes (reemplazo) | `producto_antiguo_id`, `producto_nuevo_id`, `factor`, `es_intercambiable`, `fecha_desde` | Sí | 02 (uso: 03) |
| `proveedor` | Proveedor | `codigo`, `nombre`, `rut`, `correo_pedidos`, `es_importado`, `monto_minimo_clp`, `costo_flete_clp`, `plazo_declarado_dias_habiles`, `acepta_pedidos` (`dias_fijos`, `cualquier_dia`). Nuevos: `telefono`; `revision_defecto_dias_habiles` y `oc_tolerancia_cierre_fraccion` (valores propios del proveedor para las claves de §8 de nivel Pv; nulo = valor de la empresa); `entrega_solo_en_central` (Paso 12); `es_pedido_agrupado` (la pyme junta todo lo del proveedor en una OC; Paso 8). 02 los da de alta en RF-DAT-010, RF-DAT-011 y RF-DAT-013 | Sí | 02 |
| `producto_proveedor` | Condiciones de compra de un producto a un proveedor | `producto_id`, `proveedor_id`, `codigo_proveedor`, `unidad_compra`, `factor`, `moq`, `multiplo`, `costo_compra_clp`, `es_principal`, `fecha_desde` | Sí | 02 |
| `calendario` | Días de atención de la empresa o de una sucursal | `sucursal_id` (nulo = empresa), `dias_semana_atencion`. Nuevo: `abre_feriados` (abre los feriados no irrenunciables) | Sí | 02 |
| `feriado` | Feriados de Chile | `fecha`, `nombre`, `tipo` (`nacional`, `irrenunciable`, `regional`), `region_codigo` (ISO 3166-2:CL; obligatorio si y solo si `tipo` = `regional`), `comuna` (feriado de algunas comunas) | No | 02 |
| `dia_especial` | Cierre o apertura propia de la empresa o sucursal | `sucursal_id`, `fecha`, `es_cerrado`, `motivo` | Sí | 02 |
| `dia_pedido_proveedor` | Días de pedido de un proveedor, por sucursal o general | `proveedor_id`, `sucursal_id`, `dias_semana` o `cada_dias_habiles`, `hora_corte`, `dias_reparto` | Sí | 02 (uso en R: 03) |
| `ruta_traslado` | Ruta entre sucursales (plan Pago) | `sucursal_origen_id`, `sucursal_destino_id`, `plazo_dias_habiles`, `dias_despacho`, `costo_fijo_clp`, `costo_variable_clp` (por unidad base trasladada). Nuevo: `ciclo_despacho_dias_habiles` (R_tras propio; nulo = `ciclo_despacho_defecto_dias_habiles`) | Sí | 02 (uso: 03) |
| `sucursal_alias` (nueva) | Texto de los archivos que se resuelve a una sucursal o se ignora | `texto_origen` (normalizado), `sucursal_id` (nulo = ignorar) | Sí | 02 |
| `cliente_relacionado` (nueva) | Empresa propia o relacionada cuyas ventas no son demanda | `cliente_ref` (seudónimo), `etiqueta`, `rut_enmascarado` | Sí | 02 |

### 5.3 Datos transaccionales

| Entidad | Propósito | Campos clave | empresa_id | Dueño |
|---|---|---|---|---|
| `carga_archivo` | Un archivo y su procesamiento | `tipo` (`ventas`, `stock`, `productos`, `proveedores`, `producto_proveedor`, `ordenes_compra`, `recepciones`, `comprometido`), `sucursal_id`, `fecha_datos`, `nombre_archivo`, `ruta_almacenamiento`, `hash`, `filas_total`, `filas_validas`, `estado`, `motivo_cuarentena` (lista de códigos), `mapeo_columnas_id`, `origen` (`manual`, `conector` [E2]), `subida_por`. Nuevos: `fecha_desde`, `fecha_hasta` (período que cubren los datos; 02 deja de usar `periodo_desde` y `periodo_hasta`), `envio_id` (agrupa los archivos de un mismo envío), `es_foto_completa`, `filas_omitidas`, `formato`, `liberada_por`, `liberada_en`, `motivo_liberacion` | Sí | 02 |
| `carga_cobertura` (nueva) | Sucursales y días que cubre cada carga de hechos; base de la vigencia | `carga_id`, `sucursal_id`, `fecha_desde`, `fecha_hasta` | Sí | 02 |
| `carga_error` | Error o advertencia por fila | `carga_id`, `fila`, `columna`, `valor`, `codigo`, `es_bloqueante`, `mensaje` | Sí | 02 |
| `mapeo_columnas` | Mapeo confirmado y reutilizable | `tipo_archivo`, `firma_encabezados`, `correspondencia` (encabezado → campo canónico), `confirmado_por`. Nuevos: `hoja`, `fila_encabezado`, `separador`, `formato_numero`, `formato_fecha`, `montos_con_iva`, `tipo_stock` (`fisico`, `disponible`), `cantidades_en_unidades_compra`, `valores` (por ejemplo, estados de OC del sistema de la pyme) | Sí | 02 (propuesta por Abastin: 05) |
| `mapeo_documento` | Efecto en la demanda de cada tipo de documento | `tipo_documento_origen`, `efecto` (`venta`, `devolucion`, `nota_credito_monto`, `traslado`, `consignacion`, `interno`, `excluir`) | Sí | 02 (uso: 03) |
| `foto_stock` | Stock al cierre de un día | `sucursal_id`, `producto_id`, `fecha_datos`, `stock_fisico`, `carga_id`. Nuevos: `tipo_stock` (`fisico`, `disponible`; el del mapeo), `stock_consignacion` | Sí | 02 |
| `venta` | Venta por documento (o resumida por día) | `sucursal_id`, `producto_id`, `fecha`, `cantidad`, `tipo_documento_origen`, `numero_documento`, `linea`, `documento_referencia` (documento al que se refiere una devolución o nota de crédito), `cliente_ref` (seudónimo), `monto_neto_clp`, `es_venta_especial`, `carga_id`. Nuevos: `granularidad` (`documento`, `dia`, `mes`); `codigo_referencia_nc` (código 1, 2 o 3 del sistema de la pyme que dice si la nota de crédito devuelve unidades o solo monto, 02 RF-DAT-101; no es el documento referido) | Sí | 02 (detección de especiales: 03) |
| `comprometido` | Unidades vendidas por retirar o reservadas | `sucursal_id`, `producto_id`, `fecha_datos`, `cantidad`, `carga_id` | Sí | 02 |
| `orden_compra` | OC a un proveedor | `numero`, `proveedor_id`, `sucursal_destino_id`, `estado`, `es_atrasada`, `origen` (`abasto`, `externa`), `corrida_id`, `monto_total_clp`, `fecha_envio`, `fecha_confirmada`, `medio_envio` (`pdf`, `excel`, `correo`, `externo`), `aprobada_por`, `aprobada_en`, `motivo_cierre`. Nuevos: `numero_externo` (n.° en el sistema de la pyme), `enviada_en`, `correo_para` (destinatarios), `correo_estado` (`pendiente`, `enviado`, `fallido`, `rebotado`), `notas` (texto para el proveedor), `motivo_rechazo`, `motivo_cierre_texto`. 04 deja de usar `correo_envio`, `tiene_rebote_correo` y `observaciones` | Sí | 04 |
| `orden_compra_linea` | Línea de OC | `orden_compra_id`, `producto_id`, `cantidad_unidades_compra`, `factor`, `cantidad`, `costo_unitario_clp`, `cantidad_recibida`, `cantidad_cancelada`, `fecha_esperada`, `es_atrasada`, `cantidad_sugerida`, `resultado_motor_id`, `motivo_cambio`. Nuevos: `motivo_cambio_texto`, `es_relleno`, `es_referencial`, `referencial_confirmada_por`, `tiene_excepcion_proveedor`, `excepcion_texto`, `banderas` (04 §5.6) | Sí | 04 |
| `recepcion` | Llegada de mercadería | `orden_compra_id`, `sucursal_id`, `fecha_recepcion`, `origen` (`marcada`, `inferida_confirmada`, `carga`), `registrada_por`. Nuevos: `es_fecha_de_carga` (la fecha no es real y no sirve para medir el plazo), `propuesta_id` (recepción inferida que la originó) | Sí | 04 (inferencia: 03) |
| `recepcion_linea` | Cantidad recibida por línea | `recepcion_id`, `orden_compra_linea_id`, `producto_id`, `cantidad` | Sí | 04 |
| `orden_compra_pregunta_recepcion` (nueva) | Estado de la pregunta diaria "¿Llegó el pedido?" de una OC (04 RF-COM-035) | `orden_compra_id` (una fila por OC), `sucursal_id`, `primera_pregunta_dia`, `ultimo_aviso_dia`, `avisos_enviados`, `preguntar_desde`, `ultima_respuesta` (`completo`, `parcial`, `no_llego`), `respondida_por`, `respondida_en` | Sí | 04 |
| `traslado` | Documento de traslado (plan Pago) | `numero`, `sucursal_origen_id`, `sucursal_destino_id`, `estado`, `tipo` (`reparto_central`, `entre_sucursales`), `corrida_id`, `fecha_envio`, `fecha_recepcion`, `tiene_diferencia`, `es_atrasado`. Nuevo: `motivo_anulacion` | Sí | 04 |
| `traslado_linea` | Línea de traslado | `traslado_id`, `producto_id`, `cantidad_enviada`, `cantidad_recibida`. Nuevos: `cantidad_sugerida` (lo que sugirió 03; 07 deja de usar `cantidad_propuesta`), `motivo_cambio`, `motivo_cambio_texto` | Sí | 04 |
| `compra_calzada` (nueva, bloque 4) | Compra contra un pedido confirmado de un cliente | `sucursal_id`, `producto_id`, `cantidad`, `referencia_cliente` (texto libre, sin datos personales), `necesita_para`, `estado` (§6.8), `orden_compra_linea_id`, `fecha_entrega`, `nota` | Sí | 04 |
| `solicitud_sucursal` (nueva, bloque 4) | Producto que pide un Encargado para su sucursal | `sucursal_id`, `producto_id` (o `texto_producto` si no está en el catálogo), `cantidad`, `motivo`, `estado` (§6.8), `respuesta`, `resuelta_por`, `orden_compra_linea_id` | Sí | 04 |

### 5.4 Motor

| Entidad | Propósito | Campos clave | empresa_id | Dueño |
|---|---|---|---|---|
| `configuracion_motor` | Parámetros versionados de la empresa (claves de §8 con nivel E) | `version`, `vigente_desde`, `parametros`, `motivo`, `creado_por`. Inmutable: cada cambio es una versión nueva | Sí | 03 |
| `politica_asignada` | Política para un alcance | `alcance` (`empresa`, `segmento`, `proveedor`, `producto`), `sucursal_id` (opcional en `proveedor` y `producto`), `segmento_codigo` (formato `F{A..D}_V{A..C}`, por ejemplo `FB_VA`, o `CRITICO`), `proveedor_id`, `producto_id`, `modo` (opcional: uno de los cuatro modos, o `no_comprar` con motivo obligatorio; vacío cuando la política fija solo parámetros, como CSL o piso, y el modo sale de un alcance menos específico o del árbol; 03 RF-MOT-075), `csl_objetivo`, `minimo_fijo`, `piso`, `revisar_en`, `motivo` (obligatorio), `origen` (`usuario`, `propuesta_confirmada`). Reglas: al menos uno de `modo`, `csl_objetivo`, `piso` o `minimo_fijo` no es nulo; `segmento_codigo` cumple `^(F[A-D]_V[A-C]|CRITICO)$` | Sí | 03 |
| `clasificacion` | Clases del mes por producto × sucursal | `producto_id`, `sucursal_id`, `mes`, `clase_frecuencia`, `clase_valor`, `patron_demanda`, `es_estacional`, `es_nuevo`, `es_sin_movimiento`, `clase_candidata` y `meses_repetida` (histéresis del eje de frecuencia). Nuevos: `meses_con_venta_3`, `meses_con_venta_6`, `meses_con_venta_12` (m3, m6 y m12 de §4.7; 03 deja de usar `m3`, `m6` y `m12` como nombres de campo), `clase_valor_candidata`, `meses_repetida_valor`, `patron_demanda_candidato`, `meses_repetido_patron` (histéresis de los otros dos ejes), `adi`, `cv2`, `cliente_max_fraccion`, `clase_frecuencia_red`, `clase_valor_sucursal`, `ic_ultimo_anio`, `temporada`, `corrida_id` | Sí | 03 |
| `plazo_medido` | Plazo calculado por proveedor × sucursal | `proveedor_id`, `sucursal_id` (nulo = todo el proveedor), `mediana_dias_habiles`, `sigma_dias_habiles`, `p90_dias_habiles`, `recepciones_validas`, `fuente`, `corrida_id`. Nuevos: `cv`, `oc_abiertas_censuradas`, `plazo_vigente_dias_habiles` (el L que usan 03 y 04 en RF-COM-020) | Sí | 03 |
| `corrida_motor` | Una ejecución del cálculo | `tipo` (`diaria`, `manual`, `vista_previa`), `estado`, `fecha_datos`, `configuracion_version`, `intento`, `iniciada_en`, `terminada_en`, `error`, `disparada_por`. Nuevos: `foto_entrada` (cargas y versiones usadas; 07 deja de usar `insumos`), `parametros_vista_previa` (solo en `vista_previa`; 03 deja de usar `parametros_propuestos`), `disparo` (`envio`, `carga`, `configuracion`, `maestro`, `plan`, `propuesta`, `manual`, `vista_previa`, `reintento`; la tabla de disparos de 03 RF-MOT-002 dice cuándo vale cada uno), `version_motor`, `duracion_segundos`, `memoria_pico_mb`, `espera_cola_segundos` (06) | Sí | 03 (ejecución técnica: 06) |
| `resultado_motor` | Resultado por producto × sucursal × corrida | Contrato C2 (§10.2) | Sí | 03 |
| `resultado_motor_explicacion` (nueva) | Explicación paso a paso (C3) de cada fila de `resultado_motor`, aparte por tamaño y porque se conserva menos tiempo | `resultado_motor_id`, `corrida_id`, `sucursal_id`, `pasos` (lista C3) | Sí | 03 (forma: 07) |
| `resultado_traslado` | Traslado o reparto sugerido por la red (plan Pago) | `corrida_id`, `producto_id`, `sucursal_origen_id`, `sucursal_destino_id`, `cantidad`, `motivo` | Sí | 03 |
| `ajuste_manual` | Cambio humano a una sugerencia | `producto_id`, `sucursal_id`, `corrida_id`, `modo` (`unidades`, `dias_cobertura`, `nivel_objetivo`), `valor`, `cantidad_resultante`, `motivo_codigo`, `motivo_texto`, `vence_en`, `estado`, `regla_recurrente_id`. Nuevos: `aporte` [u] (lo que el ajuste agrega o quita a la compra del par en la corrida vigente), `orden_compra_linea_id` (línea de OC que lo cerró; 04 deja de usar `cerrado_por_orden_compra_id`) | Sí | 04 |
| `regla_recurrente` | Ajuste que se repite | `alcance` (`individual`, `grupo`), `producto_id`, `sucursal_id`, `filtros`, `modo`, `valor`, `motivo_texto`, `cada_dias_corridos`, `proxima_ejecucion`, `fecha_fin`, `activa`. Nuevo: `motivo_codigo` (catálogo de 04 §3.0) | Sí | 04 |

### 5.5 Abastin

| Entidad | Propósito | Campos clave | empresa_id | Dueño |
|---|---|---|---|---|
| `conversacion` | Hilo con Abastin | `usuario_id`, `canal` (`web`, `whatsapp` [E3], `teams` [E3]), `tipo` (`onboarding`, `asesor`, `carga`), `estado`. Nuevos: `titulo`, `contexto_pagina` (ruta, entidad y entidad_id desde donde se abrió), `instrucciones_version`, `herramientas_version`, `carga_id` (en `tipo` = `carga`), `cerrada_en`, `compartida_con_acceso_soporte_id` (acceso de soporte con que el autor la compartió; nulo si no está compartida, 05 RF-ABA-100.CA8) | Sí | 05 |
| `mensaje` | Mensaje del hilo | `conversacion_id`, `rol` (`usuario`, `abastin`, `herramienta`, `sistema`), `contenido`, `herramienta`, `consumo_ia_id`. Nuevos: `datos` (entrada de la herramienta o datos estructurados del mensaje; 05 deja de usar `herramienta_entrada`), `es_error`, `contenido_borrado_en` | Sí | 05 |
| `propuesta` | Cambio pendiente de confirmación | `tipo` (catálogo de C4, §10.2), `origen` (`abastin`, `motor`, `usuario`: el "Proponer cambio" del Comprador, 02 RF-DAT-011.CA7), `conversacion_id`, `entidad`, `entidad_id`, `cambio` (exacto y validado), `estado`, `vence_en`, `resuelta_por`, `resuelta_en`. Nuevos: `dirigida_a_rol`, `valores_base` (valores actuales de cada campo del `cambio` al crearla; 07 deja de usar `base_hash`), `resolucion_motivo` (texto del rechazo o `editada_en_formulario`; 07 deja de usar `motivo_rechazo`), `vista_previa_corrida_id`, `monto_referencia_clp`, `clave_dedup`. Quien la pidió es `creado_por` (05 deja de usar `solicitada_por`) | Sí | 05 (mecanismo); cada tipo, el dueño de la entidad que cambia |
| `consumo_ia` | Uso del modelo por llamada | `usuario_id`, `conversacion_id`, `funcion` (`onboarding`, `asesor`, `carga`, `mapeo`), `modelo`, `tokens_entrada`, `tokens_salida`, `costo_usd_estimado`, `instante`. Nuevos: `tokens_cache_lectura` y `tokens_cache_escritura` (reemplazan a `tokens_cache`), `intento`, `stop_reason`, `region_inferencia` | Sí | 05 (tope: 01) |
| `onboarding` (nueva) | Avance del onboarding de una empresa (una fila por empresa) | `estado` (§6.8), `fase` (`empresa`, `datos`, `carga_inicial`, `proveedores`, `servicio`, `recomendacion`), `catalogo_version`, `respuestas` (por código de pregunta: valor, estado, canal `chat` o `formulario`, autor y fecha), `recomendacion_confirmada_en`, `completado_en`, `completado_por` | Sí | 05 (RF-ABA-012) |
| `pregunta_caso` (nueva) | Pregunta que se hace cuando aparece el caso, después del onboarding | `codigo` (PC01 a PC10), `entidad`, `entidad_id`, `dirigida_a_rol`, `estado` (§6.8), `respuesta`, `respondida_por`, `respondida_en` | Sí | 05 (RF-ABA-016) |
| `evaluacion_abastin` (nueva) | Resultado de la evaluación que habilita publicar un cambio de modelo, instrucciones o herramientas | `instante`, versiones (instrucciones, herramientas, catálogos), `modelos`, `esfuerzos`, `resultado_por_categoria`, `resultado_por_caso`, `costo_total_usd`, `costo_medio_e1_usd`, `aprobada` | No | 05 (RF-ABA-120, RF-ABA-121) |

### 5.6 Indicadores

| Entidad | Propósito | Campos clave | empresa_id | Dueño |
|---|---|---|---|---|
| `linea_base` | Foto de referencia congelada | `estado` (`en_sombra`, `congelada`, `descartada`), `sombra_desde`, `sombra_hasta`, `congelada_en`, `definiciones`, `valores`, `confirmada_por`. Nuevos: `origen` (`modo_sombra`, `historia`), `notas`. El panel fijo y la lista de costos constantes van en `linea_base_panel` | Sí | 04 |
| `linea_base_panel` (nueva) | Panel fijo y costo constante de cada par de una línea base. Solo inserción; no cambia una vez congelada la línea base | `linea_base_id`, `producto_id`, `sucursal_id`, `costo_unitario_clp` | Sí | 04 (forma: 07) |
| `indicador` | Valor de un indicador | `codigo`, `periodo`, `sucursal_id` (nulo = empresa), `clase`, `valor`, `valor_bajo`, `valor_alto`, `corrida_id`. Nuevos: `periodo_tipo`, `unidad`, `detalle` (pares incluidos, excluidos y días medidos) | Sí | 04 |
| `episodio_sugerencia` (nueva) | Una oportunidad de compra de un par, para medir la adherencia de forma determinista. Tabla de hechos: no se borra | `producto_id`, `sucursal_id`, `corrida_id`, `fecha_inicio`, `cantidad_sugerida`, `revision_dias_habiles`, `plazo_dias_habiles`, `costo_unitario_clp`, `fecha_fin`, `cantidad_comprada`, `estado` (§6.8), `dias_quiebre_fraccion`, `exceso_final_clp` | Sí | 04 (RF-IND-008) |

---

## 6. Máquinas de estado

"Quién" usa los roles de §9 más **sistema** (automático). Toda transición hecha por una persona queda en `auditoria`. Una transición no listada está prohibida, y la API debe rechazarla.

### 6.1 Orden de compra

`borrador → por_aprobar → aprobada → enviada → recepcion_parcial → cerrada | cerrada_con_faltante`, y `anulada` desde los estados previos al envío (o desde `enviada` sin recepciones).

Se agregan `por_aprobar` y `aprobada` a la lista del fundador para cumplir su decisión de que el Administrador apruebe antes del envío. "Confirmada" de la investigación no es un estado: la fecha y la cantidad confirmadas por el proveedor son datos de la OC enviada.

| Desde | Hacia | Quién | Condición y efecto |
|---|---|---|---|
| (nueva) | `borrador` | Comprador, Administrador | Desde sugerencias (una OC por proveedor × sucursal de destino) o a mano. Marca sus productos como "ya en borrador"; no es tránsito |
| (nueva) | `enviada`, `recepcion_parcial`, `cerrada` | sistema | Al aceptar una carga de OC hechas fuera de Abasto (`origen = externa`), según sus saldos y recepciones |
| `borrador` | `por_aprobar` | Comprador, Administrador | Al menos una línea con cantidad > 0. Avisa a los Administradores |
| `borrador` | `aprobada` | Administrador | Aprobación directa, incluida una OC creada por él mismo |
| `por_aprobar` | `aprobada` | Administrador | Registra `aprobada_por` y `aprobada_en` |
| `por_aprobar` | `borrador` | Administrador (rechaza, motivo obligatorio), Comprador (la retira) | Avisa a quien la creó |
| `aprobada` | `borrador` | Comprador, Administrador | Cualquier cambio de líneas, cantidades, proveedor o destino. Exige aprobar de nuevo |
| `aprobada` | `enviada` | Comprador, Administrador; sistema al despachar el correo | Envío por correo desde Abasto, o marca manual después de descargar el PDF o Excel, o de enviarla por otro medio (`medio_envio` = `externo`). Registra `fecha_envio` y `medio_envio`. Desde aquí el saldo es tránsito y corre el plazo |
| `enviada` | `recepcion_parcial` | Comprador, Administrador, Encargado de la sucursal de destino | Recepción registrada o inferida y confirmada que deja saldo en alguna línea |
| `enviada`, `recepcion_parcial` | `cerrada` | sistema | Todas las líneas con saldo 0, o recibidas dentro de `oc_tolerancia_cierre_fraccion` |
| `enviada`, `recepcion_parcial` | `cerrada_con_faltante` | Comprador, Administrador | Cierra el saldo con motivo: pasa a `cantidad_cancelada` y deja de ser tránsito |
| `borrador`, `por_aprobar`, `aprobada` | `anulada` | Comprador (si la creó), Administrador | Motivo obligatorio |
| `enviada` sin recepciones | `anulada` | Administrador | Motivo obligatorio (el proveedor no la tomará) |

- Terminales: `cerrada`, `cerrada_con_faltante`, `anulada`.
- Una OC enviada no se edita. Se pueden registrar la fecha y la cantidad confirmadas por el proveedor, y cancelar el saldo de una línea (sube `cantidad_cancelada`) sin cambiar de estado.
- **Bandera `es_atrasada`** (línea y OC): no es un estado. Regla en RF-COM-020.

### 6.2 Traslado (plan Pago)

`borrador → aprobado → en_preparacion → enviado → recibido_parcial → recibido`, y `borrador`, `aprobado` o `en_preparacion → anulado`. Decisión del fundador del 18-11-2026: nada se traslada sin la aprobación de un Administrador; el Encargado de la sucursal de origen prepara y despacha, y el de destino recibe, total o parcial.

| Desde | Hacia | Quién | Condición y efecto |
|---|---|---|---|
| (nuevo) | `borrador` | Comprador, Administrador | Desde un traslado o reparto sugerido (`resultado_traslado`) o a mano |
| `borrador` | `aprobado` | Administrador | Desde aquí lo aprobado se descuenta del disponible del origen (comprometido) y cuenta como tránsito para el destino |
| `borrador`, `aprobado`, `en_preparacion` | `anulado` | Comprador o Administrador (`borrador`); Administrador (`aprobado`, `en_preparacion`) | Motivo obligatorio; deja de estar comprometido y de ser tránsito |
| `aprobado` | `en_preparacion` | Administrador, Encargado de la sucursal de origen | Descarga el documento de traslado para armar el despacho |
| `aprobado`, `en_preparacion` | `enviado` | Administrador, Encargado de la sucursal de origen | Registra cantidades enviadas y `fecha_envio`. El saldo (enviado − recibido) es tránsito para el destino |
| `enviado` | `recibido_parcial`, `recibido` | Administrador, Encargado de la sucursal de destino | Registra cantidades recibidas. Si llega todo, o si se da por terminado con menos, `recibido`; si falta y se sigue esperando, `recibido_parcial` |
| `recibido_parcial` | `recibido` | Administrador, Encargado de la sucursal de destino | Llega el resto o se da por terminado. Si lo recibido difiere de lo enviado, `tiene_diferencia` |

- Terminales: `recibido`, `anulado`. Un traslado enviado no se anula: si no llega, se recibe con cantidad 0 y diferencia.
- **Bandera `es_atrasado`**: enviado y no recibido después del plazo de la ruta más la misma gracia de la OC (§8.1).

### 6.3 Carga de archivo

| Desde | Hacia | Quién | Condición y efecto |
|---|---|---|---|
| (nueva) | `recibida` | Administrador, Comprador, Encargado (solo sus sucursales); sistema (conector [E2]) | Archivo guardado en almacenamiento privado, con hash |
| `recibida` | `rechazada` | sistema | Error de archivo que se detecta antes del mapeo (`ARCHIVO_ILEGIBLE`, `ARCHIVO_SOSPECHOSO`; 02 RF-DAT-032) |
| `recibida` | `esperando_mapeo` | sistema | No hay un mapeo confirmado que calce con los encabezados. Abastin puede proponer uno |
| `recibida` | `validando` | sistema | Hay un mapeo confirmado que calza |
| `esperando_mapeo` | `validando` | Quien subió, Administrador, Comprador | Confirma el mapeo |
| `esperando_mapeo` | `descartada` | Quien subió, Administrador, Comprador | — |
| `validando` | `rechazada` | sistema | Al menos un error bloqueante. Ninguna fila se usa; cada error se informa con fila, columna, valor y código |
| `validando` | `en_cuarentena` | sistema | Sin errores bloqueantes, pero el archivo es sospechoso: parcial, repetido, sucursal faltante, caída brusca de filas o los demás controles de archivo de 02 §3.7 |
| `validando` | `aceptada` | sistema | Sin errores bloqueantes ni sospechas. Emite `carga.aceptada`; la corrida la pide 02 por envío (RF-DAT-076, RF-MOT-002), y no mientras la carga inicial esté incompleta |
| `en_cuarentena` | `aceptada` | Administrador, Comprador | Libera con motivo. Una carga con `REMITENTE_NUEVO` [E2] la libera solo un Administrador |
| `en_cuarentena` | `descartada` | Quien subió, Administrador, Comprador | — |
| `aceptada` | `reemplazada` | sistema | Se acepta otra carga que la sustituye según las reglas de reemplazo de 02 (por ejemplo, otra foto de stock de la misma sucursal y fecha) |

- Terminales: `rechazada`, `descartada`, `reemplazada`. `aceptada` es estable.
- Las advertencias no bloquean y se muestran junto a la carga aceptada.

### 6.4 Corrida del motor

| Desde | Hacia | Quién | Condición y efecto |
|---|---|---|---|
| (nueva) | `en_cola` | sistema, según la tabla de disparos de RF-MOT-002; Administrador o Comprador (recalcular); Administrador (vista previa) | Una sola corrida `diaria` o `manual` por empresa en curso; las demás esperan |
| `en_cola` | `en_proceso` | sistema (trabajador) | — |
| `en_cola` | `cancelada` | sistema | Otra corrida más nueva de la misma empresa la reemplaza antes de partir |
| `en_proceso` | `exitosa` | sistema | Si `tipo` ≠ `vista_previa`, pasa a ser `empresa.corrida_vigente_id` (último cálculo bueno). Emite `corrida.exitosa` |
| `en_proceso` | `fallida` | sistema | Error registrado en el monitoreo. El resultado vigente no cambia |
| `fallida` | `en_cola` | sistema | Reintento automático mientras `intento` < `motor_reintentos_max` |

- Terminales: `exitosa`, `cancelada`, y `fallida` con los reintentos agotados. En ese caso se emite `corrida.fallida` (alerta al fundador y aviso a los usuarios con la fecha del último cálculo bueno).
- Una corrida `vista_previa` nunca se vuelve vigente.

### 6.5 Solicitud de plan de pago

`solicitada → llamada_agendada → integrando → activo`, y `descartada` desde cualquier estado no terminal.

Se agrega `solicitada` a la lista del fundador: la agenda es un enlace externo, así que Abasto no sabe si el cliente agendó hasta que el fundador lo registra.

| Desde | Hacia | Quién | Condición y efecto |
|---|---|---|---|
| (nueva) | `solicitada` | Administrador de la empresa | Desde Abasto. Se le muestra el enlace de agenda externa (`configuracion_plataforma`). Avisa al fundador |
| (nueva) | `llamada_agendada` | super-admin; Administrador de la empresa | Super-admin: el cliente contactó directo (si la empresa no existe, el super-admin la crea e invita a su primer Administrador). Administrador: agenda su reunión en la agenda propia (01 RF-PLAT-074). Correo al fundador y al cliente |
| (nueva) | `activo` | Administrador de la empresa | «Contratar» 1 sucursal (hoy no se ofrece en la web): asigna el plan al confirmar, con cobro por transferencia y `transferencia_confirmar_antes_de` = ahora + `transferencia_plazo_confirmacion_dias`; el super-admin confirma la transferencia en el panel (decisión del fundador del 18-11-2026) |
| `solicitada` | `llamada_agendada` | super-admin; Administrador de la empresa | Super-admin: registra `fecha_llamada`. Administrador: agenda la reunión de puesta en marcha en la agenda propia de Abasto, y `fecha_llamada` es su día (decisión del fundador del 20-11-2026, 01 RF-PLAT-074) |
| `llamada_agendada` | `solicitada` | Administrador de la empresa; super-admin | Se canceló la reunión de puesta en marcha: falta volver a agendarla (01 RF-PLAT-074.CA6) |
| `llamada_agendada` | `integrando` | super-admin | Después de la llamada; las integraciones se configuran con un acceso de soporte autorizado |
| `integrando` | `activo` | super-admin | Activación manual: crea el `plan_asignado` de Pago con precio y forma de cobro. La empresa conserva todos sus datos y su configuración |
| `solicitada`, `llamada_agendada`, `integrando` | `descartada` | super-admin (motivo); Administrador (retira su solicitud antes de `integrando`) | — |
| `activo` | `cancelada` | Administrador de la empresa | Cancela su plan de pago, sin perder datos: sigue hasta el último día pagado (`plan_asignado.termina_en`) y después queda en Gratis; sin un período pagado, vuelve a Gratis al instante (decisión del fundador del 16-12-2026, spec 2026-12-16-cancelar-fin-de-periodo). Guarda `cancelada_en`, `cancelada_por` y `motivo_cancelacion` |
| `cancelada` | `activo` | Administrador de la empresa | Se arrepiente antes de `termina_en`: la contratación y el plan quedan como estaban |

- Terminales: `descartada`, `cancelada` cuando ya pasó `termina_en` (y `activo` mientras no se cancele). Una nueva intención se registra como otra solicitud.

### 6.6 Acceso de soporte

`solicitado → autorizado → vencido | revocado`, con `rechazado` y `vencido` también desde `solicitado`.

Se agrega `rechazado` a la lista del fundador, para distinguir una negativa de una revocación.

| Desde | Hacia | Quién | Condición y efecto |
|---|---|---|---|
| (nuevo) | `solicitado` | super-admin | Con motivo, alcance y duración pedida. Avisa a los Administradores |
| (nuevo) | `autorizado` | Administrador | Autorización directa (por ejemplo, durante la llamada de integración) |
| `solicitado` | `autorizado` | Administrador | Fija `vence_en` (por defecto `soporte_duracion_defecto_horas`, máximo `soporte_duracion_max_dias_corridos`) y el alcance |
| `solicitado` | `rechazado` | Administrador | — |
| `solicitado` | `vencido` | sistema | Sin respuesta en `soporte_solicitud_vigencia_horas`, o la empresa pasa a `suspendida` o `por_eliminar` (01 RF-PLAT-080.CA5) |
| `autorizado` | `vencido` | sistema | Llega `vence_en` |
| `autorizado` | `revocado` | Administrador (en cualquier momento), super-admin (termina antes); sistema | El sistema lo revoca cuando la empresa pasa a `suspendida` o `por_eliminar` (01 RF-PLAT-080.CA5) |

- Mientras esté `autorizado`, el super-admin ve los datos comerciales de esa empresa (y los cambia si el alcance es `lectura_escritura`). Toda acción queda en `auditoria` con su `acceso_soporte_id`.
- Terminales: `rechazado`, `vencido`, `revocado`.

### 6.7 Empresa

`activa ↔ suspendida`, `activa | suspendida → por_eliminar → eliminada`, y `por_eliminar → activa`.

Se agrega `por_eliminar` [PROPUESTA] como plazo de arrepentimiento antes de un borrado que no se puede deshacer.

| Desde | Hacia | Quién | Condición y efecto |
|---|---|---|---|
| (nueva) | `activa` | sistema (registro autoservicio, plan Gratis); super-admin (alta asistida) | — |
| `activa` | `suspendida` | super-admin | Motivo obligatorio. Los usuarios no pueden entrar (ven un aviso de contacto), no se aceptan cargas ni corren corridas. Los datos se conservan |
| `suspendida` | `activa` | super-admin | — |
| `activa`, `suspendida` | `por_eliminar` | Administrador (con 2FA y confirmación escrita del nombre de la empresa); super-admin (a pedido escrito de la empresa) | Se comporta como `suspendida`. Programa el borrado a `eliminacion_gracia_dias_corridos` |
| `por_eliminar` | `activa` | Administrador, super-admin | Cancela el borrado dentro del plazo |
| `por_eliminar` | `eliminada` | sistema | Borra los datos comerciales y personales de la empresa. Conserva solo el registro mínimo de 06 RF-SEG-028.CA3: `id`, `estado`, `creado_en`, `eliminacion_pedida_en`, `eliminacion_programada_en`, `eliminada_en`, `eliminacion_pedida_por_tipo` (`administrador` o `super_admin`) y el conteo de filas borradas por tabla (en el `detalle` de la acción auditada `empresa.eliminada`). Los usuarios sin otra membresía se anonimizan conservando su `id`. Los respaldos caducan según 06 |

- Terminal: `eliminada`.

### 6.8 Máquinas simples

| Entidad | Estados | Reglas |
|---|---|---|
| `invitacion` | `pendiente → aceptada \| vencida \| revocada` | Vence a los `invitacion_vigencia_dias_corridos`. La revoca un Administrador. Una pendiente cuenta para el límite de usuarios |
| `membresia` | `activa ↔ desactivada` | La cambia un Administrador. Nunca puede quedar una empresa sin un Administrador activo |
| `propuesta` | `pendiente → aplicada \| rechazada \| vencida` | La confirma o rechaza una persona cuyo rol puede hacer ese cambio por sí misma. Aplicar es la misma operación (y el mismo control de permisos) que haría esa persona. Vence a los `propuesta_vigencia_dias_corridos` o si cambian los datos en que se basó |
| `carga_previa` | `subiendo → analizando \| descartada`; `analizando → lista \| rechazada`; `lista → analizando \| confirmando \| descartada`; `confirmando → confirmada \| rechazada \| lista`; `rechazada → analizando \| descartada` | Prototipo de la carga en dos pasos (02 §3.5, decisiones del prototipo): nada pasa a los hechos sin `confirmando → confirmada`. TODO(definitiva): es la máquina de `carga_archivo` de §6.3 |
| `ajuste_manual` | `vigente → vencido \| archivado \| cerrado_por_oc` | Vence en `vence_en`; se archiva al reemplazarlo; se cierra cuando una OC lo cubre |
| `linea_base` | `en_sombra → congelada \| descartada` | La congela o la descarta un Administrador. Una congelada no cambia más; una descartada no se usa en comparaciones (04 RF-IND-011). Una línea base nueva no borra la anterior |
| `episodio_sugerencia` | `abierto → seguido \| ajustado \| no_comprado` | Lo cierra el sistema al terminar su ventana (04 RF-IND-008) |
| `conversacion` | `abierta → cerrada` | — |
| `onboarding` | `no_iniciado` o `no_aplica` al crearse; `no_iniciado \| no_aplica → en_curso`; `no_iniciado \| en_curso → omitido`; `omitido → en_curso`; `en_curso → completado` | Nace `no_iniciado` (sistema, registro autoservicio) o `no_aplica` (sistema, alta asistida). Pasa a `en_curso` con la primera respuesta guardada (Administrador; super-admin con acceso de soporte `lectura_escritura`). Desde `no_aplica` solo se pasa a `en_curso` desde el formulario común, nunca desde el chat. Lo omite o lo retoma un Administrador. Lo completa el sistema. Detalle en 05 RF-ABA-012 |
| `pregunta_caso` | `pendiente → respondida \| descartada` | La responde quien puede aplicar el destino, o el sistema si el destino ya recibió un valor por otra vía; la descarta quien la recibe ("No sé" o "Descartar") (05 RF-ABA-016) |
| `envio_correo` | `en_cola → enviado \| fallido \| suprimido_en_pruebas`; `enviado → rebotado` | Las hace el sistema. `suprimido_en_pruebas` es el correo que el ambiente de pruebas no envía (06) |
| `alerta_plataforma` | `abierta → atendida` | La atiende el super-admin, o el sistema cuando su condición desaparece (01 RF-ADM-030.CA4) |
| `cambio_correo` | `pendiente → aplicado \| cancelado` | Lo pide el super-admin; lo aplica el sistema al cumplirse la confirmación de la dirección nueva, la espera de `correo_cambio_espera_horas` y, si la persona es Administrador, la confirmación de otro Administrador de su empresa (si es el único, bastan la espera y el aviso); lo cancelan el titular ("No fui yo"), un Administrador (rechaza), el super-admin o el vencimiento del enlace (01 RF-ADM-044) |
| `cobro` | `pendiente → pagado \| anulado` | Cobro mensual por transferencia (spec 2026-11-27-cobro). Lo crea el sistema; lo marca pagado o lo anula (con motivo) el super-admin. La mora se calcula, no es un estado |
| `reunion` | `agendada → cancelada` | Reunión de puesta en marcha de una contratación Premium o Corporativo (01 RF-PLAT-074, decisión del fundador del 20-11-2026). La agenda y la reprograma o cancela el Administrador hasta `cambio_hasta_horas` antes, y el super-admin con motivo; reprogramar no cambia el estado. Se cancela sola al retirar o descartar la solicitud |
| `compra_calzada` | `pendiente` o `en_orden` al crearse; `pendiente → en_orden \| anulada`; `en_orden → pendiente \| entregada \| anulada` | Bloque 4 (04 RF-COM-030). La crean el Comprador o el Administrador: nace `en_orden` si el producto tiene proveedor principal (va a la OC) y `pendiente` si no. Vuelve a `pendiente` si se quita su línea del borrador. `entregada` cuando el cliente la retira |
| `solicitud_sucursal` | `pendiente → aceptada \| rechazada`; `aceptada → pendiente` | Bloque 4 (04 RF-COM-031). La crea el Encargado (o el Comprador o el Administrador) para una sucursal suya; la aceptan o rechazan el Comprador o el Administrador. Vuelve a `pendiente` si se quita su línea del borrador |
| `exportacion` | `en_cola → lista \| fallida`; `lista → vencida` | Las hace el sistema; vence a los `retencion_exportacion_dias_corridos` (06 RF-SEG-016) |

Estas transiciones, igual que las de §6.1 a §6.7, son las que 07 siembra en `transicion_permitida`.

---

## 7. Plan × función

### 7.1 Funciones

"Etapa" es la etapa en que llega la función. "Sí con tope" significa que el uso cuenta contra un límite de §7.2.

| Función | Gratis | Pago | Etapa | Dueño |
|---|---|---|---|---|
| Registro autoservicio (correo y contraseña, o Google); la empresa parte en Gratis | Sí | Sí (o alta asistida por el fundador) | 1 | 01 |
| Onboarding conversacional con Abastin (`onboarding_conversacional`) y formulario común equivalente | Sí con tope (el formulario siempre disponible) | No: el alta es la llamada; el fundador usa el formulario común con acceso de soporte | 1 | 05 |
| Usuarios y roles; 2FA obligatoria para Administradores | Sí con tope | Sí con tope | 1 | 01 |
| Sucursales | 1, sin bodega central | Varias, con bodega central | 1 | 01 |
| Carga manual diaria de Excel o CSV, validación por fila, cuarentena | Sí | Sí | 1 | 02 |
| Reconocimiento de columnas por Abastin | Sí con tope | Sí con tope | 1 | 02, 05 |
| Productos en el maestro | Sí con tope | Sí con tope | 1 | 02 |
| Motor: cuatro modos, segmentación, Poisson, redondeo, semáforo, explicación | Sí | Sí | 1 | 03 |
| Lógica de red: compra por escalón, reparto, traslados sugeridos | No (apagada) | Sí | 1 | 03 |
| Sugerencias con explicación, filtros, ajuste manual, reglas recurrentes | Sí | Sí | 1 | 04 |
| OC con ciclo completo: armado, aprobación, PDF, Excel, correo, recepción, atraso | Sí | Sí | 1 | 04 |
| OC en formato para tu sistema (CSV, Excel o JSON; una o varias) y su formato configurable | Sí | Sí | 1 | 04 |
| Documento de traslado | No | Sí | 1 | 04 |
| Indicadores, línea base, modo sombra, adherencia | Sí | Sí | 1 | 04 |
| Abastin como asesor de configuración | Sí con tope | Sí con tope | 1 | 05 |
| Abastin permanente: consultas, avisos de cambios, propuestas | No | Sí con tope | 1 | 05 |
| Solicitud de plan de pago desde Abasto | Sí | — | 1 | 01 |
| Acceso de soporte autorizado | Sí | Sí | 1 | 01 |
| Conector genérico (exportación diaria en carpeta o correo) | No | Sí | 2 | 02 |
| Conectores Bsale y Defontana | No | Sí | 2 | 02 |
| Abastin por WhatsApp; después Teams | No | Sí con tope | 3 | 05 |
| Cobro en línea (Flow.cl o Mercado Pago) y factura electrónica | — | Sí | 4 | 01 |
| Mejoras del motor: variabilidad del plazo, venta esporádica, tendencia y estacionalidad avanzada, tope de presupuesto, descuentos y compra anticipada, lote económico y pedido conjunto (Paso 16), desempeño de proveedores, kits y perecibles, exportar mínimos y máximos | Según 03 | Sí | 4 | 03 |

Funciones habilitadas por plan (claves en `plan`), con su valor inicial:

| Función | Gratis | Pago |
|---|---|---|
| `onboarding_conversacional` | Encendida | Apagada (el alta es la llamada) |
| `red_multisucursal` | Apagada | Encendida |
| `abastin_permanente` | Apagada | Encendida |
| `conectores` | Apagada | Apagada hasta la etapa 2 |
| `canales_mensajeria` | Apagada | Apagada hasta la etapa 3 |
| `cobro_en_linea` | Apagada | Apagada hasta la etapa 4 |

Ningún capítulo pregunta "¿es Pago?": pregunta si la función está habilitada (contrato C6, §10.2). Una empresa de alta asistida no usa el onboarding conversacional aunque siga en Gratis: su `onboarding` nace en `no_aplica` (§6.8).

### 7.2 Límites por defecto (configurables, sin tocar código)

> **Cambio, decisión del fundador del 17-11-2026.** Se reemplaza el plan Gratis por una **prueba de 30 días con todo completo** (código `prueba`, mismas funciones y límites que Multisucursal, más `onboarding_conversacional`). Al registrarse, la empresa queda en prueba con fecha de término (`plan_asignado.vence_en`); la app muestra los días que quedan. Al vencer, la empresa queda en **solo lectura, sin perder datos**, hasta elegir uno de dos planes de pago con precio "a conversar": **1 sucursal** (`una_sucursal`: lo de Multisucursal con `limite_sucursales` 1 y sin `red_multisucursal`) o **Multisucursal** (`pago`, el Pago de la tabla con bodega central). Elegir plan crea la `solicitud_plan_pago` (con `plan_codigo`). Los días de la prueba son la clave `prueba_dias` de `configuracion_plataforma` (30); el fundador puede extender la prueba de una empresa desde el panel. La columna Gratis queda solo para las empresas anteriores al cambio, que siguen en Gratis hasta pasarlas a mano (TODO(definitiva): comando de `abasto-admin`). TODO(definitiva): llevar este cambio a §7.1, 01, 05 y 07 en todo el texto.

> **Cambio, decisión del fundador del 18-11-2026: precios visibles y contratación directa.** Los "a conversar" y "Hablemos" se reemplazan por precios en UF + IVA: **1 sucursal** ~2 UF/mes sin instalación; **Multisucursal** ~4 UF/mes más un monto por sucursal adicional y una puesta en marcha única de ~5 UF (gratis con contrato anual). Viven en `configuracion_plataforma.precios_planes` (más `transferencia_datos`, `transferencia_plazo_confirmacion_dias` y `enlace_agenda_externa`), los edita el fundador en `/plataforma/precios` (fila nueva, auditada con `precios_planes.cambiados`) y se muestran en la portada (`GET /api/v1/precios`, sin sesión), en `/plan` y al vencer la prueba. "Contratar": 1 sucursal queda activa al confirmar, con pago por transferencia que el fundador confirma en el panel (aviso si no confirma en `transferencia_plazo_confirmacion_dias`); Multisucursal pide fecha de puesta en marcha y sigue el flujo de integración. Elección mensual o anual. Correos al fundador y al cliente en cada cambio; en el panel, suspender, bajar de plan y cambiar condiciones, auditado (`empresa.condiciones_cambiadas`). Estado en el prototipo: hecho (ver 01 RF-PLAT-073). `POST /api/v1/solicitudes_plan_pago/contratar` (mensual o anual; la solicitud guarda `periodicidad`, `condiciones` en UF y, en 1 sucursal, `transferencia_confirmar_antes_de`, `transferencia_confirmada_en` y `transferencia_confirmada_por`); el fundador confirma la transferencia, suspende, reactiva, baja de plan y cambia condiciones en el panel; correos con la plantilla `contratacion` al buzón local. TODO(definitiva): el aviso de transferencia atrasada como alerta del trabajador (hoy lo calcula el panel), el correo por la cola `correo.enviar` y el precio en pesos con la UF del día.

> **Cambio del fundador del 18-11-2026 (mismo día): Gratis, Premium y Corporativo.** **Gratis** es la prueba de 30 días con todo (código `prueba`). **Premium** es el Multisucursal de antes (código `pago`): bodega central, traslados, aprobaciones por WhatsApp o Teams y la integración con el sistema de ventas y stock del cliente, que hace el fundador en la puesta en marcha. **Corporativo** (código `corporativo`, nuevo) es el más caro: todo Premium más la carga de pedidos en los portales B2B de los proveedores; se contrata y se integra igual que Premium, con la carga en portales coordinada en la puesta en marcha (TODO: la carga real en portales). Su precio es «a conversar» mientras `precios_planes.planes.corporativo.mensual_uf` sea nulo. **1 sucursal** (`una_sucursal`) queda en la base y en la API, pero no se ofrece en la portada ni en `/plan` hasta que el fundador decida.

| Clave | Gratis | Pago | Cómo se cuenta |
|---|---|---|---|
| `limite_sucursales` | 1 | 16 [PROPUESTA: 15 sucursales + bodega central] | Sucursales activas, incluida la bodega central |
| `limite_usuarios` | 2 | 30 [PROPUESTA] | Membresías activas más invitaciones pendientes |
| `limite_productos` | 5.000 | 50.000 [PROPUESTA] | Productos no eliminados del maestro (regla exacta en 01) |
| `ia_tope_mensual_usd` | 2 [PROPUESTA] | 30 [PROPUESTA] | Suma de `consumo_ia.costo_usd_estimado` del mes calendario |
| `precio_mensual_clp` | 0 | Sin precio de lista [PROPUESTA: se conversa en la llamada; §11 punto 6; 01 RF-PLAT-060.CA4] | Se fija por empresa al activar (`plan_asignado.precio_acordado_clp`) |

Los valores viven en `plan`. El fundador puede cambiarlos para una empresa en `plan_asignado.limites_propios`. Quien pasa de Gratis a Pago conserva todos sus datos y su configuración.

> **Cambio, decisión del fundador del 18-11-2026: canales de Abastín y tope de IA por plan.** `canales_mensajeria` queda **encendida en Premium (`pago`) y Corporativo** y apagada en Gratis (`prueba`), `gratis` y «1 sucursal»: sin ella, Abastín avisa y se aprueba solo en la app (botón); con ella, además por correo, WhatsApp o Teams (Teams simulado como WhatsApp en local; TODO(definitiva): Microsoft Graph y WhatsApp Business Cloud API). La API rechaza un canal no permitido con `FUNCION_NO_HABILITADA` y, si la empresa baja de plan (o vence la prueba), el canal efectivo vuelve a `app` sin borrar la elección guardada. El `ia_tope_mensual_usd` de cada plan lo cambia el fundador en `/plataforma/precios` (`PUT /api/v1/plataforma/topes_ia`, con `If-Match`): inserta una versión nueva del plan que rige desde la consulta siguiente, auditada con `plan.tope_ia_cambiado`. Estado en el prototipo: hecho.

---

## 8. Umbrales y valores por defecto

Cada umbral tiene un solo valor, igual en todos los módulos. Los capítulos los citan por su clave.

**Dónde se configura:** P = plataforma (`configuracion_plataforma`, super-admin); L = plan (`plan`, super-admin); E = empresa (`configuracion_motor` versionada, Administrador, con vista previa cuando cambia el cálculo); Pv = proveedor (maestro); Su = sucursal o ruta (maestro); Po = política asignada (alcance).

### 8.1 Umbrales de la investigación (copiados de [EXP Convenciones])

| Clave | Umbral | Valor por defecto | Unidad | Dónde | Dueño |
|---|---|---|---|---|---|
| `oc_gracia_min_dias_habiles`, `oc_gracia_fraccion_plazo` | OC atrasada (gracia sobre la fecha esperada) | máx(3; 0,2 × LT) | días hábiles | E | 04 (cálculo de L: 03) |
| `mes_censurado_fraccion_quiebre` | Mes censurado (no confiable) | ≥ 70% de los días hábiles con quiebre (0,70) | fracción | E | 03 |
| `dias_minimos_con_stock` | Mínimo de días con stock para estimar la tasa | 20 | días hábiles | E | 03 |
| `plazo_min_recepciones` | LT propio (proveedor × sucursal) | ≥ 3 recepciones válidas | recepciones | E | 03 |
| `sigma_plazo_min_recepciones` | σ_L propia (variabilidad del plazo) | ≥ 10 recepciones válidas (se guarda desde E1; se usa en el cálculo desde E4) | recepciones | E | 03 |
| `venta_escasa_meses_min` | Producto "esporádico / datos insuficientes" (venta escasa, Paso 5) | < 4 meses con venta en los últimos 12 con disponibilidad | meses | E | 03 |
| `poisson_lambda_max` | Corte normal / Poisson | λ (venta esperada en el intervalo de protección, §4.6) < 10 → Poisson | unidades | E | 03 |
| `alerta_cobertura_max_dias_habiles` | Alerta de MOQ o piso excesivo | cobertura > 90 | días hábiles | E | 03 |
| `sin_movimiento_dias_corridos` | Sin movimiento | ≥ 180 días sin venta habiendo tenido stock | días corridos | E | 03 |
| `histeresis_meses` | Histéresis de clases | un cambio se aplica solo si se repite en 2 cálculos mensuales seguidos | cálculos mensuales | E | 03 |
| `producto_nuevo_meses` | Producto nuevo | < 3 meses con disponibilidad desde la primera recepción | meses | E | 03 |

### 8.2 Motor

| Clave | Qué controla | Valor por defecto | Unidad | Dónde | Fuente |
|---|---|---|---|---|---|
| `dias_habiles_mes_aprox` | H solo si falta calendario (documentado como aproximación) | 22 (H_año = 264) | días hábiles | P | [EXP Convenciones] |
| `calendario_dias_semana_defecto` | Días de atención si la pyme no los declara | lunes a viernes, más feriados de Chile [PROPUESTA] | días | E, Su | [EXP §11 pregunta 3] |
| `revision_defecto_dias_habiles` | R si no se conocen los días de pedido del proveedor | 5 | días hábiles | E, Pv | [EXP §7.4] |
| `plazo_defecto_dias_habiles` | L sin recepciones ni plazo declarado | 10 [PROPUESTA] | días hábiles | E | [EXP §4.8 regla 5] |
| `plazo_largo_min_dias_habiles` | Importado o plazo largo (Paso 14) | L ≥ 60 | días hábiles | E | [EXP §2.10 Paso 14] |
| `plazo_traslado_defecto_dias_habiles` | Plazo bodega central → sucursal | 1 (el prototipo usaba 1 en la zona central y 2 en el resto) | días hábiles | Su | [PMC §4] |
| `ciclo_despacho_defecto_dias_habiles` | R_tras entre despachos de la central | 5 | días hábiles | Su | [PMC §4]; [EXP §6.3] |
| `lote_cobertura_dias_habiles` | Q_lote = máx(MOQ, DD × este valor), a caja | 5 | días hábiles | E | [EXP §2.5] |
| `historia_minima_meses`, `historia_ideal_meses` | Historia de ventas de la carga inicial. El Administrador no baja la mínima de 12; solo el super-admin (02 RF-DAT-081.CA5) | 12 y 24 | meses | E | [ESP Recorrido] |
| `ventana_media_ab_meses`, `ventana_sigma_meses`, `ventana_cd_meses` | Ventanas de demanda: media A/B, σ, media C/D | 6, 12, 12 | meses | E | [EXP §3.3 punto 5]; [PMC §4] |
| `frecuencia_umbrales` | Clase de frecuencia por intervalos (03 RF-MOT-040): F-A si m6 ≥ a; F-B si b ≤ m6 < a; F-C si c ≤ m6 < b y (m3 ≥ c_m3 o m12 > c_m12); F-D el resto. Con los valores por defecto (a, b, c, c_m3, c_m12) = (5, 4, 3, 2, 6) da la regla del prototipo: F-A si m6 ≥ 5; F-B si m6 = 4; F-C si m6 = 3 y (m3 ≥ 2 o m12 > 6); F-D el resto. Por ejemplo, (m3, m6, m12) = (0, 2, 12) es F-D. Los intervalos no dejan huecos al editar los umbrales. Se guarda como cinco umbrales (a_m6, b_m6, c_m6, c_m3, c_m12) | regla del prototipo: 5, 4, 3, 2, 6 | meses con venta | E (con vista previa) | [EXP §5.1]; [PMC §4]; [B:motor/parametros.py:84-95]; 03 RF-MOT-040 |
| `valor_criterio` | Base de la clase de valor | `costo` (alternativas: `margen`, `lineas`, `piezas`) | — | E | [EXP §5.2] |
| `valor_corte_a`, `valor_corte_b` | Cortes acumulados de la clase de valor | 0,80 y 0,95 | fracción | E (con vista previa) | [EXP §5.2] |
| `adi_corte`, `cv2_corte` | Cortes del patrón de demanda | 1,32 y 0,49 | — | E | [EXP §3.6] |
| `winsor_k`, `winsor_escala_mad`, `winsor_min_meses_con_venta` | Tope M+ + k × máx(escala × MAD+; 0,5 × M+; 1 u) | 3; 1,4826 (constante); 4 | —; —; meses | E (escala fija) | [EXP §3.3] |
| `censura_factor_c` | Corrección de demanda censurada si la pyme no responde | 0,5 (0 si el cliente espera; 1 si se va) | fracción | E | [EXP §3.2] |
| `censura_ventana_dias_habiles` | Ventana para reconstruir la demanda censurada | 120 [PROPUESTA, dentro del rango 90 a 180] | días hábiles | E | [EXP §3.2] |
| `censura_max_fraccion_ventana` | Si más de esta fracción está censurada, se amplía la ventana o se usa la familia, y se marca | 0,5 | fracción | E | [EXP §3.2] |
| `estacional_ic_min`, `estacional_factor_min`, `estacional_factor_max` | IC para estacional; tope del factor F | 0,6; 0,7; 1,3 | — | E | [EXP §2.10 Paso 3] |
| `grumoso_cliente_max_fraccion` | Un cliente que explica más de esta fracción de 12 meses → grumoso | 0,5 | fracción | E | [EXP §2.10 Paso 6] |
| `venta_especial_multiplo_pronostico`, `venta_especial_cliente_fraccion` | Alerta de venta especial | línea > 3 × pronóstico mensual; cliente > 0,5 de la venta del mes | —; fracción | E | [EXP §9.7] |
| `minimo_fijo_revision_dias_corridos` | Revisión de un mínimo fijo o piso (producto nuevo) | 90 | días corridos | Po | [EXP §2.10 Paso 2] |
| `grumoso_revision_meses` | Revisión del mínimo fijo de un grumoso | 3 | meses | Po | [EXP §2.10 Paso 6] |
| `p_perdida_se_va`, `p_perdida_sustituto`, `p_perdida_espera` | Probabilidad de perder la venta (Paso 5) | 1; 0,5; 0,1 | fracción | E | [EXP §2.10 Paso 5] |
| `costo_mantener_anual` | h por defecto, marcado "estimado" (sensibilidad 0,15 y 0,35) | 0,25 | fracción/año | E | [EXP §4.15] |
| `csl_economico_min`, `csl_economico_max` | Cotas del CSL económico | 0,80 y 0,99 | fracción | E | [EXP §2.10 Paso 10] |
| `redondeo_umbral_b` | Umbral u de redondeo de la clase B (A y críticos: 0; C/D y lentos: 0,5) | 0,25 [PROPUESTA] | fracción de caja | E | [EXP §7.7] |
| `relleno_tope_cobertura` | n del tope del relleno del monto mínimo: (IP + q) / DD ≤ L + n × R | 2 (tope L + 2R) | períodos R | E | [EXP §2.10 Paso 13]; 03 §3.16 |
| `traslado_espera_cliente_horas` | Espera que acepta el cliente para abastecerse vía central sin stock local | 48 (se pregunta: 24 a 48) | horas | E | [EXP §2.10 Paso 12] |
| `semaforo_verde_historia_meses`, `semaforo_verde_quiebre_max_fraccion` | Verde: ≥ 12 meses, < 30% de días en quiebre, plazo con ≥ `plazo_min_recepciones` y unidad validada | 12; 0,30 | meses; fracción | E | [EXP §9.1] |
| `semaforo_rojo_historia_meses`, `semaforo_rojo_negativo_dias_habiles` | Rojo: < 3 meses de historia sin ser nuevo, unidad dudosa o stock negativo más de 7 días seguidos | 3; 7 | meses; días hábiles | E | [EXP §9.1] |
| `motor_reintentos_max` | Reintentos automáticos de una corrida fallida | 3 [PROPUESTA] | intentos | P | [ESP Arquitectura] |
| `motor_error_filas_max_fraccion` | Fracción de filas con error sobre la cual (si se supera) una corrida se da por fallida | 0,01 [PROPUESTA] | fracción | P | 03 RF-MOT-001 |
| `censura_ventana_max_dias_habiles` | Ventana ampliada para reconstruir la demanda censurada (≥ `censura_ventana_dias_habiles`) | 240 [PROPUESTA] | días hábiles | E | [EXP §3.2]; 03 §3.16 |
| `estacional_meses_temporada` | Largo de la ventana de meses consecutivos con que se mide el IC de un estacional | 4 [PROPUESTA] | meses | E | [EXP §2.10 Paso 3]; 03 RF-MOT-045 |
| `estacional_venta_min_dias_habiles` | Días hábiles de venta que deben quedar en la temporada para que convenga recibir | 10 [PROPUESTA] | días hábiles | E | 03 RF-MOT-084 |
| `nuevo_analogos_min`, `nuevo_analogos_max`, `nuevo_credibilidad_k` | Producto nuevo: análogos mínimos y máximos, y peso de la propia historia w = n / (n + k) | 3; 6; 3 [PROPUESTA] | productos; productos; meses | E | [EXP §2.10 Paso 2]; 03 RF-MOT-083 |
| `reemplazo_meses_sin_venta`, `reemplazo_volumen_min_fraccion` | Detección de un candidato a reemplazo de código | 2; 0,5 [PROPUESTA] | meses; fracción | E | 03 RF-MOT-151 |
| `plazo_atipico_k` | Tope de una observación de plazo: M + k × máx(1,4826 × MAD; 0,5 × M; 1) | 3 [PROPUESTA] | — | E | 03 §3.6 |
| `plazo_ventana_meses` | Antigüedad de las OC con que se mide el plazo | 24 [PROPUESTA] | meses | E | 03 RF-MOT-050 |
| `cliente_ante_quiebre` | Qué hace el cliente si falta el producto, mientras la pyme no lo diga | `sustituto` (`espera`, `sustituto`, `se_va`) [PROPUESTA] | — | E | [EXP §11 pregunta 33]; 03 RF-MOT-086 |
| `contra_pedido_costo_extra_clp` | Costo extra de atender contra pedido, por línea de venta (Paso 5) | 0 | CLP por línea | E | 03 RF-MOT-086 |
| `relleno_vida_util_max_fraccion` | Parte de la vida útil que puede cubrir lo adelantado al completar el monto mínimo con productos que vencen | 0,5 [PROPUESTA] | fracción | E | 03 RF-MOT-105 |

**Nivel de servicio por ciclo (CSL) por segmento** (Paso 10, la pyme lo confirma; dónde: E y Po) [EXP §2.10 Paso 10]:

| Frecuencia \ Valor | V-A (caro) | V-B | V-C (barato) |
|---|---|---|---|
| F-A | 95% | 97% | 98% |
| F-B | 90% | 95% | 95% |
| F-C / F-D que llegan a los Pasos 7 u 8 | 85% | 90% | 90% |
| Crítico (cualquier celda) | 98% | 98% | 98% |
| Bodega central, A/B | 97% | 97% | 97% |

### 8.3 Datos y cargas

| Clave | Qué controla | Valor por defecto | Unidad | Dónde | Fuente |
|---|---|---|---|---|---|
| `cuarentena_filas_fraccion`, `cuarentena_ventana_cargas` | Archivo parcial si filas < fracción × mediana de las últimas N cargas | 0,8; 7 | fracción; cargas | E | [EXP §9.2] |
| `aviso_datos_antiguos_dias_habiles` | Aviso al usuario si los últimos datos aceptados tienen más de esta antigüedad (02 la aplica como "atrasado si faltan ≥ 1 día hábil", RF-DAT-091.CA2) | 1 [PROPUESTA; EXP dice "1 o 2 días"] | días hábiles | E | [EXP §9.2] |
| `aviso_datos_antiguos_hora` | Hora del aviso diario de datos antiguos | 11:00 [PROPUESTA] | hora America/Santiago | P | 02 RF-DAT-092 |
| `carga_tamano_max_mb` | Tamaño máximo de un archivo | 100 [PROPUESTA] | MB | P | — |
| `carga_descompresion_max_mb`, `carga_filas_max`, `carga_columnas_max`, `carga_celdas_max` | Topes de un archivo al abrirlo (protección); pasar cualquiera rechaza con `ARCHIVO_SOSPECHOSO` | 500; 2.000.000; 200; 20.000.000 [PROPUESTA] | MB; filas; columnas; celdas | P | 06 RF-SEG-015 |
| `carga_bloque_filas`, `carga_memoria_max_mb` | Filas por bloque al leer un archivo; memoria máxima de una carga | 100.000; 1.024 [PROPUESTA] | filas; MB | P | 06 RF-SEG-015.CA8 |
| `alias_columnas` | Alias de encabezados por tipo de archivo y campo canónico | Lista de 02 §3.4.2 | — | P | [PIF §4 punto 5] |
| `carga_filas_escaneo_encabezado` | Filas que se revisan para hallar la fila de títulos | 40 | filas | P | [B:motor/lectores_excel.py:33] |
| `mapeo_muestra_valores` | Valores de muestra por columna, en pantalla y hacia Abastin (05 deja de usar `mapeo_muestra_filas` y 06 `ia_muestra_filas_max`) | 5 [PROPUESTA] | valores | P | 02 §5.4 |
| `mapeo_vista_previa_filas` | Filas de la vista previa del mapeo | 20 [PROPUESTA] | filas | P | — |
| `carga_errores_max_guardados` | Errores y advertencias por fila que se guardan por carga (07 deja de usar `carga_errores_max_filas`) | 10.000 [PROPUESTA] | registros | P | — |
| `carga_errores_ejemplos_por_codigo` | Filas de ejemplo que se muestran por código de error | 20 [PROPUESTA] | filas | P | — |
| `codigo_largo_max` | Largo máximo de un código | 64 [PROPUESTA] | caracteres | P | — |
| `unidad_margen_min`, `unidad_margen_max` | Unidad dudosa si el margen implícito (precio / costo) queda fuera de este rango. La usan 02 (advertencia) y 03 (semáforo); 03 deja de usar `unidad_dudosa_razon_min` y `unidad_dudosa_razon_max` | 0,8 y 10 | — | E | [EXP §9.5] |
| `unidad_textos_sospechosos` | Textos de empaque en la descripción que hacen dudar de la unidad | "x" seguida de un número, CJ, PACK, ROLLO, SACO | — | P | [EXP §9.5] |
| `documento_palabras_efecto` | Palabras que proponen el efecto de un tipo de documento | Lista de 02 RF-DAT-045.CA2 [PROPUESTA] | — | P | — |
| `comprometido_fuente` | Cómo llega el comprometido | `sin_declarar` | — | E | [EXP §9.4]; [EXP §11 pregunta 10] |
| `oc_duplicada_ventana_dias_habiles` | Ventana para sospechar una OC externa duplicada | 3 [PROPUESTA] | días hábiles | E | — |
| `feriados_anticipacion_dias_corridos` | Anticipación de la alerta `feriados_faltantes` del año siguiente | 60 [PROPUESTA] | días corridos | P | 02 RF-DAT-021 |
| `conector_fallas_seguidas_alerta` [E2] | Fallas seguidas de un conector antes de alertar | 2 [PROPUESTA] | ejecuciones | P | — |
| `empaque_saltos_min`, `empaque_ventana_dias_corridos` [E4] | Subidas de stock en múltiplos exactos para proponer un factor (solo si el fundador aprueba 02 RF-DAT-211) | 3 y 90 [PROPUESTA] | subidas; días corridos | E | [EXP §9.5] |

### 8.4 Sugerencias y compras

| Clave | Qué controla | Valor por defecto | Unidad | Dónde | Fuente |
|---|---|---|---|---|---|
| `oc_tolerancia_cierre_fraccion` | Cierre automático de una línea si lo recibido ≥ (1 − tol) × lo pedido | 0,05 | fracción | E, Pv | [EXP §7.1] |
| `iva_tasa` | Solo para mostrar totales con IVA en la OC | 0,19 | fracción | P | — |
| `ajuste_vigencia_defecto_dias_corridos` | Vigencia de un ajuste manual si no se dice otra | 7 | días corridos | E | [PIF §2.2.1]; 04 RF-SUG-010 |
| `regla_recurrente_fin_defecto_dias_corridos` | Fecha de término por defecto de una regla recurrente | 90 [PROPUESTA] | días corridos | E | 04 RF-SUG-013 |
| `oc_correo_copias_max` | Copias a usuarios de la empresa en el correo de una OC | 3 [PROPUESTA] | usuarios | P | 04 RF-COM-011 |
| `oc_notas_max_caracteres` | Largo de las notas para el proveedor | 500 [PROPUESTA] | caracteres | P | 04 RF-COM-002 |
| `correo_oc_antiguedad_min_dias_corridos`, `tasa_correos_oc_nueva_por_dia` | Límite adicional de correos de OC al día para una empresa con menos de esta antigüedad o sin cargas de ventas aceptadas; se suma a `tasa_correos_oc_por_dia` | 14; 10 [PROPUESTA] | días corridos; correos al día | P | 04 RF-COM-024; 06 RF-SEG-017 |
| `correo_oc_quejas_max_fraccion`, `correo_oc_quejas_ventana_dias_corridos` | Pausa del correo de OC de una empresa si sus rebotes y quejas superan esta fracción de sus envíos en la ventana | 0,05; 7 [PROPUESTA] | fracción; días corridos | P | 04 RF-COM-024.CA4; 06 RF-ARQ-010 |

Valores fijos de la pregunta de recepción (04 RF-COM-035), en el código y no configurables en esta versión: se avisa también al encargado de compras y a su reemplazo (05 RF-ABA-150) desde el 3.er día hábil sin respuesta; se avisa como máximo 5 días hábiles; los avisos salen desde las 9:00 de Santiago.

### 8.5 Indicadores

| Clave | Qué controla | Valor por defecto | Unidad | Dónde | Fuente |
|---|---|---|---|---|---|
| `modo_sombra_semanas_min`, `modo_sombra_semanas_max` | Duración del modo sombra | 4 y 8 | semanas | E | [ESP Motor]; [EXP §8.12] |
| `adherencia_tolerancia_fraccion` | Línea seguida si lo comprado está dentro de ±tol de lo sugerido | 0,20 | fracción | E | [EXP §8.9] |
| `sin_movimiento_tramos_dias_corridos` | Tramos del stock sin movimiento | 180, 270, 360 | días corridos | E | [EXP §8.7] |
| `factor_perdida_bajo`, `factor_perdida_alto` | Rango de f_p de la venta perdida, hasta que la pyme responda qué hace su cliente cuando falta un producto ([EXP §11 pregunta 33]) | 0,2 y 0,6 [PROPUESTA] | fracción | E | [EXP §8.3]; 04 RF-IND-003 |
| `venta_perdida_ventana_semanas` | Ventana de la venta perdida estimada | 12 [PROPUESTA, dentro de 8 a 12] | semanas | E | [EXP §8.3]; 04 RF-IND-003 |
| `adherencia_min_episodios` | Episodios mínimos para mostrar la adherencia | 30 [PROPUESTA] | episodios | E | 04 RF-IND-008 |
| `linea_base_dias_con_foto_min_fraccion` | Fracción mínima de días con foto de stock para congelar la línea base | 0,8 [PROPUESTA] | fracción | E | 04 RF-IND-011 |
| `salud_dias_sin_carga_rojo_dias_habiles` | Insignia de salud de datos en rojo por días sin carga | 3 [PROPUESTA] | días hábiles | E | 04 RF-IND-009 |
| `salud_negativo_amarillo_fraccion`, `salud_negativo_rojo_fraccion` | Insignia de salud en amarillo o rojo por fracción de pares con stock negativo | 0,01 y 0,05 [PROPUESTA] | fracción | E | 04 RF-IND-009 |

### 8.6 Plataforma, acceso y Abastin

| Clave | Qué controla | Valor por defecto | Unidad | Dónde | Fuente |
|---|---|---|---|---|---|
| Límites de §7.2 | Sucursales, usuarios, productos, tope de IA | §7.2 | — | L | [ESP Planes] |
| `alerta_sin_carga_dias_habiles` | Alerta al fundador si una empresa no tiene cargas aceptadas en este plazo | 5 [PROPUESTA] | días hábiles | P | [ESP Roles] |
| `soporte_duracion_defecto_horas`, `soporte_duracion_max_dias_corridos` | Duración de un acceso de soporte | 72 y 30 [PROPUESTA] | horas; días corridos | P | [ESP Roles] |
| `soporte_solicitud_vigencia_horas` | Vencimiento de una solicitud de acceso sin respuesta | 72 [PROPUESTA] | horas | P | — |
| `invitacion_vigencia_dias_corridos` | Vencimiento de una invitación | 7 [PROPUESTA] | días corridos | P | — |
| `eliminacion_gracia_dias_corridos` | Plazo entre el pedido de borrado y el borrado | 14 [PROPUESTA] | días corridos | P | [LEY 21.719] |
| `propuesta_vigencia_dias_corridos` | Vencimiento de una propuesta pendiente | 7 [PROPUESTA] | días corridos | P | — |
| `enlace_agenda_externa` | Enlace que ve el Administrador para agendar la llamada | Vacío hasta que el fundador lo cargue | URL `https://` | P | [ESP Planes]; 01 §5.3 |
| `precios_planes` | Precios visibles de «1 sucursal» y «Multisucursal» en UF + IVA: mensual, sucursal adicional, puesta en marcha y si es gratis con contrato anual (jsonb) | 1 sucursal: 2 UF/mes, sin instalación; Multisucursal: 4 UF/mes, 1 UF por sucursal adicional, 5 UF de puesta en marcha, gratis con contrato anual | 0 a 1000 UF por monto | P | Decisión del fundador del 18-11-2026; 01 §6.4 |
| `transferencia_datos` | Datos bancarios que ve el cliente al contratar «1 sucursal» con pago por transferencia | Vacío hasta que el fundador lo cargue | Objeto con `banco`, `tipo_cuenta`, `numero`, `titular`, `rut`, `correo` y `otros` (al menos banco y número), o el texto de antes, hasta 500 caracteres | P | Decisión del fundador del 18-11-2026; 01 §6.4 |
| `transferencia_plazo_confirmacion_dias` | Días corridos que tiene el fundador para confirmar la transferencia antes del aviso | 5 | 1 a 60 | P | Decisión del fundador del 18-11-2026; 01 §6.4 |
| `correo_contacto_plataforma` | Correo que muestran los mensajes de contacto | El correo exclusivo que crea el fundador (08) | correo | P | 01 §5.3 |
| `terminos_version_vigente` | Versión vigente de los Términos y la Política de privacidad | "1" | texto | P | 01 §5.3 |
| `correo_cambio_espera_horas` | Espera mínima entre el pedido de un cambio de correo asistido y su aplicación | 72 [PROPUESTA] | horas | P | 01 RF-ADM-044 |
| `recuperacion_reciente_dias_corridos` | Plazo en que no se combinan un cambio de correo y un restablecimiento de 2FA, y en que Google no se vincula sin contraseña | 30 [PROPUESTA] | días corridos | P | 01 RF-PLAT-002, RF-ADM-043, RF-ADM-044 |
| `contrasena_largo_min` | Largo mínimo de una contraseña | 10 [PROPUESTA] | caracteres | P | 01 §5.3; 06 RF-SEG-013 |
| `verificacion_correo_vigencia_horas` | Vigencia del enlace de verificación de correo | 24 [PROPUESTA] | horas | P | 01 §5.3 |
| `recuperacion_contrasena_vigencia_minutos` | Vigencia del enlace de recuperación de contraseña | 60 [PROPUESTA] | minutos | P | 01 §5.3 |
| `codigos_respaldo_2fa_cantidad` | Códigos de respaldo de la 2FA | 10 [PROPUESTA]; se siembra en B10 (C3) | códigos | P | 01 §5.3 |
| `login_bloqueo_intentos`, `login_bloqueo_minutos` | Bloqueo de inicio de sesión por intentos fallidos | 10; 15 [PROPUESTA] | intentos; minutos | P | 06 RF-SEG-013 |
| `sesion_vigencia_dias_corridos`, `sesion_super_admin_vigencia_horas` | Vigencia de una sesión | 7; 12 [PROPUESTA] | días corridos; horas | P | 06 RF-SEG-010 |
| `reautenticacion_vigencia_minutos` | Vigencia de una reautenticación. No hay dispositivo confiable: la 2FA se pide en cada inicio de sesión (se dio de baja `dispositivo_confiable_dias_corridos`) | 10 [PROPUESTA] | minutos | P | 06 RF-SEG-011, RF-SEG-012 |
| `super_admin_max` | Cuentas de super-admin permitidas | 2 [PROPUESTA] | cuentas | P | 06 RF-SEG-009 |
| `precio_modelo_ia` | Precio por millón de tokens de cada modelo y tipo de token (entrada, salida, escritura y lectura de caché), para estimar el costo | Tabla de 05 RF-ABA-110 [PROPUESTA: verificar contra la página de precios vigente antes de producción] | USD | P | [CLA]; [ESP Arquitectura] |
| `ia_tope_aviso_fraccion` | Fracción del tope de IA en que se avisa `ia.tope_cercano` | 0,80 | fracción | P | 05 RF-ABA-091 |
| `abastin_modelo_por_funcion` | Modelo de cada función de Abastin (06 deja de usar `ia_modelo`) | `claude-opus-5-5` en todas | — | P | [CLA]; 05 RF-ABA-110 |
| `abastin_esfuerzo_por_funcion` | Esfuerzo de razonamiento por función | `medium`; `low` en `mapeo` [PROPUESTA] | — | P | [CLA]; 05 RF-ABA-110 |
| `abastin_modelo_evaluador` | Modelo del evaluador con pauta | `claude-opus-5-5` | — | P | [CLA] |
| `abastin_max_tokens_respuesta` | Máximo de tokens de salida por llamada | 16.000 | tokens | P | [CLA] |
| `abastin_iteraciones_max` | Llamadas al modelo por turno del usuario | 8 [PROPUESTA] | llamadas | P | 05 §5.4 |
| `abastin_respuesta_palabras_max` | Largo de una respuesta normal | 150 [PROPUESTA] | palabras | P | [EXP §10.3] |
| `abastin_mensaje_max_caracteres` | Largo de un mensaje del usuario | 2.000 [PROPUESTA] | caracteres | P | — |
| `abastin_herramienta_filas_max` | Filas por resultado de herramienta | 50 [PROPUESTA] | filas | P | [EXP §10.2] |
| `abastin_texto_dato_max_caracteres` | Recorte de los textos de la pyme que van al modelo | 200 [PROPUESTA] | caracteres | P | — |
| `abastin_propuestas_pendientes_max` | Propuestas pendientes de Abastin por conversación | 20 [PROPUESTA] | propuestas | P | — |
| `ia_inferencia_geo`, `ia_timeout_segundos` | Región de procesamiento pedida al modelo; espera máxima de una llamada | `us`; 90 [PROPUESTA] | —; segundos | P | 06 RF-SEG-019; §11 punto 18 |
| `ia_inferencia_geo_recargo` | Multiplicador del costo estimado cuando la llamada se procesa con región `us` (05 RF-ABA-090.CA2) | 1,1 [PROPUESTA, sin verificar contra la página de precios vigente] | veces | P | [CLA]; 05 §5.4 |
| `ia_resultado_herramienta_max_kb` | Tamaño de un resultado de herramienta; cota complementaria de `abastin_herramienta_filas_max` (rige la que se alcance primero). El corte del turno es solo `abastin_iteraciones_max` (se dio de baja `ia_herramientas_por_turno_max`) | 20 [PROPUESTA] | KB | P | 06 RF-SEG-020, RF-SEG-021; 05 RF-ABA-061.CA2 |
| `ia_limite_gasto_pruebas_usd`, `ia_limite_gasto_produccion_usd` | Límite de gasto mensual de la cuenta de la API por ambiente. El de pruebas cubre una corrida completa de la evaluación de 05 RF-ABA-120 (≈ 45 USD) | 60; 300 [PROPUESTA] | USD al mes | P | 06 RF-SEG-022 |
| `onboarding_preguntas_max`, `onboarding_proveedores_max` | Preguntas del onboarding; proveedores que se configuran en él | 15; 10 | preguntas; proveedores | P | [EXP §11] |
| `conversacion_inactividad_cierre_dias_corridos`, `conversacion_contexto_max_tokens` | Cierre de una conversación sin uso; tamaño de entrada desde el que se abre una nueva | 7; 100.000 [PROPUESTA] | días corridos; tokens | P | 05 §5.4 |
| `eval_repeticiones`, `eval_umbral_extraccion_fraccion`, `eval_umbral_tono_fraccion`, `eval_costo_onboarding_max_fraccion`, `eval_cache_lectura_min_fraccion` | Puerta de evaluación de Abastin | 3; 0,95; 0,90; 0,75; 0,95 [PROPUESTA] | corridas; fracción | P | 05 RF-ABA-120, RF-ABA-121; 06 RNF-OPS-008 |
| `jwt_api_vigencia_minutos`, `clave_firma_rotacion_meses`, `secreto_rotacion_meses` | Vigencia del token hacia la API; rotación de claves y secretos | 5; 12; 12 [PROPUESTA] | minutos; meses; meses | P | 06 RF-ARQ-005, RF-SEG-014 |
| `dependencia_antiguedad_min_dias_corridos` | Antigüedad mínima de una versión de dependencia para adoptarla | 14 [PROPUESTA] | días corridos | P | 06 RF-ARQ-003 |
| `bd_pool_api_max`, `bd_pool_trabajador_max`, `bd_timeout_api_segundos` | Conexiones y espera de la base | 10; 5; 15 [PROPUESTA] | conexiones; conexiones; segundos | P | 06 RF-ARQ-006 |
| `migracion_lock_timeout_segundos` | Espera máxima de un bloqueo (`lock_timeout`) en la conexión que aplica las migraciones | 5 (aprobada por el fundador el 01-11-2026) | segundos | P | 07 RF-BD-028.CA4 |
| `api_reintento_despues_segundos` | Segundos que la API pide esperar (`Retry-After`) cuando responde 503; también el intervalo con que reintenta las comprobaciones de arranque y la comprobación de despliegue | 30 (valor provisional aprobado por el controlador el 02-11-2026; el fundador la confirma al cerrar la fase A) | segundos | P | 07 RF-API-003.CA7 |
| `motor_lectura_timeout_minutos`, `motor_timeout_minutos`, `motor_concurrencia_por_instancia`, `cargas_concurrencia_por_instancia` | Tiempo máximo de lectura y de una corrida; corridas y cargas a la vez por instancia | 5; 75; 1; 1 [PROPUESTA] | minutos; minutos; corridas; cargas | P | 06 RF-ARQ-007, RF-ARQ-008 |
| `reconciliacion_frecuencia_minutos`, `resumen_frecuencia_minutos` | Frecuencia de la reconciliación de trabajos y del cálculo de `resumen_empresa` | 5; 15 [PROPUESTA] | minutos | P | 06 RF-ARQ-007, RF-SEG-006 |
| `purga_lote_filas` | Filas por lote en las purgas de retención y en las migraciones de datos | 10.000 [PROPUESTA] | filas | P | 06 RF-SEG-031.CA1; 07 RF-BD-023.CA8, RF-BD-028.CA3 |
| `subencargado_aviso_dias_corridos` | Anticipación del aviso a las empresas de un subencargado nuevo | 30 [PROPUESTA] | días corridos | P | 06 RF-SEG-027.CA4 |
| `trabajo_reintentos_max`, `correo_reintentos_max` | Reintentos técnicos de un trabajo y de un correo (los de una corrida son `motor_reintentos_max`) | 3; 5 [PROPUESTA] | intentos | P | 06 RF-ARQ-007, RF-ARQ-010 |
| `trabajo_atascado_minutos`, `cola_espera_alerta_minutos` | Trabajo atascado; espera en cola que alerta (`cola_atrasada`) | 10; 30 [PROPUESTA] | minutos | P | 06 RF-ARQ-007 |
| `url_firmada_vigencia_minutos`, `subida_boleto_vigencia_minutos` | Vigencia de los enlaces de descarga y de subida | 5; 15 [PROPUESTA] | minutos | P | 06 RF-ARQ-009, RF-SEG-015 |
| `tasa_*` | Límites de tasa por ruta y actor, incluidas `tasa_correo_cuenta_por_destinatario_hora` (3), `tasa_invitaciones_por_dia` (20), `tasa_solicitudes_plan_por_dia` (3) y `tasa_correos_oc_nueva_por_dia` (§8.4) | Tabla de 06 RF-SEG-017 [PROPUESTA] | por minuto, hora o día | P | 06 RF-SEG-017 |
| `derechos_respuesta_dias_corridos` | Plazo para responder un pedido de derechos de datos personales | 30 [PROPUESTA: plazo legal sin verificar] | días corridos | P | [LEY 21.719]; 06 RF-SEG-029 |
| `incidente_aviso_empresas_horas` | Plazo para avisar a las empresas de un incidente de datos | 24 [PROPUESTA] | horas | P | 06 RF-SEG-030 |
| `simulacro_frecuencia_meses` | Frecuencia del simulacro de restauración | 3 [PROPUESTA] | meses | P | 06 RF-OPS-008 |
| `funcion_abastin_activa`, `funcion_cargas_activa`, `funcion_correo_activa` | Interruptores de función para apagar una pieza ante un incidente | verdadero | interruptor | P | 06 RF-SEG-030 |
| `api_pagina_defecto`, `api_pagina_max` | Tamaño de página de la API | 50; 500 [PROPUESTA] | filas | P | 07 §8.2 |
| `idempotencia_vigencia_horas` | Tiempo que se guarda la respuesta de una clave de idempotencia | 24 [PROPUESTA] | horas | P | 07 §8.2 |
| `actividad_resolucion_minutos` | Cada cuánto se actualiza `empresa.ultima_actividad_en` | 15 [PROPUESTA] | minutos | P | 07 §8.2 |
| `avisos_refresco_segundos` | Cada cuánto la web vuelve a pedir el número de avisos no leídos de la campana | 60 [PROPUESTA] | segundos | P | 01 RF-PLAT-110.CA1 |

### 8.7 Retención de datos

Toda clave de retención sigue el patrón `retencion_<dato>_<unidad>`. El mecanismo de purga y la tabla son de 06 (RF-SEG-031), y cada valor se lee de `configuracion_plataforma` (nivel P). Los capítulos 02, 05, 06 y 07 dejan de usar los nombres anteriores, indicados entre paréntesis.

| Clave | Qué se conserva | Valor por defecto | Unidad | Dueño del valor |
|---|---|---|---|---|
| `retencion_archivo_original_dias_corridos` | Archivo original de una carga aceptada o reemplazada y su reporte de errores, desde la subida. Al purgarlo se conservan las filas de `carga_error` con `valor` vaciado (antes `archivo_retencion_dias_corridos` en 06 y `retencion_archivo_carga_dias_corridos` en 07) | 90 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_archivo_rechazado_dias_corridos` | Archivo original de una carga rechazada o descartada | 30 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_hechos_reemplazados_dias_corridos` | Filas de hechos de una carga `reemplazada`, desde `reemplazada_en` | 90 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_exportacion_dias_corridos` | Exportaciones (antes `exportacion_retencion_dias_corridos`) | 7 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_hechos_meses` | `venta`, `foto_stock` y `comprometido` (antes `hechos_retencion_meses` en 06) | 36 [PROPUESTA] | meses | 06 (RF-SEG-031) |
| `retencion_resultado_dias_corridos` | Campos numéricos de `resultado_motor`, `resultado_traslado` y `plazo_medido`, salvo la foto mensual (primera corrida exitosa con `fecha_datos` en el mes siguiente a cada mes cerrado, 03 RF-MOT-003.CA5) y lo que respalda una OC o un ajuste (antes `resultado_retencion_dias_corridos` en 06) | 90 [PROPUESTA] (cubre `modo_sombra_semanas_max` con margen) | días corridos | 06 (RF-SEG-031) |
| `retencion_foto_mensual_meses` | Foto mensual de `resultado_motor` (03 RF-MOT-003.CA5), base del error del pronóstico [E4] | 25 [PROPUESTA] | meses | 06 (RF-SEG-031) |
| `retencion_explicacion_dias_corridos` | `resultado_motor_explicacion` (antes `resultado_explicacion_retencion_dias_corridos` en 06) | 35 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_corrida_auxiliar_dias_corridos` | Corridas de vista previa y cálculos intermedios | 7 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_clasificacion_meses` | `clasificacion` mensual | 24 [PROPUESTA] | meses | 06 (RF-SEG-031) |
| `retencion_conversacion_dias_corridos` | Contenido de las conversaciones de Abastin (antes `conversacion_retencion_dias_corridos` en 05; 06 proponía 12 meses) | 180 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_auditoria_meses` | `auditoria` (antes `auditoria_retencion_meses`), salvo el registro mínimo de una empresa eliminada | 24 [PROPUESTA] | meses | 06 (RF-SEG-031) |
| `prueba_dias` | Duración de la prueba con todo de una empresa nueva (decisión del fundador, 17-11-2026; §7.2) | 30 | días corridos | 01 (RF-PLAT-060) |
| `prueba_extension_max_dias` | Máximo de días con que el fundador extiende de una vez la prueba de una empresa (decisión del fundador, 17-11-2026; §7.2) | 90 | días corridos | 01 (RF-ADM-012) |
| `retencion_invitacion_dias_corridos` | Invitaciones vencidas, revocadas o aceptadas | 30 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_solicitud_plan_pago_meses` | Solicitudes de plan de pago terminadas (datos de contacto) | 24 [PROPUESTA] | meses | 06 (RF-SEG-031) |
| `retencion_sesion_vencida_dias_corridos` | Sesiones vencidas (antes `sesion_purga_dias_corridos`) | 30 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_trabajo_cola_dias_corridos` | Trabajos terminados de la cola | 30 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_envio_correo_meses` | `envio_correo` | 12 [PROPUESTA] | meses | 06 (RF-SEG-031) |
| `retencion_respaldo_dias_corridos` | Respaldo externo (antes `respaldo_retencion_dias_corridos`) | 30 [PROPUESTA] | días corridos | 06 (RF-SEG-031) |
| `retencion_incidente_anios` | `incidente_seguridad` (antes `incidente_retencion_anios`) | 5 [PROPUESTA] | años | 06 (RF-SEG-031) |

`indicador`, `linea_base`, `linea_base_panel` y `episodio_sugerencia` no se purgan. Esta tabla y 06 RF-SEG-031 usan las mismas claves y valores; 07 §3.7.1 solo indica dónde aplica cada clave, sin valores. La aplican 02 (archivos y hechos), 05 (conversaciones) y 07 (modelo físico). La confirmación de los plazos es la pregunta 10 de 06 §11.

---

## 9. Roles y permisos

Vista de alto nivel; el detalle es de 01. "Sus sucursales" = las asignadas al Encargado en `membresia_sucursal`. El super-admin no tiene rol dentro de las empresas: sin acceso de soporte vigente ve solo resúmenes.

| Acción | Super-admin | Administrador | Comprador | Encargado de sucursal |
|---|---|---|---|---|
| 2FA obligatoria | Sí | Sí | No (opcional) | No (opcional) |
| Ver el panel de plataforma (plan, estado, alta, última actividad, uso de productos, sucursales, cargas e IA de cada empresa) | Sí | No | No | No |
| Crear empresa (alta asistida) e invitar a su primer Administrador | Sí | No | No | No |
| Cambiar plan, activar Pago, suspender o reactivar una empresa | Sí | No | No | No |
| Seguir solicitudes de plan de pago | Sí (todas) | Crear y retirar la suya; ver su estado | No | No |
| Ver datos comerciales de la empresa | Solo con acceso de soporte vigente | Todas las sucursales | Todas las sucursales | Sus sucursales |
| Autorizar o revocar acceso de soporte | Pedir y terminar antes | Sí | No | No |
| Configurar empresa, sucursales, calendario, proveedores, políticas, umbrales y cortes | Con acceso de lectura y escritura | Sí | Ver | No |
| Invitar usuarios y asignar roles y sucursales | No | Sí | No | No |
| Editar datos de productos (descripción, familia, marca, unidad, fraccionable, importado, vida útil, costo, precio, proveedor principal) y condiciones de compra producto × proveedor; confirmar la unidad | Con acceso de lectura y escritura | Sí | Sí [PROPUESTA] | Ver |
| Editar marcas del dueño (crítico, estado del ciclo de vida, temporada, kit), corte de historia y equivalencias | Con acceso de lectura y escritura | Sí | Ver y proponer (02 RF-DAT-011.CA7) | Ver |
| Subir cargas y confirmar su mapeo | Con acceso de lectura y escritura | Sí | Sí | Sus sucursales (el mapeo, solo de las cargas que subió) |
| Liberar una carga en cuarentena | No | Sí | Sí, salvo `REMITENTE_NUEVO` [E2] [PROPUESTA] | No |
| Descartar una carga (en espera de mapeo o en cuarentena) | No | Sí | Sí [PROPUESTA] | Solo las que subió; no liberar |
| Ver sugerencias y explicaciones | Con acceso | Sí | Sí | Sus sucursales (solo ver) |
| Ajuste manual y reglas recurrentes | No | Sí | Sí | No |
| Crear y editar OC, pedir aprobación | No | Sí | Sí | No |
| Aprobar OC | No | Sí | No | No |
| Enviar OC aprobada (PDF, Excel, correo) | No | Sí | Sí [PROPUESTA] | No |
| Descargar OC para su sistema (una o varias) | No | Sí | Sí | Sus sucursales |
| Cambiar el formato de OC para su sistema | Con acceso de lectura y escritura | Sí | No | No |
| Registrar recepciones y confirmar recepciones inferidas | No | Sí | Sí [PROPUESTA] | Sus sucursales (destino) |
| Cerrar saldo o anular OC | No | Sí | Cerrar saldo; anular sus OC no enviadas [PROPUESTA] | No |
| Crear traslados | No | Sí | Sí [PROPUESTA] | No |
| Marcar traslado enviado / recibido | No | Sí | Sí [PROPUESTA] | Sus sucursales (origen / destino) |
| Ver indicadores | Resúmenes | Sí | Sí | Sus sucursales |
| Congelar línea base, iniciar modo sombra | No | Sí | No | No |
| Usar Abastin | No | Sí | Sí | Sí (sus sucursales) |
| Confirmar una propuesta de Abastin | No | Si su rol puede hacer el cambio | Si su rol puede hacer el cambio | Si su rol puede hacer el cambio |
| Ver la auditoría | De plataforma | De su empresa | No | No |
| Pedir el borrado de la empresa | A pedido escrito | Sí (con 2FA) | No | No |

---

## 10. Interfaces entre capítulos

### 10.1 Qué define y qué consume cada capítulo

**01 Plataforma y planes**
- Define: registro e inicio de sesión (flujo), alta de empresa en Gratis, alta asistida, sucursales y rol de bodega central, usuarios, invitaciones, membresías y permisos detallados (desarrolla §9), cuándo se exige 2FA, planes, límites y su verificación (C6), cambio de plan y conservación de datos, solicitud de plan de pago con enlace de agenda externo, panel del fundador y sus métricas, alertas de plataforma, suspensión y borrado (§6.7), acceso de soporte (§6.6), mecanismo de avisos (bandeja, correo, preferencias), cobro en línea y factura [E4].
- Consume: conteo de productos y última carga aceptada (02); estado de corridas (03); consumo de IA (05); autenticación, 2FA, aplicación técnica del acceso de soporte y borrado (06); modelo y API (07).

**02 Datos y cargas**
- Define: maestros de §5.2, tipos de archivo y campos canónicos por tipo, plantillas descargables, carga inicial (`historia_minima_meses`) y diaria, reconocimiento determinista y confirmación de columnas, catálogo de códigos de error y advertencia de carga, controles de archivo y cuarentena (§6.3), mapeo de documentos, comprometido, carga de OC y recepciones externas, reglas de reemplazo de cargas, conducta al exceder `limite_productos`, conectores [E2].
- Consume: límites, roles y sucursales (01); herramienta de propuesta de mapeo (05); qué datos y campos necesita el motor (03); almacenamiento privado y cola (06); modelo y API (07).
- Publica: contrato C1 hacia 03.

**03 Motor de cálculo**
- Define: todo lo listado en §1.2 para 03, incluidos el catálogo de motivos y banderas, las plantillas de explicación por paso, la simulación de opciones para el onboarding (C9), las propuestas que origina el motor (recepciones inferidas, ventas especiales, estacionales, reemplazos) y cómo se combinan los Pasos del árbol con las políticas asignadas.
- Consume: C1 (02); calendario, maestros y rutas (02); C5 (04); funciones habilitadas (01, C6); ejecución en el trabajador y reintentos técnicos (06).
- Publica: C2 y C3 hacia 04 y 05; `resultado_traslado` hacia 04; `clasificacion` hacia 04 (filtros) y 05; C9 hacia 05.

**04 Sugerencias, compras e indicadores**
- Define: pantallas de sugerencias, ajuste manual y regla recurrente, armado de OC (agrupado por proveedor × destino, con MOQ y múltiplo que entrega 03), aprobación, envío y formato del PDF, Excel y correo, recepciones, cierre, anulación, atraso (RF-COM-020), traslados (§6.2), tablero de indicadores, línea base, modo sombra, adherencia.
- Consume: C2, C3 y `resultado_traslado` (03); maestros (02); roles y avisos (01); propuestas de Abastin (05, C4); correo transaccional (06).
- Publica: C5 hacia 03; datos de OC y sugerencias hacia las herramientas de lectura de 05.

**05 Abastin**
- Define: reglas de conducta, onboarding y formulario común (mismas preguntas y mismo resultado), orden de las preguntas [EXP §11], cómo enseña con los datos propios (usa C9), catálogo de herramientas de lectura y de propuesta con sus permisos, mecanismo de propuestas (C4), asesor permanente y sus avisos (Pago), registro de consumo y conducta al llegar al tope (el formulario y las pantallas siguen funcionando), canales [E3].
- Consume: árbol, explicaciones y simulación (03); flujo de mapeo (02); sugerencias y OC (04); plan, rol y tope (01); seguridad de la IA y contexto de empresa (06, C7); API para las herramientas (07).

**06 Arquitectura, seguridad y RNF**
- Define: piezas y despliegue (Next.js en Vercel; FastAPI con SQLAlchemy 2, Pydantic v2 y Alembic; trabajador con Procrastinate sobre psycopg 3; motor en Python con Polars; Postgres en Supabase Pro; almacenamiento privado; correo transaccional; monitoreo; todo en EE.UU. costa este), monorepo `apps/web`, `apps/api`, `packages/engine`, Python 3.14 con uv y Node 24 LTS, Better Auth, RLS por `empresa_id` con usuario de base sin bypass (C7), seguridad de Abastin (empresa fijada por el servidor antes de llamar al modelo, sin SQL libre), registro de auditoría, respaldos diarios, Ley 21.719, monitoreo y reintentos técnicos, tiempos y capacidad, costo de partida, ambientes (local, pruebas, producción), pruebas de aislamiento en cada cambio y recorridos completos, puertas de publicación.
- Consume: acciones auditadas, trabajos en cola y volúmenes esperados (01 a 05); modelo (07).
- Publica: C7 hacia todos.

**07 Modelo de datos y API**
- Define: modelo físico de §5, política RLS por tabla, migraciones, rutas y esquemas de la API según §3.1, formato único de error (incluido el error por fila de carga), paginación, idempotencia de las acciones (aprobar, enviar, recibir), contratos de los trabajos en cola, correspondencia Better Auth ↔ dominio (§3.2).
- Consume: campos funcionales de 01 a 05; reglas de seguridad de 06.

**08 Etapas y construcción**
- Define: listas de IDs por etapa (las compila desde el campo Etapa de cada requisito; no lo reasigna), bloques de trabajo de punta a punta y su orden, criterios de cierre y demo por bloque, método (3 a 5 agentes en paralelo en copias separadas, TDD, revisión independiente, unión solo con todas las pruebas en verde, incluidas las de aislamiento), promoción entre ambientes, cuentas que crea el fundador y cuándo, validación de mercado (15 a 20 entrevistas, 3 a 5 pilotos).
- Consume: IDs, etapa y plan de todos los capítulos; ambientes y puertas (06).

### 10.2 Contratos que cruzan capítulos

| Contrato | De → a | Contenido mínimo |
|---|---|---|
| C1 Datos aceptados | 02 → 03 | Hechos (`venta`, `foto_stock`, `comprometido`, OC y recepciones externas) por `fecha_datos`, solo de cargas `aceptada`. Nunca de una carga rechazada, en cuarentena o reemplazada |
| C2 `resultado_motor` | 03 → 04, 05 | Por `corrida_id` × `producto_id` × `sucursal_id`: `dd`, `sigma_mensual`, `plazo_dias_habiles`, `fuente_plazo`, `revision_dias_habiles`, `stock_fisico`, `comprometido`, `transito`, `posicion_inventario`, `es_ya_en_borrador`, `clase_frecuencia`, `clase_valor`, `patron_demanda`, `es_critico`, `semaforo`, `paso_arbol`, `modo`, `variante` (`rs`, `rss`), `origen_politica` (alcance de donde viene), `csl_objetivo`, `factor_seguridad`, `stock_seguridad`, `punto_pedido`, `nivel_objetivo`, `quiebres_esperados_anio`, `sugerido` (unidades base), `sugerido_unidades_compra`, `redondeo_aplicado`, `fuente_abastecimiento` (`directa`, `bodega_central`, `contra_pedido`), `motivos[]`, `banderas[]`, `explicacion` (C3, guardada en `resultado_motor_explicacion`). Además, pedidos por 04 y 07: `proveedor_id` (proveedor usado para R y L), `politica_asignada_id`, `unidad_compra`, `factor_compra`, `transito_a_tiempo` (T_L), `semaforo_motivos[]`, `es_riesgo_quiebre`, `exceso` [u] (calculado sobre IP, §4.3) y `monto_exceso_clp`, para que el indicador, la tarjeta y la columna física usen la misma fórmula (04 RF-SUG-002.CA3, RF-IND-005.CA1). 03 RF-MOT-130 fija la lista completa |
| C3 Explicación | 03 → 04, 05 | Lista ordenada de pasos `{codigo_paso, titulo, formula, plantilla, valores{}, texto}`. 03 es dueño de las plantillas; 04 y 05 las muestran sin reescribir los números |
| C4 Propuesta | 05 (mecanismo) ↔ dueño de la entidad | `{tipo, origen, entidad, entidad_id, cambio, estado, vence_en}`. Aplicarla llama a la misma operación de la API que usaría la persona, con su rol y sus permisos. Los tipos son los del catálogo único que sigue; cada capítulo valida y aplica los de sus entidades |
| C5 Estado de compras | 04 → 03 | Líneas de OC con estado, saldo, `fecha_esperada` y `es_atrasada`; recepciones con fecha y cantidad; recepciones inferidas pendientes de confirmar; traslados enviados con saldo por recibir; productos "ya en borrador" |
| C6 Límites y funciones | 01 → todos | `funcion_habilitada(empresa, clave)`, `limite(empresa, clave)`, `uso(empresa, clave)` |
| C7 Contexto de empresa | 06 → todos | `empresa_id`, `usuario_id`, `rol`, `sucursal_ids` permitidas y `acceso_soporte_id`, fijados por el servidor desde la sesión antes de cualquier consulta y antes de llamar al modelo. Ningún cliente ni Abastin los elige |
| C8 Eventos | emisor → 01 (avisos) y 06 (monitoreo) | §10.3 |
| C9 Simulación de opciones | 03 → 05 | Para un segmento y cada política candidata, con los datos de la pyme: inventario promedio [CLP], pedidos al mes, quiebres esperados al año, y por qué el árbol recomienda una |
| C10 Ajustes y reglas vigentes | 04 → 03 | `ajuste_manual` vigentes por par (`modo`, `valor`, orden de creación) y `regla_recurrente` activas con su `proxima_ejecucion`; 03 calcula `aporte` y `cantidad_resultante` (03 §3.13, RF-MOT-120, RF-MOT-121) y 04 los muestra |

**Catálogo único de tipos de propuesta (C4).** Todo tipo se nombra `<entidad>.<accion>`, con la entidad de §5 que cambia, y lleva el nombre que le da el dueño de esa entidad. `propuesta.tipo` acepta solo esta lista, que es la unión de los tipos de 01 §6.3, 02 §5.5, 03 RF-MOT-150, 04 §6.2 y 05 §3.6. Es la lista que recorre la prueba de 05 RF-ABA-052.CA6 y la que valida `propuesta.tipo` (07). Un tipo nuevo se pide al dueño de este archivo. "Origen típico" es indicativo: un tipo puede venir de cualquier origen de `propuesta.origen`.

| Tipo | Entidad (dueño) | Quién la confirma | Origen típico | Reemplaza a |
|---|---|---|---|---|
| `onboarding.responder` | `onboarding` y su destino (05; destino en 01, 02 o 03) | Administrador | abastin | `respuesta_onboarding` (05) |
| `pregunta_caso.responder` | `pregunta_caso` y su destino (05; destino en 02, 03 o 04) | El rol que puede aplicar el destino | abastin | `respuesta_caso` (05) |
| `mapeo_columnas.confirmar` | `mapeo_columnas` (02) | Quien subió, Administrador, Comprador | abastin | `mapeo_columnas` (05) |
| `politica_asignada.guardar` | `politica_asignada` (03) | Administrador | abastin | `politica` (05) |
| `configuracion_motor.crear_version` | `configuracion_motor` (03), incluida la clave `comprometido_fuente` | Administrador | abastin | `configuracion` (05); `empresa.comprometido_fuente` (02) |
| `proveedor.condiciones` | `proveedor` (02) | Administrador | abastin | `proveedor` (05) |
| `dia_pedido_proveedor.guardar` | `dia_pedido_proveedor` (02) | Administrador | abastin | `proveedor` (05) |
| `calendario.guardar` | `calendario` (02) | Administrador | abastin | `calendario` (05) |
| `dia_especial.crear` | `dia_especial` (02) | Administrador | abastin | `calendario` (05) |
| `producto.marcas` | `producto` (02): ciclo de vida, crítico, temporada, kit virtual | Administrador | abastin, motor, usuario | `marca_producto` (05); `producto_estacional` (03) |
| `producto.unidad` | `producto` (02): unidad base, factor, fraccionable | Administrador, Comprador | abastin | — |
| `producto.historia_desde` | `producto` (02) | Administrador | usuario | — |
| `producto_equivalencia.crear` | `producto_equivalencia` (02) | Administrador | motor, usuario | `reemplazo_codigo` (03) |
| `producto_proveedor.condiciones` | `producto_proveedor` (02) | Administrador, Comprador | abastin | — |
| `mapeo_documento.guardar` | `mapeo_documento` (02) | Administrador | abastin | — |
| `cliente_relacionado.crear` | `cliente_relacionado` (02) | Administrador | abastin | — |
| `venta.marcar_especial` | `venta` (02) | Administrador, Comprador | motor | `venta_especial` (03) |
| `ruta_traslado.guardar` | `ruta_traslado` (02, plan Pago) | Administrador | abastin | — |
| `empresa.actualizar_datos` | `empresa` (01) | Administrador | abastin | — |
| `sucursal.crear` | `sucursal` (01) | Administrador | abastin | — |
| `sucursal.actualizar` | `sucursal` (01) | Administrador | abastin | — |
| `recepcion.confirmar_inferida` | `recepcion` (04) | Comprador, Administrador, Encargado del destino | motor | `recepcion_inferida` (03, 04); `confirmar_recepcion_inferida` (07) |
| `orden_compra.registrar_fecha_confirmada` | `orden_compra` (04) | Comprador, Administrador | abastin | `oc_fecha_confirmada` (04) |
| `orden_compra_linea.cancelar_saldo` | `orden_compra_linea` (04) | Comprador, Administrador | abastin | `oc_cerrar_saldo` (04, 05) |
| `ajuste_manual.crear` | `ajuste_manual` (04) | Comprador, Administrador | abastin | `ajuste_crear` (04); `ajuste_manual` (05) |

Retirado: `oc_borrador_crear` (04), que habría sido `orden_compra.crear_borradores`. Abastin no arma órdenes de compra; lleva al armado de 04, que agrupa por proveedor y respeta mínimos y múltiplos (05 RF-ABA-070.CA3). La clave de deduplicación de `recepcion.confirmar_inferida` es `recepcion_inferida:<orden_compra_id>:<fecha>` (una propuesta por OC y día, 03 RF-MOT-024.CA1).

### 10.3 Eventos de dominio y avisos

Cada emisor define cuándo se emite el evento. 01 define cómo se entrega el aviso (bandeja y correo, con preferencias) y fija en 01 §7.2 el correo por defecto y si es obligatorio para cada evento de esta tabla. Esta es la lista cerrada contra la que 07 valida `notificacion.evento`: un evento nuevo se pide al dueño de este archivo.

Todo evento debe traer en su contenido el identificador del proceso que lo originó (`corrida_id`, `carga_id` o el del trabajo programado), para que 01 agrupe los avisos repetidos en uno (C8; 01 RF-PLAT-112.CA2).

| Evento | Emisor | Cuándo | Avisa a |
|---|---|---|---|
| `carga.aceptada` | 02 | Carga aceptada | Quien subió. El evento no pide una corrida: la pide 02 una vez por envío (02 RF-DAT-076, 03 RF-MOT-002) |
| `carga.rechazada` | 02 | Carga rechazada | Quien subió |
| `carga.en_cuarentena` | 02 | Carga en cuarentena | Quien subió, Administradores, Compradores |
| `carga.inicial_completa` | 02 | Se completa la carga inicial (02 RF-DAT-080) | Administradores |
| `datos.antiguos` | 02 | A la hora `aviso_datos_antiguos_hora`, una sucursal tiene datos más antiguos que `aviso_datos_antiguos_dias_habiles` (02 RF-DAT-092) | Administradores, Compradores, Encargados de la sucursal |
| `carga.esperando_mapeo` [E2] | 02 | Llega por conector una carga sin mapeo que calce (02 RF-DAT-200) | Administradores, Compradores |
| `conector.correo_rechazado` [E2] | 02 | Llega un correo de un remitente no autorizado o no autenticado, o sin adjuntos aceptados (02 RF-DAT-200) | Administradores |
| `corrida.exitosa` | 03 | Corrida diaria o manual exitosa | Usuarios de la empresa (según preferencia) |
| `corrida.fallida` | 03 | Reintentos agotados | Super-admin (alerta); usuarios (con la fecha del último cálculo bueno) |
| `proveedor.plazo_mayor` | 03 | Plazo medido supera al declarado (aviso del asesor permanente, Pago) | Compradores, Administradores |
| `oc.por_aprobar` | 04 | OC enviada a aprobación | Administradores |
| `oc.aprobada`, `oc.rechazada` | 04 | Resultado de la aprobación | Quien la creó |
| `oc.atrasada` | 04 | Línea pasa a atrasada (RF-COM-020) | Compradores, Administradores, Encargados del destino |
| `oc.envio_fallido` | 04 | El correo de una OC falló o rebotó (04 RF-COM-011) | Quien la envió |
| `oc.correo_pausado` | 04 | Se pausa el envío de OC por correo de la empresa por rebotes o quejas (04 RF-COM-024.CA4) | Administradores; super-admin (alerta `correo_oc_pausado`) |
| `oc.recepcion_registrada` | 04 | Se registra una recepción de la OC (04 RF-COM-014) | Quien creó la OC |
| `oc.recepcion_por_confirmar` | 04 | Una OC en camino llegó a su fecha esperada y nadie ha confirmado si llegó: un aviso por OC y día hábil, hasta 5 (04 RF-COM-035). Solo en la bandeja, sin correo | Encargados del destino; desde el 3.er día hábil, también el encargado de compras y su reemplazo (05 RF-ABA-150); sin Encargado en el destino, el encargado de compras desde el primer día |
| `traslado.enviado`, `traslado.con_diferencia` | 04 | Traslado enviado; recibido con diferencia | Encargados del destino; Comprador que lo creó y Administradores |
| `traslado.atrasado` | 04 | Traslado pasa a atrasado (§6.2; 04 RF-TRA-006) | Compradores, Administradores, Encargados del origen y del destino |
| `solicitud.creada` | 04 | Un Encargado pide un producto para su sucursal (04 RF-COM-031) | Compradores, Administradores |
| `solicitud.resuelta` | 04 | El Comprador acepta o rechaza el pedido de una sucursal (04 RF-COM-031) | Encargados de esa sucursal |
| `linea_base.lista_para_congelar` | 04 | El modo sombra cumple las condiciones para congelar (04 RF-IND-011) | Administradores |
| `propuesta.creada` | 05 | Nueva propuesta pendiente dirigida a alguien distinto de quien conversa | El usuario que puede resolverla |
| `ia.tope_cercano`, `ia.tope_alcanzado` | 05 | Consumo de IA llega a `ia_tope_aviso_fraccion` (0,80) y al 100% del tope | Administradores; super-admin (alerta `tope_ia` al 100%) |
| `empresa.creada` | 01 | Empresa creada por registro autoservicio o alta asistida | Super-admin |
| `empresa.sin_carga` | 01 | Sin cargas aceptadas en `alerta_sin_carga_dias_habiles` | Super-admin (alerta) |
| `empresa.limite_alcanzado` | 01 | El uso de sucursales, usuarios o productos llega a su límite (una vez hasta que vuelve a quedar bajo él) | Administradores; super-admin (alerta `limite_alcanzado`) |
| `empresa.plan_cambiado` | 01 | Activación de Pago, baja a Gratis o cambio de precio, forma de cobro o límites | Administradores |
| `empresa.suspendida`, `empresa.reactivada` | 01 | El super-admin suspende o reactiva la empresa | Administradores |
| `empresa.borrado_programado` | 01 | La empresa pasa a `por_eliminar` | Administradores; super-admin (alerta `borrado_solicitado`) |
| `empresa.borrado_cancelado` | 01 | Se cancela el borrado dentro del plazo | Administradores; super-admin |
| `empresa.borrado_fallido` | 01 | Falla el borrado de la empresa | Super-admin (alerta `borrado_fallido`) |
| `invitacion.aceptada` | 01 | Una persona acepta su invitación | Quien invitó |
| `solicitud_plan.creada` | 01 | Nueva solicitud de plan de pago | Super-admin |
| `solicitud_plan.actualizada` | 01 | La solicitud cambia de estado o de fecha de llamada | Administradores si la movió el super-admin; super-admin si la movió un Administrador |
| `acceso_soporte.solicitado` | 01 | Super-admin pide acceso | Administradores |
| `acceso_soporte.autorizado` | 01 | Un Administrador autoriza el acceso | Super-admin; los demás Administradores |
| `acceso_soporte.terminado` | 01 | El acceso pasa a `rechazado`, `revocado` o `vencido` | Administradores; super-admin |
| `usuario.2fa_restablecida` | 01 | El super-admin restablece la 2FA de un usuario (01 RF-ADM-043) | Administradores de cada empresa del usuario |
| `usuario.cambio_correo_pedido` | 01 | Se pide un cambio de correo asistido (01 RF-ADM-044) | Los demás Administradores de cada empresa donde el usuario es Administrador |
| `usuario.correo_cambiado` | 01 | Se aplica un cambio de correo asistido (01 RF-ADM-044) | Administradores de cada empresa del usuario |

---

## 11. Decisiones abiertas y propuestas de este archivo

Los capítulos usan estos valores, marcados [PROPUESTA], hasta que el fundador los confirme.

| # | Propuesta o pendiente | Dónde | Decide |
|---|---|---|---|
| 1 | Estados `por_aprobar` y `aprobada` en la OC; toda OC requiere aprobación de un Administrador, que puede aprobar la suya | §6.1 | Fundador |
| 2 | Estado `solicitada` en la solicitud de plan de pago | §6.5 | Fundador |
| 3 | Estado `rechazado` en el acceso de soporte; duración 72 h por defecto y 30 días como máximo; alcance de lectura o de lectura y escritura | §6.6, §8.6 | Fundador |
| 4 | Estado `por_eliminar` con 14 días de arrepentimiento antes del borrado | §6.7, §8.6 | Fundador y 06 (Ley 21.719) |
| 5 | Límites del plan Pago (16 sucursales, 30 usuarios, 50.000 productos) y topes de IA (2 USD Gratis, 30 USD Pago) | §7.2 | Fundador |
| 6 | Precio del plan Pago | §7.2 | Fundador |
| 7 | A lo más una bodega central por empresa en la etapa 1 | §4.1, §5.1 | Fundador |
| 8 | El Encargado registra recepciones y marca traslados de sus sucursales (se lee como "cargar datos de sus sucursales") | §9 | Fundador |
| 9 | Plazo por defecto 10 días hábiles; calendario por defecto de lunes a viernes | §8.2 | Fundador; 03 |
| 10 | Ventana de censura de 120 días hábiles; umbral de redondeo de la clase B de 0,25; 3 reintentos de corrida; las claves nuevas del motor marcadas [PROPUESTA] (03 §3.16, pregunta F-10 de 03 §8) | §8.2 | 03 |
| 11 | Aviso de datos antiguos a 1 día hábil; alerta al fundador a 5 días hábiles sin carga aceptada | §8.3, §8.6 | Fundador |
| 12 | Tamaño máximo de archivo de 100 MB y demás claves nuevas de §8.3, §8.4, §8.5 y §8.6 marcadas [PROPUESTA] (cada capítulo dueño las lista en sus decisiones abiertas) | §8.3 a §8.6 | Dueño de cada clave; fundador |
| 13 | Rango del factor de pérdida f_p: 0,2 a 0,6 mientras la pyme no responda la pregunta OB14 del onboarding (05 RF-ABA-010; [EXP §11 pregunta 33]) | §8.5 | 04 con el fundador |
| 14 | Qué pasa al bajar de Pago a Gratis (sucursales y usuarios sobre el límite, datos de red) | §7 | 01 con el fundador |
| 15 | Cómo se exige la 2FA a un Administrador que entra con Google. Resuelto por 06 RF-SEG-011: se exige también al entrar con Google, y no hay dispositivo confiable (la 2FA se pide en cada inicio de sesión). El super-admin no puede entrar con Google (06 RF-SEG-011.CA6) | §9 | 06 (cerrado) |
| 16 | Precios de los modelos de IA para estimar el costo (tabla de 05 RF-ABA-110, sin verificar contra la página vigente), y costo de partida (60 a 100 USD al mes más la IA) con precios vigentes | §8.6 | 05 y 06 |
| 17 | Plazos de retención de §8.7. Cerrado en los documentos: 00 y 06 usan las mismas claves y valores, y 07 §3.7.1 solo dice dónde aplica cada clave (90 días los resultados, 35 la explicación, 90 los archivos aceptados, 25 meses la foto mensual, 180 días las conversaciones). La confirmación del fundador es la pregunta 10 de 06 §11 | §8.7 | Fundador, con 06 (Ley 21.719) |
| 18 | Pedir que la IA procese en EE.UU. (`ia_inferencia_geo` = `us`), con un recargo sin verificar. 05 recomendaba no fijarlo y dejó la evaluación a 06, que lo fija por la Ley 21.719 | §8.6 | Fundador, con 06 |
| 19 | Spec maestro. Cerrado: el editor jefe lo creó el 01-11-2026 en la ruta de §1.2 | §1.2 | Editor jefe (cerrado) |
| 20 | Además de ver sugerencias y armar OC (decisión 10), el Comprador puede enviar al proveedor una OC ya aprobada, registrar recepciones y confirmar las inferidas, cerrar saldos y anular sus OC no enviadas, liberar o descartar cargas en cuarentena, y crear y mover traslados. Solo aprobar la OC queda para el Administrador | §9; 02 RF-DAT-140; 04 §3.6 a §3.8 | Fundador |
