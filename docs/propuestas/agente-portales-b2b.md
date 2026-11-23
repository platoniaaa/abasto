# Propuesta · Agente que carga las OC en los portales B2B de los proveedores

> Versión 1 · 22-11-2026 · Estado: propuesta de diseño, **sin construir**. Para revisión del fundador. No cambia ningún requisito vigente hasta que el fundador la apruebe; mientras tanto rige 04 RF-COM-025.CA5 ("Abasto no entra a ningún portal").

## Resumen para el fundador

Hoy, cuando un proveedor recibe pedidos por su portal B2B, Abastín deja listo el Excel y el CSV y una persona entra al portal y lo carga a mano. Esta propuesta describe un **agente de portales** que hace esa carga por la pyme, en tres etapas:

1. **Copiloto.** El agente entra al portal, llena el carro con la OC aprobada y se detiene. Una persona revisa la pantalla y aprieta "Enviar" ella misma.
2. **Automático con aviso.** Para portales ya probados, el agente aprieta "Enviar" solo y trae el comprobante (número de pedido del proveedor, captura de pantalla y total).
3. **Catálogo de portales.** Cada portal que automatizamos queda como una "receta" que sirve para todos los clientes que compran a ese proveedor.

Las reglas de siempre no cambian: los números los calcula el motor; el agente solo copia la OC aprobada, nunca decide cantidades. Nada sale sin el "dale". El agente **nunca** salta un captcha ni un código de verificación: se detiene y pide ayuda. Las claves del portal se guardan cifradas, solo con permiso del cliente, y ninguna empresa ve las de otra. Es parte del plan Corporativo.

---

## 1. Lo que existe hoy

- `proveedor.canal_pedido = 'portal'` y `proveedor.portal_url` (04 RF-COM-025; 07 tabla `proveedor`).
- Al aprobar, `compras/comprador.py` devuelve `portal` / `falta_portal` / `portal_no_disponible`; la OC queda `aprobada`.
- `compras/proveedor_confirma.py`: el plan debe tener la función `portal_b2b` (solo Corporativo).
- Abastín avisa "Carga este pedido en el portal de X" (05 RF-ABA-147.CA3); la persona pulsa "Ya lo cargué" → `POST /ordenes/{id}/portal_cargado` → OC `enviada`, `medio_envio = 'portal'`, `portal_cargada_en`, auditado `orden_compra.cargada_en_portal`.
- Trabajador Procrastinate en `trabajador.py` (ya mueve el correo en cola).

El agente se apoya en todo esto: no cambia el estado `aprobada` ni el botón "Ya lo cargué", que sigue siendo la salida manual si el agente no puede.

## 2. Arquitectura

### 2.1 Navegador automatizado, no "uso de computador" libre

| Opción | Ventaja | Problema |
|---|---|---|
| **Playwright con receta por portal** (recomendada) | Pasos fijos y verificables; barato; mismo resultado cada vez; se prueba con grabaciones | Hay que escribir una receta por portal |
| Uso de computador con IA (el modelo mira la pantalla y decide clics) | Sirve para portales nuevos sin receta | Caro, lento, no repetible; la IA tocaría el pedido, lo que choca con "Abasto calcula, Abastín conversa" |

Decisión propuesta: **Playwright con recetas**. La IA solo se usa fuera de la carga, para ayudar a *escribir* una receta nueva (en desarrollo, con revisión humana), nunca para decidir clics con datos reales de un cliente.

Una **receta** es un módulo con pasos fijos: `entrar` → `ir_al_carro` → `vaciar_carro` → `agregar_lineas` → `leer_resumen` → `enviar` → `leer_comprobante`. Cada paso declara cómo reconoce que llegó bien (por ejemplo, "aparece el texto Mi carro").

### 2.2 Dónde corre

- Un **trabajador aparte** (`trabajador-portales`), separado del trabajador actual, con Chromium sin pantalla. Motivo: un navegador pesa, puede colgarse y no debe frenar los correos.
- Corre en un contenedor propio en el mismo proveedor de nube que la API (hoy Render), con salida a internet solo hacia los dominios de portales del catálogo (lista permitida).
- Cada carga usa un **contexto de navegador nuevo**, sin cookies de otra empresa. Al terminar se borra.
- Límite: una carga a la vez por portal y por empresa; tiempo máximo por carga (ej. 5 minutos).

### 2.3 Cola de trabajos (Procrastinate)

- Cola nueva `portales`. Al aprobar una OC con canal `portal` y agente activo para ese proveedor, se encola `cargar_oc_en_portal(empresa_id, orden_id)`.
- El trabajo abre su sesión con `empresa_id` fijado (mismo mecanismo RLS que la API), lee la OC y la credencial, corre la receta y guarda el resultado.
- Reintentos: solo para fallas de red **antes** de llegar al carro. Nunca se reintenta después de apretar "Enviar" sin haber leído el comprobante (riesgo de pedido duplicado): en ese caso queda "Revisar en el portal" y se avisa.
- Idempotencia: clave `orden_id + intento`; si la OC ya no está `aprobada`, el trabajo termina sin hacer nada.

### 2.4 Estados nuevos de la carga (tabla `carga_portal`, con `empresa_id` y RLS)

`en_cola` → `entrando` → `carro_listo` (copiloto: espera a la persona) → `enviada` (con comprobante) · o `necesita_ayuda` (2FA, captcha, producto no encontrado, diferencia) · o `fallo` (portal caído, receta rota).

La OC solo pasa a `enviada` cuando hay comprobante (etapa 2) o cuando la persona confirma (etapa 1).

## 3. Credenciales del portal

- **Permiso explícito**: el dueño (rol A) activa "Abasto carga mis pedidos en el portal de X", lee qué hará el agente y escribe usuario y clave. Queda auditado (`portal.credencial_guardada`, sin la clave). Se puede revocar en un clic; al revocar se borra la clave.
- **Recomendación al cliente**: crear en el portal un **usuario aparte para Abasto**, solo con permiso de comprar, si el portal lo permite. Así puede cortarlo él mismo.
- **Cifrado**: tabla `credencial_portal (empresa_id, proveedor_id, usuario_cifrado, clave_cifrada, version_llave, creada_por, creada_en, ultimo_uso)`. Cifrado de sobre: cada fila con su llave de datos, envuelta por una llave maestra que vive en el gestor de secretos del proveedor de nube, nunca en la base ni en el repo. La API **solo escribe**; **solo** el trabajador de portales puede descifrar.
- **RLS**: la tabla tiene la política de siempre por `empresa_id`; además ninguna ruta de la API devuelve la clave, ni siquiera al dueño (se muestra "guardada el 20-11, último uso ayer").
- Nunca en registros, capturas ni mensajes a la IA. Las capturas se toman después del login.

## 4. 2FA, captchas y bloqueos

Regla fija: **el agente nunca salta, resuelve ni contrata a terceros para resolver un captcha o un código de verificación.**

- Si aparece un captcha, un código por SMS/correo o "confirma que eres tú", la carga pasa a `necesita_ayuda` y Abastín avisa: "El portal de X pide un código. Entra tú y carga este pedido; dejé el archivo listo." Vuelve al flujo manual de hoy.
- Opción futura a conversar: si el portal manda el código a un correo, la persona puede escribir el código en Abasto en ese momento y el agente sigue (la persona lo hace, no el agente).
- Si el portal bloquea la cuenta o muestra un aviso de uso automatizado, el agente se apaga para ese portal en todas las empresas y se avisa al fundador.

## 5. Verificación contra la OC aprobada antes de enviar

Antes de "Enviar" (o de dejar el carro listo en copiloto), el agente lee el resumen del carro **del portal** y lo compara con la OC:

1. Mismas líneas: cada código de la OC está y no hay líneas extra (por eso primero vacía el carro).
2. Misma cantidad y unidad por línea (con la conversión de empaque de la ficha, si la hay; nunca redondea por su cuenta).
3. Total del portal dentro de una tolerancia contra el total de la OC (ej. 2 %, configurable por empresa), porque el portal puede tener precios distintos.
4. Misma dirección de despacho / sucursal.

Cualquier diferencia → no envía, queda `necesita_ayuda` y Abastín muestra la tabla de diferencias (código, OC, portal). La comparación es código determinista, no IA.

## 6. Comprobante y auditoría

- Comprobante guardado en la OC: número de pedido del proveedor, fecha y hora, total que mostró el portal, captura del resumen y de la confirmación (almacenamiento de archivos por empresa).
- Auditoría nueva: `orden_compra.cargada_por_agente` (copiloto, con quién apretó Enviar) y `orden_compra.enviada_por_agente` (automático), más `carga_portal.necesita_ayuda` y `carga_portal.fallo`. La traza de pasos (sin datos sensibles) queda 90 días para soporte.
- Abastín avisa al dueño con el comprobante, como hoy avisa la confirmación del proveedor.

## 7. Las tres etapas en detalle

| | Etapa 1 · Copiloto | Etapa 2 · Automático con aviso | Etapa 3 · Catálogo |
|---|---|---|---|
| Quién aprieta Enviar | La persona | El agente | Igual que 2 |
| Cómo ve la persona el carro | Una vista en vivo del navegador del agente dentro de Abasto (o, si no se puede, el portal en su navegador con el carro ya armado en su sesión) | Solo el comprobante | — |
| Cuándo se habilita | Portal con receta | Portal "probado": ≥ 20 cargas copiloto sin diferencias en ≥ 2 clientes, y el cliente lo enciende por proveedor | Receta compartida por todos los clientes del proveedor |
| Salida si falla | Flujo manual de hoy | Flujo manual de hoy | Igual |

Etapa 3: la receta es por **portal**, no por cliente; lo propio de cada cliente (credencial, sucursal de despacho, códigos) va en la configuración de esa empresa. El catálogo es una tabla global sin datos de clientes (`portal_catalogo: dominio, receta, version, estado, probado_desde`). Agregar un portal nuevo es trabajo del equipo de Abasto, no del cliente.

## 8. Si el portal cambia

- Cada paso de la receta verifica dónde está; si no reconoce la pantalla, se detiene (`fallo`, "el portal cambió") y nunca adivina.
- Prueba diaria de humo por portal con una cuenta de prueba (si el proveedor la da) que entra y abre el carro sin comprar.
- Si una receta falla dos veces seguidas en distintos clientes, se pausa sola para ese portal y todos vuelven al flujo manual, con aviso al fundador.
- Recetas versionadas; se puede volver a la anterior.

## 9. Términos de uso de cada portal

- Antes de automatizar un portal se leen sus términos. Si prohíben el acceso automatizado, **no se automatiza** salvo permiso escrito del proveedor.
- Camino preferido: hablar con el proveedor. Muchos ofrecen carga por archivo, EDI o API; eso es mejor que un navegador y Abasto lo usaría primero.
- El cliente declara al activar que es titular de la cuenta y autoriza a Abasto a usarla en su nombre (texto a revisar por un abogado).
- El agente se identifica de forma honesta si el portal lo permite y respeta límites de velocidad; no se esconde ni se hace pasar por una persona para evadir controles.

## 10. Cómo encaja en el plan Corporativo

- Sigue detrás de la función `portal_b2b` (solo Corporativo). En otros planes el canal `portal` sigue "no disponible".
- Precio: base del Corporativo + cobro por portal activado (puesta en marcha) y quizá por carga, a definir. La receta nueva para un portal que no está en el catálogo se cobra como integración.
- Cambios de textos al construir: 04 RF-COM-025.CA5, 05 RF-ABA-147 y `docs/referencia/abastin-personaje-y-rol.md` (hoy dice que Abastín no promete cargar en portales). No se promete nada en la portada hasta que la etapa 1 funcione con un cliente.

## 11. Plan de piloto con un portal real

1. **Elegir** un cliente Corporativo y **un** proveedor con portal, mucho volumen y sin captcha en el login.
2. **Pedir permiso** al cliente y, si se puede, al proveedor; leer sus términos.
3. **Cuenta aparte** para Abasto en el portal, creada por el cliente.
4. **Grabar** a mano el flujo de pedido una vez, con el cliente, y escribir la receta.
5. **Etapa 1 por 4 semanas**: todas las OC de ese proveedor en copiloto; la persona aprieta Enviar. Medir: cargas sin diferencias, minutos ahorrados, veces que se pidió ayuda.
6. **Revisión** con el fundador. Si hay ≥ 20 cargas sin diferencias, encender etapa 2 solo para ese proveedor, con aviso.
7. **Segundo cliente** del mismo proveedor reutilizando la receta (prueba de la etapa 3).

## 12. Fuera de alcance

Pagar en el portal, aceptar contraofertas del proveedor, cambiar cantidades por quiebre de stock del proveedor (se avisa y decide la persona), y leer el catálogo o precios del portal para otros fines.

## 13. Reunión de puesta en marcha con el cliente

Decisión del fundador (22-11-2026): lo que depende del cliente se conversa en una reunión de puesta en marcha, no se decide de antemano. En la reunión se ve:

1. Qué proveedores tiene con portal y con cuál empezamos.
2. Si el portal pide códigos o captchas al entrar (si los pide siempre, ese portal no sirve para el agente).
3. Si puede crear en el portal un usuario aparte para Abasto, solo con permiso de comprar.
4. Cuánta diferencia de total entre el portal y la OC acepta antes de que el agente pare (se guarda por empresa).
5. Si en el copiloto prefiere ver el carro dentro de Abasto o entrar él al portal con el carro armado.
6. Sucursal y dirección de despacho que usa en cada portal.

**Las claves nunca se pasan en la reunión** (ni por chat, correo, WhatsApp ni papel). Nadie de Abasto las ve ni las escucha. Al terminar la reunión, el cliente las escribe él mismo en la pantalla de Abasto (§13.1).

### 13.1 Pantalla "Conectar portal" (dentro de Abasto)

En Proveedores → el proveedor → "Conectar portal". Solo la ve el dueño (rol A) en el plan Corporativo. Muestra:

- **Qué hará Abasto**: "Abasto entrará al portal de X solo para cargar las órdenes que tú apruebes. No paga, no cambia tus datos y no hace pedidos sin tu 'dale'."
- **Por qué es seguro**, en palabras simples:
  - "Tu clave se guarda cifrada. Nadie de Abasto puede verla, ni siquiera nosotros."
  - "Solo el robot que carga tus pedidos puede usarla, y solo en el portal de X."
  - "Te recomendamos crear un usuario aparte para Abasto en el portal. Así puedes cortarlo cuando quieras desde el mismo portal."
  - "Puedes desconectar el portal aquí en un clic; la clave se borra al instante."
- Campos usuario y clave, y la casilla de autorización ("Soy titular de esta cuenta y autorizo a Abasto a cargar mis pedidos aprobados", texto a revisar por un abogado).
- Botón "Probar conexión": el agente entra y sale sin comprar, y muestra "Conectado" o qué falló.
- Después de guardar, solo se ve "Conectado el 20-11 · último uso ayer" y los botones "Cambiar clave" y "Desconectar". La clave nunca se vuelve a mostrar.

Cada acción queda en la auditoría sin la clave (`portal.credencial_guardada`, `portal.credencial_borrada`, `portal.conexion_probada`). Por debajo rige §3 (cifrado, RLS, solo el trabajador de portales descifra).

## 14. Preguntas para el fundador

Las del cliente se ven en la reunión (§13). Quedan estas:

1. ¿Cómo se cobra: incluido en Corporativo, por portal activado, por carga, o una mezcla?
2. Para la etapa 2, ¿bastan 20 cargas sin diferencias, o prefieres otra cifra o tu visto bueno caso a caso?
3. ¿Le pedimos permiso al proveedor antes de automatizar, o basta con el permiso del cliente cuando los términos no lo prohíben?
4. ¿Revisamos con un abogado el texto de autorización de la pantalla antes del piloto?
5. ¿Con qué cliente hacemos la primera reunión de puesta en marcha?
