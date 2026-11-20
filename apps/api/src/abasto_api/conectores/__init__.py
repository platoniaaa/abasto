"""Conectores con el sistema de ventas y stock del cliente (02 RF-DAT-200 a RF-DAT-204), función `conectores` del plan.

- `base`: la interfaz común (productos, stock por sucursal, ventas, proveedores y compras) y sus errores.
- `http`: el cliente HTTP inyectable, con reintentos; en las pruebas, respuestas grabadas.
- `registro`: qué conectores hay, qué credenciales pide cada uno y cómo se construyen.
- `bsale`, `defontana`, `archivo`: los conectores. `webhook` verifica la firma HMAC del receptor genérico.
- `cifrado`: las credenciales cifradas por empresa (AES-GCM).
- `normalizar`: lleva lo leído al mismo camino de lectura, validación y guardado que la carga de Excel (`compras.lector`,
  `compras.servicio`), sin duplicarlo.
- `servicio`: la base (crear, configurar, probar, sincronizar, bitácora, idempotencia y alerta por fallas seguidas).
"""
