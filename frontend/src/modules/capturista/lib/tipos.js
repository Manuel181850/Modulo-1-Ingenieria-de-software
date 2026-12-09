import {
  AtSign,
  Building,
  Car,
  FileText,
  Globe,
  Image,
  Mail,
  MapPin,
  Network,
  Phone,
  Share2,
  User,
} from 'lucide-react'

// Ícono y color por tipo de entidad
export const ESTILO_TIPO = {
  PERSONA: { icono: User, color: 'text-sky-400', fondo: '#38bdf8' },
  ALIAS: { icono: AtSign, color: 'text-violet-400', fondo: '#a78bfa' },
  CORREO: { icono: Mail, color: 'text-cyan-400', fondo: '#22d3ee' },
  TELEFONO: { icono: Phone, color: 'text-emerald-400', fondo: '#34d399' },
  DOMINIO: { icono: Globe, color: 'text-amber-400', fondo: '#fbbf24' },
  IP: { icono: Network, color: 'text-orange-400', fondo: '#fb923c' },
  PERFIL_RED_SOCIAL: { icono: Share2, color: 'text-pink-400', fondo: '#f472b6' },
  UBICACION: { icono: MapPin, color: 'text-rose-400', fondo: '#fb7185' },
  ORGANIZACION: { icono: Building, color: 'text-indigo-400', fondo: '#818cf8' },
  VEHICULO: { icono: Car, color: 'text-lime-400', fondo: '#a3e635' },
  IMAGEN: { icono: Image, color: 'text-teal-400', fondo: '#2dd4bf' },
  DOCUMENTO: { icono: FileText, color: 'text-slate-300', fondo: '#cbd5e1' },
}

export const estiloTipo = (clave) => ESTILO_TIPO[clave] ?? ESTILO_TIPO.DOCUMENTO

// Tipos cuyo valor es técnico y se muestra en fuente monoespaciada
export const TIPOS_MONO = new Set(['CORREO', 'TELEFONO', 'DOMINIO', 'IP', 'ALIAS', 'VEHICULO'])
