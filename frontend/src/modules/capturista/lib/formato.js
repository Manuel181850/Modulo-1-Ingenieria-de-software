const FECHA = new Intl.DateTimeFormat('es-MX', { dateStyle: 'medium', timeStyle: 'short' })
const SOLO_FECHA = new Intl.DateTimeFormat('es-MX', { dateStyle: 'medium' })

function aFecha(valor) {
  if (!valor) return null
  // SQLite devuelve fechas sin zona; se interpretan como UTC
  const texto = /[zZ]|[+-]\d\d:?\d\d$/.test(valor) ? valor : `${valor}Z`
  const fecha = new Date(texto)
  return Number.isNaN(fecha.getTime()) ? null : fecha
}

export function fechaHora(valor) {
  const fecha = aFecha(valor)
  return fecha ? FECHA.format(fecha) : '—'
}

export function soloFecha(valor) {
  const fecha = aFecha(valor)
  return fecha ? SOLO_FECHA.format(fecha) : '—'
}

export function haceCuanto(valor) {
  const fecha = aFecha(valor)
  if (!fecha) return '—'
  const minutos = Math.round((Date.now() - fecha.getTime()) / 60000)
  if (minutos < 1) return 'hace un momento'
  if (minutos < 60) return `hace ${minutos} min`
  const horas = Math.round(minutos / 60)
  if (horas < 24) return `hace ${horas} h`
  const dias = Math.round(horas / 24)
  return dias === 1 ? 'ayer' : `hace ${dias} días`
}

export function tamano(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export function localAhora() {
  const ahora = new Date()
  ahora.setMinutes(ahora.getMinutes() - ahora.getTimezoneOffset())
  return ahora.toISOString().slice(0, 16)
}

export function localDesdeIso(valor) {
  const fecha = aFecha(valor)
  if (!fecha) return localAhora()
  fecha.setMinutes(fecha.getMinutes() - fecha.getTimezoneOffset())
  return fecha.toISOString().slice(0, 16)
}

export function isoDesdeLocal(valor) {
  return new Date(valor).toISOString()
}
