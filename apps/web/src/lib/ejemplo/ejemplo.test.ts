import { describe, expect, test } from "vitest";

import { diaDeLaSemana, hoyEnSantiago, restarMeses, sumarDias } from "./fechas";
import { generarEjemplo, PRODUCTOS_CON_SOBRESTOCK, PRODUCTOS_EN_CERO, PRODUCTOS_POR_QUEBRARSE } from "./generar";
import {
  codigoDeProducto,
  codigoDeProveedor,
  esCodigoDeEjemplo,
  nombreDeArchivo,
  PLANILLAS_DE_EJEMPLO,
  PREFIJO_EJEMPLO,
  rubroDeCodigo,
  rubroParaEjemplo,
  RUBROS_DE_EJEMPLO,
} from "./marca";
import { planillasDeEjemplo } from "./planillas";

const HOY = "2026-11-29";

/** Lee un CSV separado por punto y coma, con comillas dobles como las escribe Excel. */
function leerCsv(texto: string): string[][] {
  const filas: string[][] = [];
  let fila: string[] = [];
  let celda = "";
  let entreComillas = false;
  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (entreComillas) {
      if (c === '"' && texto[i + 1] === '"') {
        celda += '"';
        i++;
      } else if (c === '"') entreComillas = false;
      else celda += c;
    } else if (c === '"') entreComillas = true;
    else if (c === ";") {
      fila.push(celda);
      celda = "";
    } else if (c === "\n") {
      fila.push(celda);
      filas.push(fila);
      fila = [];
      celda = "";
    } else celda += c;
  }
  return filas;
}

const aIso = (planilla: string) => planilla.split("-").reverse().join("-");

/** Los meses completos entre dos fechas, como los cuenta la API al revisar una carga de ventas (`meses_entre`). */
function mesesEntre(desde: string, hasta: string): number {
  const fin = sumarDias(hasta, 1);
  const meses = (Number(fin.slice(0, 4)) - Number(desde.slice(0, 4))) * 12 + Number(fin.slice(5, 7)) - Number(desde.slice(5, 7));
  return Math.max(0, meses - (Number(fin.slice(8)) < Number(desde.slice(8)) ? 1 : 0));
}

describe.each(RUBROS_DE_EJEMPLO)("las planillas del ejemplo de %s", (rubro) => {
  const planillas = planillasDeEjemplo(rubro, HOY);
  const [proveedores, productos, ventas, stock] = planillas.map((p) => leerCsv(p.contenido));

  test("son cuatro, en el orden en que se cargan y con la marca en el nombre del archivo", () => {
    expect(planillas.map((p) => p.planilla)).toEqual(["proveedores", "productos", "ventas", "stock"]);
    expect(planillas.map((p) => p.nombre)).toEqual(PLANILLAS_DE_EJEMPLO.map((t) => `ejemplo-abasto-${rubro}-${t}.csv`));
  });

  test("traen los encabezados de las plantillas de Abasto: la carga las reconoce sin que nadie elija columnas", () => {
    expect(proveedores[0]).toEqual(["Código proveedor", "Nombre", "Plazo (días)", "Monto mínimo de pedido", "Días de pedido", "Costo de pedir", "Forma de envío"]);
    expect(productos[0]).toEqual(["Código producto", "Descripción", "Costo unitario", "Unidad", "Proveedor", "Múltiplo", "Crítico"]);
    expect(ventas[0]).toEqual(["Código producto", "Fecha", "Cantidad"]);
    expect(stock[0]).toEqual(["Código producto", "Stock", "Fecha"]);
    // Ninguna planilla lleva correos, teléfonos ni contactos: el ejemplo no inventa datos de personas.
    expect([proveedores[0], productos[0]].flat().join(" ")).not.toMatch(/correo|tel[eé]fono|whatsapp|contacto/i);
    expect(planillas.map((p) => p.contenido).join("\n")).not.toContain("@");
  });

  test("cada fila trae todas sus celdas y los números van sin puntos de miles", () => {
    for (const [planilla, filas] of [proveedores, productos, ventas, stock].entries()) {
      for (const fila of filas) expect(fila.length, `${planillas[planilla].nombre}: ${fila.join(";")}`).toBe(filas[0].length);
      expect(planillas[planilla].filas).toBe(filas.length - 1);
    }
    for (const fila of productos.slice(1)) expect(fila[2]).toMatch(/^\d+$/);
    for (const fila of ventas.slice(1)) expect(fila[2]).toMatch(/^[1-9]\d*$/);
    for (const fila of stock.slice(1)) expect(fila[1]).toMatch(/^\d+$/);
    for (const fila of proveedores.slice(1)) expect(Number(fila[2])).toBeGreaterThan(0);
  });

  test("tiene el tamaño pedido: 7 proveedores, 120 productos y unas pocas miles de ventas en archivos chicos", () => {
    expect(proveedores).toHaveLength(1 + 7);
    expect(productos).toHaveLength(1 + 120);
    expect(stock).toHaveLength(1 + 120);
    expect(ventas.length).toBeGreaterThan(3000);
    expect(ventas.length).toBeLessThan(9000);
    // Cada archivo cabe en una sola parte (1 MB) y no pasa a segundo plano en la API (2 MB).
    for (const p of planillas) expect(new TextEncoder().encode(p.contenido).length).toBeLessThan(1_000_000);
  });

  test("todos los códigos llevan la marca del ejemplo, no se repiten y calzan entre planillas", () => {
    const codigosProveedor = proveedores.slice(1).map((f) => f[0]);
    const codigosProducto = productos.slice(1).map((f) => f[0]);
    for (const codigo of [...codigosProveedor, ...codigosProducto]) {
      expect(codigo.startsWith(PREFIJO_EJEMPLO)).toBe(true);
      expect(rubroDeCodigo(codigo)).toBe(rubro);
    }
    expect(new Set(codigosProveedor).size).toBe(7);
    expect(new Set(codigosProducto).size).toBe(120);
    // La API propone fusionar códigos que solo difieren en mayúsculas, guiones o ceros a la izquierda: aquí no hay.
    const clave = (c: string) => c.toLowerCase().replace(/[^a-z0-9]/g, "").replace(/^0+/, "");
    expect(new Set(codigosProducto.map(clave)).size).toBe(120);
    for (const fila of productos.slice(1)) expect(codigosProveedor).toContain(fila[4]);
    const conocidos = new Set(codigosProducto);
    for (const fila of [...ventas.slice(1), ...stock.slice(1)]) expect(conocidos.has(fila[0])).toBe(true);
    expect(new Set(stock.slice(1).map((f) => f[0])).size).toBe(120);
    // Todo producto tiene ventas: ninguno queda como recién agregado.
    expect(new Set(ventas.slice(1).map((f) => f[0])).size).toBe(120);
  });

  test("las ventas van desde el día 1 de hace 6 meses hasta ayer y el stock es de hoy", () => {
    const fechas = ventas.slice(1).map((f) => f[1]);
    for (const f of fechas) expect(f).toMatch(/^\d{2}-\d{2}-\d{4}$/);
    const iso = fechas.map(aIso).sort();
    expect(iso[0] >= "2026-05-01" && iso[0] <= "2026-05-04").toBe(true); // el 1 de mayo es feriado irrenunciable y el 3, domingo
    expect(iso.at(-1)).toBe("2026-11-28");
    expect(iso.every((f) => f < HOY)).toBe(true);
    expect(mesesEntre("2026-05-01", "2026-11-28")).toBe(6);
    for (const fila of stock.slice(1)) expect(fila[2]).toBe("29-11-2026");
  });

  test("no hay ventas los domingos ni los feriados en que el comercio cierra", () => {
    const iso = ventas.slice(1).map((f) => aIso(f[1]));
    expect(iso.some((f) => diaDeLaSemana(f) === 0)).toBe(false);
    expect(iso.some((f) => ["09-18", "09-19"].includes(f.slice(5)))).toBe(false);
    expect(iso.some((f) => diaDeLaSemana(f) === 6)).toBe(true);
  });

  test("es repetible: el mismo rubro y el mismo día dan exactamente los mismos archivos", () => {
    expect(planillasDeEjemplo(rubro, HOY)).toEqual(planillas);
  });

  test("lo ya vendido no cambia al día siguiente: solo se agrega un día", () => {
    const manana = leerCsv(planillasDeEjemplo(rubro, sumarDias(HOY, 1))[2].contenido);
    const hasta = (filas: string[][], tope: string) => filas.slice(1).filter((f) => aIso(f[1]) <= tope);
    expect(hasta(manana, "2026-11-28")).toEqual(ventas.slice(1));
    expect(manana.length).toBeGreaterThanOrEqual(ventas.length);
  });
});

describe.each(RUBROS_DE_EJEMPLO)("el stock del ejemplo de %s", (rubro) => {
  const ejemplo = generarEjemplo(rubro, HOY);
  const situacion = (s: string) => ejemplo.stock.filter((x) => x.situacion === s);

  test("tiene vida: unos pocos productos en cero o por quebrarse y otros con sobrestock", () => {
    expect(situacion("en_cero")).toHaveLength(PRODUCTOS_EN_CERO);
    expect(situacion("por_quebrarse")).toHaveLength(PRODUCTOS_POR_QUEBRARSE - PRODUCTOS_EN_CERO);
    expect(situacion("sobrestock")).toHaveLength(PRODUCTOS_CON_SOBRESTOCK);
    expect(situacion("normal")).toHaveLength(120 - PRODUCTOS_POR_QUEBRARSE - PRODUCTOS_CON_SOBRESTOCK);
    for (const s of situacion("en_cero")) expect(s.stock).toBe(0);
  });

  test("lo que está por quebrarse tiene algo, pero menos de lo que se vende mientras llega un pedido", () => {
    const plazoHabil = (dias: number) => {
      let habiles = 0;
      for (let i = 1; i <= dias; i++) if ([1, 2, 3, 4, 5].includes(diaDeLaSemana(sumarDias(HOY, i)))) habiles++;
      return Math.max(1, habiles);
    };
    for (const s of [...situacion("por_quebrarse"), ...situacion("en_cero")]) {
      const producto = ejemplo.productos.find((p) => p.codigo === s.codigo);
      if (!producto) throw new Error(s.codigo);
      expect(s.ventaPorDiaHabil).toBeGreaterThan(0);
      expect(s.stock, s.codigo).toBeLessThan(s.ventaPorDiaHabil * plazoHabil(producto.plazoDias));
    }
    for (const s of situacion("por_quebrarse")) expect(s.stock).toBeGreaterThanOrEqual(1);
  });

  test("lo que tiene sobrestock guarda varias veces lo que tiene un producto normal que vende parecido", () => {
    for (const s of situacion("sobrestock")) {
      const producto = ejemplo.productos.find((p) => p.codigo === s.codigo);
      if (!producto) throw new Error(s.codigo);
      // Más de dos meses de venta (42 días hábiles) o, en lo que casi no rota, al menos 6 unidades de más.
      expect(s.stock, s.codigo).toBeGreaterThanOrEqual(Math.min(Math.ceil(s.ventaPorDiaHabil * 42), 7));
    }
  });
});

test("la venta sigue las estaciones de Chile: en noviembre se vende más riego que en junio, y menos estufas", () => {
  const ejemplo = generarEjemplo("ferreteria", HOY);
  const unidades = (temporada: string, mes: string) => {
    const codigos = new Set(ejemplo.productos.filter((p) => p.temporada === temporada).map((p) => p.codigo));
    return ejemplo.ventas.filter((v) => codigos.has(v.codigo) && v.fecha.slice(5, 7) === mes).reduce((suma, v) => suma + v.cantidad, 0);
  };
  expect(unidades("verano", "11")).toBeGreaterThan(unidades("verano", "06") * 1.5);
  expect(unidades("invierno", "06")).toBeGreaterThan(unidades("invierno", "11") * 1.5);
  const planas = unidades("plana", "06") / unidades("plana", "10");
  expect(planas).toBeGreaterThan(0.8);
  expect(planas).toBeLessThan(1.25);
});

test("el inicio de las ventas siempre es un día 1 y la API cuenta al menos 6 meses, también a fin de mes y en año bisiesto", () => {
  for (const [hoy, desde] of [
    ["2026-11-01", "2026-05-01"],
    ["2026-08-31", "2026-02-01"],
    ["2027-03-01", "2026-09-01"],
    ["2028-02-29", "2027-08-01"],
    ["2027-01-15", "2026-07-01"],
  ]) {
    const ejemplo = generarEjemplo("repuestos", hoy);
    expect(ejemplo.ventasDesde).toBe(desde);
    expect(ejemplo.ventasHasta).toBe(sumarDias(hoy, -1));
    expect(mesesEntre(ejemplo.ventasDesde, ejemplo.ventasHasta)).toBeGreaterThanOrEqual(6);
    expect(ejemplo.ventas.every((v) => v.fecha >= desde && v.fecha < hoy)).toBe(true);
  }
  expect(() => generarEjemplo("ferreteria", "29-11-2026")).toThrow(/aaaa-mm-dd/);
});

describe("la marca del ejemplo", () => {
  test("los códigos empiezan con EJEMPLO- y dicen de qué rubro son", () => {
    expect(codigoDeProducto("ferreteria", 1)).toBe("EJEMPLO-F001");
    expect(codigoDeProducto("repuestos", 120)).toBe("EJEMPLO-R120");
    expect(codigoDeProveedor("ferreteria", 7)).toBe("EJEMPLO-FP7");
    expect(rubroDeCodigo("EJEMPLO-R014")).toBe("repuestos");
    expect(rubroDeCodigo("ejemplo-fp2")).toBe("ferreteria");
    expect(rubroDeCodigo("EJEMPLO-X001")).toBeNull();
    expect(rubroDeCodigo("EJ-205")).toBeNull();
    expect(esCodigoDeEjemplo("AB-EJEMPLO-1")).toBe(false);
  });

  test("el archivo de cada carga también lleva la marca", () => {
    expect(nombreDeArchivo("repuestos", "ventas")).toBe("ejemplo-abasto-repuestos-ventas.csv");
  });

  test("el rubro sale de la configuración inicial solo si es ferretería o repuestos", () => {
    expect(rubroParaEjemplo("ferreteria")).toBe("ferreteria");
    expect(rubroParaEjemplo("repuestos")).toBe("repuestos");
    expect(rubroParaEjemplo("distribuidora")).toBeNull();
    expect(rubroParaEjemplo(undefined)).toBeNull();
  });
});

describe("las fechas del ejemplo", () => {
  test("restar meses respeta el fin de mes", () => {
    expect(restarMeses("2026-08-31", 6)).toBe("2026-02-28");
    expect(restarMeses("2026-11-29", 6)).toBe("2026-05-29");
    expect(restarMeses("2026-03-15", 6)).toBe("2025-09-15");
    expect(restarMeses("2026-12-01", -1)).toBe("2027-01-01");
  });

  test("hoy es el día de Chile, no el del servidor", () => {
    expect(hoyEnSantiago(new Date("2026-11-29T02:30:00Z"))).toBe("2026-11-28");
    expect(hoyEnSantiago(new Date("2026-11-29T12:00:00Z"))).toBe("2026-11-29");
  });
});
