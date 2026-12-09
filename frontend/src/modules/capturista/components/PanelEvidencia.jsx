import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Archive,
  Download,
  FileClock,
  Link2,
  Paperclip,
  Pencil,
  ShieldCheck,
  ShieldX,
  Tag,
  Upload,
  X,
} from 'lucide-react'
import { MAX_MB_ARCHIVO, api, descargarArchivo } from '../api/cliente.js'
import { fechaHora, tamano } from '../lib/formato.js'
import { TIPOS_MONO, estiloTipo } from '../lib/tipos.js'
import FormularioEvidencia from './FormularioEvidencia.jsx'
import {
  Boton,
  COLORES_ETIQUETA,
  Cargando,
  ChipEtiqueta,
  MensajeError,
  Modal,
  claseEtiquetaCampo,
  claseInput,
  useAviso,
} from './ui.jsx'

const NOMBRE_ACCION = {
  ALTA: 'Alta de la evidencia',
  MODIFICACION: 'Modificación',
  BAJA_LOGICA: 'Baja lógica',
  CARGA_ARCHIVO: 'Carga de archivo',
  DESCARGA_ARCHIVO: 'Descarga de archivo',
  VERIFICACION_HASH: 'Verificación de hash',
  RELACION: 'Relación agregada',
  BAJA_RELACION: 'Relación retirada',
  ETIQUETA: 'Etiqueta agregada',
  QUITAR_ETIQUETA: 'Etiqueta retirada',
}

function esDefinicionLocalComprobable(definicion, claveEsperada = null) {
  if (!definicion || typeof definicion !== 'object' || Array.isArray(definicion)) {
    return false
  }
  if (!Array.isArray(definicion.campos) || definicion.campos.length === 0) {
    return false
  }
  const ref = definicion.referencia_plantilla
  const origen =
    ref && typeof ref === 'object' && !Array.isArray(ref)
      ? ref.origen
      : definicion.origen_plantilla ?? definicion.origen
  if (typeof origen !== 'string' || origen.trim() !== 'CATALOGO_LOCAL') {
    return false
  }
  const tipoDef = definicion.clave_tipo ?? definicion.clave ?? definicion.tipo_entidad
  if (typeof tipoDef !== 'string' || tipoDef.trim() === '') {
    return false
  }
  if (claveEsperada && tipoDef.trim() !== String(claveEsperada).trim()) {
    return false
  }
  return true
}

function etiquetaOrigenPlantilla(ref) {
  if (!ref || typeof ref !== 'object' || !ref.origen) return null
  if (ref.origen === 'EQUIPO_5') {
    return `Plantilla E5: ${ref.id ?? ''}${ref.version !== undefined ? ` v${ref.version}` : ''}`.trim()
  }
  if (ref.origen === 'CATALOGO_LOCAL') return 'Catálogo local'
  if (ref.origen === 'SIN_REFERENCIA') return 'Histórica sin referencia'
  return `Origen desconocido (${ref.origen})`
}

function valorLegible(valor, campo = null) {
  if (valor === true) return 'Sí'
  if (valor === false) return 'No'
  if (valor === null || valor === undefined || valor === '') return '—'
  if (Array.isArray(valor)) {
    return valor.length > 0 ? valor.map((v) => valorLegible(v, campo)).join(', ') : '—'
  }
  if (typeof valor === 'object') return JSON.stringify(valor)
  if (campo) {
    if (Array.isArray(campo.opciones_detalle)) {
      const match = campo.opciones_detalle.find((o) => String(o.valor) === String(valor))
      if (match?.etiqueta) return String(match.etiqueta)
    }
    if (Array.isArray(campo.opciones)) {
      const matchObj = campo.opciones.find(
        (o) => o && typeof o === 'object' && String(o.valor ?? o.value) === String(valor),
      )
      if (matchObj) return String(matchObj.etiqueta ?? matchObj.label ?? valor)
    }
  }
  return String(valor)
}

function cambiosLegibles(anteriores, nuevos) {
  const antes = { ...(anteriores ?? {}) }
  const despues = { ...(nuevos ?? {}) }
  for (const origen of [antes, despues]) {
    const atributos = origen.atributos
    if (atributos && typeof atributos === 'object') {
      delete origen.atributos
      Object.entries(atributos).forEach(([k, v]) => {
        if (k !== '_plantilla') origen[`atributos.${k}`] = v
      })
    }
  }
  const campos = [...new Set([...Object.keys(antes), ...Object.keys(despues)])]
  return campos
    .filter((c) => JSON.stringify(antes[c]) !== JSON.stringify(despues[c]) || !anteriores || !nuevos)
    .map((c) => ({ campo: c, antes: antes[c], despues: despues[c], tieneAntes: c in antes, tieneDespues: c in despues }))
}

function Pestana({ activa, onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex items-center gap-1.5 border-b-2 px-3 py-2.5 text-sm ${
        activa ? 'border-cyan-500 text-slate-100' : 'border-transparent text-slate-400 hover:text-slate-200'
      }`}
    >
      {children}
    </button>
  )
}

function ConMotivo({ titulo, descripcion, accion, onConfirmar, onCerrar }) {
  const [motivo, setMotivo] = useState('')
  const [error, setError] = useState('')
  const [guardando, setGuardando] = useState(false)
  return (
    <Modal titulo={titulo} subtitulo={descripcion} onCerrar={onCerrar} ancho="max-w-md">
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault()
          setGuardando(true)
          try {
            await onConfirmar(motivo)
          } catch (err) {
            setError(err.detail?.mensaje || err.message)
            setGuardando(false)
          }
        }}
      >
        <div>
          <label htmlFor="motivo-baja" className={claseEtiquetaCampo}>
            Motivo <span className="text-rose-400">*</span>
          </label>
          <input id="motivo-baja" className={claseInput} required minLength={5} value={motivo} onChange={(e) => setMotivo(e.target.value)} />
        </div>
        <MensajeError>{error}</MensajeError>
        <div className="flex justify-end gap-2">
          <Boton variante="secundario" onClick={onCerrar}>Cancelar</Boton>
          <Boton type="submit" variante="peligro" cargando={guardando}>{accion}</Boton>
        </div>
      </form>
    </Modal>
  )
}

export default function PanelEvidencia({
  idEvidencia,
  idCaso,
  caso = null,
  idCapturista = null,
  tipos,
  puedeEditar,
  evidenciasCaso,
  onRecargarTipos,
  onCambio,
  onCerrar,
  onAbrir,
}) {
  const [alturaNavbar, setAlturaNavbar] = useState(0)

  useEffect(() => {
    const navbar = document.querySelector('header.sticky')
    const barraModulo = document.querySelector(
      'header.bg-slate-900\\/90'
    )

    const actualizar = () => {
      const limiteNavbar =
        navbar?.getBoundingClientRect().bottom ?? 0

      const limiteModulo =
        barraModulo?.getBoundingClientRect().bottom ?? 0

      setAlturaNavbar(
        Math.max(0, limiteNavbar, limiteModulo)
      )
    }

    actualizar()

    const observer = new ResizeObserver(actualizar)

    if (navbar) observer.observe(navbar)
    if (barraModulo) observer.observe(barraModulo)

    window.addEventListener('scroll', actualizar, { passive: true })
    window.addEventListener('resize', actualizar)

    return () => {
      observer.disconnect()
      window.removeEventListener('scroll', actualizar)
      window.removeEventListener('resize', actualizar)
    }
  }, [])

  const avisar = useAviso()
  const [ev, setEv] = useState(null)
  const [error, setError] = useState('')
  const [errorCustodia, setErrorCustodia] = useState('')
  const [pestana, setPestana] = useState('datos')
  const [custodia, setCustodia] = useState(null)
  const [tiposRelacion, setTiposRelacion] = useState([])
  const [editar, setEditar] = useState(false)
  const [baja, setBaja] = useState(false)
  const [quitarRelacion, setQuitarRelacion] = useState(null)
  const [verificaciones, setVerificaciones] = useState({})
  const [subiendo, setSubiendo] = useState(false)
  const [nuevaEtiqueta, setNuevaEtiqueta] = useState({ nombre: '', color: 'cyan' })
  const [nuevaRelacion, setNuevaRelacion] = useState({ id_evidencia_destino: '', tipo_relacion: '', descripcion: '' })
  const [busquedaDestino, setBusquedaDestino] = useState('')
  const [destinosRemotos, setDestinosRemotos] = useState([])

  const evReqRef = useRef(0)
  const custodiaReqRef = useRef(0)
  const destinosReqRef = useRef(0)

  const cargar = useCallback(
    async (signal) => {
      const reqId = ++evReqRef.current
      try {
        const datos = await api.evidencia(idEvidencia, { signal })
        if (reqId !== evReqRef.current || signal?.aborted) return
        setEv(datos)
        setCustodia(null)
        setErrorCustodia('')
      } catch (e) {
        if (e?.aborted || reqId !== evReqRef.current) return
        const codigo = e?.detail?.codigo || e?.codigo
        if (codigo === 'PLANTILLA_HISTORICA_NO_DISPONIBLE') {
          setError(
            `${e.detail?.mensaje || e.message} (No se pudo recuperar la plantilla histórica asociada).`,
          )
        } else {
          setError(e.detail?.mensaje || e.message)
        }
      }
    },
    [idEvidencia],
  )

  useEffect(() => {
    custodiaReqRef.current += 1
    const controller = new AbortController()
    setEv(null)
    setError('')
    setErrorCustodia('')
    setCustodia(null)
    setVerificaciones({})
    setEditar(false)
    setBaja(false)
    setQuitarRelacion(null)
    setSubiendo(false)
    setBusquedaDestino('')
    setNuevaRelacion({ id_evidencia_destino: '', tipo_relacion: '', descripcion: '' })
    setPestana('datos')
    cargar(controller.signal)
    return () => controller.abort()
  }, [idEvidencia, cargar])

  useEffect(() => {
    const controller = new AbortController()
    api
      .tiposRelacion({ signal: controller.signal })
      .then((res) => {
        if (!controller.signal.aborted) setTiposRelacion(Array.isArray(res) ? res : [])
      })
      .catch(() => {})
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (pestana !== 'custodia' || custodia !== null || errorCustodia) return
    const reqId = ++custodiaReqRef.current
    const controller = new AbortController()

    api
      .custodia(idEvidencia, { signal: controller.signal })
      .then((m) => {
        if (reqId !== custodiaReqRef.current || controller.signal.aborted) return
        setCustodia(Array.isArray(m) ? [...m].reverse() : [])
      })
      .catch((e) => {
        if (e?.aborted || reqId !== custodiaReqRef.current) return
        setErrorCustodia(e.detail?.mensaje || e.message)
      })

    return () => controller.abort()
  }, [pestana, custodia, errorCustodia, idEvidencia])

  // Separación explícita: modificar evidencia requiere que esté activa; retirar relaciones históricas solo requiere expediente editable
  const puedeModificarEvidencia = Boolean(puedeEditar && ev?.activo)
  const puedeRetirarRelacion = Boolean(puedeEditar)

  useEffect(() => {
    if (!puedeModificarEvidencia || pestana !== 'relaciones' || !idCaso) return
    const reqId = ++destinosReqRef.current
    const controller = new AbortController()
    const timer = setTimeout(() => {
      api
        .evidencias(idCaso, { q: busquedaDestino.trim(), limit: 50 }, { signal: controller.signal })
        .then((res) => {
          if (reqId !== destinosReqRef.current || controller.signal.aborted) return
          setDestinosRemotos(Array.isArray(res?.items) ? res.items : [])
        })
        .catch(() => {})
    }, 250)

    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [puedeModificarEvidencia, pestana, idCaso, busquedaDestino, idEvidencia])

  async function despuesDeCambio(mensaje) {
    if (mensaje) avisar(mensaje)
    await cargar()
    onCambio()
  }

  async function ejecutar(promesa, mensaje) {
    try {
      await promesa
      await despuesDeCambio(mensaje)
      return true
    } catch (e) {
      avisar(e.detail?.mensaje || e.message, 'error')
      return false
    }
  }

  if (!ev) {
    return (
      <aside style={{ top: alturaNavbar, marginTop: 0 }} className="fixed bottom-0 right-0 z-30 w-full max-w-xl border-l border-slate-800 bg-slate-900 shadow-2xl">
        {error ? <div className="p-6"><MensajeError>{error}</MensajeError></div> : <Cargando />}
      </aside>
    )
  }

  const refEv = ev.referencia_plantilla || ev.atributos?._plantilla || null
  const origenEv = refEv?.origen
  const tipoVigente = tipos.find((t) => t.clave === ev.tipo.clave)
  const rawDefinicion = ev.definicion_plantilla ?? ev.plantilla_historica
  const definicionExplicita =
    rawDefinicion &&
    typeof rawDefinicion === 'object' &&
    !Array.isArray(rawDefinicion) &&
    Array.isArray(rawDefinicion.campos)
      ? rawDefinicion
      : null

  const definicionMostrar =
    definicionExplicita ||
    ((origenEv === 'CATALOGO_LOCAL' || origenEv === 'SIN_REFERENCIA') &&
    esDefinicionLocalComprobable(tipoVigente, ev.tipo.clave)
      ? tipoVigente
      : null)

  const camposOrdenados = [...(definicionMostrar?.campos ?? [])].sort((a, b) => {
    const oa = typeof a.orden === 'number' ? a.orden : Number.MAX_SAFE_INTEGER
    const ob = typeof b.orden === 'number' ? b.orden : Number.MAX_SAFE_INTEGER
    return oa - ob
  })
  const camposVisibles = camposOrdenados.filter((c) => !c.oculto && !c.hidden)
  const nombresDefinidos = new Set(camposOrdenados.map((c) => c.nombre))
  const atributosHistoricosExtra = Object.entries(ev.atributos ?? {}).filter(
    ([k]) => k !== '_plantilla' && !nombresDefinidos.has(k),
  )

  const { icono: Icono, color } = estiloTipo(ev.tipo.clave)
  const edicionPlantillaHabilitada = ev.edicion_habilitada !== false
  const textoOrigen = etiquetaOrigenPlantilla(refEv)

  const mapaCandidatos = new Map()
  ;[...(destinosRemotos ?? []), ...(evidenciasCaso ?? [])].forEach((item) => {
    if (item && item.id_evidencia !== ev.id_evidencia) {
      mapaCandidatos.set(item.id_evidencia, item)
    }
  })
  const candidatos = Array.from(mapaCandidatos.values())

  return (
    <aside style={{ top: alturaNavbar, marginTop: 0 }} className="fixed bottom-0 right-0 z-30 flex w-full max-w-xl flex-col border-l border-slate-800 bg-slate-900 shadow-2xl" aria-label="Detalle de evidencia">
      <header className="border-b border-slate-800 px-5 pt-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className={`flex flex-wrap items-center gap-1.5 text-xs font-medium ${color}`}>
              <Icono className="h-4 w-4" /> {ev.tipo.nombre} · #{ev.id_evidencia} · v{ev.version}
              {!ev.activo && <span className="rounded bg-slate-700/60 px-1.5 text-slate-300">De baja</span>}
              {textoOrigen && (
                <span className="rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5 text-[11px] font-normal text-slate-400">
                  {textoOrigen}
                </span>
              )}
            </p>
            <h2 className={`mt-1 break-all text-lg font-semibold text-slate-100 ${TIPOS_MONO.has(ev.tipo.clave) ? 'font-mono' : ''}`}>
              {ev.valor_principal}
            </h2>
          </div>
          <button type="button" onClick={onCerrar} className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100" aria-label="Cerrar detalle">
            <X className="h-5 w-5" />
          </button>
        </div>
        {puedeModificarEvidencia && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {edicionPlantillaHabilitada && (
              <Boton variante="secundario" onClick={() => setEditar(true)}>
                <Pencil className="h-4 w-4" /> Editar
              </Boton>
            )}
            <Boton variante="peligro" onClick={() => setBaja(true)}>
              <Archive className="h-4 w-4" /> Dar de baja
            </Boton>
          </div>
        )}
        {puedeModificarEvidencia && !edicionPlantillaHabilitada && (
          <p className="mt-2 rounded border border-amber-800/70 bg-amber-950/50 px-2.5 py-1.5 text-xs text-amber-200">
            {ev.error_plantilla_historica ||
              'Edición de atributos bloqueada porque no se pudo recuperar la versión exacta de su plantilla histórica.'}
          </p>
        )}
        <nav className="mt-3 flex gap-1 overflow-x-auto">
          <Pestana activa={pestana === 'datos'} onClick={() => setPestana('datos')}>Datos</Pestana>
          <Pestana activa={pestana === 'archivos'} onClick={() => setPestana('archivos')}>
            <Paperclip className="h-4 w-4" /> Archivos ({ev.archivos.length})
          </Pestana>
          <Pestana activa={pestana === 'relaciones'} onClick={() => setPestana('relaciones')}>
            <Link2 className="h-4 w-4" /> Relaciones ({ev.relaciones.length})
          </Pestana>
          <Pestana activa={pestana === 'custodia'} onClick={() => setPestana('custodia')}>
            <FileClock className="h-4 w-4" /> Custodia
          </Pestana>
        </nav>
      </header>

      <div className="flex-1 space-y-5 overflow-y-auto px-5 py-5">
        {pestana === 'datos' && (
          <>
            <dl className="grid grid-cols-1 gap-x-4 gap-y-3 sm:grid-cols-2">
              {camposVisibles.map((campo) => (
                <div key={campo.nombre} className={campo.principal || campo.tipo === 'texto_largo' ? 'sm:col-span-2' : ''}>
                  <dt className="text-xs text-slate-500">{campo.etiqueta || campo.nombre}</dt>
                  <dd className={`mt-0.5 break-words text-sm text-slate-200 ${['ip', 'dominio', 'correo', 'telefono'].includes(campo.tipo) ? 'font-mono' : ''}`}>
                    {valorLegible(ev.atributos?.[campo.nombre], campo)}
                  </dd>
                </div>
              ))}
              {atributosHistoricosExtra.map(([claveHist, valorHist]) => (
                <div key={claveHist}>
                  <dt className="text-xs text-slate-500">
                    {claveHist}
                    {definicionMostrar ? ' (histórico)' : ''}
                  </dt>
                  <dd className="mt-0.5 break-words font-mono text-sm text-slate-200">
                    {valorLegible(valorHist)}
                  </dd>
                </div>
              ))}
            </dl>
            <div className="rounded-lg border border-slate-800 bg-slate-950 p-4">
              <h3 className="mb-3 text-xs font-medium uppercase tracking-wider text-slate-400">Procedencia</h3>
              <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
                <div className="sm:col-span-2"><dt className="text-xs text-slate-500">Fuente</dt><dd className="text-slate-200">{ev.fuente}</dd></div>
                <div><dt className="text-xs text-slate-500">Herramienta</dt><dd className="text-slate-200">{ev.herramienta}</dd></div>
                <div><dt className="text-xs text-slate-500">Fecha de obtención</dt><dd className="text-slate-200">{fechaHora(ev.fecha_obtencion)}</dd></div>
                <div><dt className="text-xs text-slate-500">Capturista</dt><dd className="text-slate-200">Usuario #{ev.id_capturista}</dd></div>
                <div><dt className="text-xs text-slate-500">Registrada</dt><dd className="text-slate-200">{fechaHora(ev.fecha_registro)}</dd></div>
              </dl>
              {ev.notas && <p className="mt-3 border-t border-slate-800 pt-3 text-sm text-slate-300">{ev.notas}</p>}
            </div>
            <div>
              <h3 className="mb-2 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-slate-400">
                <Tag className="h-3.5 w-3.5" /> Etiquetas
              </h3>
              <div className="flex flex-wrap gap-1.5">
                {ev.etiquetas.length === 0 && <span className="text-sm text-slate-500">Sin etiquetas</span>}
                {ev.etiquetas.map((et) => (
                  <ChipEtiqueta
                    key={et.id_etiqueta}
                    etiqueta={et}
                    onQuitar={puedeModificarEvidencia ? () => ejecutar(api.quitarEtiqueta(ev.id_evidencia, et.id_etiqueta), 'Etiqueta retirada') : undefined}
                  />
                ))}
              </div>
              {puedeModificarEvidencia && (
                <form
                  className="mt-3 flex gap-2"
                  onSubmit={async (e) => {
                    e.preventDefault()
                    if (await ejecutar(api.etiquetar(ev.id_evidencia, nuevaEtiqueta), 'Etiqueta asignada')) {
                      setNuevaEtiqueta({ nombre: '', color: nuevaEtiqueta.color })
                    }
                  }}
                >
                  <input className={claseInput} placeholder="Nueva etiqueta, p. ej. sospechoso" value={nuevaEtiqueta.nombre} minLength={2} maxLength={40} required onChange={(e) => setNuevaEtiqueta({ ...nuevaEtiqueta, nombre: e.target.value })} />
                  <select className={`${claseInput} w-28`} value={nuevaEtiqueta.color} onChange={(e) => setNuevaEtiqueta({ ...nuevaEtiqueta, color: e.target.value })} aria-label="Color">
                    {COLORES_ETIQUETA.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <Boton type="submit" variante="secundario">Agregar</Boton>
                </form>
              )}
            </div>
          </>
        )}

        {pestana === 'archivos' && (
          <>
            {ev.archivos.length === 0 && (
              <p className={`text-sm ${ev.pendiente_archivo ? 'text-amber-400' : 'text-slate-500'}`}>
                {ev.pendiente_archivo ? 'Este tipo de evidencia requiere un archivo y aún no tiene.' : 'Sin archivos adjuntos.'}
              </p>
            )}
            <ul className="space-y-3">
              {ev.archivos.map((a) => {
                const v = verificaciones[a.id_archivo]
                return (
                  <li key={a.id_archivo} className="rounded-lg border border-slate-800 bg-slate-950 p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-slate-100">{a.nombre_original}</p>
                        <p className="text-xs text-slate-500">{a.tipo_mime} · {tamano(a.tamano_bytes)} · {fechaHora(a.fecha_carga)}</p>
                      </div>
                      <div className="flex shrink-0 gap-1">
                        <Boton
                          variante="fantasma"
                          title="Verificar integridad"
                          onClick={async () => {
                            try {
                              const r = await api.verificarArchivo(a.id_archivo)
                              setVerificaciones((x) => ({ ...x, [a.id_archivo]: r }))
                              setCustodia(null)
                            } catch (e) {
                              avisar(e.detail?.mensaje || e.message, 'error')
                            }
                          }}
                        >
                          <ShieldCheck className="h-4 w-4" /> Verificar
                        </Boton>
                        <Boton variante="fantasma" title="Descargar" onClick={() => descargarArchivo(a).then(() => setCustodia(null)).catch((e) => avisar(e.detail?.mensaje || e.message, 'error'))}>
                          <Download className="h-4 w-4" />
                        </Boton>
                      </div>
                    </div>
                    <p className="mt-3 text-xs text-slate-500">SHA-256</p>
                    <p className="break-all font-mono text-xs text-cyan-300">{a.hash_sha256}</p>
                    {v && (
                      <p className={`mt-2 flex items-center gap-1.5 text-xs ${v.integro ? 'text-emerald-400' : 'text-rose-400'}`}>
                        {v.integro ? <ShieldCheck className="h-4 w-4" /> : <ShieldX className="h-4 w-4" />}
                        {v.integro ? 'Íntegro: el hash coincide con el registrado' : 'ALERTA: el archivo fue alterado'}
                      </p>
                    )}
                  </li>
                )
              })}
            </ul>
            {puedeModificarEvidencia && (
              <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-700 bg-slate-950 px-4 py-6 text-sm text-slate-400 hover:border-cyan-600/60">
                <Upload className="h-4 w-4 text-cyan-400" />
                {subiendo
                  ? 'Cargando y calculando SHA-256…'
                  : `Adjuntar archivo (PDF, imagen, Office, texto, máx. ${MAX_MB_ARCHIVO} MB)`}
                <input
                  type="file"
                  className="sr-only"
                  disabled={subiendo}
                  onChange={async (e) => {
                    const archivo = e.target.files?.[0]
                    e.target.value = ''
                    if (!archivo) return
                    setSubiendo(true)
                    await ejecutar(
                      api.subirArchivo(ev.id_evidencia, archivo, ev.tipo.clave),
                      'Archivo cargado y hash calculado',
                    )
                    setSubiendo(false)
                  }}
                />
              </label>
            )}
          </>
        )}

        {pestana === 'relaciones' && (
          <>
            {ev.relaciones.length === 0 && <p className="text-sm text-slate-500">Sin relaciones con otras entidades.</p>}
            <ul className="space-y-2">
              {ev.relaciones.map((r) => {
                const otra = r.evidencia_relacionada
                const { icono: IconoOtra, color: colorOtra } = estiloTipo(otra.tipo)
                return (
                  <li key={r.id_relacion} className="flex items-center gap-3 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2.5">
                    <span className="shrink-0 rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] text-slate-300">
                      {r.direccion === 'SALIENTE' ? `${r.tipo_relacion} →` : `← ${r.tipo_relacion}`}
                    </span>
                    <button type="button" onClick={() => onAbrir(otra.id_evidencia)} className="flex min-w-0 flex-1 items-center gap-2 text-left text-sm text-slate-200 hover:text-cyan-300">
                      <IconoOtra className={`h-4 w-4 shrink-0 ${colorOtra}`} />
                      <span className="truncate">{otra.valor_principal}</span>
                    </button>
                    {puedeRetirarRelacion && (
                      <button type="button" className="rounded p-1 text-slate-500 hover:bg-slate-800 hover:text-rose-300" aria-label="Quitar relación" onClick={() => setQuitarRelacion(r)}>
                        <X className="h-4 w-4" />
                      </button>
                    )}
                  </li>
                )
              })}
            </ul>
            {puedeModificarEvidencia && (
              <form
                className="space-y-3 rounded-lg border border-slate-800 bg-slate-950 p-4"
                onSubmit={async (e) => {
                  e.preventDefault()
                  const cuerpo = { ...nuevaRelacion, id_evidencia_destino: Number(nuevaRelacion.id_evidencia_destino) }
                  if (await ejecutar(api.relacionar(ev.id_evidencia, cuerpo), 'Relación registrada')) {
                    setNuevaRelacion({ id_evidencia_destino: '', tipo_relacion: '', descripcion: '' })
                  }
                }}
              >
                <h3 className="text-sm font-medium text-slate-200">Relacionar con otra entidad del caso</h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label htmlFor="rel-tipo" className={claseEtiquetaCampo}>Tipo de relación</label>
                    <input id="rel-tipo" list="tipos-relacion" required className={`${claseInput} font-mono`} placeholder="USA_CORREO" value={nuevaRelacion.tipo_relacion} onChange={(e) => setNuevaRelacion({ ...nuevaRelacion, tipo_relacion: e.target.value })} />
                    <datalist id="tipos-relacion">
                      {tiposRelacion.map((t) => <option key={t} value={t} />)}
                    </datalist>
                  </div>
                  <div>
                    <label htmlFor="rel-buscar" className={claseEtiquetaCampo}>Filtrar entidad destino</label>
                    <input
                      id="rel-buscar"
                      className={claseInput}
                      placeholder="Buscar en todo el caso…"
                      value={busquedaDestino}
                      onChange={(e) => setBusquedaDestino(e.target.value)}
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label htmlFor="rel-destino" className={claseEtiquetaCampo}>Entidad relacionada</label>
                    <select id="rel-destino" required className={claseInput} value={nuevaRelacion.id_evidencia_destino} onChange={(e) => setNuevaRelacion({ ...nuevaRelacion, id_evidencia_destino: e.target.value })}>
                      <option value="">Selecciona…</option>
                      {candidatos.map((c) => (
                        <option key={c.id_evidencia} value={c.id_evidencia}>
                          #{c.id_evidencia} · {c.tipo.nombre}: {c.valor_principal}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="sm:col-span-2">
                    <label htmlFor="rel-desc" className={claseEtiquetaCampo}>Descripción (opcional)</label>
                    <input id="rel-desc" className={claseInput} value={nuevaRelacion.descripcion} onChange={(e) => setNuevaRelacion({ ...nuevaRelacion, descripcion: e.target.value })} />
                  </div>
                </div>
                <Boton type="submit" variante="secundario"><Link2 className="h-4 w-4" /> Relacionar</Boton>
              </form>
            )}
          </>
        )}

        {pestana === 'custodia' && (
          errorCustodia ? (
            <MensajeError>{errorCustodia}</MensajeError>
          ) : custodia === null ? (
            <Cargando texto="Cargando cadena de custodia…" />
          ) : (
            <ol className="relative space-y-4 border-l border-slate-800 pl-5">
              {custodia.map((m) => {
                const cambios = cambiosLegibles(m.datos_anteriores, m.datos_nuevos)
                return (
                  <li key={m.id_movimiento} className="relative">
                    <span className="absolute -left-[26px] top-1 h-2.5 w-2.5 rounded-full border-2 border-slate-900 bg-cyan-500" />
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <p className="text-sm font-medium text-slate-100">{NOMBRE_ACCION[m.accion] ?? m.accion}</p>
                      <p className="text-xs text-slate-500">{fechaHora(m.fecha_movimiento)}</p>
                    </div>
                    <p className="text-xs text-slate-500">
                      Usuario #{m.id_usuario} · versión {m.version}
                      {m.ip_origen && <> · IP <span className="font-mono">{m.ip_origen}</span></>}
                    </p>
                    {m.motivo && <p className="mt-1 text-sm text-slate-300">Motivo: {m.motivo}</p>}
                    {m.accion !== 'ALTA' && cambios.length > 0 && (
                      <dl className="mt-2 space-y-1 rounded-md bg-slate-950 p-2.5 text-xs">
                        {cambios.map((c) => (
                          <div key={c.campo} className="grid grid-cols-[9rem_1fr] gap-2">
                            <dt className="truncate text-slate-500" title={c.campo}>{c.campo}</dt>
                            <dd className="break-all font-mono text-slate-300">
                              {c.tieneAntes && <span className="text-rose-300 line-through">{valorLegible(c.antes)}</span>}
                              {c.tieneAntes && c.tieneDespues && ' → '}
                              {c.tieneDespues && <span className="text-emerald-300">{valorLegible(c.despues)}</span>}
                            </dd>
                          </div>
                        ))}
                      </dl>
                    )}
                  </li>
                )
              })}
            </ol>
          )
        )}
      </div>

      {editar && (
        <FormularioEvidencia
          tipos={tipos}
          idCaso={idCaso}
          caso={caso}
          idCapturista={idCapturista}
          evidencia={ev}
          onRecargarTipos={onRecargarTipos}
          onCerrar={() => setEditar(false)}
          onGuardado={async () => {
            setEditar(false)
            await despuesDeCambio()
          }}
        />
      )}
      {baja && (
        <ConMotivo
          titulo="Dar de baja la evidencia"
          descripcion="No se borra: queda inactiva y conserva todo su historial."
          accion="Dar de baja"
          onCerrar={() => setBaja(false)}
          onConfirmar={async (motivo) => {
            await api.bajaEvidencia(ev.id_evidencia, motivo)
            setBaja(false)
            await despuesDeCambio('Evidencia dada de baja')
          }}
        />
      )}
      {quitarRelacion && (
        <ConMotivo
          titulo="Quitar relación"
          descripcion={`${quitarRelacion.tipo_relacion} con ${quitarRelacion.evidencia_relacionada.valor_principal}`}
          accion="Quitar relación"
          onCerrar={() => setQuitarRelacion(null)}
          onConfirmar={async (motivo) => {
            await api.bajaRelacion(quitarRelacion.id_relacion, motivo)
            setQuitarRelacion(null)
            await despuesDeCambio('Relación retirada')
          }}
        />
      )}
    </aside>
  )
}
