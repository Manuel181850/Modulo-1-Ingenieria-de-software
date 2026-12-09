import { useId, useMemo } from 'react'
import { estiloTipo } from '../lib/tipos.js'

import { normalizarGrafo, distribuirGrafo } from '../lib/geometriaGrafo.mjs'
const SIGLA = {
  PERSONA: 'PER', ALIAS: 'ALI', CORREO: 'MAIL', TELEFONO: 'TEL', DOMINIO: 'DOM', IP: 'IP',
  PERFIL_RED_SOCIAL: 'RED', UBICACION: 'UBI', ORGANIZACION: 'ORG', VEHICULO: 'VEH',
  IMAGEN: 'IMG', DOCUMENTO: 'DOC',
}

// Distribución adaptativa; no garantiza ausencia de cruces o etiquetas superpuestas.
export default function GrafoRelaciones({ grafo, onAbrir }) {
  const marcador = useId()
  const datos = useMemo(() => normalizarGrafo(grafo), [grafo])
  const { posiciones, trazados, viewBox } = useMemo(() => distribuirGrafo(datos), [datos])

  if (!datos.nodos.length) return <p role="status" className="py-8 text-center text-slate-400">No hay evidencias activas para mostrar.</p>

  return (
    <svg viewBox={viewBox.join(' ')} className="h-auto w-full" role="group" aria-label="Grafo de relaciones entre entidades">
      <defs>
        <marker id={marcador} viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M0,0 L10,5 L0,10 z" fill="#475569" />
        </marker>
      </defs>
      {trazados.map(({ arista: a, trazado, etiqueta }) => (
        <g key={a.id}>
          <title>{a.tipo_relacion}</title>
          <path d={trazado} fill="none" stroke="#334155" strokeWidth="1.5" markerEnd={`url(#${marcador})`} />
          <text x={etiqueta.x} y={etiqueta.y} textAnchor="middle" className="fill-slate-400 font-mono" fontSize="10" stroke="#0f172a" strokeWidth="4" paintOrder="stroke">
            {a.tipo_relacion}
          </text>
        </g>
      ))}
      {datos.nodos.map((nodo) => {
        const p = posiciones[nodo.id]
        const { fondo } = estiloTipo(nodo.tipo)
        const texto = nodo.etiqueta.length > 26 ? `${nodo.etiqueta.slice(0, 25)}…` : nodo.etiqueta
        return (
          <g key={nodo.id} role="button" aria-label={`Abrir evidencia ${nodo.etiqueta}`} onClick={() => onAbrir?.(nodo.id)} className="cursor-pointer" tabIndex={0} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onAbrir?.(nodo.id) } }}>
            <title>{nodo.etiqueta}</title>
            <circle cx={p.x} cy={p.y} r="18" fill="#0f172a" stroke={fondo} strokeWidth="2.5" />
            <text x={p.x} y={p.y + 4} textAnchor="middle" fontSize="10" fontWeight="600" fill={fondo}>
              {SIGLA[nodo.tipo] ?? nodo.tipo.slice(0, 3)}
            </text>
            <text x={p.x} y={p.y + 34} textAnchor="middle" fontSize="11" className="fill-slate-200" stroke="#0f172a" strokeWidth="4" paintOrder="stroke">
              {texto}
            </text>
          </g>
        )
      })}
    </svg>
  )
}
