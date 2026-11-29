import { GloboAbastin } from "../../../componentes/abastin/GloboAbastin";
import { type RubroEjemplo, TarjetaEjemplo } from "../../../componentes/alta/TarjetaEjemplo";

/** Los rubros que tienen ejemplo propio. Distribuidora y Otro ven el de ferretería, como hace la tarjeta con un rubro que no conoce. */
const EJEMPLOS: RubroEjemplo[] = ["ferreteria", "repuestos"];

/**
 * El panel del alta de la empresa: Abastín saluda por el nombre y muestra cómo compraría una empresa del rubro que se elige al
 * lado. Las dos tarjetas van dibujadas y la hoja de estilos deja a la vista la del rubro marcado: cambia sin JavaScript y, al
 * cambiar, la tarjeta vuelve a armar el pedido. En celular el panel queda compacto (solo Abastín) y la tarjeta no se ve.
 */
export function PanelNegocio({ nombre }: { nombre: string }) {
  return (
    <div className="panel-negocio">
      <GloboAbastin titulo={nombre ? `Hola, ${nombre}.` : "Hola."}>
        Soy Abastín, tu comprador digital. Cuéntame de tu negocio y te muestro cómo compraría una empresa como la tuya.
      </GloboAbastin>
      <div className="panel-negocio__ejemplos marco-alta__extra">
        {EJEMPLOS.map((rubro) => (
          <div key={rubro} className="panel-negocio__ejemplo" data-rubro={rubro}>
            <TarjetaEjemplo rubro={rubro} />
          </div>
        ))}
      </div>
    </div>
  );
}
