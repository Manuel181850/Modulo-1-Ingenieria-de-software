import {
  encabezadosSesion,
  guardarCachePerfilInstitucional,
  limpiarCacheSesion,
  modoDesarrolloHabilitado,
  tokenSesion,
  usuarioActual,
} from '../lib/sesion.js'

// Proxy exclusivo E4, conservando compatibilidad con el entorno original.
const API_HOST = (
  import.meta.env.VITE_EQ04_API_URL ||
  import.meta.env.VITE_API_URL ||
  'http://localhost:8000'
).replace(/\/$/, '')
const API_BASE = `${API_HOST}/api/v1/capturista`
// Perfil institucional del Equipo 2 (requiere Bearer)
const AUTH_ME_URL = import.meta.env.VITE_API_AUTH_ME || `${API_HOST}/api/v1/auth/perfil`
const maxMbConfig = Number(import.meta.env.VITE_MAX_MB_ARCHIVO)
export const MAX_MB_ARCHIVO =
  Number.isFinite(maxMbConfig) && maxMbConfig > 0 ? maxMbConfig : 20

function extraerDetalleYMensaje(body, status) {
  const rawDetail =
    body && typeof body === 'object' && 'detail' in body ? body.detail : body

  if (typeof rawDetail === 'string' && rawDetail.trim()) {
    return {
      detail: { mensaje: rawDetail },
      mensaje: rawDetail,
    }
  }

  if (Array.isArray(rawDetail)) {
    const textos = rawDetail
      .map((item) => {
        if (typeof item === 'string') return item
        const campo = Array.isArray(item?.loc) ? item.loc.slice(1).join('.') : ''
        const msg = item?.msg || item?.mensaje || JSON.stringify(item)
        return campo ? `${campo}: ${msg}` : msg
      })
      .filter(Boolean)
    const mensaje = textos.join(' · ') || `Error de validación (${status})`
    return {
      detail: {
        codigo: 'VALIDACION_ERROR',
        mensaje,
        errores: rawDetail,
      },
      mensaje,
    }
  }

  if (rawDetail && typeof rawDetail === 'object') {
    const mensaje =
      rawDetail.mensaje ||
      rawDetail.message ||
      rawDetail.error ||
      `Error HTTP ${status}`
    return {
      detail: { ...rawDetail },
      mensaje,
    }
  }

  const fallback = `Error HTTP ${status}`
  return {
    detail: { mensaje: fallback },
    mensaje: fallback,
  }
}

function crearErrorDesdeCuerpo(body, status) {
  const { detail, mensaje } = extraerDetalleYMensaje(body, status)
  const err = new Error(mensaje)
  err.status = status
  err.estado = status
  err.detail = detail
  if (detail?.codigo !== undefined) err.codigo = detail.codigo
  if (detail?.version_vigente !== undefined) err.version_vigente = detail.version_vigente
  return err
}

async function construirErrorHttp(res) {
  let body = null
  const tipoContenido = res.headers.get('content-type') || ''
  try {
    if (tipoContenido.includes('application/json')) {
      body = await res.json()
    } else {
      const texto = await res.text()
      if (texto) body = texto
    }
  } catch {
    body = null
  }

  return crearErrorDesdeCuerpo(body, res.status)
}

function encabezadosBase(esFormData = false) {
  const base = typeof encabezadosSesion === 'function' ? encabezadosSesion() : {}
  const headers = { ...base }

  if (!headers.Authorization && typeof tokenSesion === 'function') {
    const token = tokenSesion()
    if (token) headers.Authorization = `Bearer ${token}`
  }

  if (esFormData) {
    delete headers['Content-Type']
    delete headers['content-type']
  } else if (!headers['Content-Type'] && !headers['content-type']) {
    headers['Content-Type'] = 'application/json'
  }

  return headers
}

async function ejecutarFetchJson(url, opciones = {}) {
  const { method = 'GET', body, signal, esFormData = false } = opciones
  try {
    const res = await fetch(url, {
      method,
      signal,
      headers: encabezadosBase(esFormData),
      body: body === undefined ? undefined : esFormData ? body : JSON.stringify(body),
    })

    if (!res.ok) {
      throw await construirErrorHttp(res)
    }

    if (res.status === 204) return null

    const payload = await res.json()
    if (
      payload &&
      typeof payload === 'object' &&
      !Array.isArray(payload) &&
      'ok' in payload
    ) {
      if (payload.ok === false) {
        throw crearErrorDesdeCuerpo(payload, res.status)
      }
      if ('data' in payload) {
        return payload.data
      }
    }

    return payload
  } catch (err) {
    if (err?.name === 'AbortError' || signal?.aborted) {
      const abortErr = new Error('Solicitud cancelada')
      abortErr.aborted = true
      throw abortErr
    }
    throw err
  }
}

async function peticion(ruta, opciones = {}) {
  return ejecutarFetchJson(`${API_BASE}${ruta}`, opciones)
}

function normalizarPerfilInstitucional(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null
  const fuente = raw.usuario && typeof raw.usuario === 'object' ? raw.usuario : raw
  const idRaw = fuente.id_usuario ?? fuente.id ?? fuente.user_id ?? fuente.sub
  const idUsuario =
    typeof idRaw === 'number' && Number.isInteger(idRaw) && idRaw > 0
      ? idRaw
      : typeof idRaw === 'string' && /^\d+$/.test(idRaw.trim())
      ? Number(idRaw.trim())
      : null
  const rolRaw = fuente.rol_general ?? fuente.rol ?? fuente.role ?? ''
  const rolGeneral = typeof rolRaw === 'string' ? rolRaw.trim().toUpperCase() : ''

  return {
    ...fuente,
    ...(idUsuario !== null ? { id_usuario: idUsuario } : {}),
    nombre:
      fuente.nombre ??
      fuente.nombre_completo ??
      fuente.username ??
      fuente.correo ??
      '',
    correo: fuente.correo ?? fuente.email ?? '',
    rol_general: rolGeneral,
  }
}

function decodificarPayloadJwt(token) {
  try {
    if (typeof token !== 'string') return null
    const partes = token.split('.')
    if (partes.length < 2) return null
    const base64 = partes[1].replace(/-/g, '+').replace(/_/g, '/')
    const json = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => `%${`00${c.charCodeAt(0).toString(16)}`.slice(-2)}`)
        .join(''),
    )
    const parsed = JSON.parse(json)
    return parsed && typeof parsed === 'object' ? parsed : null
  } catch {
    return null
  }
}

function construirQuery(params = {}) {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      search.set(k, String(v))
    }
  })
  const qs = search.toString()
  return qs ? `?${qs}` : ''
}

export async function descargarArchivo(archivo) {
  const res = await fetch(`${API_BASE}/archivos/${archivo.id_archivo}/descarga`, {
    headers: encabezadosBase(true),
  })
  if (!res.ok) {
    throw await construirErrorHttp(res)
  }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = archivo.nombre_original || `archivo-${archivo.id_archivo}`
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
  URL.revokeObjectURL(url)
}

export const api = {
  perfilInstitucional: async (opts = {}) => {
    try {
      const datos = await ejecutarFetchJson(AUTH_ME_URL, opts)
      const perfil = normalizarPerfilInstitucional(datos)
      if (!perfil) {
        throw crearErrorDesdeCuerpo(
          { mensaje: 'Respuesta inválida del servicio institucional de identidad.' },
          502,
        )
      }
      return guardarCachePerfilInstitucional(perfil)
    } catch (err) {
      if (err?.aborted) throw err

      if (err?.status === 401 || err?.status === 403) {
        limpiarCacheSesion({ notificar: false })
        throw err
      }

      // En entorno local aislado sin endpoint central /api/v1/auth/me, permite perfil de desarrollo
      if (modoDesarrolloHabilitado() && (err?.status === 404 || err?.status === 405)) {
        const localDev = normalizarPerfilInstitucional(
          usuarioActual() || decodificarPayloadJwt(tokenSesion()),
        )
        if (localDev) {
          return guardarCachePerfilInstitucional(localDev)
        }
      }

      throw err
    }
  },

  casosAsignados: (params = {}, opts = {}) =>
    peticion(`/casos-asignados${construirQuery(params)}`, opts),

  tiposEntidad: (opts = {}) => peticion('/tipos-entidad', opts),

  resumenCaso: (idCaso, opts = {}) => peticion(`/casos/${idCaso}/resumen`, opts),

  etiquetas: (opts = {}) => peticion('/etiquetas', opts),

  grafo: (idCaso, opts = {}) => peticion(`/casos/${idCaso}/grafo`, opts),

  evidencias: (idCaso, params = {}, opts = {}) =>
    peticion(`/casos/${idCaso}/evidencias${construirQuery(params)}`, opts),

  evidencia: (idEvidencia, opts = {}) => peticion(`/evidencias/${idEvidencia}`, opts),

  crearEvidencia: (idCaso, datos, opts = {}) =>
    peticion(`/casos/${idCaso}/evidencias`, { ...opts, method: 'POST', body: datos }),

  modificarEvidencia: (idEvidencia, datos, opts = {}) =>
    peticion(`/evidencias/${idEvidencia}`, { ...opts, method: 'PUT', body: datos }),

  bajaEvidencia: (idEvidencia, motivo, opts = {}) =>
    peticion(`/evidencias/${idEvidencia}/baja`, {
      ...opts,
      method: 'PATCH',
      body: { motivo },
    }),

  subirArchivo: (idEvidencia, archivo, claveTipo, opts = {}) => {
    const form = new FormData()
    form.append('archivo', archivo)
    if (claveTipo) form.append('clave_tipo', claveTipo)
    return peticion(`/evidencias/${idEvidencia}/archivos`, {
      ...opts,
      method: 'POST',
      body: form,
      esFormData: true,
    })
  },

  verificarArchivo: (idArchivo, opts = {}) =>
    peticion(`/archivos/${idArchivo}/verificacion`, opts),

  tiposRelacion: (opts = {}) => peticion('/tipos-relacion', opts),

  relacionar: (idEvidencia, datos, opts = {}) =>
    peticion(`/evidencias/${idEvidencia}/relaciones`, {
      ...opts,
      method: 'POST',
      body: datos,
    }),

  bajaRelacion: (idRelacion, motivo, opts = {}) =>
    peticion(`/relaciones/${idRelacion}/baja`, {
      ...opts,
      method: 'PATCH',
      body: { motivo },
    }),

  etiquetar: (idEvidencia, datos, opts = {}) =>
    peticion(`/evidencias/${idEvidencia}/etiquetas`, {
      ...opts,
      method: 'POST',
      body: datos,
    }),

  quitarEtiqueta: (idEvidencia, idEtiqueta, opts = {}) =>
    peticion(`/evidencias/${idEvidencia}/etiquetas/${idEtiqueta}`, {
      ...opts,
      method: 'DELETE',
    }),

  custodia: (idEvidencia, opts = {}) =>
    peticion(`/evidencias/${idEvidencia}/custodia`, opts),
}
