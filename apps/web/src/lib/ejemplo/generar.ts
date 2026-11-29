// Arma el ejemplo de un rubro para un día dado: proveedores, productos, las ventas de los últimos 6 meses (hasta ayer) y el
// stock de hoy. Es repetible: el mismo rubro y el mismo día dan siempre lo mismo, y la venta de un producto en una fecha no
// cambia aunque el ejemplo se arme otro día.
//
// Para que Inicio y Sugerencias muestren algo vivo, el stock no es parejo: unos pocos productos quedan por quebrarse (lo que
// hay no alcanza hasta que llegue un pedido), otros con sobrestock (varios meses de venta guardados) y el resto en un nivel
// normal. Lo que está en temporada tiende a faltar y lo que ya pasó de temporada tiende a sobrar.
import { azar, poisson } from "./azar";
import { catalogoDe } from "./catalogo";
import { diaDeLaSemana, esFechaIso, rango, restarMeses, sumarDias } from "./fechas";
import { codigoDeProducto, codigoDeProveedor, type RubroEjemplo } from "./marca";
import { FACTOR_POR_MES, type ProductoEjemplo, type ProveedorEjemplo, type Temporada } from "./tipos";

/** Las ventas parten el día 1 del mes de hace 6 meses: así el motor ve meses completos y no un primer mes de tres días. */
export const MESES_DE_VENTAS = 6;
/** Cuántos productos del ejemplo quedan con menos stock del que se vende mientras llega un pedido. */
export const PRODUCTOS_POR_QUEBRARSE = 13;
/** De esos, cuántos están en cero hoy. */
export const PRODUCTOS_EN_CERO = 3;
/** Cuántos quedan con varios meses de venta guardados. */
export const PRODUCTOS_CON_SOBRESTOCK = 12;

/** Feriados irrenunciables (mes-día): el comercio cierra. */
const CERRADO = new Set(["01-01", "05-01", "09-18", "09-19", "12-25"]);
/** Los días hábiles (lunes a viernes) entre un pedido y el siguiente, si el proveedor no dice otra cosa. */
const DIAS_ENTRE_PEDIDOS = 5;
/** Cuánto más que la venta esperada conviene tener, por si se vende más de lo normal. */
const HOLGURA = 1.5;
/** Un producto que casi no rota no se da por quebrado: no es lo que le duele a la tienda. */
const ROTACION_MINIMA_PARA_QUEBRAR = 14;

export type SituacionDeStock = "en_cero" | "por_quebrarse" | "normal" | "sobrestock";

export type ProveedorGenerado = { codigo: string } & Omit<ProveedorEjemplo, "productos">;
export type ProductoGenerado = { codigo: string; proveedor: string; plazoDias: number; diasPedido?: string } & ProductoEjemplo;
export type VentaGenerada = { codigo: string; fecha: string; cantidad: number };
export type StockGenerado = { codigo: string; stock: number; situacion: SituacionDeStock; ventaPorDiaHabil: number };

export type Ejemplo = {
  rubro: RubroEjemplo;
  hoy: string;
  ventasDesde: string;
  ventasHasta: string;
  proveedores: ProveedorGenerado[];
  productos: ProductoGenerado[];
  ventas: VentaGenerada[];
  stock: StockGenerado[];
};

/** Orden de los textos por sus caracteres, sin reglas de idioma: el resultado no depende de dónde corra. */
function porTexto(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function abierto(fecha: string, semana: readonly number[]): boolean {
  return semana[diaDeLaSemana(fecha)] > 0 && !CERRADO.has(fecha.slice(5));
}

function esHabil(fecha: string): boolean {
  const dia = diaDeLaSemana(fecha);
  return dia >= 1 && dia <= 5;
}

function diasHabiles(desde: string, hasta: string): number {
  return rango(desde, hasta).filter(esHabil).length;
}

/** Cuánto se vende ese día respecto de un día normal, pasando suave de un mes al siguiente (sin saltos el día 1). */
export function factorDeTemporada(temporada: Temporada, fecha: string): number {
  const factores = FACTOR_POR_MES[temporada];
  const [anio, mes, dia] = fecha.split("-").map(Number);
  const diasDelMes = new Date(Date.UTC(anio, mes, 0)).getUTCDate();
  const posicion = (dia - 0.5) / diasDelMes; // 0 al empezar el mes, 1 al terminar
  const vecino = posicion < 0.5 ? (mes + 10) % 12 : mes % 12; // el mes anterior o el siguiente (índices de 0 a 11)
  const peso = Math.abs(posicion - 0.5); // cuánto pesa el vecino: 0 a mitad de mes, 0,5 en el borde
  return factores[mes - 1] * (1 - peso) + factores[vecino] * peso;
}

function ventasDe(producto: ProductoGenerado, dias: string[], semana: readonly number[]): VentaGenerada[] {
  const ventas: VentaGenerada[] = [];
  for (const fecha of dias) {
    const temporada = factorDeTemporada(producto.temporada, fecha);
    const probabilidad = Math.min(0.97, (producto.rotacion / 100) * temporada * semana[diaDeLaSemana(fecha)]);
    if (azar(producto.codigo, fecha, "dia") >= probabilidad) continue;
    const cantidad = 1 + poisson((producto.porVenta - 1) * temporada, azar(producto.codigo, fecha, "cantidad"));
    ventas.push({ codigo: producto.codigo, fecha, cantidad });
  }
  // Todo producto del ejemplo tiene historia desde el comienzo: si no vendió nada la primera semana, se le anota una unidad
  // en uno de los primeros días (si no, parecería un producto recién agregado y su venta diaria saldría inflada).
  const primeraSemana = sumarDias(dias[0], 6);
  if (!ventas.some((v) => v.fecha <= primeraSemana)) {
    const fecha = dias[Math.floor(azar(producto.codigo, "primera") * Math.min(5, dias.length))];
    ventas.unshift({ codigo: producto.codigo, fecha, cantidad: 1 });
  }
  return ventas;
}

/** Los meses completos (`aaaa-mm`) que hay entre el inicio de las ventas y el mes en curso, sin contarlo. */
function mesesCerrados(desde: string, hoy: string): string[] {
  const meses: string[] = [];
  for (let d = `${desde.slice(0, 7)}-01`; d.slice(0, 7) < hoy.slice(0, 7); d = restarMeses(d, -1)) meses.push(d.slice(0, 7));
  return meses;
}

/**
 * Unidades por día hábil (lunes a viernes), como las cuenta el motor de Abasto: el promedio de los meses completos, y en el
 * mes de la primera venta solo desde ese día.
 */
function ventaPorDiaHabil(ventas: VentaGenerada[], meses: string[]): number {
  if (ventas.length === 0) return 0;
  const primera = ventas.reduce((min, v) => (v.fecha < min ? v.fecha : min), ventas[0].fecha);
  const porMes: number[] = [];
  for (const mes of meses) {
    if (mes < primera.slice(0, 7)) continue;
    const desde = mes === primera.slice(0, 7) ? primera : `${mes}-01`;
    const habiles = diasHabiles(desde, sumarDias(restarMeses(`${mes}-01`, -1), -1));
    if (habiles === 0) continue;
    const unidades = ventas.filter((v) => v.fecha.slice(0, 7) === mes).reduce((suma, v) => suma + v.cantidad, 0);
    porMes.push(unidades / habiles);
  }
  return porMes.length === 0 ? 0 : porMes.reduce((a, b) => a + b, 0) / porMes.length;
}

/** Cada cuántos días hábiles se le pide al proveedor: «cada 10» son 10; «lun, jue», dos veces por semana. */
function diasEntrePedidos(diasPedido: string | undefined): number {
  if (!diasPedido) return DIAS_ENTRE_PEDIDOS;
  const cada = /^cada (\d+)$/.exec(diasPedido);
  if (cada) return Number(cada[1]);
  return Math.max(1, Math.ceil(5 / diasPedido.split(",").length));
}

/** Con el puntaje más bajo primero; a igual puntaje, por código. */
function masBajos<T extends { codigo: string }>(lista: T[], puntaje: (x: T) => number, cuantos: number): T[] {
  return [...lista].sort((a, b) => puntaje(a) - puntaje(b) || porTexto(a.codigo, b.codigo)).slice(0, cuantos);
}

function repartirStock(productos: ProductoGenerado[], ventaPorDia: Map<string, number>, hoy: string): StockGenerado[] {
  const mes = Number(hoy.slice(5, 7)) - 1;
  const enTemporada = (p: ProductoGenerado) => FACTOR_POR_MES[p.temporada][mes] >= 1.25;
  const fueraDeTemporada = (p: ProductoGenerado) => FACTOR_POR_MES[p.temporada][mes] <= 0.75;
  const plazoHabil = (p: ProductoGenerado) => Math.max(1, diasHabiles(sumarDias(hoy, 1), sumarDias(hoy, p.plazoDias)));
  // Lo que se vende mientras llega un pedido hecho hoy: con menos que esto, el producto se quiebra antes.
  const esperando = (p: ProductoGenerado) => (ventaPorDia.get(p.codigo) ?? 0) * plazoHabil(p);
  // Solo se da por quebrarse lo que de verdad se mueve: que rote y que en el plazo se venda más de una unidad.
  const pueden = productos.filter((p) => p.rotacion >= ROTACION_MINIMA_PARA_QUEBRAR && !fueraDeTemporada(p) && esperando(p) >= 1.5);
  const porQuebrarse = masBajos(pueden, (p) => azar(p.codigo, "quiebre") - (enTemporada(p) ? 0.35 : 0), PRODUCTOS_POR_QUEBRARSE);
  const enCero = new Set(masBajos(porQuebrarse, (p) => azar(p.codigo, "cero"), PRODUCTOS_EN_CERO).map((p) => p.codigo));
  const quiebran = new Set(porQuebrarse.map((p) => p.codigo));
  const resto = productos.filter((p) => !quiebran.has(p.codigo));
  const sobran = new Set(
    masBajos(resto, (p) => azar(p.codigo, "sobra") - (fueraDeTemporada(p) ? 0.4 : 0) + (enTemporada(p) ? 0.3 : 0), PRODUCTOS_CON_SOBRESTOCK).map((p) => p.codigo),
  );
  return productos.map((p): StockGenerado => {
    const venta = ventaPorDia.get(p.codigo) ?? 0;
    const plazo = plazoHabil(p);
    const falta = esperando(p);
    // Lo que conviene tener: la venta del plazo más la de la espera hasta el próximo pedido, con holgura.
    const entrePedidos = diasEntrePedidos(p.diasPedido);
    const conviene = venta * (plazo + entrePedidos + (entrePedidos - 1) / 2) * HOLGURA;
    const u = azar(p.codigo, "nivel");
    if (enCero.has(p.codigo)) return { codigo: p.codigo, stock: 0, situacion: "en_cero", ventaPorDiaHabil: venta };
    if (quiebran.has(p.codigo)) {
      const stock = Math.max(1, Math.min(Math.floor(falta * (0.15 + 0.5 * u)), Math.ceil(falta) - 1));
      return { codigo: p.codigo, stock, situacion: "por_quebrarse", ventaPorDiaHabil: venta };
    }
    if (sobran.has(p.codigo)) {
      const stock = Math.max(Math.ceil(conviene) + 6, Math.ceil(conviene * (2.2 + 2.8 * u)));
      return { codigo: p.codigo, stock, situacion: "sobrestock", ventaPorDiaHabil: venta };
    }
    const stock = Math.max(Math.ceil(falta) + 1, Math.round(conviene * (0.5 + 0.65 * u)));
    return { codigo: p.codigo, stock, situacion: "normal", ventaPorDiaHabil: venta };
  });
}

/** El ejemplo de `rubro` visto el día `hoy` (`aaaa-mm-dd`, en Chile): ventas desde hace 6 meses hasta ayer y stock de hoy. */
export function generarEjemplo(rubro: RubroEjemplo, hoy: string): Ejemplo {
  if (!esFechaIso(hoy)) throw new Error(`La fecha del ejemplo debe ser aaaa-mm-dd: ${hoy}`);
  const catalogo = catalogoDe(rubro);
  const proveedores: ProveedorGenerado[] = [];
  const productos: ProductoGenerado[] = [];
  catalogo.proveedores.forEach((proveedor, i) => {
    const { productos: suyos, ...datos } = proveedor;
    const codigo = codigoDeProveedor(rubro, i + 1);
    proveedores.push({ codigo, ...datos });
    for (const producto of suyos) {
      productos.push({ codigo: codigoDeProducto(rubro, productos.length + 1), proveedor: codigo, plazoDias: proveedor.plazoDias, diasPedido: proveedor.diasPedido, ...producto });
    }
  });
  const ventasDesde = `${restarMeses(hoy, MESES_DE_VENTAS).slice(0, 7)}-01`;
  const ventasHasta = sumarDias(hoy, -1);
  const dias = rango(ventasDesde, ventasHasta).filter((d) => abierto(d, catalogo.semana));
  const meses = mesesCerrados(ventasDesde, hoy);
  const ventas: VentaGenerada[] = [];
  const ventaPorDia = new Map<string, number>();
  for (const producto of productos) {
    const suyas = ventasDe(producto, dias, catalogo.semana);
    ventas.push(...suyas);
    ventaPorDia.set(producto.codigo, ventaPorDiaHabil(suyas, meses));
  }
  ventas.sort((a, b) => porTexto(a.fecha, b.fecha) || porTexto(a.codigo, b.codigo));
  return { rubro, hoy, ventasDesde, ventasHasta, proveedores, productos, ventas, stock: repartirStock(productos, ventaPorDia, hoy) };
}
