import { useMemo } from 'react'
import { estiloTipo } from '../lib/tipos.js'

const ANCHO = 820
const ALTO = 520
const SIGLA = {
  PERSONA: 'PER', ALIAS: 'ALI', CORREO: 'MAIL', TELEFONO: 'TEL', DOMINIO: 'DOM', IP: 'IP',
  PERFIL_RED_SOCIAL: 'RED', UBICACION: 'UBI', ORGANIZACION: 'ORG', VEHICULO: 'VEH',
  IMAGEN: 'IMG', DOCUMENTO: 'DOC',
}

// Recorre el grafo a lo ancho para que las entidades conectadas queden juntas
function ordenar(grafo) {
  const vecinos = new Map(grafo.nodos.map((n) => [n.id, []]))
  grafo.aristas.forEach((a) => {
    vecinos.get(a.origen)?.push(a.destino)
    vecinos.get(a.destino)?.push(a.origen)
  })
  const visto = new Set()
  const orden = []
  const porGrado = [...grafo.nodos].sort((a, b) => vecinos.get(b.id).length - vecinos.get(a.id).length)
  for (const inicio of porGrado) {
    if (visto.has(inicio.id)) continue
    const cola = [inicio.id]
    visto.add(inicio.id)
    while (cola.length) {
      const id = cola.shift()
      orden.push(id)
      for (const v of vecinos.get(id)) if (!visto.has(v)) (visto.add(v), cola.push(v))
    }
  }
  return orden
}

// Distribuye los nodos en círculo; suficiente para casos con decenas de
// entidades. Para casos grandes se puede cambiar por vis.js o Cytoscape.
export default function GrafoRelaciones({ grafo, onAbrir }) {
  const posiciones = useMemo(() => {
    const orden = ordenar(grafo)
    const n = orden.length
    const radio = Math.min(ANCHO, ALTO) / 2 - 70
    return Object.fromEntries(
      orden.map((id, i) => {
        const angulo = (2 * Math.PI * i) / Math.max(n, 1) - Math.PI / 2
        return [id, { x: ANCHO / 2 + radio * 1.35 * Math.cos(angulo), y: ALTO / 2 + radio * Math.sin(angulo) }]
      }),
    )
  }, [grafo])

  return (
    <svg viewBox={`0 0 ${ANCHO} ${ALTO}`} className="h-auto w-full" role="img" aria-label="Grafo de relaciones entre entidades">
      <defs>
        <marker id="flecha" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M0,0 L10,5 L0,10 z" fill="#475569" />
        </marker>
      </defs>
      {grafo.aristas.map((a) => {
        const o = posiciones[a.origen]
        const d = posiciones[a.destino]
        if (!o || !d) return null
        const largo = Math.hypot(d.x - o.x, d.y - o.y) || 1
        const fin = { x: d.x - ((d.x - o.x) / largo) * 22, y: d.y - ((d.y - o.y) / largo) * 22 }
        return (
          <g key={a.id}>
            <line x1={o.x} y1={o.y} x2={fin.x} y2={fin.y} stroke="#334155" strokeWidth="1.5" markerEnd="url(#flecha)" />
            <text x={(o.x + d.x) / 2} y={(o.y + d.y) / 2 - 4} textAnchor="middle" className="fill-slate-400 font-mono" fontSize="10" stroke="#0f172a" strokeWidth="4" paintOrder="stroke">
              {a.tipo_relacion}
            </text>
          </g>
        )
      })}
      {grafo.nodos.map((nodo) => {
        const p = posiciones[nodo.id]
        const { fondo } = estiloTipo(nodo.tipo)
        const texto = nodo.etiqueta.length > 26 ? `${nodo.etiqueta.slice(0, 25)}…` : nodo.etiqueta
        return (
          <g key={nodo.id} onClick={() => onAbrir(nodo.id)} className="cursor-pointer" tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && onAbrir(nodo.id)}>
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
