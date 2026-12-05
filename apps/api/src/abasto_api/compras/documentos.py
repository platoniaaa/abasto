"""La orden de compra como Excel o PDF simple, y el documento de traslado en PDF. El PDF se escribe a mano: una tabla de texto no
justifica otra dependencia."""

import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Final

from openpyxl import Workbook
from openpyxl.styles import Font

from abasto_api.seguridad_celdas import parece_formula

LINEAS_POR_PAGINA: Final = 40
_ALTO_PAGINA: Final = 842
_MARGEN: Final = 50


@dataclass(frozen=True)
class LineaDocumento:
    codigo: str
    descripcion: str
    cantidad: Decimal
    costo_unitario_clp: Decimal
    monto_linea_clp: Decimal


@dataclass(frozen=True)
class OrdenDocumento:
    empresa: str
    numero: int
    proveedor: str
    sucursal: str
    estado: str
    fecha: date
    total_clp: Decimal
    lineas: tuple[LineaDocumento, ...]


def clp(valor: Decimal) -> str:
    """`$1.234`: CLP no lleva decimales."""
    return "$" + f"{valor:,.0f}".replace(",", ".")


def cantidad(valor: Decimal) -> str:
    texto = f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return texto.rstrip("0").rstrip(",")


def orden_a_excel(orden: OrdenDocumento) -> bytes:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = f"OC {orden.numero}"
    negrita = Font(bold=True)
    hoja.append([f"Orden de compra N° {orden.numero}"])
    hoja["A1"].font = Font(bold=True, size=14)
    for etiqueta, valor in (
        ("Empresa", orden.empresa),
        ("Proveedor", orden.proveedor),
        ("Sucursal de destino", orden.sucursal),
        ("Fecha", orden.fecha.strftime("%d-%m-%Y")),
        ("Estado", orden.estado),
    ):
        hoja.append([etiqueta, valor])
    hoja.append([])
    hoja.append(["Código", "Descripción", "Cantidad", "Costo unitario (CLP sin IVA)", "Total línea (CLP sin IVA)"])
    for celda in hoja[hoja.max_row]:
        celda.font = negrita
    for linea in orden.lineas:
        hoja.append(
            [
                linea.codigo,
                linea.descripcion,
                float(linea.cantidad),
                float(linea.costo_unitario_clp),
                float(linea.monto_linea_clp),
            ]
        )
    hoja.append(["", "", "", "Total sin IVA", float(orden.total_clp)])
    for celda in hoja[hoja.max_row]:
        celda.font = negrita
    # Los textos van como texto: un código o una descripción que parece fórmula no se vuelve fórmula (inyección en Excel). La
    # regla es la común de `seguridad_celdas`; en Excel basta marcar la celda como texto, así que el valor no cambia.
    for fila in hoja.iter_rows():
        for celda in fila:
            if isinstance(celda.value, str) and parece_formula(celda.value):
                celda.data_type = "s"
    for columna, ancho in (("A", 20), ("B", 42), ("C", 12), ("D", 26), ("E", 26)):
        hoja.column_dimensions[columna].width = ancho
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _escapar(texto: str) -> bytes:
    crudo = texto.encode("cp1252", "replace")
    return crudo.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _texto(x: int, y: int, texto: str, *, fuente: str = "F1", tamano: int = 9, derecha: bool = False) -> bytes:
    """Un texto en (x, y). Con `derecha`, `x` es el borde derecho, estimando 0,5 em por carácter."""
    if derecha:
        x -= int(len(texto) * tamano * 0.5)
    return b"BT /" + fuente.encode() + b" %d Tf %d %d Td (" % (tamano, x, y) + _escapar(texto) + b") Tj ET\n"


def _pagina(orden: OrdenDocumento, lineas: tuple[LineaDocumento, ...], numero: int, total_paginas: int, final: bool) -> bytes:
    y = _ALTO_PAGINA - _MARGEN
    partes = [_texto(_MARGEN, y, f"Orden de compra N° {orden.numero}", fuente="F2", tamano=14)]
    for dato in (
        f"Empresa: {orden.empresa}",
        f"Proveedor: {orden.proveedor}",
        f"Sucursal de destino: {orden.sucursal}",
        f"Fecha: {orden.fecha.strftime('%d-%m-%Y')}    Estado: {orden.estado}    Página {numero} de {total_paginas}",
    ):
        y -= 15
        partes.append(_texto(_MARGEN, y, dato))
    y -= 25
    partes.append(_texto(_MARGEN, y, "Código", fuente="F2"))
    partes.append(_texto(135, y, "Descripción", fuente="F2"))
    partes.append(_texto(410, y, "Cantidad", fuente="F2", derecha=True))
    partes.append(_texto(480, y, "Costo", fuente="F2", derecha=True))
    partes.append(_texto(545, y, "Total", fuente="F2", derecha=True))
    for linea in lineas:
        y -= 15
        partes.append(_texto(_MARGEN, y, linea.codigo[:16]))
        partes.append(_texto(135, y, linea.descripcion[:48]))
        partes.append(_texto(410, y, cantidad(linea.cantidad), derecha=True))
        partes.append(_texto(480, y, clp(linea.costo_unitario_clp), derecha=True))
        partes.append(_texto(545, y, clp(linea.monto_linea_clp), derecha=True))
    if final:
        y -= 25
        partes.append(_texto(545, y, f"Total sin IVA: {clp(orden.total_clp)}", fuente="F2", tamano=11, derecha=True))
    return b"".join(partes)


def orden_a_pdf(orden: OrdenDocumento) -> bytes:
    """Un PDF 1.4 con Helvetica y codificación WinAnsi, de `LINEAS_POR_PAGINA` líneas por página."""
    tramos = [orden.lineas[i : i + LINEAS_POR_PAGINA] for i in range(0, len(orden.lineas), LINEAS_POR_PAGINA)] or [()]
    return pdf_de_paginas(
        [_pagina(orden, tramo, indice + 1, len(tramos), indice == len(tramos) - 1) for indice, tramo in enumerate(tramos)]
    )


def pdf_de_paginas(flujos: list[bytes]) -> bytes:
    """Un PDF 1.4 A4 con una página por flujo de contenido, con Helvetica (F1) y Helvetica-Bold (F2) en WinAnsi."""
    objetos: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        4: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    }
    hijos = []
    for indice, flujo in enumerate(flujos):
        pagina, contenido = 5 + indice * 2, 6 + indice * 2
        objetos[pagina] = (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            b"/Contents %d 0 R >>" % contenido
        )
        objetos[contenido] = b"<< /Length %d >>\nstream\n" % len(flujo) + flujo + b"endstream"
        hijos.append(b"%d 0 R" % pagina)
    objetos[2] = b"<< /Type /Pages /Kids [" + b" ".join(hijos) + b"] /Count %d >>" % len(hijos)

    salida = bytearray(b"%PDF-1.4\n")
    posiciones = {}
    for numero in sorted(objetos):
        posiciones[numero] = len(salida)
        salida += b"%d 0 obj\n" % numero + objetos[numero] + b"\nendobj\n"
    inicio = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for numero in sorted(objetos):
        salida += b"%010d 00000 n \n" % posiciones[numero]
    salida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objetos) + 1, inicio)
    return bytes(salida)


@dataclass(frozen=True)
class LineaTraslado:
    codigo: str
    descripcion: str
    unidad: str
    cantidad: Decimal


@dataclass(frozen=True)
class TrasladoDocumento:
    empresa: str
    numero: int
    origen: str
    destino: str
    estado: str
    fecha_envio: date | None
    lineas: tuple[LineaTraslado, ...]


def _pagina_traslado(
    traslado: TrasladoDocumento, lineas: tuple[LineaTraslado, ...], numero: int, total_paginas: int, final: bool
) -> bytes:
    y = _ALTO_PAGINA - _MARGEN
    partes = [_texto(_MARGEN, y, f"Traslado interno N° {traslado.numero}", fuente="F2", tamano=14)]
    if traslado.estado in ("aprobado", "en_preparacion"):
        y -= 18
        partes.append(_texto(_MARGEN, y, "APROBADO · para preparar el despacho", fuente="F2", tamano=11))
    envio = traslado.fecha_envio.strftime("%d-%m-%Y") if traslado.fecha_envio else "por despachar"
    for dato in (
        f"Empresa: {traslado.empresa}",
        f"Desde: {traslado.origen}",
        f"Hacia: {traslado.destino}",
        f"Fecha de envío: {envio}    Página {numero} de {total_paginas}",
    ):
        y -= 15
        partes.append(_texto(_MARGEN, y, dato))
    y -= 25
    partes.append(_texto(_MARGEN, y, "Código", fuente="F2"))
    partes.append(_texto(135, y, "Descripción", fuente="F2"))
    partes.append(_texto(370, y, "Unidad", fuente="F2"))
    partes.append(_texto(470, y, "Cantidad", fuente="F2", derecha=True))
    partes.append(_texto(490, y, "Recibido", fuente="F2"))
    for linea in lineas:
        y -= 15
        partes.append(_texto(_MARGEN, y, linea.codigo[:16]))
        partes.append(_texto(135, y, linea.descripcion[:42]))
        partes.append(_texto(370, y, linea.unidad[:14]))
        partes.append(_texto(470, y, cantidad(linea.cantidad), derecha=True))
        partes.append(_texto(490, y, "________"))
    if final:
        y -= 45
        partes.append(_texto(_MARGEN, y, "Entregado por: ______________________"))
        partes.append(_texto(320, y, "Recibido por: ______________________"))
        partes.append(_texto(_MARGEN, _MARGEN, "Documento interno de Abasto. No es un documento tributario.", tamano=8))
    return b"".join(partes)


def traslado_a_pdf(traslado: TrasladoDocumento) -> bytes:
    """El documento de traslado de 04 RF-TRA-007.CA3, para preparar el despacho y firmar la entrega."""
    lineas = traslado.lineas
    tramos = [lineas[i : i + LINEAS_POR_PAGINA] for i in range(0, len(lineas), LINEAS_POR_PAGINA)] or [()]
    return pdf_de_paginas(
        [
            _pagina_traslado(traslado, tramo, indice + 1, len(tramos), indice == len(tramos) - 1)
            for indice, tramo in enumerate(tramos)
        ]
    )
