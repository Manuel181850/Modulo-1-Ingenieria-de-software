import { useCallback, useEffect, useRef, useState } from 'react'
import { FolderSearch, Shield, User } from 'lucide-react'
import { api } from './api/cliente.js'
import SesionDesarrollo from './components/SesionDesarrollo.jsx'
import { Cargando, MensajeError, ProveedorAvisos } from './components/ui.jsx'
import {
  limpiarCacheSesion,
  modoDesarrolloHabilitado,
  rolActual,
  suscribirCambioSesion,
  tokenSesion,
} from './lib/sesion.js'
import DetalleCaso from './pages/DetalleCaso.jsx'
import CasosAsignados from './pages/CasosAsignados.jsx'

// Montaje definitivo del módulo de evidencias (Equipo 4), conservando /capturista para Equipo 5
export const RUTA_BASE_MODULO = '/evidencias'

function extraerIdCasoDeRuta(pathname = '') {
  const limpio = String(pathname || '').replace(/\/+$/, '')
  const match = limpio.match(/^\/evidencias(?:\/casos)?\/(\d+)$/)
  if (!match) return null
  const id = Number(match[1])
  return Number.isInteger(id) && id > 0 ? id : null
}

function sincronizarRutaNavegador(idCaso) {
  if (typeof window === 'undefined') return
  const actual = window.location.pathname.replace(/\/+$/, '')
  if (actual !== RUTA_BASE_MODULO && !actual.startsWith(`${RUTA_BASE_MODULO}/`)) {
    return
  }

  const destino =
    idCaso !== null && idCaso !== undefined
      ? `${RUTA_BASE_MODULO}/casos/${idCaso}`
      : RUTA_BASE_MODULO

  if (actual !== destino) {
    window.history.pushState({ idCaso }, '', destino)
  }
}

function ContenidoCapturista({ idCasoInicial = null }) {
  const [perfilInstitucional, setPerfilInstitucional] = useState(null)
  const [cargandoPerfil, setCargandoPerfil] = useState(true)
  const [errorSesion, setErrorSesion] = useState('')
  const [versionSesion, setVersionSesion] = useState(0)
  const [idCasoActivo, setIdCasoActivo] = useState(() => {
    if (typeof idCasoInicial === 'number' && Number.isInteger(idCasoInicial) && idCasoInicial > 0) {
      return idCasoInicial
    }
    if (typeof window !== 'undefined') {
      return extraerIdCasoDeRuta(window.location.pathname)
    }
    return null
  })

  const perfilReqRef = useRef(0)

  useEffect(() => {
    return suscribirCambioSesion(() => {
      setVersionSesion((n) => n + 1)
    })
  }, [])

  useEffect(() => {
    if (typeof window === 'undefined') return undefined
    const manejarPopState = () => {
      const actual = window.location.pathname.replace(/\/+$/, '')
      if (actual === RUTA_BASE_MODULO || actual.startsWith(`${RUTA_BASE_MODULO}/`)) {
        setIdCasoActivo(extraerIdCasoDeRuta(actual))
      }
    }
    window.addEventListener('popstate', manejarPopState)
    return () => window.removeEventListener('popstate', manejarPopState)
  }, [])

  useEffect(() => {
    const reqId = ++perfilReqRef.current
    const controller = new AbortController()
    setCargandoPerfil(true)
    setErrorSesion('')

    api
      .perfilInstitucional({ signal: controller.signal })
      .then((perfil) => {
        if (reqId !== perfilReqRef.current || controller.signal.aborted) return
        setPerfilInstitucional(perfil)
        setErrorSesion('')
      })
      .catch((err) => {
        if (err?.aborted || reqId !== perfilReqRef.current) return

        if (err?.status === 401 || err?.status === 403) {
          limpiarCacheSesion({ notificar: false })
          setPerfilInstitucional(null)
          setIdCasoActivo(null)
          setErrorSesion(
            err.detail?.mensaje ||
              'Tu sesión institucional expiró o no tiene autorización para acceder al módulo de evidencias.',
          )
          return
        }

        if (!tokenSesion() && !modoDesarrolloHabilitado()) {
          limpiarCacheSesion({ notificar: false })
          setPerfilInstitucional(null)
          setIdCasoActivo(null)
          setErrorSesion('No se detectó una sesión institucional activa. Inicia sesión para continuar.')
          return
        }

        setPerfilInstitucional(null)
        setErrorSesion(
          err.detail?.mensaje ||
            err.message ||
            'No fue posible validar la identidad institucional del usuario.',
        )
      })
      .finally(() => {
        if (reqId === perfilReqRef.current && !controller.signal.aborted) {
          setCargandoPerfil(false)
        }
      })

    return () => controller.abort()
  }, [versionSesion])

  const abrirCaso = useCallback((casoOId) => {
    const id =
      typeof casoOId === 'number'
        ? casoOId
        : typeof casoOId === 'object' && casoOId !== null
        ? Number(casoOId.id_caso)
        : Number(casoOId)

    if (!Number.isInteger(id) || id <= 0) return
    setIdCasoActivo(id)
    sincronizarRutaNavegador(id)
  }, [])

  const volverALista = useCallback(() => {
    setIdCasoActivo(null)
    sincronizarRutaNavegador(null)
  }, [])

  const rolTexto = rolActual(perfilInstitucional)

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={volverALista}
              className="flex items-center gap-2 text-left text-slate-100 hover:text-cyan-400"
            >
              <FolderSearch className="h-5 w-5 text-cyan-400" />
              <span className="text-sm font-semibold tracking-tight sm:text-base">
                Evidencias OSINT
              </span>
            </button>
            <span className="hidden rounded border border-slate-800 bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-slate-400 sm:inline">
              {RUTA_BASE_MODULO}
            </span>
          </div>

          <div className="flex items-center gap-3">
            {perfilInstitucional && (
              <div className="flex items-center gap-2 rounded-md border border-slate-800 bg-slate-950 px-2.5 py-1 text-xs text-slate-300">
                <User className="h-3.5 w-3.5 text-cyan-400" />
                <span className="max-w-[12rem] truncate font-medium">
                  {perfilInstitucional.nombre || `Usuario #${perfilInstitucional.id_usuario}`}
                </span>
                {rolTexto && (
                  <span className="inline-flex items-center gap-1 rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] text-cyan-300">
                    <Shield className="h-3 w-3" />
                    {rolTexto}
                  </span>
                )}
              </div>
            )}
            <SesionDesarrollo perfilInstitucional={perfilInstitucional} />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {cargandoPerfil ? (
          <Cargando texto="Verificando sesión institucional…" />
        ) : errorSesion && !perfilInstitucional ? (
          <div className="mx-auto max-w-xl space-y-4 pt-6">
            <MensajeError>{errorSesion}</MensajeError>
          </div>
        ) : idCasoActivo !== null ? (
          <DetalleCaso
            idCaso={idCasoActivo}
            perfilInstitucional={perfilInstitucional}
            onVolver={volverALista}
            version={versionSesion}
          />
        ) : (
          <CasosAsignados onAbrir={abrirCaso} version={versionSesion} />
        )}
      </main>
    </div>
  )
}

export default function CapturistaPage(props) {
  return (
    <ProveedorAvisos>
      <ContenidoCapturista {...props} />
    </ProveedorAvisos>
  )
}
