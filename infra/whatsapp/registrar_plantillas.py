"""Sube las plantillas de `infra/whatsapp/plantillas.json` a Meta para que las apruebe (B10).

Uso, desde la raíz del repositorio:

    uv run python -m infra.whatsapp.registrar_plantillas              # solo valida y muestra lo que haría
    uv run python -m infra.whatsapp.registrar_plantillas --confirmar  # las sube (necesita las dos variables)

Variables (solo en la terminal del fundador, nunca en el repositorio ni en `.env`):

- `WHATSAPP_TOKEN`: el token permanente del usuario de sistema de Meta Business (permiso `whatsapp_business_management`).
- `WHATSAPP_CUENTA_ID`: el identificador de la cuenta de WhatsApp Business (WABA), en WhatsApp Manager > Configuración.

Sin `--confirmar` nunca llama a Meta. Con `--confirmar` exige las dos variables y se niega a correr en CI (`CI` definida). Una
plantilla que ya existe en Meta se informa y no se toca. El token no se imprime nunca.
"""

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

import httpx

from infra.whatsapp import plantillas

URL_GRAPH: Final = "https://graph.facebook.com"
VERSION_GRAPH: Final = "v21.0"
SEGUNDOS_ESPERA: Final = 20.0
YA_EXISTE: Final = 2388023
"""`error_subcode` de Meta cuando ya hay una plantilla con ese nombre e idioma."""


def _url(cuenta: str) -> str:
    return f"{URL_GRAPH}/{VERSION_GRAPH}/{cuenta}/message_templates"


def subir(
    lista: Sequence[Mapping[str, object]], token: str, cuenta: str, transporte: httpx.BaseTransport | None = None
) -> list[tuple[str, str]]:
    """Manda cada plantilla; devuelve `(nombre, resultado)` con `enviada (id ..., estado ...)`, `ya existía` o `error ...`."""
    resultados: list[tuple[str, str]] = []
    with httpx.Client(transport=transporte, timeout=SEGUNDOS_ESPERA) as cliente:
        for plantilla in lista:
            nombre = str(plantilla["name"])
            try:
                respuesta = cliente.post(
                    _url(cuenta), json=plantillas.para_meta(plantilla), headers={"Authorization": f"Bearer {token}"}
                )
            except httpx.HTTPError as error:
                resultados.append((nombre, f"error de conexión ({type(error).__name__})"))
                continue
            try:
                cuerpo = respuesta.json()
            except ValueError:
                cuerpo = {}
            if respuesta.status_code < 400:  # noqa: PLR2004
                resultados.append((nombre, f"enviada (id {cuerpo.get('id')}, estado {cuerpo.get('status')})"))
            elif (cuerpo.get("error") or {}).get("error_subcode") == YA_EXISTE:
                resultados.append((nombre, "ya existía en Meta; no se tocó"))
            else:
                detalle = cuerpo.get("error") or {}
                resultados.append(
                    (nombre, f"error {respuesta.status_code} (Meta {detalle.get('code')}: {detalle.get('message')})")
                )
    return resultados


def principal(
    argumentos: Sequence[str] | None = None,
    entorno: Mapping[str, str] = os.environ,
    transporte: httpx.BaseTransport | None = None,
) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    analizador = argparse.ArgumentParser(prog="infra.whatsapp.registrar_plantillas", description=__doc__.split("\n", 1)[0])
    analizador.add_argument("--archivo", type=Path, default=plantillas.ARCHIVO)
    analizador.add_argument("--confirmar", action="store_true", help="sube las plantillas a Meta (sin esto, solo muestra)")
    datos_cli = analizador.parse_args(argumentos)
    datos = plantillas.cargar(datos_cli.archivo)
    problemas = plantillas.validar(datos)
    if problemas:
        print("plantillas.json tiene problemas; no se sube nada:")
        for problema in problemas:
            print(f"  - {problema}")
        return 1
    lista = datos["plantillas"]
    print(f"plantillas.json está bien: {len(lista)} plantillas.")
    token = entorno.get("WHATSAPP_TOKEN", "").strip()
    cuenta = entorno.get("WHATSAPP_CUENTA_ID", "").strip()
    if not datos_cli.confirmar:
        destino = _url(cuenta or "<WHATSAPP_CUENTA_ID>")
        for plantilla in lista:
            print(f"  haría POST {destino}: {plantilla['name']} ({plantilla['category']}, {plantilla['language']})")
        print("No se llamó a Meta. Para subirlas: define WHATSAPP_TOKEN y WHATSAPP_CUENTA_ID y agrega --confirmar.")
        return 0
    if entorno.get("CI", "").strip():
        print("En CI no se suben plantillas a Meta.")
        return 2
    if not token or not cuenta:
        print("Faltan WHATSAPP_TOKEN o WHATSAPP_CUENTA_ID en el entorno; no se subió nada.")
        return 2
    resultados = subir(lista, token, cuenta, transporte)
    for nombre, resultado in resultados:
        print(f"  {nombre}: {resultado}")
    print("Revisa el estado en WhatsApp Manager > Plantillas y márcalas en el panel del fundador cuando Meta las apruebe.")
    return 1 if any(r.startswith("error") for _, r in resultados) else 0


if __name__ == "__main__":
    sys.exit(principal())
