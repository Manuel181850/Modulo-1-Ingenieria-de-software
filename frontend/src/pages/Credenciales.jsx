import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Check,
  Copy,
  Key,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export default function Credenciales() {
  const [credenciales, setCredenciales] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');

  const [nombre, setNombre] = useState('');
  const [alcance, setAlcance] = useState('notificaciones:crear');
  const [diasExpiracion, setDiasExpiracion] = useState(30);
  const [creando, setCreando] = useState(false);

  const [claveNueva, setClaveNueva] = useState(null);
  const [copiada, setCopiada] = useState(false);

  const obtenerToken = () => localStorage.getItem('token') || '';

  const cargarCredenciales = async () => {
    setCargando(true);
    setError('');
    try {
      const resp = await fetch(`${API_URL}/api/v1/auth/credenciales`, {
        headers: {
          Authorization: `Bearer ${obtenerToken()}`,
        },
      });
      const json = await resp.json();
      if (!resp.ok || !json.ok) {
        throw new Error(json.mensaje || 'Error al cargar credenciales');
      }
      setCredenciales(json.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  };

  const crearCredencial = async (e) => {
    e.preventDefault();
    if (!nombre.trim()) return;
    setCreando(true);
    setError('');
    setClaveNueva(null);

    try {
      const resp = await fetch(`${API_URL}/api/v1/auth/credenciales`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${obtenerToken()}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          nombre: nombre.trim(),
          alcance: alcance.trim(),
          dias_expiracion: Number(diasExpiracion) || 30,
        }),
      });
      const json = await resp.json();
      if (!resp.ok || !json.ok) {
        throw new Error(json.mensaje || 'No se pudo generar la API Key');
      }
      setClaveNueva({
        nombre: json.data.nombre,
        api_key: json.data.api_key,
      });
      setNombre('');
      await cargarCredenciales();
    } catch (err) {
      setError(err.message);
    } finally {
      setCreando(false);
    }
  };

  const revocarCredencial = async (idCredencial) => {
    setError('');
    try {
      const resp = await fetch(
        `${API_URL}/api/v1/auth/credenciales/${idCredencial}`,
        {
          method: 'DELETE',
          headers: {
            Authorization: `Bearer ${obtenerToken()}`,
          },
        }
      );
      const json = await resp.json();
      if (!resp.ok || !json.ok) {
        throw new Error(json.mensaje || 'No se pudo revocar la credencial');
      }
      setCredenciales((prev) =>
        prev.map((item) =>
          item.id_credencial === idCredencial
            ? { ...item, activa: false }
            : item
        )
      );
    } catch (err) {
      setError(err.message);
    }
  };

  const copiarClave = async () => {
    if (!claveNueva?.api_key) return;
    await navigator.clipboard.writeText(claveNueva.api_key);
    setCopiada(true);
    setTimeout(() => setCopiada(false), 2000);
  };

  useEffect(() => {
    cargarCredenciales();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between bg-slate-900 border border-slate-800 rounded-lg p-5">
        <div className="flex items-center gap-3">
          <Key className="w-5 h-5 text-cyan-500" />
          <div>
            <h2 className="text-lg font-semibold text-slate-100">
              API Keys de Servicio
            </h2>
            <p className="text-sm text-slate-400">
              Credenciales para integración de módulos externos (Equipos 10 y 11)
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={cargarCredenciales}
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

      {claveNueva && (
        <div className="bg-amber-950/40 border border-amber-700 rounded-lg p-5 space-y-3">
          <div className="flex items-center gap-2 text-amber-300 font-medium text-sm">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>
              Clave generada para <strong>{claveNueva.nombre}</strong>. Cópiala
              ahora y envíala por canal privado; no se volverá a mostrar.
            </span>
          </div>
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
            <code className="flex-1 bg-slate-950 border border-slate-800 rounded-md px-3 py-2 text-sm font-mono text-cyan-300 break-all">
              {claveNueva.api_key}
            </code>
            <button
              type="button"
              onClick={copiarClave}
              className="inline-flex items-center justify-center gap-1.5 px-3 py-2 text-sm font-medium rounded-md bg-cyan-600 hover:bg-cyan-500 text-white transition shrink-0"
            >
              {copiada ? (
                <>
                  <Check className="w-4 h-4" />
                  Copiada
                </>
              ) : (
                <>
                  <Copy className="w-4 h-4" />
                  Copiar clave
                </>
              )}
            </button>
          </div>
        </div>
      )}

      <form
        onSubmit={crearCredencial}
        className="bg-slate-900 border border-slate-800 rounded-lg p-5 grid grid-cols-1 sm:grid-cols-4 gap-4 items-end"
      >
        <div className="sm:col-span-2">
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Nombre del equipo o servicio
          </label>
          <input
            type="text"
            required
            placeholder="Ej. Equipo 10 - Chatbots"
            value={nombre}
            onChange={(e) => setNombre(e.target.value)}
            className="w-full bg-slate-950 border border-slate-800 rounded-md px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-600"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Alcance
          </label>
          <input
            type="text"
            required
            value={alcance}
            onChange={(e) => setAlcance(e.target.value)}
            className="w-full bg-slate-950 border border-slate-800 rounded-md px-3 py-2 text-sm font-mono text-slate-100 focus:outline-none focus:border-cyan-600"
          />
        </div>

        <div className="flex gap-2">
          <div className="w-24">
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Días
            </label>
            <input
              type="number"
              min="1"
              max="365"
              value={diasExpiracion}
              onChange={(e) => setDiasExpiracion(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-md px-3 py-2 text-sm font-mono text-slate-100 focus:outline-none focus:border-cyan-600"
            />
          </div>

          <button
            type="submit"
            disabled={creando}
            className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 text-sm font-medium text-white bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 rounded-md transition"
          >
            <Plus className="w-4 h-4" />
            {creando ? 'Creando...' : 'Generar'}
          </button>
        </div>
      </form>

      <div className="bg-slate-900 border border-slate-800 rounded-lg overflow-hidden">
        {cargando ? (
          <div className="p-8 text-center text-slate-400 text-sm">
            Cargando credenciales...
          </div>
        ) : credenciales.length === 0 ? (
          <div className="p-8 text-center text-slate-400 text-sm">
            No hay API Keys registradas.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-800 text-xs text-slate-400 bg-slate-950/50">
                  <th className="py-3 px-4 font-medium">Servicio</th>
                  <th className="py-3 px-4 font-medium">Alcance</th>
                  <th className="py-3 px-4 font-medium">Estado</th>
                  <th className="py-3 px-4 font-medium">Expira</th>
                  <th className="py-3 px-4 font-medium text-right">Acción</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 text-sm">
                {credenciales.map((item) => (
                  <tr key={item.id_credencial} className="hover:bg-slate-800/30">
                    <td className="py-3 px-4 font-medium text-slate-100">
                      {item.nombre}
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-300">
                      {item.alcance}
                    </td>
                    <td className="py-3 px-4">
                      {item.activa ? (
                        <span className="text-xs px-2 py-0.5 rounded-md bg-emerald-950 text-emerald-300 border border-emerald-800">
                          Activa
                        </span>
                      ) : (
                        <span className="text-xs px-2 py-0.5 rounded-md bg-red-950 text-red-300 border border-red-800">
                          Revocada
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-400">
                      {item.expira_en
                        ? new Date(item.expira_en).toLocaleDateString('es-MX')
                        : 'Sin expiración'}
                    </td>
                    <td className="py-3 px-4 text-right">
                      {item.activa ? (
                        <button
                          type="button"
                          onClick={() => revocarCredencial(item.id_credencial)}
                          className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium rounded-md bg-red-950/70 hover:bg-red-900 text-red-200 border border-red-800 transition"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          Revocar
                        </button>
                      ) : (
                        <span className="text-xs text-slate-500">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}