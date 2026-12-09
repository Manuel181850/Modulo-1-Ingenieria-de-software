// Sesión del usuario.
// Equipo 2 almacena el JWT en localStorage y sessionStorage con la clave "token",
// y los datos del usuario en localStorage con la clave "usuario_actual".
// Los encabezados provisionales X-Dev-* SOLO se envían si VITE_DEV_AUTH_ENABLED=true
// y no existe un JWT institucional.


export const EVENTO_SESION = 'sesion:actualizada'

const CLAVES_TOKEN = ['access_token', 'token', 'jwt_token', 'auth_token']
const CLAVES_USUARIO = ['usuario_actual', 'usuario', 'perfil_usuario', 'user']
const CLAVE_DEV_TOKEN = 'udint_capturista_dev_token'
const CLAVE_DEV_USUARIO = 'udint_capturista_dev_usuario'

const EVENTOS_SESION = [
  EVENTO_SESION,
  'sesion-actualizada',
  'auth:changed',
  'auth:login',
  'auth:logout',
]

let cachePerfilInstitucional = null

function leerSessionStorage(clave) {
  try {
    return window.sessionStorage?.getItem(clave) ?? null
  } catch {
    return null
  }
}

function leerStorage(clave) {
  try {
    return window.sessionStorage?.getItem(clave) ?? window.localStorage?.getItem(clave) ?? null
  } catch {
    return null
  }
}

export function modoDesarrolloHabilitado() {
  try {
    return Boolean(
      import.meta.env?.DEV ||
        String(import.meta.env?.VITE_MODO_DESARROLLO || '').trim().toLowerCase() === 'true',
    )
  } catch {
    return false
  }
}

export function tokenSesion() {
  if (modoDesarrolloHabilitado()) {
    const devToken = leerSessionStorage(CLAVE_DEV_TOKEN)
    if (typeof devToken === 'string' && devToken.trim() !== '') {
      return devToken.trim()
    }
  }

  for (const clave of CLAVES_TOKEN) {
    const valor = leerStorage(clave)
    if (typeof valor === 'string' && valor.trim() !== '') {
      return valor.trim()
    }
  }
  return null
}

export function encabezadosSesion(extra = {}) {
  const headers = { ...extra }
  const token = tokenSesion()
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }
  return headers
}

export function usuarioActual() {
  if (modoDesarrolloHabilitado()) {
    const devRaw = leerSessionStorage(CLAVE_DEV_USUARIO)
    if (devRaw) {
      try {
        const parsedDev = JSON.parse(devRaw)
        if (parsedDev && typeof parsedDev === 'object' && !Array.isArray(parsedDev)) {
          return parsedDev
        }
      } catch {
        // Ignorar entrada JSON inválida en desarrollo
      }
    }
  }

  for (const clave of CLAVES_USUARIO) {
    const raw = leerStorage(clave)
    if (!raw) continue
    try {
      const parsed = JSON.parse(raw)
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
        return parsed
      }
    } catch {
      // Ignorar entradas que no sean JSON válido
    }
  }
  return null
}

export function sesionActual() {
  const token = tokenSesion()
  const usuario = cachePerfilInstitucional || usuarioActual()
  if (!token && !usuario) return null
  return { token, usuario }
}

export function rolActual(perfilInstitucional = null) {
  const fuente = perfilInstitucional || cachePerfilInstitucional || usuarioActual()
  const rol =
    fuente?.rol_general ??
    fuente?.rol ??
    fuente?.role ??
    fuente?.usuario?.rol_general ??
    fuente?.usuario?.rol ??
    ''
  return typeof rol === 'string' ? rol.trim().toUpperCase() : ''
}

export function obtenerCachePerfilInstitucional() {
  return cachePerfilInstitucional
}

export function guardarCachePerfilInstitucional(perfil) {
  cachePerfilInstitucional =
    perfil && typeof perfil === 'object' && !Array.isArray(perfil) ? { ...perfil } : null
  return cachePerfilInstitucional
}

export function limpiarCacheSesion({ notificar = false } = {}) {
  cachePerfilInstitucional = null
  try {
    window.sessionStorage?.removeItem(CLAVE_DEV_TOKEN)
    window.sessionStorage?.removeItem(CLAVE_DEV_USUARIO)
  } catch {
    // Ignorar restricciones de almacenamiento
  }
  if (notificar && typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(EVENTO_SESION))
  }
}

export function guardarSesion({ token, usuario } = {}) {
  cachePerfilInstitucional = null
  try {
    if (modoDesarrolloHabilitado()) {
      if (typeof token === 'string' && token.trim() !== '') {
        window.sessionStorage?.setItem(CLAVE_DEV_TOKEN, token.trim())
      } else if (token === null || token === '') {
        window.sessionStorage?.removeItem(CLAVE_DEV_TOKEN)
      }

      if (usuario && typeof usuario === 'object' && !Array.isArray(usuario)) {
        window.sessionStorage?.setItem(CLAVE_DEV_USUARIO, JSON.stringify(usuario))
      } else if (usuario === null) {
        window.sessionStorage?.removeItem(CLAVE_DEV_USUARIO)
      }
    } else {
      if (typeof token === 'string' && token.trim() !== '') {
        window.sessionStorage?.setItem('access_token', token.trim())
      }
      if (usuario && typeof usuario === 'object' && !Array.isArray(usuario)) {
        window.sessionStorage?.setItem('usuario_actual', JSON.stringify(usuario))
      }
    }

    if (typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent(EVENTO_SESION))
    }
  } catch {
    // Ignorar errores de almacenamiento restringido
  }
}

export function cerrarSesion() {
  limpiarCacheSesion({ notificar: false })
  try {
    for (const clave of [...CLAVES_TOKEN, ...CLAVES_USUARIO]) {
      window.sessionStorage?.removeItem(clave)
      window.localStorage?.removeItem(clave)
    }
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('auth:logout'))
    }
  } catch {
    // Ignorar errores de almacenamiento restringido
  }
}

export function suscribirCambioSesion(callback) {
  if (typeof window === 'undefined' || typeof callback !== 'function') {
    return () => {}
  }

  const clavesVigilar = new Set([
    ...CLAVES_TOKEN,
    ...CLAVES_USUARIO,
    CLAVE_DEV_TOKEN,
    CLAVE_DEV_USUARIO,
  ])

  const manejarStorage = (e) => {
    if (!e.key || clavesVigilar.has(e.key)) {
      cachePerfilInstitucional = null
      callback()
    }
  }

  const manejarEvento = () => {
    cachePerfilInstitucional = null
    callback()
  }

  window.addEventListener('storage', manejarStorage)
  for (const nombreEvento of EVENTOS_SESION) {
    window.addEventListener(nombreEvento, manejarEvento)
  }

  return () => {
    window.removeEventListener('storage', manejarStorage)
    for (const nombreEvento of EVENTOS_SESION) {
      window.removeEventListener(nombreEvento, manejarEvento)
    }
  }
}

export const suscribirCambiosSesion = suscribirCambioSesion
