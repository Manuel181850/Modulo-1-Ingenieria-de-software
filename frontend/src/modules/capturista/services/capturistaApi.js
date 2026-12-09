import {
  api,
  descargarArchivo as descargarArchivoCliente,
  ErrorApi,
  MAX_BYTES_ARCHIVO,
  MAX_MB_ARCHIVO,
} from '../api/cliente.js'

export { api, ErrorApi, MAX_BYTES_ARCHIVO, MAX_MB_ARCHIVO }

function separarSignal(params = {}, opts = {}) {
  if (!params || typeof params !== 'object') {
    return { filtros: {}, opciones: opts }
  }
  const { signal, ...filtros } = params
  return {
    filtros,
    opciones: signal ? { ...opts, signal } : opts,
  }
}

// Sesión institucional (Equipo 2)
export const obtenerPerfilInstitucional = (opts) => api.perfilInstitucional(opts)
export const obtenerPerfil = (opts) => api.perfilInstitucional(opts)

// Casos asignados y catálogos
export const listarCasosAsignados = (params = {}, opts = {}) => {
  const { filtros, opciones } = separarSignal(params, opts)
  return api.casosAsignados(filtros, opciones)
}
export const obtenerCasosAsignados = listarCasosAsignados

export const listarTiposEntidad = (opts) => api.tiposEntidad(opts)
export const obtenerTiposEntidad = listarTiposEntidad

export const listarTiposRelacion = (opts) => api.tiposRelacion(opts)
export const obtenerTiposRelacion = listarTiposRelacion

export const listarEtiquetas = (opts) => api.etiquetas(opts)
export const obtenerEtiquetas = listarEtiquetas

export const obtenerResumenCaso = (idCaso, opts) => api.resumenCaso(idCaso, opts)
export const obtenerEstadisticas = (params = {}, opts = {}) => {
  const { filtros, opciones } = separarSignal(params, opts)
  return api.estadisticas(filtros, opciones)
}

// Evidencias (CRUD, búsqueda y baja lógica)
export const buscarEvidencias = (idCaso, params = {}, opts = {}) => {
  const { filtros, opciones } = separarSignal(params, opts)
  return api.evidencias(idCaso, filtros, opciones)
}
export const listarEvidencias = buscarEvidencias

export const registrarEvidencia = (idCaso, payload, opts) =>
  api.crearEvidencia(idCaso, payload, opts)
export const crearEvidencia = registrarEvidencia

export const consultarEvidencia = (idEvidencia, opts) => api.evidencia(idEvidencia, opts)
export const obtenerEvidencia = consultarEvidencia

export const modificarEvidencia = (idEvidencia, payload, opts) =>
  api.modificarEvidencia(idEvidencia, payload, opts)
export const actualizarEvidencia = modificarEvidencia

export const darDeBajaEvidencia = (idEvidencia, motivo, opts) =>
  api.bajaEvidencia(idEvidencia, motivo, opts)
export const bajaEvidencia = darDeBajaEvidencia

// Cadena de custodia
export const consultarCustodia = (idEvidencia, opts) => api.custodia(idEvidencia, opts)
export const obtenerCustodia = consultarCustodia

// Archivos adjuntos e integridad SHA-256
export const cargarArchivo = (idEvidencia, file, claveTipo = '', opts = {}) =>
  api.subirArchivo(idEvidencia, file, claveTipo, opts)
export const subirArchivo = cargarArchivo

export const verificarIntegridadArchivo = (idArchivo, opts) =>
  api.verificarArchivo(idArchivo, opts)
export const verificarArchivo = verificarIntegridadArchivo

export const descargarArchivo = (archivoOId, nombreOOpts = 'evidencia', opts = {}) => {
  if (archivoOId && typeof archivoOId === 'object') {
    const opciones = typeof nombreOOpts === 'object' ? nombreOOpts : opts
    return descargarArchivoCliente(archivoOId, opciones)
  }
  const nombreFallback = typeof nombreOOpts === 'string' ? nombreOOpts : 'evidencia'
  const opciones = typeof nombreOOpts === 'object' ? nombreOOpts : opts
  return descargarArchivoCliente(
    { id_archivo: archivoOId, nombre_original: nombreFallback },
    opciones,
  )
}

// Relaciones y grafo
export const relacionarEvidencias = (idEvidencia, payload, opts) =>
  api.relacionar(idEvidencia, payload, opts)
export const crearRelacion = relacionarEvidencias

export const quitarRelacion = (idRelacion, motivo, opts) =>
  api.bajaRelacion(idRelacion, motivo, opts)
export const bajaRelacion = quitarRelacion

export const obtenerGrafoCaso = (idCaso, opts) => api.grafo(idCaso, opts)
export const obtenerGrafo = obtenerGrafoCaso

// Etiquetas
export const etiquetarEvidencia = (idEvidencia, payload, opts) =>
  api.etiquetar(idEvidencia, payload, opts)
export const asignarEtiqueta = etiquetarEvidencia

export const quitarEtiqueta = (idEvidencia, idEtiqueta, opts) =>
  api.quitarEtiqueta(idEvidencia, idEtiqueta, opts)
export const eliminarEtiqueta = quitarEtiqueta

const capturistaApi = {
  obtenerPerfilInstitucional,
  obtenerPerfil,
  listarCasosAsignados,
  obtenerCasosAsignados,
  listarTiposEntidad,
  obtenerTiposEntidad,
  listarTiposRelacion,
  obtenerTiposRelacion,
  listarEtiquetas,
  obtenerEtiquetas,
  obtenerResumenCaso,
  obtenerEstadisticas,
  buscarEvidencias,
  listarEvidencias,
  registrarEvidencia,
  crearEvidencia,
  consultarEvidencia,
  obtenerEvidencia,
  modificarEvidencia,
  actualizarEvidencia,
  darDeBajaEvidencia,
  bajaEvidencia,
  consultarCustodia,
  obtenerCustodia,
  cargarArchivo,
  subirArchivo,
  verificarIntegridadArchivo,
  verificarArchivo,
  descargarArchivo,
  relacionarEvidencias,
  crearRelacion,
  quitarRelacion,
  bajaRelacion,
  obtenerGrafoCaso,
  obtenerGrafo,
  etiquetarEvidencia,
  asignarEtiqueta,
  quitarEtiqueta,
  eliminarEtiqueta,
}

export default capturistaApi
