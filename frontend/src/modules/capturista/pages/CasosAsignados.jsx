import { useEffect, useMemo, useRef, useState } from 'react'
import { Briefcase, ChevronRight, Clock, FolderOpen, Inbox, Paperclip, RefreshCw, Search } from 'lucide-react'
import { api } from '../api/cliente.js'
import { BadgeEstatus, BadgePrioridad, Cargando, MensajeError, Vacio, claseInput } from '../components/ui.jsx'
import { fechaHora, haceCuanto } from '../lib/formato.js'

const FILTROS = [
  { valor: '', texto: 'Todos' },
  { valor: 'ABIERTO', texto: 'Abiertos' },
  { valor: 'EN INVESTIGACION', texto: 'En investigación' },
  { valor: 'EN PAUSA', texto: 'En pausa' },
  { valor: 'CERRADO', texto: 'Cerrados' },
]

export default function CasosAsignados({ onAbrir, version }) {
  const [casos, setCasos] = useState(null)
  const [error, setError] = useState('')
  const [estatus, setEstatus] = useState('')
  const [texto, setTexto] = useState('')
  const [recargar, setRecargar] = useState(0)
  const reqIdRef = useRef(0)

  useEffect(() => {
    const reqId = ++reqIdRef.current
    const controller = new AbortController()
    setCasos(null)
    setError('')

    api
      .casosAsignados({}, { signal: controller.signal })
      .then((datos) => {
        if (reqId === reqIdRef.current && !controller.signal.aborted) {
          setCasos(Array.isArray(datos) ? datos : [])
        }
      })
      .catch((e) => {
        if (e?.aborted || reqId !== reqIdRef.current) return
        setError(e.message)
        setCasos([])
      })

    return () => controller.abort()
  }, [recargar, version])

  const visibles = useMemo(() => {
    const q = texto.trim().toLowerCase()
    return (casos ?? []).filter(
      (c) =>
        (!estatus || c.estatus === estatus) &&
        (!q || c.numero_caso.toLowerCase().includes(q) || c.titulo.toLowerCase().includes(q)),
    )
  }, [casos, estatus, texto])

  const totales = useMemo(
    () => ({
      casos: casos?.length ?? 0,
      activos: casos?.filter((c) => c.estatus !== 'CERRADO').length ?? 0,
      evidencias: casos?.reduce((s, c) => s + c.total_evidencias, 0) ?? 0,
    }),
    [casos],
  )

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-cyan-400">Módulo Capturista</p>
          <h1 className="mt-1 text-2xl font-semibold text-slate-100">Casos asignados</h1>
          <p className="mt-1 text-sm text-slate-400">
            Solo ves los casos que tienes asignados. Abre uno para capturar o consultar su evidencia.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setRecargar((n) => n + 1)}
          className="inline-flex items-center gap-2 rounded-md border border-slate-800 bg-slate-900 px-3 py-2 text-sm text-slate-300 hover:bg-slate-800"
        >
          <RefreshCw className="h-4 w-4" /> Actualizar
        </button>
      </header>

      <dl className="grid grid-cols-3 gap-3">
        {[
          ['Casos asignados', totales.casos, Briefcase],
          ['Activos', totales.activos, FolderOpen],
          ['Evidencias capturadas', totales.evidencias, Paperclip],
        ].map(([etiqueta, valor, Icono]) => (
          <div key={etiqueta} className="rounded-lg border border-slate-800 bg-slate-900 px-4 py-3">
            <dt className="flex items-center gap-1.5 text-xs text-slate-400">
              <Icono className="h-4 w-4" /> {etiqueta}
            </dt>
            <dd className="mt-1 text-2xl font-semibold tabular-nums text-slate-100">{casos ? valor : '—'}</dd>
          </div>
        ))}
      </dl>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative sm:w-80">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            className={`${claseInput} pl-9`}
            placeholder="Buscar por folio o título"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            aria-label="Buscar caso"
          />
        </div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filtrar por estatus">
          {FILTROS.map((f) => (
            <button
              key={f.valor}
              type="button"
              onClick={() => setEstatus(f.valor)}
              className={`rounded-md px-2.5 py-1.5 text-xs font-medium ${
                estatus === f.valor
                  ? 'bg-cyan-600 text-white'
                  : 'border border-slate-800 bg-slate-900 text-slate-400 hover:text-slate-200'
              }`}
            >
              {f.texto}
            </button>
          ))}
        </div>
      </div>

      <MensajeError>{error}</MensajeError>

      <section className="overflow-hidden rounded-lg border border-slate-800 bg-slate-900">
        {casos === null ? (
          <Cargando texto="Cargando casos asignados…" />
        ) : visibles.length === 0 ? (
          <Vacio icono={Inbox} titulo={casos.length ? 'Ningún caso coincide con el filtro' : 'No tienes casos asignados'}>
            {casos.length ? 'Cambia el estatus o el texto de búsqueda.' : 'Cuando el administrador te asigne un caso aparecerá aquí.'}
          </Vacio>
        ) : (
          <ul className="divide-y divide-slate-800">
            {visibles.map((caso) => (
              <li key={caso.id_caso}>
                <button
                  type="button"
                  onClick={() => onAbrir(caso.id_caso)}
                  className="group flex w-full flex-col gap-3 px-4 py-4 text-left hover:bg-slate-800/50 sm:flex-row sm:items-center"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-cyan-400">{caso.numero_caso}</span>
                      <BadgeEstatus estatus={caso.estatus} />
                      <BadgePrioridad prioridad={caso.prioridad} />
                    </div>
                    <p className="mt-1.5 truncate text-sm font-medium text-slate-100">{caso.titulo}</p>
                    <p className="mt-0.5 text-xs text-slate-500">{caso.categoria_delito}</p>
                  </div>
                  <div className="flex items-center gap-6 text-xs text-slate-400 sm:w-auto">
                    <div className="w-24">
                      <p className="text-slate-500">Evidencias</p>
                      <p className="mt-0.5 text-sm font-semibold tabular-nums text-slate-200">{caso.total_evidencias}</p>
                    </div>
                    <div className="w-36" title={fechaHora(caso.ultima_actualizacion)}>
                      <p className="flex items-center gap-1 text-slate-500">
                        <Clock className="h-3.5 w-3.5" /> Última actualización
                      </p>
                      <p className="mt-0.5 text-sm text-slate-200">{haceCuanto(caso.ultima_actualizacion)}</p>
                    </div>
                    <ChevronRight className="hidden h-5 w-5 text-slate-600 group-hover:text-cyan-400 sm:block" />
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
