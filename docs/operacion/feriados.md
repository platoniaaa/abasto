# Fuente de los feriados de Chile

Datos de `apps/api/migraciones/datos/20261101_referencia/feriados_cl.csv` (07 RF-BD-029.CA1; 02 RF-DAT-021.CA3). Rango: 2024-01-01 a 2027-12-31.

**Decisión del controlador (01-11-2026).** La fuente oficial es la legislación de feriados de la Biblioteca del Congreso Nacional de Chile (bcn.cl, leychile.cl). Cada fecha se contrastó con un segundo sitio público. Los archivos se leyeron como páginas y el CSV se escribió a mano: no se descargó ningún archivo.

## Normas leídas en bcn.cl

- Ley 2977 (feriados base): https://www.bcn.cl/leychile/navegar?idNorma=23639
- Ley 19668 (San Pedro y San Pablo y Encuentro de Dos Mundos pasan al lunes): https://www.bcn.cl/leychile/navegar?idNorma=160270
- Ley 20215, art. 35 ter (17 o 20 de septiembre según el día de la semana de Fiestas Patrias): https://www.bcn.cl/leychile/navegar?idLey=20215
- Ley 20299 (31 de octubre, Iglesias Evangélicas y Protestantes): https://www.bcn.cl/leychile/navegar?idLey=20299
- Ley 20983 (17 de septiembre y 2 de enero en casos que indica): https://www.bcn.cl/leychile/navegar?idNorma=1098384
- Ley 21357 (solsticio de invierno, Día Nacional de los Pueblos Indígenas): https://www.bcn.cl/leychile/navegar?idNorma=1161743
- Ley 20663 (7 de junio en la Región de Arica y Parinacota): https://www.bcn.cl/leychile/navegar?i=1050508
- Listado temático de feriados: https://www.bcn.cl/leychile/Consulta/listado_n_sel?agr=2&sub=1151
- Irrenunciables (1 de enero, 1 de mayo, 18 y 19 de septiembre, 25 de diciembre): https://www.bcn.cl/api-leyfacil/servicio/ObtenerGuiaPublicadaHTML?uri=trabajar-en-festividades

## Sitios usados para contrastar

- https://feriados.co/chile/2024, /2025, /2026 y /2027
- https://www.calendariochile.com/feriados (2026)
- https://www.pauta.cl/dato-en-pauta/2026/08/17/cuales-son-los-feriados-que-quedan-en-2026-conoce-el-calendario-y-los-festivos-de-2027.html (2026 restante y 2027, con 17 de septiembre de 2027)

## Lo que no está confirmado

- **2027 no está promulgado.** Las fechas de 2027 salen de aplicar la ley vigente: Semana Santa (domingo de Pascua 28-03), traslados al lunes de la Ley 19668, 31 de octubre sin traslado (domingo), 17 de septiembre por la Ley 20983 (18 y 19 caen sábado y domingo) y el solsticio. Si el Gobierno o el Congreso cambian algo, se corrige con una revisión nueva de datos.
- **Solsticio.** La Ley 21357 fija el feriado el día del solsticio de invierno, sin la fecha. Se usaron 2024-06-20, 2025-06-20, 2026-06-21 y 2027-06-21, según la hora del solsticio y lo publicado por Pauta para 2027. feriados.co y calendariochile.com traen 2026-06-20 y feriados.co trae 2027-06-20: es la única diferencia de fechas con los sitios, y hay que resolverla cuando el Ministerio del Interior publique el decreto.
- **Chillán y Chillán Viejo, 20 de agosto (región de Ñuble).** Solo lo confirman los sitios de contraste; no se encontró su norma en bcn.cl durante esta lectura.
- **17 de septiembre de 2027.** feriados.co no lo lista; la Ley 20983 y Pauta sí.
