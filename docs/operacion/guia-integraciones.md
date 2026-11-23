# Guía de integraciones: conectar el sistema de ventas y stock de un cliente

Para el fundador, en la puesta en marcha de un cliente Premium o Corporativo. Con esto el cliente deja de subir planillas: Abasto trae solo el stock, las ventas y los productos de su sistema.

Tiempo esperado: 5 a 10 minutos por cliente, si el cliente tiene a mano sus credenciales.

## Antes de empezar

1. El cliente está en **Premium** o **Corporativo** (o en integración: la solicitud de plan en «integrando»). Los demás planes no tienen la función `conectores`.
2. Las sucursales del cliente ya existen en Abasto (Configuración → Sucursales). El asistente las relaciona con las del sistema del cliente.
3. Pide el **acceso de soporte de ver y cambiar** en la ficha de la empresa (`/plataforma/empresas/…`) y espera a que un Administrador lo autorice. Entra en modo soporte. (O hazlo en la llamada, con el Administrador del cliente compartiendo pantalla: él mismo puede seguir los pasos.)
4. Abre **Configuración → Integraciones con tu sistema de ventas** (`/configuracion/integraciones`).

El asistente tiene cuatro pasos: elegir el sistema, pegar credenciales, probar y mapear sucursales, primera sincronización.

## Bsale

Qué trae: productos (cada variante con su SKU), costo promedio, stock disponible por sucursal, ventas (boletas, facturas y notas de crédito, que restan) y recepciones de stock (se cuentan, todavía no se guardan como OC).

1. Pídele al cliente el **access token** de Bsale. Lo saca un usuario administrador de Bsale en Configuración → Integraciones → API, o pidiéndolo a soporte de Bsale.
2. En Integraciones, elige **Bsale**, pega el token y deja 90 días de ventas para la primera vez (puedes poner hasta 730).
3. **Probar la conexión**: Abasto pide las sucursales a Bsale. Si dice «Conectado a Bsale: N sucursales», sigue. Si dice que rechazó las credenciales, el token está mal copiado o vencido.
4. **Mapear sucursales**: cada sucursal de Bsale con su sucursal de Abasto. Las que se parecen por nombre ya vienen propuestas. Lo que quede en «No traer» no se sincroniza.
5. Elige cada cuánto sincronizar (cada hora está bien) y guarda. Abasto hace la primera sincronización al tiro y te muestra el resultado.

## Defontana

Qué trae: proveedores, productos con costo, stock por bodega, ventas y órdenes de compra (se cuentan).

1. Pídele al cliente que cree en Defontana un **usuario dedicado para Abasto, solo de lectura**. No uses el usuario de una persona.
2. Anota cuatro datos: **código de cliente**, **código de empresa**, **usuario** y **contraseña**.
3. En Integraciones, elige **Defontana**, pega los cuatro datos y sigue igual que en Bsale (probar, mapear bodegas a sucursales, guardar).

Defontana no informa el plazo de entrega de los proveedores: un proveedor nuevo queda fuera hasta que le pongas su plazo en Proveedores (la bitácora lo avisa).

## Cualquier otro sistema

Hay dos caminos, según lo que el sistema del cliente sepa hacer.

### A. Exporta un archivo cada día (Excel o CSV)

1. En el sistema del cliente, programa la exportación diaria de **stock** y **ventas** (y de productos si cambian seguido).
2. Que la deje publicada en un **enlace https** (muchos sistemas lo hacen) o en la carpeta de la empresa en el servidor de Abasto.
3. **Una sola vez**, sube cada archivo a mano en **Datos** para que Abasto aprenda sus columnas. Desde ahí las recuerda.
4. En Integraciones, elige **Archivo en carpeta o URL** y pega el enlace (o el nombre de la carpeta) de cada tipo de dato.
5. Sincroniza. Cada archivo se toma una sola vez (por su huella); si llega uno con columnas nuevas, la bitácora dice «Falta enseñar columnas» y basta con subirlo una vez a mano.

### B. Puede mandar los datos (un integrador o un script)

1. En Integraciones, elige **Receptor (webhook)** → **Crear receptor**.
2. Abasto muestra **una sola vez** la dirección y el secreto de firma. Cópialos y entrégalos al integrador por un canal seguro (no por correo abierto). Si se pierden, **Rotar secreto**.
3. El integrador manda cada envío a `POST <dirección>/<tipo>` (`productos`, `proveedores`, `stock` o `ventas`), con:
   - el cuerpo: un CSV, un Excel, o JSON `{"filas": [{"codigo_producto": "A-1", "sucursal": "centro", "stock": 12}]}` con los nombres de campo de las planillas de Abasto;
   - `X-Abasto-Firma: t=<segundos unix>,v1=<HMAC-SHA256 en hex de "<t>." + cuerpo, con el secreto>`;
   - opcional `Idempotency-Key`: el mismo envío no se procesa dos veces.

Ejemplo en Python para el integrador:

```python
import hashlib, hmac, json, time, urllib.request

secreto = "whsec_..."            # el que mostró Abasto
direccion = "https://.../api/v1/integraciones/entrada/<receptor>/stock"
cuerpo = json.dumps({"filas": [{"codigo_producto": "A-1", "sucursal": "centro", "stock": 12}]}).encode()
t = int(time.time())
firma = hmac.new(secreto.encode(), f"{t}.".encode() + cuerpo, hashlib.sha256).hexdigest()
pedido = urllib.request.Request(direccion, data=cuerpo, method="POST", headers={
    "Content-Type": "application/json", "X-Abasto-Firma": f"t={t},v1={firma}", "Idempotency-Key": "stock-2026-11-20"})
print(urllib.request.urlopen(pedido).read())
```

Sin firma válida, o con más de 5 minutos de diferencia de reloj, Abasto responde 401 y no guarda nada.

## Después de conectar

- **Bitácora**: cada sincronización queda con su resultado (Bien, Con avisos, Falló), cuántas filas leyó, guardó y omitió, y por qué.
- **Filas omitidas**: un producto nuevo sin costo, un proveedor nuevo sin plazo, una sucursal sin mapear o un código que no existe. Las demás filas sí se guardan. Lo que la empresa ya había configurado en Abasto (plazos, mínimos, unidades) no se pisa.
- **Fallas**: si el sistema del cliente no responde, Abasto reintenta antes (15, 30, 60 minutos). A la segunda falla seguida (`conector_fallas_seguidas_alerta`) te llega la alerta **conector_fallando** en el panel. Mientras tanto se usan los últimos datos buenos.
- **Pausar**: el botón Pausar detiene la sincronización sin borrar nada.
- En el panel del fundador, la ficha de la empresa muestra cada conector con su estado, la última sincronización y el error en palabras. Nunca muestra credenciales.

## Seguridad

- Las credenciales se guardan **cifradas** (AES-GCM, ligadas a la empresa y al conector) y nunca vuelven a mostrarse: solo sus últimos 4 caracteres.
- En producción hace falta el secreto `CONECTORES_CLAVE_CIFRADO` (32 bytes en base64). Si se cambia, hay que volver a pegar las credenciales de todos los conectores.
- En local y en CI, Abasto no se conecta a nadie: Bsale, Defontana y las URL responden con datos sintéticos de prueba.
