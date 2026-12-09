import { createPortal } from 'react-dom'
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { CircleCheck, CircleX, LoaderCircle, X } from 'lucide-react'

export const claseInput =
  'w-full rounded-md border border-slate-800 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-600 focus:outline-none disabled:opacity-60'
export const claseEtiquetaCampo = 'mb-1 block text-xs font-medium text-slate-400'

const VARIANTES = {
  primario: 'bg-cyan-600 text-white hover:bg-cyan-500',
  secundario: 'border border-slate-800 bg-slate-900 text-slate-200 hover:border-slate-700 hover:bg-slate-800',
  peligro: 'border border-rose-500/30 bg-rose-500/10 text-rose-300 hover:bg-rose-500/20',
  fantasma: 'text-slate-400 hover:bg-slate-800 hover:text-slate-100',
}

export function Boton({ variante = 'primario', className = '', cargando, children, ...props }) {
  return (
    <button
      type="button"
      className={`inline-flex items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTES[variante]} ${className}`}
      disabled={cargando || props.disabled}
      {...props}
    >
      {cargando && <LoaderCircle className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  )
}

const ESTATUS = {
  ABIERTO: 'bg-emerald-500/10 text-emerald-400',
  'EN INVESTIGACION': 'bg-sky-500/10 text-sky-400',
  'EN PAUSA': 'bg-amber-500/10 text-amber-400',
  CERRADO: 'bg-slate-700/40 text-slate-300',
}
const PRIORIDAD = {
  BAJA: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
  MEDIA: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
  ALTA: 'bg-orange-500/10 text-orange-400 border-orange-500/30',
  CRITICA: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
}
const COLOR_ETIQUETA = {
  cyan: 'bg-cyan-500/10 text-cyan-300 border-cyan-500/30',
  emerald: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
  amber: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
  rose: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
  violet: 'bg-violet-500/10 text-violet-300 border-violet-500/30',
  sky: 'bg-sky-500/10 text-sky-300 border-sky-500/30',
  slate: 'bg-slate-700/40 text-slate-300 border-slate-600/40',
}
export const COLORES_ETIQUETA = Object.keys(COLOR_ETIQUETA)

export function BadgeEstatus({ estatus }) {
  return (
    <span className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ${ESTATUS[estatus] ?? ESTATUS.CERRADO}`}>
      {estatus === 'EN INVESTIGACION' ? 'En investigación' : estatus.charAt(0) + estatus.slice(1).toLowerCase()}
    </span>
  )
}

export function BadgePrioridad({ prioridad }) {
  const texto = prioridad === 'CRITICA' ? 'Crítica' : prioridad.charAt(0) + prioridad.slice(1).toLowerCase()
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${PRIORIDAD[prioridad]}`}>
      {texto}
    </span>
  )
}

export function ChipEtiqueta({ etiqueta, onQuitar }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-xs ${COLOR_ETIQUETA[etiqueta.color] ?? COLOR_ETIQUETA.cyan}`}>
      #{etiqueta.nombre}
      {onQuitar && (
        <button type="button" onClick={onQuitar} className="opacity-70 hover:opacity-100" aria-label={`Quitar etiqueta ${etiqueta.nombre}`}>
          <X className="h-3 w-3" />
        </button>
      )}
    </span>
  )
}

export function Cargando({ texto = 'Cargando…' }) {
  return (
    <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-400">
      <LoaderCircle className="h-4 w-4 animate-spin" /> {texto}
    </div>
  )
}

export function Vacio({ icono: Icono, titulo, children }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-6 py-14 text-center">
      {Icono && <Icono className="h-8 w-8 text-slate-600" />}
      <p className="text-sm font-medium text-slate-300">{titulo}</p>
      {children && <p className="max-w-sm text-sm text-slate-500">{children}</p>}
    </div>
  )
}

export function Modal({ titulo, subtitulo, onCerrar, children, ancho = 'max-w-2xl' }) {
  useEffect(() => {
    const alPresionar = (e) => e.key === 'Escape' && onCerrar()
    window.addEventListener('keydown', alPresionar)
    return () => window.removeEventListener('keydown', alPresionar)
  }, [onCerrar])
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-slate-950/80 p-4 backdrop-blur-sm sm:p-8" role="dialog" aria-modal="true">
      <div className={`w-full ${ancho} rounded-lg border border-slate-800 bg-slate-900 shadow-2xl`}>
        <div className="flex items-start justify-between gap-4 border-b border-slate-800 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-100">{titulo}</h2>
            {subtitulo && <p className="mt-0.5 text-sm text-slate-400">{subtitulo}</p>}
          </div>
          <button type="button" onClick={onCerrar} className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100" aria-label="Cerrar">
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="px-5 py-4">{children}</div>
      </div>
    </div>,
    document.body
  )
}

export function MensajeError({ children }) {
  if (!children) return null
  return (
    <div className="flex items-start gap-2 rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
      <CircleX className="mt-0.5 h-4 w-4 shrink-0" /> <span>{children}</span>
    </div>
  )
}

// Avisos breves (toasts)
const ContextoAvisos = createContext(() => {})
export const useAviso = () => useContext(ContextoAvisos)

export function ProveedorAvisos({ children }) {
  const [avisos, setAvisos] = useState([])
  const avisar = useCallback((texto, tipo = 'exito') => {
    const id = Math.random()
    setAvisos((lista) => [...lista, { id, texto, tipo }])
    setTimeout(() => setAvisos((lista) => lista.filter((a) => a.id !== id)), 4000)
  }, [])
  return (
    <ContextoAvisos.Provider value={avisar}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex flex-col gap-2" aria-live="polite">
        {avisos.map((a) => (
          <div
            key={a.id}
            className={`flex items-center gap-2 rounded-lg border px-4 py-3 text-sm shadow-lg ${
              a.tipo === 'error'
                ? 'border-rose-500/30 bg-slate-900 text-rose-300'
                : 'border-emerald-500/30 bg-slate-900 text-emerald-300'
            }`}
          >
            {a.tipo === 'error' ? <CircleX className="h-4 w-4" /> : <CircleCheck className="h-4 w-4" />}
            {a.texto}
          </div>
        ))}
      </div>
    </ContextoAvisos.Provider>
  )
}
