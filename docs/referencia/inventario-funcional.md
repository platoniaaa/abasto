# Inventario funcional del prototipo: qué hacía, para quién, y qué rescatar

> Insumo para el documento de requerimientos funcionales del SaaS de compras.
> Fuente: lectura del código del prototipo académico (repo A = plataforma web FastAPI + Next.js; repo B = motor de cálculo y módulo post-venta). Todo lo que se afirma sobre el prototipo lleva su cita `(A:ruta:línea)` o `(B:ruta:línea)` para que un revisor lo compruebe.
>
> Convenciones:
> - **[HOY]** = lo que el prototipo hace tal cual está en el código.
> - **[MEJORA]** = propuesta para el SaaS nuevo; no es un hecho del prototipo.
> - Veredicto por funcionalidad: **NÚCLEO-MVP** (va en la primera versión), **DESPUÉS** (vale la pena, pero no en el MVP), **FUERA** (no corresponde al producto o era un caso particular del cliente cero).
> - Vocabulario genérico: "empresa" (tenant), "ubicación/sucursal", "bodega central (CD)", "proveedor", "lista de precios del proveedor", "ERP", "marca", "motor" (el programa que calcula el sugerido), "la herramienta de BI anterior" (de donde salía el sugerido en la fase 0).

---

## 0. Contexto en dos párrafos

El prototipo nació para replicar en una web un modelo de reposición que vivía en una herramienta de BI: una tabla de sugerido por producto × sucursal, ficha de detalle, export a Excel y sugerencias manuales, con la arquitectura preparada para fases siguientes (reglas configurables, multi-empresa, chatbot, compra asistida) (A:prompt_claude_code_plataforma_sugerido.md:17-27). Con el tiempo creció a 30+ pantallas: carros por proveedor, requerimientos de sucursal, configuración del modelo versionada, simulador, panel de inventario, tablero mensual, lista de precios, inventario cíclico, incidencias, usuarios y un chatbot con herramientas (A:apps/web/components/sidebar.tsx:68-89).

Dos rasgos del prototipo condicionan todo lo que sigue. Primero, **el motor no corre en la nube**: corre en un PC de la empresa que lee archivos Excel de carpetas sincronizadas y publica el resultado a la plataforma por API; la web solo puede "dejar pedido" un recálculo (A:apps/api/src/routers/actualizacion.py:1-12; B:docs/adr/0004-fuentes-sin-ti.md:22-27). Segundo, **es mono-empresa de hecho**: todas las tablas llevan `tenant_id`, pero siempre se llena con un valor fijo de configuración (A:apps/api/src/routers/sugerencias_manuales.py:395; A:apps/api/src/models/requerimiento.py:45), y varias reglas traen listas de sucursales o prefijos escritos en el código (A:apps/api/src/services/instock_service.py:43; A:apps/api/src/services/sugerido_service.py:49,57).

---

## 1. Roles del prototipo y qué veía cada uno

### 1.1 Cómo se decide el rol

**[HOY]** La cuenta tiene cuatro banderas en la tabla de usuarios (`es_admin`, `solo_lectura`, `es_vendedor`, `activo`) más una lista opcional de sucursales permitidas (A:apps/api/src/routers/usuarios.py:82-100). El login devuelve además permisos "especiales" calculados por correo contra variables de entorno del servidor: calibrar el modelo, pedir recálculo, editar precios, ver accesos (A:apps/api/src/routers/auth.py:46-54; A:apps/api/src/services/auth.py:221-284). El rol de inventario cíclico (`admin`/`bodega`) vive en otra tabla y se consulta aparte al entrar (A:apps/api/src/services/inventario_ciclico_service.py:94-103; A:apps/web/components/sidebar.tsx:117-120).

**[HOY]** La sesión es un token firmado HMAC con expiración; la clave se guarda con PBKDF2 (A:apps/api/src/services/auth.py:28-31,53-57). Cada petición revalida que la cuenta exista y siga activa (A:apps/api/src/services/auth.py:77-102).

**[HOY]** El menú se filtra en el navegador, pero **el gate real está en el servidor**: los routers se montan con dependencias que bloquean por rol, y hay un comentario explícito de que "esconder el menú no alcanza, la URL sigue existiendo" (A:apps/api/src/main.py:124-169; A:apps/api/src/services/auth.py:176-187).

### 1.2 Tabla de roles

| Rol | Cómo se marca | Qué veía (menú) | Qué podía hacer | Citas |
|---|---|---|---|---|
| **Admin** | `es_admin` | Todo el menú de abastecimiento + Canal digital, Cargar datos, Usuarios (ítems `soloAdmin`) | Todo: carga de datos, fuentes, usuarios, gestionar incidencias, comparar motores, tomar snapshot, aplicar vigencias de precio. Tiene todos los permisos especiales sin estar en las listas | A:apps/web/components/sidebar.tsx:85-88,109-114; A:apps/api/src/main.py:157-163; A:apps/api/src/services/auth.py:105-116 |
| **Comprador / Abastecimiento** (usuario normal) | ninguna bandera | Sugerido, Tablero, Compras, Requerimientos, Pegar lista, Catálogo, Sugerencias, Ventas, Inventario, InStock, Precios, Simulador, Incidencias, Auditoría, Modelo | Ver y operar todo lo de compras; crear sugerencias manuales, pedidos, requerimientos (resolver), InStock manual; ver precios y exportar | A:apps/web/components/sidebar.tsx:68-84; A:apps/api/src/main.py:128-150 |
| **Solo lectura** | `solo_lectura` | Igual al comprador menos Requerimientos, Pegar lista y Sugerencias (`ocultarSoloLectura`) | Ve todo; no puede crear/editar/borrar sugerencias, pedidos ni InStock (`requiere_escritura`). Sí puede resolver requerimientos (no pasa por ese gate) | A:apps/web/components/sidebar.tsx:72-75; A:apps/api/src/services/auth.py:119-132; A:docs/usuarios.md:52 |
| **Vendedor de sucursal** | `es_vendedor` + al menos una sucursal | Menú propio de 3 ítems: Productos, Nuevo requerimiento, Mis requerimientos ("otro menú, no el completo con cosas escondidas") | Consultar productos sin costo, armar y seguir requerimientos de SU sucursal. Todo lo demás responde 403, incluido el chat. Auditoría y campanita solo muestran lo suyo | A:apps/web/components/sidebar.tsx:59-66; A:apps/api/src/services/auth.py:176-187; A:apps/api/src/routers/usuarios.py:225-232; A:apps/api/src/routers/auditoria.py:77-82,117-121 |
| **Bodega (inventario cíclico)** | fila en `ic_rol` con rol `bodega` | Si no es admin, ve SOLO "Inventario cíclico" | Contar, comentar y subir evidencia en sus sucursales; no carga ni marca "requiere evidencia" | A:apps/web/components/sidebar.tsx:55-57,105-108; A:apps/api/src/routers/inventario_ciclico.py:205-217,238-264 |
| **Permisos especiales por correo** (no son roles) | variables de entorno: calibración, actualizar, precios, ver accesos | Configuración (`soloCalibracion`); botón "Actualizar ahora"; edición de precios; pestaña Accesos | Se evalúan "admin O está en la lista" | A:apps/web/components/sidebar.tsx:84; A:apps/api/src/services/auth.py:209-284; A:docs/usuarios.md:68-89 |
| **Cuenta del motor** | una cuenta admin cuyo correo está en `EMAILS_MOTOR` | No usa la web | Publica el sugerido y las tablas auxiliares por API con el mismo token de un usuario; la pantalla de usuarios la marca "La usa el motor" y avisa que cambiarle la clave la rompe | A:docs/usuarios.md:91-110; A:apps/api/src/routers/usuarios.py:78-80,175-180 |
| **Agente del PC** (no es usuario) | cabecera `X-Agente-Secret` | — | Toma del buzón las solicitudes de recálculo/actualización y reporta cómo terminó | A:apps/api/src/routers/actualizacion.py:10-13,75-78,301-358 |

**[HOY]** Página de inicio por rol: vendedor → Mis requerimientos; bodega no admin → Inventario cíclico; el resto → Sugerido (A:apps/web/app/login/page.tsx:11-17). El sugerido redirige al vendedor si llega por URL (A:apps/web/app/page.tsx:53-58).

**[HOY]** Reglas de autoprotección del admin: no puede quitarse el admin, desactivarse ni marcarse vendedor a sí mismo; la cuenta del motor no puede ser vendedor; un vendedor necesita al menos una sucursal (A:apps/api/src/routers/usuarios.py:156-180,225-232).

**[MEJORA]** Para el SaaS: roles como dato (no banderas sueltas ni listas por correo en variables de entorno), alcance por ubicación como atributo del rol, y un rol "dueño de la empresa" distinto del "admin de la plataforma". Mantener la idea de **menú distinto por rol** (no el mismo menú con cosas escondidas) y el gate en el servidor.

---

## 2. Catálogo de funcionalidades por módulo

Formato por funcionalidad: para qué sirve · cómo funciona [HOY] · reglas no obvias · veredicto.

### 2.1 Sugerido (grilla, filtros, KPIs, pestañas, export)

#### 2.1.1 Grilla del sugerido por producto × ubicación
**Para qué sirve.** Es la pantalla principal del comprador: cuánto pedir de cada producto en cada sucursal, con el contexto para decidir (stock, tránsito, demanda, proveedor, clase).

**[HOY] Flujo.**
1. La página pide hasta 5.000 filas ordenadas por sugerido descendente y los KPIs por separado (A:apps/web/app/page.tsx:212-238).
2. El endpoint aplica alcance (sucursales del usuario, sucursales cerradas, productos internos) y luego los filtros de pantalla (A:apps/api/src/routers/sugerido.py:86-98; A:apps/api/src/services/sugerido_service.py:172-193,196-268).
3. Sobre las filas del motor se suman, en Python, las sugerencias manuales vigentes, la regla de mínimos (InStock), el margen y lo "ya pedido"; además se inyectan filas sintéticas para pares que el motor no trae pero alguien pidió a mano (A:apps/api/src/services/sugerido_service.py:1254-1420).
4. Click en una fila abre la ficha producto × sucursal (A:apps/web/app/page.tsx:446-452).
5. Filtros y columnas se recuerdan por usuario en el navegador (A:apps/web/app/page.tsx:60-83,33-48).

**Reglas no obvias.**
- Si el usuario escribe algo en la búsqueda, se anulan "solo pedir", "solo nacionales" y la vista: "cuando escribe un código quiere ver TODAS las coincidencias aunque sea pedir=No" (A:apps/api/src/services/sugerido_service.py:228-236).
- Una sugerencia manual "gana" sobre el toggle "solo pedir": la fila real se muestra igual aunque el modelo diga No (A:apps/api/src/services/sugerido_service.py:1289-1296).
- Regla opcional "stock cubre + sin venta el mes anterior → no pedir": marca `pedir=No` sin tocar el número, y solo se aplica si el mes anterior está cargado ("ante la duda no se aplica: es preferible sugerir de más que ocultar compras") (A:apps/api/src/services/sugerido_service.py:848-946, guarda en 884-896). No toca pares con decisión explícita (manual o mínimo) (A:apps/api/src/services/sugerido_service.py:1400-1405).
- Los filtros de columna del grid viajan al servidor solo para KPIs y Excel, no para las filas: "para que KPIs, conteo y Excel sean EXACTOS sobre el total" (A:apps/api/src/services/sugerido_service.py:260-267; A:apps/web/app/page.tsx:132-137).
- El total devuelto se ajusta para cuadrar con lo que se entrega: "si no, el Excel trae N filas y el contador dice otra cosa" (A:apps/api/src/services/sugerido_service.py:1417-1420).
- Sucursales cerradas y productos internos se excluyen por una lista fija en el código (A:apps/api/src/services/sugerido_service.py:47-58). **[MEJORA]** deben ser configuración por empresa.

**Veredicto: NÚCLEO-MVP.** Es el producto. Lo que cambia: el motor corre en la nube y la grilla lee de la tabla publicada, sin inyecciones en Python de tres orígenes distintos; las excepciones (manual, mínimo) deben entrar al cálculo, no a la presentación.

#### 2.1.2 Filtros y opciones de los desplegables
**[HOY]** Filtros: búsqueda libre, sucursal, ABC, marca, tipo de origen, proveedor (contiene y lista exacta), solo pedir (default sí), solo nacionales, vista (A:apps/api/src/routers/sugerido.py:57-83). Las opciones de los desplegables salen de un endpoint liviano con los valores distintos del sugerido, sin aplicar los filtros de pantalla ("un desplegable que se achica según lo que ya se filtró no deja volver atrás") (A:apps/api/src/services/sugerido_service.py:1762-1794). Hay un botón "Limpiar filtros" que resetea los del servidor y los del grid pero conserva la vista (A:apps/web/app/page.tsx:139-153).

**Veredicto: NÚCLEO-MVP.**

#### 2.1.3 KPIs (tarjetas) y gráficos
**[HOY]** Cuatro-cinco tarjetas: total sugerido, valor, productos, proveedores, filas; desglosan cuánto viene de manuales y de la regla de mínimos (A:apps/api/src/services/sugerido_service.py:1673-1715). Hasta mediados de 2026 las tarjetas ignoraban las manuales "y los números de arriba no cuadraban con los de abajo" (A:apps/api/src/services/sugerido_service.py:1683-1686). Gráficos plegables agrupados por sucursal/marca/proveedor, top 15 por valor (A:apps/api/src/services/sugerido_service.py:1719-1759; A:apps/web/app/page.tsx:402-419).

**Veredicto: NÚCLEO-MVP** (tarjetas); gráficos **DESPUÉS**.

#### 2.1.4 Pestañas de proceso: Todas / Compra sucursal / Compra CD / Distribución CD → sucursales
**Para qué sirve.** Separar tres decisiones distintas: lo que cada local compra directo, lo que la bodega central compra, y lo que la bodega central reparte.

**[HOY]** Las pestañas solo se muestran al admin (A:apps/web/app/page.tsx:372-392). Cada vista es un filtro SQL: "sucursales" = no abastece por CD y no es el CD; "cd" = la fila del CD; "distribución" = abastece por CD y tiene traslado o sugerido > 0 (A:apps/api/src/services/sugerido_service.py:236-259). Cada pestaña recuerda su propio set de columnas (A:apps/web/app/page.tsx:33-48). El identificador de la bodega central está escrito en el código (A:apps/api/src/services/sugerido_service.py:240; A:apps/api/src/services/nivel_maximo.py:52).

**Veredicto: DESPUÉS.** Solo aplica a empresas con bodega central; debe activarse por configuración ("esta empresa tiene CD: sí/no, cuál ubicación es").

#### 2.1.5 Ficha producto × ubicación (vista de detalle)
**[HOY]** Muestra el mismo registro de la grilla, con la regla de mínimos y el margen aplicados "para que la ficha muestre lo mismo que las columnas" (A:apps/api/src/routers/sugerido.py:166-181), más: gráficos de stock, reposición, composición, ventas 12 meses, grupo de reemplazos, historia diaria, bloque de pedidos, sugerencias manuales del par y botón de reportar incidencia (A:apps/web/components/vista-detalle-producto.tsx:9-18,63-72). Códigos con "/" se soportan en la ruta (A:apps/api/src/routers/sugerido.py:160-165).

**Veredicto: NÚCLEO-MVP** (ficha con explicación del número); historia y reemplazos **DESPUÉS**.

#### 2.1.6 Columnas configurables con explicación
**[HOY]** Cada columna tiene etiqueta, tipo, visibilidad por defecto y un texto `info` que se muestra al pasar el mouse (A:apps/web/lib/columnas.ts:14-22,24-70). El modal de columnas las lista con su tooltip, persiste en el navegador y tiene "Restaurar por defecto" (A:apps/web/components/configurar-columnas.tsx:25-50). Columnas destacadas: meses con venta 3/6/12, venta mes a mes (12 columnas con el mes real en el título), nivel máximo, ya pedido, reemplazado por, margen (A:apps/api/src/services/excel_export.py:23-120).

**Veredicto: NÚCLEO-MVP.**

#### 2.1.7 Exportar a Excel exactamente lo filtrado
**[HOY]** El export recibe filtros + filtros de columna + columnas visibles + el orden que el usuario dejó en el grid ("si ordenó por Proveedor, el Excel tiene que salir por Proveedor") y genera el set filtrado COMPLETO, no las 5.000 de pantalla (A:apps/web/app/page.tsx:287-306; A:apps/api/src/routers/sugerido.py:184-213). Las etiquetas del Excel son la lista blanca de columnas exportables (A:apps/api/src/services/excel_export.py:18-23). La restricción por sucursal del usuario se aplica siempre en el servidor, ignorando el body (A:apps/api/src/routers/sugerido.py:189-192).

**Veredicto: NÚCLEO-MVP.**

#### 2.1.8 Reposición al nivel máximo (regla aplicada al publicar)
**[HOY]** Al cargar el sugerido, la plataforma calcula un nivel máximo entero = techo(demanda diaria × (ciclo + lead time) + stock de seguridad) y pide el faltante completo como PISO ("nunca baja un sugerido existente"), solo para clases de rotación (configurable AB o ABCD) y con demanda > 0; luego rehace la cadena de traslados del CD por producto (A:apps/api/src/services/nivel_maximo.py:1-46,82-126,135-166,179-248). El motivo documentado: miles de filas bajo su máximo sugerían cero por redondeo (A:apps/api/src/services/nivel_maximo.py:3-17).

**Veredicto: NÚCLEO-MVP** como regla del motor, no como post-proceso de la carga.

#### 2.1.9 Margen y precio de venta en la grilla
**[HOY]** Si la fila trae precio de lista del proveedor y costo, se calculan margen unitario, %, margen del sugerido y sobrecosto vs precio al distribuidor; sin precio o costo quedan vacíos ("no se inventan márgenes") (A:apps/api/src/services/margen.py:1-19,56-84; A:ENTREGA-backlog-julio.md:18-28). Los campos de precio provienen de dos listas de proveedor concretas (A:apps/api/src/services/margen.py:23-28). **[MEJORA]** generalizar a "precio de venta vigente" de cualquier origen.

**Veredicto: DESPUÉS.** Útil para priorizar compra y para el panel de ahorro; depende de tener precio de venta.

### 2.2 Sugerencias manuales y recurrentes

#### 2.2.1 Sugerencia manual de un producto ("las tres frases")
**Para qué sirve.** Que una persona agregue compra encima (o en lugar) de lo que calcula el modelo: pedido especial, promoción, quiebre que el modelo no ve.

**[HOY] Flujo.**
1. El modal pide completar una de tres frases: "quiero N unidades más, una sola vez", "quiero que nunca haya menos de N", "quiero que siempre alcance para N días de venta" (A:apps/web/components/modal-sugerencia-manual.tsx:3-17; A:apps/api/src/services/modelo_negocio.md:143-148).
2. Antes de guardar, el modal consulta el contexto del par (stock, en camino, lo que ya pide el sistema, venta diaria, lo que ya hay cargado) y una vista previa que explica "de dónde sale el número" (A:apps/api/src/routers/sugerencias_manuales.py:178-258; A:apps/web/components/modal-sugerencia-manual.tsx:90-100).
3. Al guardar, el servidor valida que el código exista (A:apps/api/src/routers/sugerencias_manuales.py:76-91), convierte días/nivel a unidades descontando stock + tránsito + sugerido del sistema (A:apps/api/src/services/sugerido_service.py:1869-1881), y si ya está cubierto responde 409 con el desglose en vez de crear una fila en cero (A:apps/api/src/routers/sugerencias_manuales.py:355-380).
4. Si ya existe una para el mismo par, el modal pregunta "Reemplazar" (archiva la anterior y apaga sus reglas) o "Sumar" (A:apps/api/src/services/recurrentes_service.py:350-398).
5. Se registra en auditoría y en la campanita del equipo (A:apps/api/src/routers/sugerencias_manuales.py:402-416).

**Reglas no obvias.**
- "Unidades" suma fijo sin mirar stock; "días" y "mantener" completan un nivel y pueden pedir 0 (A:apps/web/app/sugerencias-manuales/page.tsx:42-78).
- "Días" exige demanda > 0; sin demanda el servidor responde `sin_demanda` en la vista previa y 400 al guardar (A:apps/api/src/routers/sugerencias_manuales.py:243-258,345-353).
- La fecha límite es inclusiva en hora local del negocio: vence al comenzar el día siguiente (A:apps/api/src/routers/sugerencias_manuales.py:9-29).
- Plazo por defecto de la "una sola vez": 7 días; opciones 14, 30 o nunca (A:apps/web/components/modal-sugerencia-manual.tsx:38-39,68-73).

**Veredicto: NÚCLEO-MVP.** Las tres frases son el mejor hallazgo de UX del prototipo.

#### 2.2.2 Sugerencias masivas por filtros y lista pegada
**[HOY]** "Varios productos": aplica una frase a todos los pares que cumplen filtros (sucursal, proveedor, ABC, solo pedir); todas las filas comparten un `lote_id` para borrarlas juntas; omite los pares sin demanda o ya cubiertos y lo dice (A:apps/api/src/routers/sugerencias_manuales.py:422-511). "Pegar lista": texto desde Excel con producto, sucursal y una cantidad por línea (unidades, días o mantener); el encabezado es opcional y se detecta por alias; si una línea trae más de una cantidad manda mantener > días > unidades; los errores no abortan la carga, se devuelven con número de línea; hay vista previa sin guardar (A:apps/api/src/services/carga_manual_service.py:1-23,33-46,81-162; A:apps/api/src/routers/sugerencias_manuales.py:514-627).

**Veredicto: DESPUÉS** (M). La pegada es muy valiosa para pymes que ya viven en Excel.

#### 2.2.3 Reglas recurrentes
**[HOY]** Una regla (individual o por grupo de filtros) se ejecuta cada N días: archiva la instancia anterior que ella creó y crea una nueva recalculada con el stock del momento (A:apps/api/src/services/recurrentes_service.py:1-13,58-126). Se puede pausar/reactivar sin borrar (A:apps/api/src/routers/sugerencias_manuales.py:153-175). Con fecha de término, las instancias nacen con vencimiento y la regla se apaga sola; una limpieza archiva lo que quedó de reglas apagadas (A:apps/api/src/services/recurrentes_service.py:129-142,245-318). El procesamiento lo dispara el motor al final de su corrida porque el cron externo fallaba (A:apps/api/src/routers/admin.py:586-600).

**Veredicto: DESPUÉS** (M). En el SaaS, "nunca menos de N" y "N días de cobertura" deberían ser parámetros del producto × ubicación dentro del motor, no instancias diarias de una sugerencia.

#### 2.2.4 Cierre automático por OC, por "marcar como pedido", y vencimiento
**[HOY]** El motor manda cada mañana las OC de los últimos 90 días; una sugerencia de una sola vez se cierra con la primera OC del mismo producto y sucursal, fecha igual o posterior al día de creación (hora local), y al menos esas unidades; cualquier motivo de compra; queda anotada la OC que la cerró "porque el ERP no dice por qué se hizo una OC" (A:apps/api/src/services/oc_service.py:1-23,93-158). Las instancias de reglas no se cierran por OC (la regla se recalcula) (A:apps/api/src/services/oc_service.py:94-97). También se cierran al "marcar como pedido" (A:apps/api/src/services/recurrentes_service.py:401-427) y se archivan al vencer; archivar, no borrar, "preserva el historial" (A:apps/api/src/services/recurrentes_service.py:321-347). La pantalla lista las "Cerradas por su OC" de los últimos 14 días (A:apps/api/src/routers/sugerencias_manuales.py:261-282).

**Veredicto: NÚCLEO-MVP** en versión simplificada: si la OC nace en el SaaS, la sugerencia se cierra al incluirse en una OC; el cruce heurístico contra OC del ERP queda **DESPUÉS** para empresas que emiten la OC fuera.

#### 2.2.5 Página de sugerencias y detalle "¿esto está aportando?"
**[HOY]** Dos pestañas (únicas, recurrentes) más la regla de mínimos mostrada como regla del sistema de solo lectura (A:apps/web/app/sugerencias-manuales/page.tsx:12,133-160; A:apps/api/src/services/instock_service.py:80-88). El detalle de una sugerencia (única, lote, recurrente o mínimos) lista cada producto con lo que aporta y si está `aporta`, `sin_efecto` o `no_aplica`; nació porque 97 de 262 líneas de la regla de mínimos no agregaban nada y se veían igual que las que sí (A:apps/api/src/services/detalle_sugerencia_service.py:1-27,45-50). Se puede bajar a Excel (A:apps/api/src/routers/sugerencias_manuales.py:118-139).

**Veredicto: DESPUÉS** (S-M).

### 2.3 Compras: carros por proveedor y orden de compra

#### 2.3.1 Carros de compra por proveedor
**Para qué sirve.** Pasar del sugerido por sucursal a "qué le pido a cada proveedor", una línea por producto.

**[HOY] Flujo.**
1. La pantalla pide los carros con `solo_pedir` y muestra KPIs (proveedores, unidades, valor) y una tarjeta plegable por proveedor con sus líneas (A:apps/web/app/compras/page.tsx:19-33,108-122).
2. El servicio reutiliza la MISMA resolución de la grilla (manuales, mínimos incluidos) y suma la compra neta (sugerido menos traslado desde CD) por producto a través de las sucursales (A:apps/api/src/services/compras_service.py:1-24,40-45,104-168).
3. Filas sin proveedor del motor no entran; las fabricadas (manual, mínimo) van a "Sin proveedor asignado" si no se encontró uno en otra fuente (A:apps/api/src/services/compras_service.py:17-23,112-120).
4. Botón "Orden" por proveedor o "Exportar todas": genera un Excel con una hoja por proveedor (A:apps/api/src/routers/compras.py:114-129).

**Reglas no obvias.** El proveedor por producto lo publica el motor desde el histórico de OC, aparte del sugerido, porque las filas de mínimos y manuales "salían sin proveedor y por lo tanto fuera del carro" (A:apps/api/src/routers/admin.py:64-91). Las líneas se ordenan por subtotal y los carros por total (A:apps/api/src/services/compras_service.py:153-161).

**Veredicto: NÚCLEO-MVP.** Es el puente al objetivo "órdenes de compra por proveedor".

#### 2.3.2 Registro "ya pedido" (línea pedida)
**[HOY]** El comprador puede marcar que una línea se pidió (unidades, N° de OC, proveedor); se muestra como columna informativa, no descuenta del sugerido, caduca a los 45 días y se puede marcar recibida (A:apps/api/src/routers/compras.py:46-111; A:apps/api/src/services/pedidos_service.py:1-26,102-116). En la práctica casi nadie lo usó: "al 08-10-2026 no había ni un pedido registrado desde que existe el botón" (A:apps/api/src/services/oc_service.py:3-4), y por eso el tablero no puede medir adherencia ni lead time real (A:apps/api/src/services/tablero_service.py:21-25,57-61).

**Veredicto: NÚCLEO-MVP, pero transformado.** La lección es que la OC debe **nacer en la plataforma** (borrador → emitida → recibida), no registrarse a posteriori. Eso habilita el cierre de sugerencias, el tránsito propio y el panel de ahorro.

#### 2.3.3 Archivo para el portal del proveedor
**[HOY]** Para dos proveedores concretos genera un CSV con el formato exacto que su portal espera (columnas, fila de inicio, codificación), convirtiendo el código interno al SKU del proveedor mediante una tabla de equivalencias publicada por el motor; descarta lo que el portal rechazaría y lo informa en una cabecera (A:apps/api/src/services/archivo_portal.py:1-19,38,80-117; A:apps/api/src/routers/requerimiento.py:42-97).

**Veredicto: DESPUÉS** (M), como "plantillas de salida por proveedor" configurables (columnas, separador, SKU del proveedor), no como código por proveedor.

### 2.4 Requerimientos vendedor ↔ comprador

#### 2.4.1 Carro del vendedor de sucursal
**Para qué sirve.** Reemplazar el correo/WhatsApp con que la sucursal pide repuestos al comprador.

**[HOY] Flujo.**
1. El vendedor busca en la lista de precios y agrega al carro; también puede pegar una lista y se arma sola (A:apps/web/app/mis-requerimientos/nuevo/page.tsx:3-20; A:apps/api/src/routers/requerimientos.py:78-107).
2. La sucursal no se escribe: sale del usuario; con varias, elige entre las suyas (A:apps/api/src/routers/requerimientos.py:38-63).
3. Repetidos se suman; cantidad mínima 1; confirmación con total antes de enviar; aviso del navegador si cierra con carro armado (A:apps/web/app/mis-requerimientos/nuevo/page.tsx:108-127).
4. Al enviar, el servidor consolida duplicados, valida que todos los códigos existan, y guarda una FOTO de descripción y precio de lista del momento (A:apps/api/src/services/requerimiento_service.py:704-787; A:apps/api/src/models/requerimiento.py:11-14).
5. Se audita y se avisa al equipo de compras por la campanita (A:apps/api/src/routers/requerimientos.py:139-160).

**Veredicto: DESPUÉS** (M). Muy valioso para retail multi-sucursal; no es necesario para el primer ahorro de compra.

#### 2.4.2 Bandeja y resolución del comprador
**[HOY]** Estados: enviado → en_revisión (al abrirlo el comprador: "acuse de recibo") → procesado | rechazado; cerrado no se modifica (A:apps/api/src/models/requerimiento.py:28-36; A:apps/api/src/services/requerimiento_service.py:886-917). La bandeja muestra primero lo pendiente (A:apps/web/app/requerimientos/page.tsx:3-9,37-41). En el detalle el comprador ve por línea: frecuencia de venta 3/6/12, stock local y nacional, tránsito con "pedido desde", clase, lo que el modelo ya sugiere, dónde sí se vende si acá no, y puede aprobar cantidades distintas (A:apps/api/src/services/requerimiento_service.py:276-368; A:apps/api/src/models/requerimiento.py:91-93). Rechazar exige nota ("un no sin motivo obliga al vendedor a volver a preguntar por correo") (A:apps/api/src/services/requerimiento_service.py:921-925). Al cerrar, el vendedor recibe un aviso personal (A:apps/api/src/routers/requerimientos.py:251-265). El archivo del portal es opcional (A:apps/web/app/requerimientos/[id]/page.tsx:10-13).

**Veredicto: DESPUÉS** (M), junto con 2.4.1.

#### 2.4.3 Pegar lista suelta (comprador)
**[HOY]** Pantalla para cuando la lista llega por fuera: se pega "como venga" (tab, coma, punto y coma, espacios, con o sin encabezado), la sucursal se elige una vez, y la ambigüedad "código con espacio vs. cantidad" se resuelve preguntándole al catálogo cuál lectura existe (A:apps/api/src/services/requerimiento_service.py:1-23,84-143; A:apps/web/app/requerimiento/page.tsx:3-15).

**Veredicto: DESPUÉS** (S), compartiendo el analizador con 2.4.2.

### 2.5 Catálogo y consulta de productos

#### 2.5.1 Catálogo maestro (comprador)
**[HOY]** Lista paginada del maestro del ERP (~400k) con búsqueda, familia, procedencia, categoría, "solo con stock", columnas configurables, ficha con stock por sucursal/bodega, venta 12 meses y venta del grupo de reemplazos (A:apps/api/src/routers/catalogo.py:1-81; A:apps/web/app/catalogo/page.tsx:104-147). El autocompletado del modal completa con el maestro lo que el sugerido no tiene y marca los códigos dados de baja con su reemplazo (A:apps/api/src/routers/productos.py:46-99).

**Veredicto: NÚCLEO-MVP** (lista + ficha); reemplazos **DESPUÉS**.

#### 2.5.2 Consulta de productos sin costo (vendedor)
**[HOY]** Misma ficha por otra ruta y con modelos de respuesta que no tienen costo, proveedor ni parámetros de compra ("el dato no puede viajar al navegador") (A:apps/api/src/routers/consulta_productos.py:1-12; A:docs/consulta-productos.md:7-22). El stock es el "que el vendedor puede prometer": sin bodegas no disponibles ni saldos negativos; el tránsito, por sucursal de destino (A:apps/api/src/routers/consulta_productos.py:47-56,119-129; A:docs/consulta-productos.md:42-56). La búsqueda se recuerda en la sesión (A:apps/web/app/consulta-productos/page.tsx:16-23).

**Veredicto: DESPUÉS** (S), junto con requerimientos.

#### 2.5.3 Reemplazos / equivalencias
**[HOY]** El motor publica la cadena de reemplazos del fabricante principal para avisar que un código está descontinuado y cuál es el vigente; la agrupación de stock y demanda la hace el motor (A:apps/api/src/routers/admin.py:151-177). La clase ABC se hereda del código maestro del grupo (A:apps/api/src/services/abc_stock_service.py:22-23).

**Veredicto: DESPUÉS** (M). Importante en repuestos; en ferretería/retail menos.

### 2.6 Configuración del modelo versionada y simulador

#### 2.6.1 Parámetros del modelo con versiones
**Para qué sirve.** Que quien conoce el negocio ajuste el modelo sin programar, con historial y vuelta atrás.

**[HOY] Flujo.**
1. Pantalla por módulos (lead time, stock de seguridad, demanda, reposición, ABC) con perillas; el permiso es admin o lista de "calibración" (A:apps/web/app/configuracion/page.tsx:3-5; A:apps/api/src/routers/calibracion.py:1-12).
2. Cada guardado inserta una versión nueva = vigente + cambios, con nota y usuario; revertir inserta una copia ("avanzar hacia atrás") (A:apps/api/src/services/config_modelo_service.py:113-176).
3. Antes de aplicar, "Ver impacto" llama al simulador con los valores editados (A:apps/web/app/configuracion/page.tsx:145-160).
4. El motor lee la configuración vigente al partir (A:apps/api/src/routers/admin.py:39-46).

**Reglas no obvias.**
- Parámetros (defaults): ciclo de orden directo y vía CD, Z por clase A/B/C/D y Z reducido para importado vía CD, lead time por defecto, k de winsorización, lead time CD→sucursal por zona, tope de lead time, ventanas de tránsito nacional/importado, días hábiles por mes, reponer a máximo, clases que reponen, umbrales ABC (A:apps/api/src/services/config_modelo_service.py:20-38).
- Cada parámetro tiene rango o lista de valores permitidos; fuera de rango se rechaza ("la red que evita un Z=5") y "un parámetro sin regla no se puede editar" (A:apps/api/src/services/config_modelo_service.py:40-62,122-133).
- La pantalla muestra avisos de coherencia que no bloquean (A ≥ B ≥ C ≥ D; tránsito importado ≥ nacional; etc.) y traduce Z a "≈ 95 %" (A:apps/web/app/configuracion/page.tsx:16-60).

**Veredicto: NÚCLEO-MVP.** Es lo que vuelve multi-empresa al motor. **[MEJORA]** configuración por empresa y, si hace falta, por ubicación o categoría.

#### 2.6.2 Simulador what-if
**[HOY]** Recalcula la fórmula sobre la tabla vigente (no corre el motor) cambiando ciclo de orden, Z por clase y un factor de lead time, y compara unidades y valor contra lo vigente, por sucursal y con los 25 mayores cambios; "alcance honesto": no sirve para cambios que alteren ABC o demanda (A:apps/api/src/services/simulador_service.py:1-16,48-199). Su test clave: sin cambiar nada reproduce el sugerido vigente (A:ENTREGA-backlog-julio.md:65-67).

**Veredicto: DESPUÉS** (M). Para el panel de ahorro conviene que el motor en la nube pueda correr "en seco" con otra configuración.

#### 2.6.3 Página "Cómo se calcula el sugerido"
**[HOY]** Documentación de negocio en la propia app: 8 etapas (limpieza, ABC, demanda, proveedor y lead time, abastecimiento por CD, stock de seguridad, sugerido, traslados), reglas y parámetros, con export a Word; el mismo texto alimenta al chatbot (A:apps/web/app/modelo/page.tsx:6-30,62-68; A:apps/api/src/services/modelo_negocio.md:8-24; A:apps/api/src/services/chatbot_service.py:49-62). Resumen de la lógica: ABC por frecuencia (meses con venta en 6), demanda = promedio winsorizado de 6 o 12 meses, lead time por proveedor y sucursal con jerarquía, stock de seguridad = Z·σ·√((LT+CO)/22), sugerido = nivel máximo − stock − tránsito, reparto del CD por prioridad (A:apps/api/src/services/modelo_negocio.md:47-137).

**Veredicto: NÚCLEO-MVP.** La confianza del comprador depende de poder leer esto. **[MEJORA]** generarla desde la configuración vigente de la empresa, no mantenerla a mano "en tres lugares" (A:apps/web/app/modelo/page.tsx:8-10).

#### 2.6.4 Lead time por proveedor calculado
**[HOY]** El motor publica una foto del lead time por proveedor (global y por sucursal) con número de muestras; se consulta con buscador desde Configuración (A:apps/api/src/services/lead_time_service.py:1-50; A:apps/api/src/routers/calibracion.py:64-74).

**Veredicto: NÚCLEO-MVP** (cálculo en el motor) y vista **DESPUÉS**.

### 2.7 Snapshots, historia y comparación de motores

#### 2.7.1 Foto diaria del sugerido
**[HOY]** Después de cada carga se guarda una foto por producto × sucursal con sugerido, stock, tránsito, punto de pedido, demanda, costo y clase; solo filas con actividad; retención configurable (60 días); idempotente por día; además garantiza una fila por posición de mínimos aunque esté en cero (A:apps/api/src/services/snapshot_service.py:1-14,36-70,73-140). La ficha muestra la evolución apenas hay dos días (A:apps/api/src/services/snapshot_service.py:215-243; A:ENTREGA-backlog-julio.md:44-47). Admin puede bajar la foto de una fecha en CSV y retomarla hoy (A:apps/api/src/routers/admin.py:458-479,543-561). Todo corre best-effort después del commit de la carga (A:apps/api/src/services/snapshot_service.py:308-322).

**Veredicto: NÚCLEO-MVP.** Sin historia no hay panel de ahorro ni tablero. **[MEJORA]** retención larga (al menos 13 meses) y foto también de las OC emitidas.

#### 2.7.2 Comparación motor nuevo vs. vigente ("modo sombra")
**[HOY]** Un endpoint recibe el CSV del motor propio y lo compara contra la tabla viva en 13 columnas que mueven la decisión, con tolerancia de media unidad, tratando nulo y cero como lo mismo, aplicando antes la regla de nivel máximo; guarda paridad, por columna y 50 ejemplos; "no escribe una sola fila en sugerido" (A:apps/api/src/services/motor_comparacion.py:1-10,27-47,50-157). El panel aparece en Cargar datos cuando hay comparaciones (A:apps/web/app/cargar/page.tsx:184-185).

**Veredicto: FUERA** como funcionalidad de producto (era la migración desde el BI). **[MEJORA]** rescatar la idea para versiones del motor: correr una versión nueva en paralelo y mostrar paridad antes de activarla.

### 2.8 Fuentes de datos y semáforo de frescura

#### 2.8.1 Configuración de fuentes y PC titular
**[HOY]** La configuración de qué archivo lee el motor por fuente (carpeta portable, subcarpeta, modo de elección, plazo, si frena o avisa, si es obligatoria) vive en la plataforma, en versiones solo-agregar con nota y `base_version` para evitar pisadas; tres modos (sin configurar / prueba / activa) con una condición de dos corridas en verde para activar; un solo "PC titular" publica (A:docs/fuentes-datos.md:17-66,124-125; A:apps/api/src/routers/fuentes.py:85-197; B:docs/adr/0004-fuentes-sin-ti.md:22-59). El catálogo de fuentes lo declara el motor; "la plataforma no tiene ninguna clave de fuente escrita en el código" (A:docs/fuentes-datos.md:75-90).

**Veredicto: FUERA** en su forma actual (PC + carpetas sincronizadas). **[MEJORA]** el concepto que queda es "registro de fuentes de datos por empresa, con plazo esperado y obligatoriedad", alimentado por subida web, conector o API.

#### 2.8.2 Semáforo de frescura por fuente y franja de estado
**[HOY]** El servidor calcula un semáforo por fuente (vencido, falta, carpeta no encontrada, llegó vacío o incompleto = menos del 60 % de la última corrida ok, no se pudo leer, ventas sin el mes cerrado, atrasado sin frenar, mismo contenido que ayer, archivo nuevo, cambió de carpeta…) y una franja global (el PC no corrió hoy, la corrida se cortó, corrió con configuración del PC, dos PCs corrieron) con etiqueta e ícono, nunca solo color; la edad se mide en días hábiles y hora local (A:docs/fuentes-datos.md:127-167). Avisa a los admins por campanita cuando una corrida oficial frena o una fuente queda en rojo, máximo uno al día por motivo (A:docs/fuentes-datos.md:169-178). Hay una guía "qué mirar cada mañana" (A:docs/fuentes-datos.md:213-215).

**Veredicto: DESPUÉS** (M) en versión genérica: por cada fuente de la empresa, fecha del último dato, plazo esperado, filas vs. carga anterior, y una franja "datos al día / atrasados" visible en todas las pantallas.

#### 2.8.3 Aviso de "sugerido desactualizado" en la portada
**[HOY]** La etiqueta "Datos actualizados el …" se vuelve amarilla cuando pasaron 2 o más días hábiles desde la última carga; lo decide el servidor "para que no dependa de que el job que falló alcance a avisar" (A:apps/api/src/routers/auditoria.py:28-67; A:apps/web/app/page.tsx:103-107,336-343).

**Veredicto: NÚCLEO-MVP** (S).

#### 2.8.4 Buzón "Actualizar ahora" / "Actualizar motor"
**[HOY]** La web deja una solicitud; un agente en el PC la toma en menos de un minuto, corre el motor (22-35 min) y reporta; expira si nadie la toma en 5 min o si no avisa en 75; nunca hay dos vivas; el 409 explica con palabras de usuario por qué (A:apps/api/src/routers/actualizacion.py:1-27,57-72,96-140,196-289). Solo admin puede pedir que el PC actualice el programa del motor (A:apps/api/src/routers/actualizacion.py:238-244).

**Veredicto: FUERA.** Con el motor en la nube, "recalcular ahora" es un botón que encola un job; conservar el patrón de estado visible (pendiente / en curso / ok / error con mensaje legible).

### 2.9 Carga manual (Excel/CSV, pegado)

#### 2.9.1 Carga del sugerido desde archivo
**[HOY]** El cargador normaliza cabeceras (minúsculas, sin acentos ni espacios) y las mapea contra alias conocidos; tolera columnas extra o faltantes y reporta advertencias; vacía la tabla y reinserta; un candado evita dos cargas en paralelo (A:apps/api/src/services/excel_loader.py:1-5,24-46,51-110; A:docs/adr/0002-carga-de-datos-por-excel.md:11-28). La pantalla muestra filas, productos, sucursales, advertencias y "columnas detectadas" (A:apps/web/app/cargar/page.tsx:187-240). En producción la subida manual se oculta: "subir un Excel cualquiera podría pisar los datos buenos" (A:apps/web/app/cargar/page.tsx:32-37,120-129).

**Veredicto: NÚCLEO-MVP**, pero para los INSUMOS (ventas, stock, compras, catálogo, proveedores), no para el resultado: en el SaaS el sugerido lo calcula la plataforma. **[MEJORA]** mapeo de columnas en pantalla (ver §4).

#### 2.9.2 Carga de tablas auxiliares publicadas por el motor
**[HOY]** Endpoints admin para que el motor publique: lead time, proveedor por producto, stock por bodega, tránsito de todo el catálogo, reemplazos, ventas históricas por período (reemplaza solo los períodos que vienen), OC recientes, costos, lista del ERP, equivalencias de SKU por proveedor (A:apps/api/src/routers/admin.py:49-209,564-583,603-626; A:apps/api/src/routers/requerimiento.py:69-97). Cada publicación deja auditoría.

**Veredicto: NÚCLEO-MVP** como contrato de datos de entrada del SaaS (son exactamente las entidades que una pyme debe cargar: ventas, stock, OC/tránsito, catálogo, proveedores, costos).

#### 2.9.3 Carga con poka-yoke: lista de precios desde Excel (referencia)
**[HOY]** El archivo que se baja para editar lleva una columna `Referencia` con lo que mostraba al bajarlo; al subirlo se carga SOLO lo que la persona cambió respecto de esa referencia (no respecto de hoy, porque el recálculo nocturno no es una edición); tres huellas detectan filas desalineadas, notas alteradas por Excel y conflictos con ediciones de otra persona; vista previa antes de guardar; todo o nada ante errores de valor; confirmación extra si quita 10 o más decisiones o fija más de 200 (A:docs/precios.md:334-490). Hay además una "plantilla corta" de 5 columnas para pocos productos donde una celda vacía nunca quita nada (A:docs/precios.md:543-622).

**Veredicto: FUERA** como módulo (precios), **NÚCLEO-MVP como patrón** para cualquier carga masiva editable del SaaS (ver §3).

#### 2.9.4 Otras cargas con plantilla
**[HOY]** Inventario cíclico: plantilla Excel descargable con una fila de ejemplo, alias de encabezados, obligatorias explícitas, "nada se guarda si hay una sola fila mala" (A:apps/api/src/routers/inventario_ciclico.py:296-334; A:apps/api/src/services/inventario_ciclico_service.py:49-76). Canal digital: líneas de documento por mes, todo o nada, 409 si el envío parece parcial (menos de la mitad de líneas que antes) salvo `forzar` (A:apps/api/src/routers/canal_digital.py:208-250).

**Veredicto:** el patrón (plantilla + alias + vista previa + todo-o-nada + "parece parcial") es **NÚCLEO-MVP**.

### 2.10 Inventario: salud, ABC, tablero mensual

#### 2.10.1 Panel de salud del inventario
**Para qué sirve.** "Dónde está la plata detenida y dónde falta": el complemento del sugerido y la base de un panel de ahorro.

**[HOY]** Sobre la tabla producto × sucursal calcula: valor del inventario, inmovilizado (stock sin demanda), sobre-stock (cobertura > 90/180/365 días, elegible), quiebres con demanda, bajo punto de pedido contando tránsito, cobertura mediana (solo filas con stock, "si no la mediana daba 0,0 siempre"), corte por clase, por sucursal y por marca, top 25 inmovilizado; el stock sin costo se reporta aparte "en vez de contarse como cero"; avisa cuánto del total de unidades está en 10 códigos (granel) (A:apps/api/src/services/inventario_service.py:1-13,24-27,41-207; A:apps/web/app/inventario/page.tsx:3-5,31,75-96).

**Veredicto: NÚCLEO-MVP.** Es el "panel de ahorro" en su forma mínima (inmovilizado + sobre-stock + quiebres valorizados). **[MEJORA]** agregar la serie en el tiempo (antes/después de usar el sugerido) usando los snapshots.

#### 2.10.2 ABC por sucursal de todo el stock
**[HOY]** Matriz sucursal × clase de TODO el stock (sin filtrar bodegas); la clase sale del sugerido tal cual; lo que no tiene fila es D marcado "Sin venta 12m" para distinguirlo de una D calculada; un miembro hereda la clase de su maestro de reemplazos; las bodegas de proceso aparecen como una sucursal más, marcadas (A:apps/api/src/services/abc_stock_service.py:1-27,53-56; A:apps/web/app/tablero/abc/page.tsx:10-25).

**Veredicto: DESPUÉS** (S-M).

#### 2.10.3 Tablero mensual de abastecimiento
**[HOY]** Pocos indicadores, criterio "tiene dueño y gatilla una acción": servicio (días-SKU en quiebre por clase, desde la foto diaria), cumplimiento de mínimos (posiciones-día bajo el mínimo), inventario (reutiliza salud), obsolescencia (reemplazos × stock), salud del dato; "ejecución de la compra" se muestra vacía con el motivo porque la OC no se registra (A:apps/api/src/services/tablero_service.py:1-29,57-61,70-120; A:apps/web/app/tablero/page.tsx:10-24). Si al mes le faltan días medidos lo dice arriba (A:apps/web/app/tablero/page.tsx:112-123). Sin permiso especial: "esconderlo detrás de un rol solo lograría que lo pidieran por correo" (A:apps/api/src/routers/tablero.py:1-5).

**Veredicto: DESPUÉS** (M). Depende de tener historia y OC; es el tablero de gerencia del SaaS cuando exista el panel de ahorro.

### 2.11 Inventario cíclico
**[HOY]** Jefatura carga los lunes (producto, descripción, sucursal, clase, cantidad, costo, requiere evidencia); bodega cuenta desde el celular, comenta y sube foto/PDF (máx. 4 MB); resumen por sucursal con asignados/contados/pendientes/diferencias valorizadas, cuota semanal sugerida = productos con stock no contados en el año / semanas restantes, y aviso si falta una clase; roles propios admin/bodega por sucursal; evidencias solo las borra quien las subió o el admin (A:apps/api/src/services/inventario_ciclico_service.py:1-13,41-47,118-125; A:apps/api/src/routers/inventario_ciclico.py:1-5,173-393). Las sucursales válidas están escritas en el código (A:apps/api/src/services/inventario_ciclico_service.py:36-43). Un hallazgo pendiente: un vendedor con rol de inventario recibiría costos (A:docs/consulta-productos.md:97-101).

**Veredicto: FUERA** del SaaS de compras (es un producto de operación de bodega). Candidato a módulo opcional más adelante.

### 2.12 Incidencias y notificaciones

#### 2.12.1 Mesa de incidencias
**[HOY]** Cualquier usuario reporta (título, descripción, pantalla, producto, sucursal) desde donde vio la falla; ve lo suyo; el admin ve todo y cambia estado (abierta → en revisión → resuelta | descartada) y responde; al cerrar se avisa al que reportó (A:apps/api/src/routers/incidencias.py:1-6,32-117; A:apps/web/app/incidencias/page.tsx:14-19; A:ENTREGA-backlog-julio.md:38-42).

**Veredicto: DESPUÉS** (S). En un SaaS esto suele ir a soporte; pero el botón "reportar desde la ficha con producto y sucursal" vale la pena.

#### 2.12.2 Campanita de notificaciones
**[HOY]** Notificaciones in-app globales del equipo o personales (`para_email`); el vendedor solo ve las personales; "leída" se guarda por usuario en una lista CSV; la campanita se refresca cada 60 s (A:apps/api/src/services/auditoria_service.py:61-89,128-138,173-188; A:apps/api/src/routers/auditoria.py:110-150; A:apps/web/components/campanita-notificaciones.tsx:20-40). Fuentes de avisos: sugerencias creadas/modificadas/eliminadas, cargas masivas, requerimientos nuevos y resueltos, incidencias, vigencias de precios, fuentes en rojo, y una alerta de stock **agregada por sucursal** tras cada carga ("una por producto serían miles al día") (A:apps/api/src/services/snapshot_service.py:246-305).

**Veredicto: NÚCLEO-MVP** (S). **[MEJORA]** mismo evento → campanita, correo y canal de mensajería (WhatsApp/Teams) según preferencia del usuario.

### 2.13 Usuarios, auditoría y accesos

#### 2.13.1 Administración de usuarios
**[HOY]** Pantalla admin para crear (correo, nombre, clave inicial, roles, sucursales), editar (viaja solo lo que cambió), desactivar (nunca borrar: "se llevaría la trazabilidad"), cambiar clave (dos veces o generada al azar; nunca se muestra); largo mínimo de clave 4, leído de un endpoint de reglas; alta idempotente por correo con `solo_crear` para no pisar (A:apps/api/src/routers/usuarios.py:1-28,56,110-119,134-281; A:docs/usuarios.md:12-45). La lista marca la cuenta del motor y los permisos especiales que vienen del servidor (A:apps/api/src/routers/usuarios.py:59-100).

**Veredicto: NÚCLEO-MVP**, rediseñado: invitación por correo, recuperación de clave, política de clave razonable (ver §4).

#### 2.13.2 Auditoría y accesos
**[HOY]** Todo endpoint que cambia algo llama `registrar(...)` con acción, entidad, usuario, producto, sucursal, unidades, motivo y detalle; falla contenida con SAVEPOINT para no romper la acción principal (A:apps/api/src/services/auditoria_service.py:1-58). Pantalla con dos pestañas: actividad (sin logins) y accesos (solo admin o lista) (A:apps/api/src/routers/auditoria.py:70-107; A:apps/web/app/auditoria/page.tsx:20-48). El vendedor solo ve lo que hizo él (A:apps/api/src/routers/auditoria.py:77-82).

**Veredicto: NÚCLEO-MVP** (auditoría); accesos **DESPUÉS**.

### 2.14 Chatbot
**[HOY]** Asistente de solo consulta sobre un LLM externo con llamadas a herramientas: producto, sugerido de un par, sugerido en todas las sucursales, precios del proveedor, histórico de ventas, búsqueda, ranking top-N, totales, stock por sucursal, sugerencias vigentes, listas válidas (A:apps/api/src/services/chatbot_service.py:387-399). El prompt instruye usar herramientas antes de responder, no inventar valores, no asumir quién escribe, y lleva embebida la documentación de negocio del modelo (A:apps/api/src/services/chatbot_service.py:65-100). Cerrado al vendedor porque las herramientas devuelven costo (A:apps/api/src/main.py:166-169). Si el LLM no está configurado responde 503 accionable (A:apps/api/src/routers/chat.py:1-6,31-46).

**Veredicto: NÚCLEO-MVP** (M) como semilla del agente conversacional: herramientas = la misma API; **[MEJORA]** adaptadores de canal (WhatsApp/Teams), identidad del usuario por canal, y acciones con confirmación (crear sugerencia, aprobar OC), no solo consulta.

### 2.15 Precios y políticas de precio
**[HOY]** Lista de precios "viva" que reemplaza al Excel + ejecutable del ERP: orden de decisión fijo (precio fijo → congelado → sin stock y sin tránsito = 0 → no es producto → margen fijo → tipo "sugerido" por lista del proveedor → costo × factor), factor por (tipo, procedencia), tipo por rubro, procedencia por última compra; las decisiones humanas viven en una tabla que ningún job toca; vigencia con desde/hasta inclusivos y estados programada/vigente/vencida; clasificación de bodegas que cuentan; recálculo con candado; exportación al ERP con "solo diferencias" y registro de envíos; política editable con vista previa de cuántos precios cambian y guardado atómico (A:docs/precios.md:1-82,106-135,260-296,624-660; A:apps/api/src/routers/precios.py:1-19,73-391). Tutorial guiado de 16 pasos la primera vez (A:docs/precios.md:9-13).

**Veredicto: FUERA** del núcleo de compras (es un producto de pricing). Rescatar: el patrón "decisión humana separada del cálculo automático", la vigencia con fechas y la exportación "solo diferencias".

### 2.16 Canal digital
**[HOY]** Reposición semanal de una bodega de canal digital con política por 27 clusters Frecuencia-Piezas-Valor y tres modos (fórmula, contra pedido, mínimo fijo); pestañas Sugerido/Clusters/Productos/Política; paso a paso por producto; avisos de meses sin cargar y de "versión provisoria"; solo admin en el menú (A:apps/api/src/canal_digital/politica.py:1-21,29-38; A:apps/api/src/routers/canal_digital.py:1-5,54-183; A:apps/web/app/canal-digital/page.tsx:3,14-20,64-89; A:apps/web/components/sidebar.tsx:85-86).

**Veredicto: FUERA** como módulo. **[MEJORA]** la idea de "política de reposición por segmento (cluster) con modo por segmento" y el "paso a paso del cálculo de un producto" son reutilizables en el motor genérico.

### 2.17 InStock (mínimos obligatorios por producto × ubicación)
**[HOY]** Lista de repuestos que "no pueden faltar" en las sucursales con taller: si stock + tránsito + sugerido no llegan al mínimo (2 por defecto, por repuesto), el sugerido se completa hasta el mínimo y la fila queda pedir=Sí aunque el modelo no pida; la marca y el mínimo aplican solo en una lista fija de sucursales; dos orígenes (pauta del fabricante, recarga sola; manual, sobrevive) y los de pauta no se pueden borrar desde la pantalla (A:apps/api/src/services/instock_service.py:1-24,43,48,126-201,229-308; A:apps/api/src/routers/instock.py:1-16,36-99; A:apps/api/src/routers/admin.py:212-245). El tablero mide su cumplimiento por posiciones-día (A:apps/api/src/services/tablero_service.py:11-15).

**Veredicto: NÚCLEO-MVP** en su forma genérica: **stock mínimo forzado por producto × ubicación**, con motivo y autor, que el motor respeta como piso. **FUERA** la carga desde pautas de fabricante y la lista fija de sucursales.

### 2.18 Ventas históricas
**[HOY]** Consulta del histórico mensual (producto, sucursal, período, excluir conceptos internos) con detalle, por período y por sucursal; export CSV con tope alto y, si aun así falta, una línea de ATENCIÓN dentro del archivo ("un CSV cortado sin aviso se ve igual de completo que uno entero") (A:apps/api/src/routers/ventas_historicas.py:28-80).

**Veredicto: DESPUÉS** (S).

### 2.19 Post-venta (solo repo B)
**[HOY]** Un cargador toma la "planilla post venta" (CSV/XLSX) como snapshot completo: guarda cada fila como arreglo JSON posicional y un resumen por (período, sucursal) con CLP, unidades y líneas, detectando columnas por nombre con prioridad (B:apps/api/src/services/post_venta_loader.py:1-5,33-45,48-151). La API expone meta (columnas, períodos, sucursales), conteo, export Excel (con tope del millón de filas) y CSV en streaming con filtro por mes o por día exacto (la fecha vive como texto dentro del JSON) (B:apps/api/src/services/post_venta_service.py:19,35-51,132-221; B:apps/api/src/routers/post_venta.py:15-87). Un segundo módulo "Ventas" da KPIs del último mes vs. anterior con variación, serie mensual, por sucursal y líneas paginadas con columnas configurables (B:apps/api/src/services/ventas_post_service.py:34-213; B:apps/api/src/routers/ventas.py:15-73; B:apps/web/app/ventas/page.tsx:53-55,73-80).

**Veredicto: FUERA** en su forma (extractor de una planilla de BI). **DESPUÉS** (S) como "consulta de ventas con KPIs y export", que en el SaaS sale de la misma tabla de ventas que alimenta al motor.

---

## 3. Patrones de UX que valieron la pena y conviene repetir

1. **Explicar el número antes de pedir que se crea.** La vista previa de una sugerencia devuelve el desglose "3 en stock (bodega X: 3) + 2 en tránsito + 1 que ya sugiere el sistema = 6 u" en vez de un total (A:apps/api/src/routers/sugerencias_manuales.py:94-110,228-258). El detalle de una sugerencia tiene un bloque "+ info · cómo se calcula" plegado, con dos ejemplos reales (uno que aporta y otro que no) y la regla de "nunca mostrar la resta cruda que da negativo" (A:apps/web/components/como-se-calcula.tsx:3-22). La columna "nivel máximo" existe para poder leer "tengo 1 de 2, por eso pide 1" (A:apps/api/src/services/nivel_maximo.py:21-23).

2. **Tooltip de negocio en cada columna y en cada parámetro.** Las columnas llevan `info` y el modal de columnas lo muestra (A:apps/web/lib/columnas.ts:20-21; A:apps/web/components/configurar-columnas.tsx:44); Z se traduce a "≈ 95 %" (A:apps/web/app/configuracion/page.tsx:27-30).

3. **Avisos de datos desactualizados decididos en el servidor y visibles donde se decide.** Franja amarilla en la portada a partir de 2 días hábiles (A:apps/api/src/routers/auditoria.py:28-67; A:apps/web/app/page.tsx:336-343); "la venta está cargada hasta X y faltan N meses" en canal digital (A:apps/web/app/canal-digital/page.tsx:70-76); "este mes tiene 12 de 31 días con foto" en el tablero (A:apps/web/app/tablero/page.tsx:112-123); semáforo por fuente con etiqueta, "nunca solo el color" (A:docs/fuentes-datos.md:193-196).

4. **Poka-yoke en cargas y formularios** (que el error no pueda ocurrir, no avisarlo después):
   - El código no se escribe: se busca y se elige; la sucursal sale del usuario (A:apps/web/app/mis-requerimientos/nuevo/page.tsx:8-10).
   - Pegar "como venga" y resolver la ambigüedad preguntándole al dato (A:apps/api/src/services/requerimiento_service.py:8-17,116-121).
   - Rechazar en el servidor un código que no existe en lugar de crear una fila en blanco (A:apps/api/src/routers/sugerencias_manuales.py:76-91).
   - Vista previa sin guardar + todo-o-nada + confirmaciones extra cuando una carga quita o fija demasiado (A:docs/precios.md:457-490).
   - Archivo del portal ya en el formato de cada proveedor, sin elegir formato ni fila de inicio (A:apps/api/src/services/archivo_portal.py:8-11).
   - Reglas del servidor expuestas a la pantalla para validar antes de mandar (largo de clave, horas de sesión) (A:apps/api/src/routers/usuarios.py:110-119).
   - Avisos de coherencia que no bloquean pero se ven antes de guardar (A:apps/web/app/configuracion/page.tsx:32-60).

5. **Columnas configurables, por vista, con "restaurar"** (A:apps/web/app/page.tsx:33-48; A:apps/web/components/configurar-columnas.tsx:49-50). Mismo patrón en catálogo, precios, requerimientos y ventas (A:apps/web/app/catalogo/page.tsx:30-48; A:apps/web/app/requerimientos/[id]/page.tsx:28,103-106).

6. **Exportar exactamente lo filtrado, con el orden del usuario, y decirlo dentro del archivo si falta algo** (A:apps/web/app/page.tsx:287-306; A:apps/api/src/routers/ventas_historicas.py:53-74).

7. **Distinguir cero de "sin dato".** Un repuesto sin fila en el sugerido salía "Stock CD 0" cuando la verdad era "no lo sabemos"; ahora se muestra "—" (A:apps/web/app/requerimientos/[id]/page.tsx:49-60). El stock sin costo se cuenta aparte (A:apps/api/src/services/inventario_service.py:103-104). Un costo en cero no es margen 100 % (A:apps/web/app/requerimientos/[id]/page.tsx:77-86).

8. **Mostrar los indicadores que no se pueden calcular, vacíos y con el motivo**, en vez de esconderlos (A:apps/web/app/tablero/page.tsx:15-19; A:apps/api/src/services/tablero_service.py:21-25).

9. **Frecuencia de venta legible**: "12/12" con denominador y una lectura ("se vende casi todos los meses", "sin venta hace 3 meses") en vez de tres números crudos (A:apps/web/components/frecuencia-venta.tsx:1-15,29-40).

10. **Las tres frases** en lugar de combinaciones de casillas (A:apps/web/components/modal-sugerencia-manual.tsx:7-10), con etiquetas que explican el comportamiento al pasar el mouse (A:apps/web/app/sugerencias-manuales/page.tsx:42-78).

11. **Estados vacíos y errores en palabras del usuario.** "No hay requerimientos por resolver / Cuando un vendedor envíe uno, aparece acá" (A:apps/web/app/requerimientos/page.tsx:96-107); 403 traducido a "No tienes permiso… Pídeselo a un administrador" (A:apps/web/app/configuracion/page.tsx:105-114); el 409 del buzón dice qué hay en curso, desde cuándo y cuánto suele tardar (A:apps/api/src/routers/actualizacion.py:196-208); el mensaje del agente "se muestra tal cual, así que conviene que venga en lenguaje de usuario y no un traceback" (A:apps/api/src/routers/actualizacion.py:346-347); al vendedor "nunca la ruta de la API ni el código HTTP" (A:docs/consulta-productos.md:62-63).

12. **Versionar en vez de sobrescribir, archivar en vez de borrar.** Configuración del modelo con nota y revertir-como-copia (A:apps/api/src/services/config_modelo_service.py:153-166); fuentes con `base_version` y 409 "otro admin guardó antes" (A:docs/fuentes-datos.md:124-125); sugerencias archivadas (A:apps/api/src/services/recurrentes_service.py:321-327); usuarios desactivados (A:apps/api/src/routers/usuarios.py:15-17).

13. **Notificaciones agregadas, no por producto** (A:apps/api/src/services/snapshot_service.py:8-11,246-249), y avisos personales de cierre de ciclo al que pidió (A:apps/api/src/routers/requerimientos.py:251-265).

14. **Acuse de recibo como estado** (enviado → en revisión al abrirlo) porque "el vendedor hoy no tiene forma de saber si su correo se leyó" (A:apps/api/src/routers/requerimientos.py:170-181).

15. **Modo pantalla completa de la tabla y filtros persistentes por usuario** (A:apps/web/app/page.tsx:126-131,60-83).

16. **Tutorial guiado la primera vez** en la pantalla más compleja (A:docs/precios.md:9-13).

---

## 4. Lo que faltaba para un cliente nuevo

Todo lo de esta sección es **[MEJORA]**; se cita el código solo para mostrar el hueco.

1. **Alta de empresa (tenant) y aislamiento real.** `tenant_id` existe en todas las tablas pero se llena siempre con el valor por defecto de la configuración (A:apps/api/src/routers/sugerencias_manuales.py:395; A:apps/api/src/models/requerimiento.py:45); la API se describe como "cliente cero: …" (A:apps/api/src/main.py:72). Falta: crear empresa, asignar dueño, scoping de cada consulta por empresa, planes/límites.

2. **Onboarding guiado.** No hay asistente: el prototipo arranca con datos sembrados o con el motor ya corriendo (A:prompt_claude_code_plataforma_sugerido.md:258-267). Falta un camino "crear empresa → cargar ubicaciones → cargar catálogo/proveedores → cargar ventas y stock → ver primer sugerido", con progreso y estado vacío útil por pantalla ("todavía no hay ventas cargadas: sube el archivo o conecta tu ERP").

3. **Invitaciones y recuperación de clave.** Hoy el admin escribe la clave inicial y no hay recuperación: "la guardada nunca se muestra… no hay forma de recuperarla" (A:docs/usuarios.md:31-36; A:apps/api/src/routers/usuarios.py:192-206). La política de largo mínimo 4 fue una decisión para un mesón interno (A:apps/api/src/routers/usuarios.py:47-56). Falta: invitación por correo con enlace, "olvidé mi clave", opcionalmente SSO/MFA para el dueño.

4. **Permisos especiales como dato, no como variables de entorno.** Calibrar, actualizar, precios y ver accesos dependen de listas de correos en el servidor y "para cambiarlos hay que editar la variable" del hosting (A:docs/usuarios.md:68-80; A:apps/api/src/services/auth.py:221-284).

5. **Mapeo de columnas en pantalla.** Los alias de cabecera están escritos en el código del cargador (A:apps/api/src/services/excel_loader.py:49-110) y en cada carga especial (A:apps/api/src/services/inventario_ciclico_service.py:54-75; A:apps/api/src/services/carga_manual_service.py:33-44). El ADR lo deja como fase futura: "subir archivos desde la web, mapeo de columnas" (B:docs/adr/0004-fuentes-sin-ti.md:77-79). Falta: subir archivo → detectar columnas → que el usuario asigne "esta columna es la cantidad", recordar el mapeo por empresa y fuente.

6. **Configuración por empresa de lo que hoy son constantes.** Sucursales ocultas y prefijos de productos internos (A:apps/api/src/services/sugerido_service.py:47-58); sucursales con mínimo obligatorio (A:apps/api/src/services/instock_service.py:39-43); sucursales válidas de inventario (A:apps/api/src/services/inventario_ciclico_service.py:36-43); identificador de la bodega central (A:apps/api/src/services/nivel_maximo.py:52); columnas de stock por sucursal en el modelo (A:apps/api/src/services/sugerido_service.py:949-952); prioridad de reparto del CD y lead time CD→sucursal por zona (A:apps/api/src/services/modelo_negocio.md:78,137); proveedores con formato de portal (A:apps/api/src/services/archivo_portal.py:33-38); categorías y motivos de compra excluidos (A:apps/api/src/services/modelo_negocio.md:40-45). Todo esto debe ser dato: ubicaciones (con tipo: sucursal, CD, bodega de proceso, canal), zonas, prioridades, exclusiones.

7. **Motor en la nube.** El motor depende de un PC prendido con sesión abierta y carpetas sincronizadas (B:docs/adr/0004-fuentes-sin-ti.md:69-74; A:apps/api/src/routers/actualizacion.py:1-12). Para un SaaS: el cálculo corre como job en la nube sobre los datos cargados, con cola, estado y reintentos; la "cuenta del motor" desaparece.

8. **Orden de compra como entidad.** Hoy el circuito "termina cuando el comprador baja el Excel" (A:apps/api/src/services/tablero_service.py:57-61). Falta: borrador de OC por proveedor desde el carro, edición, emisión (PDF/Excel/correo/API), recepción parcial, y que el tránsito salga de las OC propias.

9. **Panel de ahorro.** Existen los insumos (salud del inventario, snapshot diario, simulador) pero no un indicador "cuánto ahorró la empresa" en el tiempo. Falta: línea base al entrar, evolución de inmovilizado/sobre-stock/quiebres, compra evitada por traslados, y comparación "lo que compraste vs. lo que el modelo sugería".

10. **Precio de venta y costo genéricos.** El margen depende de dos listas de proveedor concretas (A:apps/api/src/services/margen.py:23-28); el costo llega por varias vías con reglas de prioridad (A:docs/precios.md:95-98). Falta un "costo vigente" y un "precio de venta vigente" por producto, con origen y fecha.

11. **Canales del agente conversacional.** El chat es un widget web sobre un proveedor de LLM concreto (A:apps/api/src/routers/chat.py:1-6). Falta: identidad por canal, adaptadores WhatsApp/Teams, acciones con confirmación y límites por rol.

12. **Moneda, zona horaria e idioma por empresa.** Formato CLP y hora local del negocio están fijos en varios lugares (A:apps/api/src/routers/sugerencias_manuales.py:9-12; A:apps/api/src/services/oc_service.py:37,55-63).

13. **Contrato de API para integraciones del cliente.** Los endpoints de publicación son "admin" y asumen el motor como cliente (A:apps/api/src/routers/admin.py:49-209). Falta: claves de API por empresa, webhooks y documentación de carga para un ERP cualquiera.

---

## 5. Tabla resumen

Esfuerzo: S (días), M (semanas), L (más de un mes). "Dependencia de datos" = qué tiene que estar cargado para que la funcionalidad tenga sentido.

| # | Funcionalidad | Veredicto | Esfuerzo | Dependencia de datos |
|---|---|---|---|---|
| 2.1.1 | Grilla sugerido producto × ubicación | NÚCLEO-MVP | L | Ventas mensuales, stock por ubicación, OC/tránsito, catálogo, proveedor por producto |
| 2.1.2 | Filtros y opciones de desplegables | NÚCLEO-MVP | S | Resultado del motor |
| 2.1.3 | KPIs del sugerido | NÚCLEO-MVP | S | Resultado del motor, costo |
| 2.1.3 | Gráficos por sucursal/marca/proveedor | DESPUÉS | S | Resultado del motor |
| 2.1.4 | Pestañas sucursal / CD / distribución | DESPUÉS | M | Empresa con bodega central configurada |
| 2.1.5 | Ficha producto × ubicación con explicación | NÚCLEO-MVP | M | Resultado del motor, ventas 12m |
| 2.1.6 | Columnas configurables con tooltip | NÚCLEO-MVP | S | — |
| 2.1.7 | Export Excel exacto a lo filtrado | NÚCLEO-MVP | S | — |
| 2.1.8 | Reposición al nivel máximo | NÚCLEO-MVP | S (en motor) | Demanda, lead time, stock de seguridad |
| 2.1.9 | Margen / precio de venta | DESPUÉS | M | Precio de venta y costo vigentes |
| 2.2.1 | Sugerencia manual "tres frases" con vista previa | NÚCLEO-MVP | M | Stock, tránsito, demanda diaria |
| 2.2.2 | Masiva por filtros y lista pegada | DESPUÉS | M | Igual a 2.2.1 |
| 2.2.3 | Reglas recurrentes | DESPUÉS | M | Job diario |
| 2.2.4 | Cierre por OC / vencimiento / archivado | NÚCLEO-MVP (simplificado) | S | OC propias (o OC del ERP para el cruce) |
| 2.2.5 | Detalle "¿esto aporta?" | DESPUÉS | S | — |
| 2.3.1 | Carros por proveedor | NÚCLEO-MVP | M | Proveedor por producto, costo |
| 2.3.1 | Orden de compra en Excel (hoja por proveedor) | NÚCLEO-MVP | S | Carros |
| 2.3.2 | OC como entidad (reemplaza "ya pedido") | NÚCLEO-MVP | L | Carros; recepción |
| 2.3.3 | Archivo para portal del proveedor | DESPUÉS | M | Equivalencia SKU por proveedor |
| 2.4.1 | Carro del vendedor de sucursal | DESPUÉS | M | Lista de precios/catálogo, usuarios con sucursal |
| 2.4.2 | Bandeja y resolución del comprador | DESPUÉS | M | 2.4.1 + ventas, stock, tránsito |
| 2.4.3 | Pegar lista suelta | DESPUÉS | S | Catálogo |
| 2.5.1 | Catálogo maestro y ficha | NÚCLEO-MVP | M | Catálogo, stock por bodega |
| 2.5.2 | Consulta de productos sin costo | DESPUÉS | S | Catálogo, stock, tránsito |
| 2.5.3 | Reemplazos / equivalencias | DESPUÉS | M | Tabla de reemplazos |
| 2.6.1 | Configuración del modelo versionada | NÚCLEO-MVP | M | — |
| 2.6.2 | Simulador what-if | DESPUÉS | M | Resultado del motor con demanda, σ, LT |
| 2.6.3 | Página "cómo se calcula" | NÚCLEO-MVP | S | Configuración vigente |
| 2.6.4 | Lead time por proveedor | NÚCLEO-MVP (motor) / vista DESPUÉS | M | OC con fecha de emisión y recepción |
| 2.7.1 | Foto diaria del sugerido | NÚCLEO-MVP | S | Resultado del motor |
| 2.7.2 | Comparación de motores (sombra) | FUERA (idea: versiones del motor) | M | Dos corridas |
| 2.8.1 | Fuentes de datos con PC titular | FUERA | — | — |
| 2.8.2 | Semáforo de frescura por fuente | DESPUÉS | M | Registro de cargas por fuente |
| 2.8.3 | Aviso "sugerido desactualizado" | NÚCLEO-MVP | S | Fecha de última corrida |
| 2.8.4 | Buzón "actualizar ahora" vía agente PC | FUERA (reemplazar por job en nube) | S | — |
| 2.9.1 | Carga de archivos con alias de cabecera | NÚCLEO-MVP | M | — |
| 2.9.2 | Contrato de tablas de entrada (ventas, stock, OC, catálogo, costos, proveedores) | NÚCLEO-MVP | M | — |
| 2.9.3 | Carga editable con "Referencia" y huellas | FUERA (módulo) / patrón NÚCLEO | M | — |
| 2.9.4 | Plantilla + vista previa + todo-o-nada | NÚCLEO-MVP (patrón) | S | — |
| 2.10.1 | Salud del inventario (inmovilizado, sobre-stock, quiebres) | NÚCLEO-MVP | M | Stock, demanda, costo |
| 2.10.2 | ABC de todo el stock por sucursal | DESPUÉS | M | Stock por bodega, clase del motor |
| 2.10.3 | Tablero mensual | DESPUÉS | M | Snapshots de ≥1 mes, OC |
| 2.11 | Inventario cíclico | FUERA (módulo opcional) | L | Stock por bodega, costo |
| 2.12.1 | Mesa de incidencias | DESPUÉS | S | — |
| 2.12.2 | Campanita de notificaciones | NÚCLEO-MVP | S | — |
| 2.13.1 | Usuarios (con invitación y recuperación) | NÚCLEO-MVP | M | — |
| 2.13.2 | Auditoría | NÚCLEO-MVP | S | — |
| 2.13.2 | Vista de accesos | DESPUÉS | S | — |
| 2.14 | Chatbot con herramientas (base del agente) | NÚCLEO-MVP | M | API del sugerido |
| 2.14 | Canales WhatsApp/Teams y acciones | DESPUÉS | L | 2.14 |
| 2.15 | Lista de precios y políticas | FUERA (otro producto) | L | Costos, política |
| 2.16 | Canal digital por clusters | FUERA (idea: política por segmento) | L | Ventas semanales del canal |
| 2.17 | Mínimos obligatorios por producto × ubicación | NÚCLEO-MVP (genérico) | S | — |
| 2.17 | Carga de mínimos desde pautas de fabricante | FUERA | — | — |
| 2.18 | Ventas históricas (consulta + CSV) | DESPUÉS | S | Ventas mensuales |
| 2.19 | Post-venta / consulta de ventas con KPIs (B) | FUERA (forma) / DESPUÉS (consulta) | S | Ventas por línea |
| §4.1 | Alta de empresa y aislamiento | NÚCLEO-MVP | M | — |
| §4.2 | Onboarding guiado con estados vacíos útiles | NÚCLEO-MVP | M | — |
| §4.5 | Mapeo de columnas en pantalla | NÚCLEO-MVP | M | — |
| §4.6 | Ubicaciones, zonas, exclusiones como dato | NÚCLEO-MVP | M | — |
| §4.7 | Motor como job en la nube | NÚCLEO-MVP | L | 2.9.2 |
| §4.9 | Panel de ahorro | NÚCLEO-MVP (v1 = 2.10.1 + serie) | M | Snapshots, OC |

---

### Dudas abiertas para el documento de requerimientos

- Si el SaaS emite la OC o solo la propone: cambia el cierre de sugerencias, el tránsito y el panel de ahorro (2.2.4, 2.3.2).
- Qué tan común es la bodega central entre las pymes objetivo: decide si 2.1.4 y los traslados van en el motor del MVP o se activan por empresa.
- Si requerimientos vendedor↔comprador (2.4) entra como módulo del MVP para retail multi-sucursal o se pospone.
- Granularidad de la configuración del modelo (por empresa, por ubicación, por categoría) y quién la edita.
- Qué historia mínima de ventas exigir en el onboarding (el prototipo usa 6 o 12 meses según clase) y qué hacer con productos nuevos sin historia.
