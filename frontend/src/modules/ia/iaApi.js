// Contrato real: backend/app/routers/ia.py (PR #19, fusionado a main).
// Si el backend cambia de host, editar VITE_API_BASE_URL en frontend/.env.
const API_BASE = (import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '');

export async function consultarAgente({ pregunta, idCaso, signal }) {
  const token = typeof window !== 'undefined' ? window.localStorage.getItem('udint_token') : '';
  const body = {
    pregunta: pregunta.trim(),
    id_caso: idCaso === '' || idCaso === null ? null : Number(idCaso),
    id_usuario: null, // La autenticación todavía no integra el ID de usuario.
    canal: 'WEB',
  };
  const response = await fetch(`${API_BASE}/api/v1/ia/consultar`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
    signal,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    let detail = data?.detail || data?.mensaje || `Error HTTP ${response.status}`;
    if (Array.isArray(detail)) detail = detail.map((x) => x.msg || 'Error de validación').join('; ');
    throw new Error(typeof detail === 'string' ? detail : 'No se pudo procesar la consulta.');
  }
  if (!data || typeof data.respuesta !== 'string' || !Array.isArray(data.citas)) {
    throw new Error('El servidor devolvió una respuesta con formato inesperado.');
  }
  return data; // respuesta, citas, sin_informacion, id_mensaje
}
