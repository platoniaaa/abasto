import {
  ArrowLeftRight,
  Bell,
  Boxes,
  Building2,
  CalendarDays,
  ChartColumn,
  ClipboardList,
  HandPlatter,
  History,
  House,
  Inbox,
  LifeBuoy,
  ListChecks,
  LogOut,
  type LucideIcon,
  Menu,
  MessageCircle,
  Package,
  ReceiptText,
  Settings,
  ShoppingCart,
  Smartphone,
  Tags,
  Timer,
  TrendingUp,
  Truck,
  Upload,
  UserRound,
} from "lucide-react";

// Un ícono por entrada del armazón (menú, cabecera y panel del fundador). Se piden por nombre y no por componente porque
// el diseño de servidor arma parte del menú (Traslados, Plan y soporte) y a un componente de cliente solo le llegan textos.
const ICONOS = {
  inicio: House,
  bandeja: Inbox,
  sugerencias: ListChecks,
  pasado: History,
  cargas: Upload,
  stock: Boxes,
  ventas: TrendingUp,
  compras: ShoppingCart,
  ordenes: ClipboardList,
  pedidos: HandPlatter,
  productos: Package,
  proveedores: Truck,
  traslados: ArrowLeftRight,
  indicadores: ChartColumn,
  plan: LifeBuoy,
  configuracion: Settings,
  avisos: Bell,
  perfil: UserRound,
  abastin: MessageCircle,
  menu: Menu,
  salir: LogOut,
  empresas: Building2,
  precios: Tags,
  cobros: ReceiptText,
  agenda: CalendarDays,
  whatsapp: Smartphone,
  tareas: Timer,
} as const satisfies Record<string, LucideIcon>;

export type NombreIcono = keyof typeof ICONOS;

/** Ícono del armazón: siempre de lucide, 20 px y trazo 1,75. Es decorativo: el texto de al lado nombra la entrada. */
export function IconoArmazon({ nombre }: { nombre: NombreIcono }) {
  const Icono = ICONOS[nombre];
  return <Icono size={20} strokeWidth={1.75} aria-hidden="true" focusable="false" />;
}
