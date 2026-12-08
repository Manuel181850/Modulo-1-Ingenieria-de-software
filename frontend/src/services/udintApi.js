import { ROLE_DEFAULT_AREAS, getShortUserName } from '../data/mockUdintData';

const DEFAULT_API_BASE_URL = 'http://localhost:8000';
const DEFAULT_TIMEOUT_MS = 4000;
const AUTH_TOKEN_KEYS = ['token', 'access_token', 'udint_token'];

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  DEFAULT_API_BASE_URL
).replace(/\/$/, '');

export class ApiError extends Error {
  constructor(
    message,
    { status = 0, detail = '', isNetworkError = false } = {}
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    this.isNetworkError = isNetworkError;
  }
}

export function getAuthToken() {
  if (import.meta.env.VITE_API_TOKEN) {
    return import.meta.env.VITE_API_TOKEN;
  }
  try {
    for (const key of AUTH_TOKEN_KEYS) {
      const value = window.localStorage.getItem(key);
      if (value && value.trim()) {
        return value.trim();
      }
    }
  } catch {
    // localStorage no disponible
  }
  try {
    for (const key of AUTH_TOKEN_KEYS) {
      const value = window.sessionStorage.getItem(key);
      if (value && value.trim()) {
        return value.trim();
      }
    }
  } catch {
    // sessionStorage no disponible
  }
  return '';
}

function extractErrorDetail(parsedPayload, status) {
  const rawDetail = parsedPayload?.detail;
  if (typeof rawDetail === 'string' && rawDetail.trim()) {
    return rawDetail.trim();
  }
  if (Array.isArray(rawDetail) && rawDetail.length > 0) {
    const messages = rawDetail
      .map((item) => {
        if (typeof item === 'string') {
          return item;
        }
        const field = Array.isArray(item?.loc)
          ? item.loc[item.loc.length - 1]
          : '';
        return field ? `${field}: ${item.msg}` : item?.msg || '';
      })
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join(' | ');
    }
  }
  if (typeof parsedPayload?.mensaje === 'string' && parsedPayload.mensaje.trim()) {
    return parsedPayload.mensaje.trim();
  }
  if (typeof parsedPayload?.error === 'string' && parsedPayload.error.trim()) {
    return parsedPayload.error.trim();
  }
  return `Error HTTP ${status}`;
}

function unwrapResponseData(payload) {
  if (
    payload &&
    typeof payload === 'object' &&
    payload.ok === true &&
    'data' in payload &&
    !('total' in payload)
  ) {
    return payload.data;
  }
  return payload;
}

async function apiRequest(
  path,
  { method = 'GET', query, body, timeoutMs = DEFAULT_TIMEOUT_MS } = {}
) {
  const url = new URL(`${API_BASE_URL}${path}`);

  if (query) {
    Object.entries(query).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') {
        url.searchParams.set(key, String(value));
      }
    });
  }

  const headers = {
    Accept: 'application/json',
  };

  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }

  const token = getAuthToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url.toString(), {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    if (response.status === 204) {
      return null;
    }

    const contentType = response.headers.get('content-type') || '';
    const parsedPayload = contentType.includes('application/json')
      ? await response.json()
      : null;

    if (!response.ok) {
      const detail = extractErrorDetail(parsedPayload, response.status);
      throw new ApiError(detail, {
        status: response.status,
        detail,
        isNetworkError: false,
      });
    }

    return unwrapResponseData(parsedPayload);
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    throw new ApiError('No se pudo conectar con el servidor backend.', {
      status: 0,
      detail: error?.message || 'Error de red',
      isNetworkError: true,
    });
  } finally {
    window.clearTimeout(timeoutId);
  }
}

// GET /health
export function checkBackendHealth() {
  return apiRequest('/health', { timeoutMs: 2500 });
}

// GET /api/v1/casos
export function listarCasos({
  page = 1,
  limit = 10,
  estatus,
  prioridad,
  categoria_delito,
  id_usuario,
} = {}) {
  return apiRequest('/api/v1/casos', {
    query: { page, limit, estatus, prioridad, categoria_delito, id_usuario },
  });
}

// GET /api/v1/casos/{numero_caso}
export function obtenerCasoPorFolio(numeroCaso) {
  return apiRequest(`/api/v1/casos/${encodeURIComponent(numeroCaso)}`);
}

// POST /api/v1/casos
export function crearCaso(payload) {
  return apiRequest('/api/v1/casos', {
    method: 'POST',
    body: {
      titulo: payload.titulo,
      descripcion: payload.descripcion,
      entidad_afectada: payload.entidad_afectada || null,
      categoria_delito: payload.categoria_delito,
      prioridad: payload.prioridad,
    },
  });
}

// PATCH /api/v1/casos/{id_caso}/estatus
export function actualizarEstatusCaso(
  idCaso,
  { estatus_nuevo, motivo_cambio }
) {
  return apiRequest(`/api/v1/casos/${idCaso}/estatus`, {
    method: 'PATCH',
    body: { estatus_nuevo, motivo_cambio },
  });
}

// POST /api/v1/casos/{id_caso}/asignaciones
export function asignarUsuarioCaso(idCaso, { id_usuario, rol_en_caso }) {
  return apiRequest(`/api/v1/casos/${idCaso}/asignaciones`, {
    method: 'POST',
    body: { id_usuario, rol_en_caso },
  });
}

// DELETE /api/v1/casos/{id_caso}/asignaciones/{id_usuario}
export function desasignarUsuarioCaso(idCaso, idUsuario) {
  return apiRequest(`/api/v1/casos/${idCaso}/asignaciones/${idUsuario}`, {
    method: 'DELETE',
  });
}

// GET /api/v1/admin/timeline
export function obtenerTimeline({
  page = 1,
  limit = 50,
  tipo_evento,
  id_usuario,
} = {}) {
  return apiRequest('/api/v1/admin/timeline', {
    query: { page, limit, tipo_evento, id_usuario },
  });
}

// GET /api/v1/admin/consulta-general
export function consultaGeneral({
  q,
  estatus,
  fecha_inicio,
  fecha_fin,
  page = 1,
  limit = 24,
} = {}) {
  return apiRequest('/api/v1/admin/consulta-general', {
    query: { q, estatus, fecha_inicio, fecha_fin, page, limit },
  });
}

// GET /api/v1/admin/indicadores
export function obtenerIndicadores() {
  return apiRequest('/api/v1/admin/indicadores');
}

// GET /api/v1/auth/usuarios (Equipo 2)
export function listarUsuarios({ activo, rol } = {}) {
  return apiRequest('/api/v1/auth/usuarios', {
    query: {
      activo: typeof activo === 'boolean' ? String(activo) : undefined,
      rol,
    },
  });
}

// POST /api/v1/auth/usuarios (Equipo 2)
export function crearUsuarioApi({ usuario, nombre, correo, password, rol }) {
  return apiRequest('/api/v1/auth/usuarios', {
    method: 'POST',
    body: {
      usuario,
      nombre,
      correo: correo || null,
      password,
      rol,
    },
  });
}

// PATCH /api/v1/auth/usuarios/{id_usuario}/rol (Equipo 2)
export function cambiarRolUsuarioApi(idUsuario, rol) {
  return apiRequest(`/api/v1/auth/usuarios/${idUsuario}/rol`, {
    method: 'PATCH',
    body: { rol },
  });
}

// DELETE /api/v1/auth/usuarios/{id_usuario} (Equipo 2 - baja lógica)
export function darBajaUsuarioApi(idUsuario) {
  return apiRequest(`/api/v1/auth/usuarios/${idUsuario}`, {
    method: 'DELETE',
  });
}

// POST /api/v1/notificaciones/mensajes (Equipo 2)
export function crearNotificacionApi({ id_usuario, titulo, mensaje }) {
  return apiRequest('/api/v1/notificaciones/mensajes', {
    method: 'POST',
    body: {
      id_usuario,
      titulo: String(titulo).trim().slice(0, 150),
      mensaje: String(mensaje).trim().slice(0, 2000),
    },
  });
}

export function formatIsoToLogTimestamp(isoString) {
  if (!isoString) {
    return '';
  }
  if (/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(isoString)) {
    return isoString;
  }
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return isoString;
  }
  const pad = (num) => String(num).padStart(2, '0');
  return `${parsed.getFullYear()}-${pad(parsed.getMonth() + 1)}-${pad(parsed.getDate())} ${pad(parsed.getHours())}:${pad(parsed.getMinutes())}:${pad(parsed.getSeconds())}`;
}

export function normalizeBackendUsuario(userApi) {
  const nombreCompleto = (
    userApi.nombre ||
    userApi.nombre_completo ||
    userApi.usuario ||
    `Usuario #${userApi.id_usuario}`
  ).trim();
  const rol = String(userApi.rol || 'CONSULTOR').toUpperCase();
  return {
    id_usuario: Number(userApi.id_usuario),
    usuario: userApi.usuario || '',
    nombre_completo: nombreCompleto,
    nombre_corto: getShortUserName(nombreCompleto),
    correo: userApi.correo || '',
    rol,
    area: ROLE_DEFAULT_AREAS[rol] || 'Unidad UDINT',
    activo: userApi.activo ?? true,
    ultimo_acceso: userApi.ultimo_acceso ?? null,
    creado_en: userApi.creado_en ?? null,
  };
}

export function normalizeResumenEvidencias(rawResumen) {
  if (!rawResumen) {
    return [];
  }
  if (Array.isArray(rawResumen)) {
    return rawResumen
      .map((item) => ({
        tipo: String(item.tipo || item.tipo_entidad || item.clave || item.nombre || '')
          .trim()
          .toUpperCase(),
        total: Number(item.total ?? item.cantidad ?? item.count ?? 0),
      }))
      .filter((item) => item.tipo && item.total > 0);
  }
  if (typeof rawResumen === 'object') {
    return Object.entries(rawResumen)
      .map(([tipo, total]) => ({
        tipo: String(tipo).trim().toUpperCase(),
        total: Number(total ?? 0),
      }))
      .filter((item) => item.tipo && item.total > 0);
  }
  return [];
}

export function normalizeBackendCaso(
  casoApi,
  existingCaso = null,
  { isDetail = false } = {}
) {
  const hasDetailPayload =
    isDetail ||
    'asignaciones' in casoApi ||
    'asignados' in casoApi ||
    'descripcion' in casoApi;

  const rawAsignaciones =
    casoApi.asignaciones ||
    casoApi.asignados ||
    existingCaso?.asignaciones ||
    [];
  const asignaciones = rawAsignaciones.map((asig) => ({
    ...asig,
    activo: asig.activo ?? true,
  }));

  const rawResumen =
    casoApi.resumen_evidencias ??
    casoApi.evidencias_resumen ??
    existingCaso?.resumen_evidencias ??
    null;

  const hasEvidenciasCount =
    casoApi.evidencias_count !== undefined && casoApi.evidencias_count !== null;
  const hasTotalEvidencias =
    casoApi.total_evidencias !== undefined && casoApi.total_evidencias !== null;

  return {
    id_caso: casoApi.id_caso,
    numero_caso: casoApi.numero_caso,
    titulo: casoApi.titulo,
    descripcion:
      casoApi.descripcion ??
      existingCaso?.descripcion ??
      'Sin descripción registrada.',
    entidad_afectada:
      casoApi.entidad_afectada ?? existingCaso?.entidad_afectada ?? null,
    categoria_delito: casoApi.categoria_delito,
    prioridad: casoApi.prioridad,
    estatus: casoApi.estatus,
    fecha_apertura: casoApi.fecha_apertura,
    fecha_cierre: casoApi.fecha_cierre ?? null,
    id_usuario_creador: casoApi.id_usuario_creador ?? 1,
    fecha_ultima_modificacion:
      casoApi.fecha_ultima_modificacion ?? casoApi.fecha_apertura,
    evidencias_count: hasEvidenciasCount
      ? Number(casoApi.evidencias_count)
      : hasTotalEvidencias
        ? Number(casoApi.total_evidencias)
        : (existingCaso?.evidencias_count ?? 0),
    has_evidencias_metric:
      hasEvidenciasCount ||
      hasTotalEvidencias ||
      Boolean(existingCaso?.has_evidencias_metric),
    resumen_evidencias: normalizeResumenEvidencias(rawResumen),
    direccion_ip: casoApi.direccion_ip ?? existingCaso?.direccion_ip ?? '',
    correo_relacionado:
      casoApi.correo_relacionado ?? existingCaso?.correo_relacionado ?? '',
    asignaciones,
    historial_estatus:
      casoApi.historial_estatus ?? existingCaso?.historial_estatus ?? [],
    _isHydrated: hasDetailPayload || Boolean(existingCaso?._isHydrated),
  };
}

function findMatchingHistorialMotivo(eventoApi, linkedCaso) {
  if (eventoApi.motivo_cambio) {
    return eventoApi.motivo_cambio;
  }
  const tipo = String(eventoApi.tipo_evento || '').toUpperCase();
  if (tipo !== 'CAMBIO_ESTATUS' || !linkedCaso?.historial_estatus?.length) {
    return null;
  }

  const desc = eventoApi.descripcion || '';
  const transitionMatch = desc.match(/cambi[oó]\s+de\s+(.+?)\s+a\s+(.+)$/i);
  const eventMs = eventoApi.fecha_evento
    ? new Date(eventoApi.fecha_evento).getTime()
    : Number.NaN;

  let bestItem = null;
  let bestDiff = Number.POSITIVE_INFINITY;

  for (const item of linkedCaso.historial_estatus) {
    if (!item?.motivo_cambio) {
      continue;
    }
    if (transitionMatch) {
      const prevExpected = transitionMatch[1].trim().toUpperCase();
      const nextExpected = transitionMatch[2].trim().toUpperCase();
      const prevActual = String(item.estatus_anterior || '').toUpperCase();
      const nextActual = String(item.estatus_nuevo || '').toUpperCase();
      if (prevActual !== prevExpected || nextActual !== nextExpected) {
        continue;
      }
    }
    const itemMs = item.fecha_cambio
      ? new Date(item.fecha_cambio).getTime()
      : Number.NaN;
    if (!Number.isNaN(eventMs) && !Number.isNaN(itemMs)) {
      const diff = Math.abs(eventMs - itemMs);
      if (diff <= 15000 && diff < bestDiff) {
        bestDiff = diff;
        bestItem = item;
      }
    } else if (transitionMatch && !bestItem) {
      bestItem = item;
    }
  }

  return bestItem?.motivo_cambio || null;
}

export function normalizeBackendTimelineEvent(
  eventoApi,
  casosById,
  usuariosMap
) {
  const folioMatch = (eventoApi.descripcion || '').match(/UDINT-\d{4}-\d{4,}/);
  const linkedCaso =
    eventoApi.tabla_afectada === 'casos' && eventoApi.id_registro
      ? casosById.get(Number(eventoApi.id_registro))
      : null;

  const numeroCaso =
    folioMatch?.[0] ||
    linkedCaso?.numero_caso ||
    (eventoApi.tabla_afectada || 'SISTEMA').toUpperCase();

  const responsableUser =
    eventoApi.id_usuario != null
      ? usuariosMap.get(Number(eventoApi.id_usuario))
      : null;
  const usuarioResponsable =
    responsableUser?.correo ||
    (responsableUser?.usuario
      ? `@${responsableUser.usuario}`
      : responsableUser?.nombre_completo) ||
    (eventoApi.id_usuario != null
      ? `Usuario #${eventoApi.id_usuario}`
      : 'Sistema / Automático');

  const motivoEspecifico = findMatchingHistorialMotivo(eventoApi, linkedCaso);

  return {
    id_auditoria: eventoApi.id_auditoria,
    codigo_bitacora: `BIT-${eventoApi.id_auditoria}`,
    id_usuario: eventoApi.id_usuario ?? null,
    tipo_evento: eventoApi.tipo_evento,
    tabla_afectada: eventoApi.tabla_afectada,
    id_registro: eventoApi.id_registro ?? null,
    numero_caso: numeroCaso,
    direccion_ip: eventoApi.direccion_ip || 'N/D',
    fecha_evento: formatIsoToLogTimestamp(eventoApi.fecha_evento),
    accion: eventoApi.descripcion || eventoApi.tipo_evento,
    justificacion:
      motivoEspecifico ||
      eventoApi.descripcion ||
      'Evento registrado en bitácora del servidor.',
    usuario_responsable: usuarioResponsable,
  };
}
