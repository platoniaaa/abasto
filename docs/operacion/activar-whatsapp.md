# Activar WhatsApp de Abastín

Guía para el fundador, paso a paso y sin conocimientos técnicos. Al terminar, Abastín conversa por WhatsApp con las personas de
tus clientes Premium y Corporativo: les avisa cuando hay una orden de compra lista, ellas aprueban con un botón, reciben el
resumen de la mañana y los avisos de órdenes atrasadas.

**Cómo funciona.** Abasto tiene **un solo número** de WhatsApp Business (el de Abastín). Tus clientes **no necesitan** cuenta de
Meta ni nada especial: cada persona aprieta «Conectar mi WhatsApp» en la app, se abre WhatsApp con un mensaje ya escrito, lo
envía y listo. Meta nos dice su número real, así que queda verificado sin escribir códigos. Para desconectarse, la persona le
escribe «salir» a Abastín.

**Qué no cambia.** Abasto calcula los números; Abastín solo los cuenta. Nada sale a un proveedor sin el «dale» del dueño. El plan
Gratis sigue solo con la app.

Mientras no hagas estos pasos, WhatsApp queda **apagado**: en local y en las pruebas se usa la bandeja simulada
(`/dev/whatsapp`), que no manda nada a internet.

Tiempo estimado: una tarde para los pasos 1 a 6, y entre unas horas y 2 días esperando que Meta revise la empresa y las
plantillas.

---

## Lo que necesitas antes de empezar

- Una cuenta personal de Facebook (la tuya) para entrar a Meta Business.
- Los datos de la empresa: razón social, RUT, dirección, sitio web y un correo con el dominio de Abasto.
- **Un número de teléfono nuevo para Abastín**, que no esté usado en ninguna app de WhatsApp (ni la normal ni la Business). Puede
  ser un chip prepago o un número fijo que reciba SMS o llamadas. Ese número va a ser el de Abastín para siempre: elígelo bien.
- Acceso al gestor de secretos del proveedor de nube (Render), donde van las claves. **Las claves nunca van al repositorio, al
  correo ni a un chat.**

---

## Paso 1. Crear la cuenta de Meta Business

1. Entra a **business.facebook.com** con tu Facebook y aprieta **Crear cuenta**.
2. Nombre: el de la empresa (Abasto). Tu nombre y el correo de la empresa.
3. Guarda el **identificador de la cuenta comercial** (está en Configuración del negocio > Información del negocio).

## Paso 2. Crear la app de Meta

1. Entra a **developers.facebook.com** > **Mis apps** > **Crear app**.
2. Tipo: **Empresa** (Business). Nombre: «Abasto». Elige la cuenta comercial del paso 1.
3. En el panel de la app, busca **WhatsApp** y aprieta **Configurar**. Meta crea una **cuenta de WhatsApp Business** (la «WABA»)
   y un número de prueba.
4. Anota el **identificador de la cuenta de WhatsApp Business** (en WhatsApp > Configuración de la API). Es tu
   `WHATSAPP_CUENTA_ID` para el paso 7.

## Paso 3. Agregar el número de Abastín

1. En la app: **WhatsApp > Configuración de la API > Agregar número de teléfono**.
2. Nombre visible: **Abastín de Abasto** (Meta lo revisa; tiene que parecerse al nombre de la empresa).
3. Categoría: Software / Tecnología. Descripción corta: «Asistente de compras de Abasto».
4. Escribe el número y verifícalo con el código que llega por SMS o llamada.
5. Anota dos cosas de ese número:
   - el **identificador del número** («Phone number ID»), que es tu `WHATSAPP_NUMERO_ID`;
   - el número mismo en dígitos, con el código de país y sin `+` ni espacios (por ejemplo `56912345678`), que es tu
     `WHATSAPP_NUMERO_PUBLICO`. Con él se arma el botón «Conectar mi WhatsApp».
6. Sube la foto de perfil: el logo de Abastín (el carrito «a»).

## Paso 4. Verificar la empresa

1. En **business.facebook.com > Configuración > Centro de seguridad > Verificación del negocio**, aprieta **Iniciar
   verificación**.
2. Sube lo que pide (por ejemplo, el certificado de inicio de actividades o una factura con la razón social y la dirección).
3. Meta tarda de unas horas a unos días. Sin la verificación, el número solo puede escribirle a pocas personas por día.

## Paso 5. Crear el token permanente

El token es la clave con la que Abasto manda mensajes. El de prueba que muestra Meta dura 24 horas; se necesita uno permanente.

1. En **Configuración del negocio > Usuarios > Usuarios del sistema**, aprieta **Agregar**. Nombre: «abasto-api». Rol:
   **Administrador**.
2. Con ese usuario elegido, aprieta **Asignar activos**: la app «Abasto» (control total) y la cuenta de WhatsApp Business
   (control total).
3. Aprieta **Generar token**. App: Abasto. Vencimiento: **Nunca**. Permisos: `whatsapp_business_messaging` y
   `whatsapp_business_management`.
4. Copia el token **una sola vez** directo al gestor de secretos (paso 6). Es tu `WHATSAPP_TOKEN`. Si se pierde o se filtra, se
   genera otro y se revoca el anterior (`docs/runbooks/rotar-secreto.md`).

## Paso 6. Poner las claves en la nube

En el panel de Render, en el servicio de la **API** y en el del **trabajador**, agrega estas variables (botón «Environment»):

| Variable | Valor |
|---|---|
| `ABASTO_CANALES_PROVEEDOR` | `real` |
| `WHATSAPP_TOKEN` | el token permanente del paso 5 |
| `WHATSAPP_NUMERO_ID` | el identificador del número (paso 3) |
| `WHATSAPP_NUMERO_PUBLICO` | el número en dígitos, por ejemplo `56912345678` (paso 3) |
| `WHATSAPP_IDIOMA` | `es` |
| `WHATSAPP_SECRETO_APP` | solo en la API: en la app de Meta, **Configuración > Básica > Clave secreta de la app** |
| `WHATSAPP_TOKEN_VERIFICACION` | solo en la API: un texto largo que inventas tú (por ejemplo 30 letras al azar) |

Guarda y deja que Render reinicie los servicios.

## Paso 7. Conectar el webhook

El webhook es la dirección a la que Meta manda los mensajes que las personas le escriben a Abastín.

1. En la app de Meta: **WhatsApp > Configuración > Webhook > Editar**.
2. **URL de devolución de llamada**: `https://api.<tu dominio>/api/v1/canales/whatsapp/webhook` (la misma que muestra el panel del
   fundador en **WhatsApp**).
3. **Token de verificación**: el mismo texto que pusiste en `WHATSAPP_TOKEN_VERIFICACION`.
4. Aprieta **Verificar y guardar**. Si Meta dice que no pudo verificar, revisa que la API esté arriba y que el texto sea idéntico.
5. En **Campos del webhook**, suscribe **messages**.

## Paso 8. Subir las plantillas

Un mensaje que **inicia** Abasto (el aviso de una orden por aprobar, el resumen de la mañana, una orden atrasada) solo puede ir
con una **plantilla aprobada por Meta**. Están listas en `infra/whatsapp/plantillas.json`:

| Plantilla | Para qué |
|---|---|
| `abastin_aprobacion_oc` | Orden lista para aprobar, con los botones «Dale, aprobar» y «No» |
| `abastin_resumen_matutino` | El resumen de la mañana de lo que conviene pedir |
| `abastin_orden_atrasada` | Una orden enviada que el proveedor no entregó a tiempo |
| `abastin_novedad_oc` | Otras novedades de una orden (el proveedor confirmó o despachó) |
| `abastin_codigo_vinculacion` | El código de 6 dígitos para quien prefiere escribir su número (Meta lo pide como «autenticación») |
| `abastin_oc_proveedor` | La orden aprobada que sale al WhatsApp de pedidos del proveedor |

Para subirlas, en tu computador, desde la carpeta del repositorio (en Git Bash):

```bash
export WHATSAPP_TOKEN="<el token del paso 5>"          # solo en esta terminal
export WHATSAPP_CUENTA_ID="<la cuenta de WhatsApp Business del paso 2>"
uv run python -m infra.whatsapp.registrar_plantillas              # primero: revisa el archivo y muestra lo que haría
uv run python -m infra.whatsapp.registrar_plantillas --confirmar  # después: las sube
```

- Sin `--confirmar` no llama a Meta: solo revisa el archivo.
- Si una ya existe, lo dice y no la toca.
- Al terminar, cierra la terminal (así el token no queda guardado).

Meta revisa cada plantilla (de minutos a 2 días). Mira el estado en **WhatsApp Manager > Plantillas de mensajes**. Cuando una
quede **Aprobada**, márcala en el panel del fundador (**WhatsApp > Plantillas > Marcar aprobada**). Si Meta rechaza alguna,
anota el motivo y pide el cambio en `plantillas.json` (el código de envío usa exactamente esos nombres; no los cambies en Meta).

## Paso 9. Probar

1. Entra al **panel del fundador > WhatsApp**. Debes ver «Sí» en las cinco claves y «Envío real a Meta: Sí».
2. Entra a Abasto con una empresa de prueba en plan **Premium**, ve a **Abastín > Dónde te llegan los avisos** y aprieta
   **Conectar mi WhatsApp**.
3. En el celular: aprieta **Abrir WhatsApp** (o escanea el QR desde el computador) y envía el mensaje. En segundos llega la
   bienvenida de Abastín y un correo «Se vinculó tu WhatsApp».
4. En el panel del fundador, «Webhook recibiendo» muestra la hora del último mensaje y la empresa cuenta 1 persona conectada.
5. En **Abastín**, elige WhatsApp como canal de aprobación y aprieta **Revisar ahora**: el aviso llega al celular con los botones.
   Aprieta **Dale, aprobar**: la orden queda aprobada y sale al proveedor.
6. Escribe **salir** a Abastín: te confirma que se desconectó y la app vuelve a mostrar «Sin número verificado».

Si algo falla, el panel muestra **Últimos errores** (solo códigos, nunca números ni mensajes). Los más comunes:

| Código | Qué significa | Qué hacer |
|---|---|---|
| `FIRMA_INVALIDA` | Llegó algo al webhook sin la firma de Meta | Revisa `WHATSAPP_SECRETO_APP` (paso 6) |
| `WHATSAPP_401` | El token no sirve | Genera otro token permanente (paso 5) |
| `WHATSAPP_400 (Meta 132001)` | La plantilla no existe o no está aprobada | Revisa el paso 8 |
| `WHATSAPP_400 (Meta 131047)` | Pasaron más de 24 horas desde el último mensaje de la persona y no se usó plantilla | Avísale al equipo técnico |

## Para invitar a tu equipo (y a tus clientes)

El Administrador de cada empresa ve en **Abastín > Tu equipo en WhatsApp** quién tiene WhatsApp conectado y puede apretar
**Invitar a mi equipo a conectar su WhatsApp**: a cada persona que aprueba pedidos le llega un correo con el enlace. Nadie puede
conectar el número de otra persona: cada una lo hace desde su propio teléfono.

## Costos

Meta cobra por conversación iniciada por Abasto con plantilla (las de utilidad, en Chile, son unos pocos pesos cada una). Las
respuestas dentro de las 24 horas siguientes a un mensaje de la persona son gratis. Los topes de la plataforma
(`tasa_*_whatsapp_*` en la configuración) limitan el gasto.
