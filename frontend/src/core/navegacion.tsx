/**
 * Las pantallas del sistema y quién ve cada una. Una sola lista para el menú
 * lateral y para el buscador (Ctrl+K): así nunca ofrecen cosas distintas.
 */
import type { ReactNode } from 'react'
import {
  HomeOutlined, CustomerServiceOutlined, ProfileOutlined, TeamOutlined, CalendarOutlined,
  MedicineBoxOutlined, InboxOutlined, ToolOutlined, ShoppingCartOutlined, WalletOutlined,
  ExperimentOutlined, PieChartOutlined, ClockCircleOutlined, HistoryOutlined,
  UserSwitchOutlined, BugOutlined, BellOutlined, DollarOutlined, BarChartOutlined,
} from '@ant-design/icons'
import { esVeterinario, esAdmin } from '../services/api'

export interface ItemMenu {
  label: string
  to: string
  icon: ReactNode
  /** solo veterinario */
  vet?: boolean
  /** solo recepcionista (administradora) */
  admin?: boolean
}

export const SECCION_CLINICA: ItemMenu[] = [
  { label: 'Inicio',       to: '/',             icon: <HomeOutlined />,            admin: true },
  { label: 'Recepción',    to: '/recepcion',    icon: <CustomerServiceOutlined />, admin: true },
  { label: 'Mi panel',     to: '/mi-panel',     icon: <ProfileOutlined />,         vet: true },
  { label: 'Clientes',     to: '/clientes',     icon: <TeamOutlined /> },
  { label: 'Turnos',       to: '/turnos',       icon: <CalendarOutlined /> },
  // La ve el doctor (qué está medicado) y también recepción (a quién llamar).
  { label: 'Tratamientos', to: '/tratamientos', icon: <MedicineBoxOutlined /> },
]

export const SECCION_ADMIN: ItemMenu[] = [
  { label: 'Inventario', to: '/inventario', icon: <InboxOutlined />,        admin: true },
  { label: 'Productos',  to: '/productos',  icon: <ToolOutlined />,         admin: true },
  { label: 'Ventas',     to: '/ventas',     icon: <ShoppingCartOutlined />, admin: true },
  { label: 'Caja',       to: '/caja',       icon: <WalletOutlined />,       admin: true },
  { label: 'Recordatorios', to: '/recordatorios', icon: <BellOutlined />,    admin: true },
  { label: 'Vacunación', to: '/vacunacion', icon: <ExperimentOutlined />,   admin: true },
  { label: 'Reportes',   to: '/reportes',   icon: <PieChartOutlined />,     admin: true },
  { label: 'Asistencia', to: '/asistencia', icon: <ClockCircleOutlined />,  admin: true },
  { label: 'Actividad',  to: '/actividad',  icon: <HistoryOutlined />,      admin: true },
  { label: 'Usuarios',   to: '/usuarios',   icon: <UserSwitchOutlined />,   admin: true },
  { label: 'Gasto de IA', to: '/gasto-ia',  icon: <DollarOutlined />,       admin: true },
  { label: 'Errores',    to: '/errores',    icon: <BugOutlined />,          admin: true },
  // Medición de la tesis: solo aparece al encender VITE_MODULOS_TESIS (y MODULOS_TESIS en el servidor)
  ...(import.meta.env.VITE_MODULOS_TESIS === 'true'
    ? [{ label: 'Mediciones', to: '/mediciones', icon: <BarChartOutlined />, admin: true } as ItemMenu]
    : []),
]

export const visibles = (items: ItemMenu[]) =>
  items.filter(i => (!i.vet || esVeterinario()) && (!i.admin || esAdmin()))
