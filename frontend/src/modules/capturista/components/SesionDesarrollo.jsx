import { useEffect, useState } from 'react'
import { KeyRound, RotateCcw, ShieldAlert, UserCheck } from 'lucide-react'
import {
  guardarSesion,
  limpiarCacheSesion,
  modoDesarrolloHabilitado,
  suscribirCambioSesion,
  tokenSesion,
  usuarioActual,
} from '../lib/sesion.js'
import { Boton, claseEtiquetaCampo, claseInput, useAviso } from './ui.jsx'

const ROLES_DESARROLLO = [
  { valor: 'CAPTURISTA', etiqueta: 'CAPTURISTA (edición en casos asignados)' },
  { valor: 'ADMINISTRADOR', etiqueta: 'ADMINISTRADOR (acceso global)' },
  { valor: 'ANALISTA', etiqueta: 'ANALISTA (solo lectura)' },
]

export default function SesionDesarrollo({ perfilInstitucional = null }) {
  const habilitado = modoDesarrolloHabilitado()
  const avisar = useAviso()
  const [abierto, setAbierto] = useState(false)
  const [token, setToken] = useState(() => (habilitado ? tokenSesion() ?? '' : ''))
  const [idUsuario, setIdUsuario] = useState(() => {
    if (!habilitado) return '1'
    const actual = usuarioActual()
    return actual?.id_usuario ? String(actual.id_usuario) : '1'
  })
  const [nombre, setNombre] = useState(() => {
    if (!habilitado) return ''
    return usuarioActual()?.nombre ?? ''
  })
  const [correo, setCorreo] = useState(() => {
    if (!habilitado) return ''
    return usuarioActual()?.correo ?? ''
  })
  const [rolGeneral, setRolGeneral] = useState(() => {
    if (!habilitado) return 'CAPTURISTA'
    return usuarioActual()?.rol_general ?? 'CAPTURISTA'
  })

  useEffect(() => {
    if (!habilitado) return undefined
    return suscribirCambioSesion(() => {
      setToken(tokenSesion() ?? '')
      const u = usuarioActual()
      if (u) {
        if (u.id_usuario !== undefined && u.id_usuario !== null) {
          setIdUsuario(String(u.id_usuario))
        }
        setNombre(u.nombre ?? '')
        setCorreo(u.correo ?? '')
        if (u.rol_general) setRolGeneral(u.rol_general)
      }
    })
  }, [habilitado])

  if (!habilitado) return null

  const fuenteActiva = perfilInstitucional || usuarioActual()
  const hayToken = Boolean(tokenSesion())

  function aplicarSesionDesarrollo(e) {
    e.preventDefault()
    const idNum = Number(idUsuario)
    const idValido = Number.isInteger(idNum) && idNum > 0 ? idNum : 1
    const rolNormalizado = String(rolGeneral || 'CAPTURISTA').trim().toUpperCase()

    guardarSesion({
      token: token.trim() || null,
      usuario: {
        id_usuario: idValido,
        nombre: nombre.trim() || `Usuario Dev #${idValido}`,
        correo: correo.trim() || `dev${idValido}@udint.local`,
        rol_general: rolNormalizado,
      },
    })
    setAbierto(false)
    avisar(`Sesión de desarrollo actualizada (${rolNormalizado})`)
  }

  function restablecerSesionDesarrollo() {
    limpiarCacheSesion({ notificar: true })
    setToken('')
    setIdUsuario('1')
    setNombre('')
    setCorreo('')
    setRolGeneral('CAPTURISTA')
    setAbierto(false)
    avisar('Caché de sesión de desarrollo restablecida')
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setAbierto((prev) => !prev)}
        className="inline-flex items-center gap-1.5 rounded-md border border-amber-700/70 bg-amber-950/50 px-2.5 py-1.5 text-xs font-medium text-amber-200 hover:border-amber-500/80 hover:bg-amber-900/50"
        title="Configurar token JWT o perfil provisional en entorno de desarrollo"
      >
        <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
        <span>DevAuth</span>
        <span className="font-mono text-[11px] text-amber-300/90">
          {fuenteActiva?.rol_general || (hayToken ? 'JWT' : 'Sin sesión')}
        </span>
      </button>

      {abierto && (
        <div className="absolute right-0 z-40 mt-2 w-80 rounded-lg border border-slate-700 bg-slate-900 p-4 shadow-2xl sm:w-96">
          <div className="mb-3 flex items-center justify-between border-b border-slate-800 pb-2">
            <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-amber-300">
              <KeyRound className="h-3.5 w-3.5" /> Sesión de desarrollo
            </p>
            <span className="text-[11px] text-slate-500">Solo entorno DEV</span>
          </div>

          <form onSubmit={aplicarSesionDesarrollo} className="space-y-3">
            <div>
              <label htmlFor="dev-jwt" className={claseEtiquetaCampo}>
                Token Bearer JWT
              </label>
              <input
                id="dev-jwt"
                type="text"
                className={`${claseInput} font-mono text-xs`}
                placeholder="eyJhbGciOiJIUzI1NiIs..."
                value={token}
                onChange={(e) => setToken(e.target.value)}
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="dev-id" className={claseEtiquetaCampo}>
                  ID Usuario
                </label>
                <input
                  id="dev-id"
                  type="number"
                  min={1}
                  step={1}
                  className={claseInput}
                  value={idUsuario}
                  onChange={(e) => setIdUsuario(e.target.value)}
                />
              </div>

              <div>
                <label htmlFor="dev-rol" className={claseEtiquetaCampo}>
                  Rol general
                </label>
                <select
                  id="dev-rol"
                  className={claseInput}
                  value={rolGeneral}
                  onChange={(e) => setRolGeneral(e.target.value)}
                >
                  {ROLES_DESARROLLO.map((r) => (
                    <option key={r.valor} value={r.valor}>
                      {r.etiqueta}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="dev-nombre" className={claseEtiquetaCampo}>
                  Nombre
                </label>
                <input
                  id="dev-nombre"
                  type="text"
                  className={claseInput}
                  placeholder="Capturista Demo"
                  value={nombre}
                  onChange={(e) => setNombre(e.target.value)}
                />
              </div>

              <div>
                <label htmlFor="dev-correo" className={claseEtiquetaCampo}>
                  Correo
                </label>
                <input
                  id="dev-correo"
                  type="email"
                  className={claseInput}
                  placeholder="capturista@udint.mx"
                  value={correo}
                  onChange={(e) => setCorreo(e.target.value)}
                />
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 pt-1">
              <Boton
                type="button"
                variante="secundario"
                onClick={restablecerSesionDesarrollo}
              >
                <RotateCcw className="h-3.5 w-3.5" /> Limpiar
              </Boton>
              <div className="flex gap-2">
                <Boton
                  type="button"
                  variante="fantasma"
                  onClick={() => setAbierto(false)}
                >
                  Cerrar
                </Boton>
                <Boton type="submit">
                  <UserCheck className="h-3.5 w-3.5" /> Aplicar
                </Boton>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
