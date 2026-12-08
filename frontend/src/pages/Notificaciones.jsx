import { useEffect, useState } from 'react';
import { Bell, Check, CheckCheck, RefreshCw } from 'lucide-react';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export default function Notificaciones() {
  const [notificaciones, setNotificaciones] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');

  const obtenerToken = () => localStorage.getItem('token') || '';

  const cargarNotificaciones = async () => {
    setCargando(true);
    setError('');
    try {
      const resp = await fetch(`${API_URL}/api/v1/notificaciones/mensajes`, {
        headers: {
          Authorization: `Bearer ${obtenerToken()}`,
        },
      });
      const json = await resp.json();
      if (!resp.ok || !json.ok) {
        throw new Error(json.mensaje || 'Error al cargar notificaciones');
      }
      setNotificaciones(json.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  };

  const marcarComoLeida = async (idNotificacion) => {
    try {
      const resp = await fetch(
        `${API_URL}/api/v1/notificaciones/mensajes/${idNotificacion}/leida`,
        {
          method: 'PATCH',
          headers: {
            Authorization: `Bearer ${obtenerToken()}`,
          },
        }
      );
      const json = await resp.json();
      if (!resp.ok || !json.ok) {
        throw new Error(json.mensaje || 'No se pudo actualizar el aviso');
      }
      setNotificaciones((prev) =>
        prev.map((item) =>
          item.id_notificacion === idNotificacion
            ? { ...item, leida: true }
            : item
        )
      );
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    cargarNotificaciones();
  }, []);

  const sinLeer = notificaciones.filter((n) => !n.leida).length;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between bg-slate-900 border border-slate-800 rounded-lg p-5">
        <div className="flex items-center gap-3">
          <Bell className="w-5 h-5 text-cyan-500" />
          <div>
            <h2 className="text-lg font-semibold text-slate-100">
              Notificaciones
            </h2>
            <p className="text-sm text-slate-400">
              Tienes {sinLeer}{' '}
              {sinLeer === 1 ? 'aviso sin leer' : 'avisos sin leer'}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={cargarNotificaciones}
          className="inline-flex items-center gap-2 px-3 py-2 text-sm font-medium rounded-md bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700 transition"
        >
          <RefreshCw className="w-4 h-4" />
          Actualizar
        </button>
      </div>

      {error && (
        <div className="bg-red-950/60 border border-red-800 text-red-200 text-sm rounded-lg p-4">
          {error}
        </div>
      )}

      {cargando ? (
        <div className="bg-slate-900 border border-slate-800 rounded-lg p-8 text-center text-slate-400 text-sm">
          Cargando avisos...
        </div>
      ) : notificaciones.length === 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-lg p-8 text-center text-slate-400 text-sm">
          No tienes notificaciones registradas.
        </div>
      ) : (
        <div className="space-y-3">
          {notificaciones.map((item) => (
            <div
              key={item.id_notificacion}
              className={`bg-slate-900 border rounded-lg p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 transition ${
                item.leida
                  ? 'border-slate-800 opacity-75'
                  : 'border-cyan-800/70'
              }`}
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-100">
                    {item.titulo}
                  </span>
                  {!item.leida && (
                    <span className="text-xs px-2 py-0.5 rounded-md bg-cyan-950 text-cyan-300 border border-cyan-800">
                      Nueva
                    </span>
                  )}
                </div>
                <p className="text-sm text-slate-400">{item.mensaje}</p>
                <p className="text-xs font-mono text-slate-500">
                  {new Date(item.creada_en).toLocaleString('es-MX')}
                </p>
              </div>

              <div className="shrink-0">
                {item.leida ? (
                  <span className="inline-flex items-center gap-1.5 text-xs text-slate-400 px-3 py-1.5">
                    <CheckCheck className="w-4 h-4 text-emerald-500" />
                    Leída
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => marcarComoLeida(item.id_notificacion)}
                    className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium text-white bg-cyan-600 hover:bg-cyan-500 rounded-md transition"
                  >
                    <Check className="w-4 h-4" />
                    Marcar como leída
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}