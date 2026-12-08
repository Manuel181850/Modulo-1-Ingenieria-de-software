import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Clock,
  RefreshCw,
  Search,
  ShieldCheck,
} from 'lucide-react';

const API_BASE_DEFAULT =
  import.meta.env.VITE_API_URL || 'http://localhost:8000';

const OPCIONES_EVENTO = [
  { valor: '', etiqueta: 'Todos los eventos' },
  { valor: 'LOGIN_EXITOSO', etiqueta: 'Inicio de sesión' },
  { valor: 'LOGIN_FALLIDO', etiqueta: 'Intentos fallidos' },
  { valor: 'LOGOUT', etiqueta: 'Cierre de sesión' },
  { valor: 'USUARIO_CREADO', etiqueta: 'Alta de usuario' },
  { valor: 'ROL_ACTUALIZADO', etiqueta: 'Cambio de rol' },
  { valor: 'PASSWORD_RESTABLECIDO', etiqueta: 'Restablecer contraseña' },
  { valor: 'USUARIO_BAJA', etiqueta: 'Baja lógica' },
];

function obtenerEstilosEvento(evento) {
  const texto = (evento || '').toUpperCase();
  if (texto.includes('FALLIDO') || texto.includes('BAJA')) {
    return 'bg-red-950/70 text-red-300 border-red-800/80';
  }
  if (texto.includes('EXITOSO') || texto.includes('CREADO')) {
    return 'bg-emerald-950/70 text-emerald-300 border-emerald-800/80';
  }
  if (texto.includes('ROL') || texto.includes('PASSWORD')) {
    return 'bg-amber-950/70 text-amber-300 border-amber-800/80';
  }
  return 'bg-slate-800 text-slate-300 border-slate-700';
}

function formatearFecha(isoString) {
  if (!isoString) return '—';
  const fecha = new Date(isoString);
  if (Number.isNaN(fecha.getTime())) return isoString;
  return new Intl.DateTimeFormat('es-MX', {
    dateStyle: 'short',
    timeStyle: 'medium',
  }).format(fecha);
}

export default function Bitacora({
  token,
  apiBaseUrl = API_BASE_DEFAULT,
}) {
  const [registros, setRegistros] = useState([]);
  const [filtroUsuario, setFiltroUsuario] = useState('');
  const [filtroEvento, setFiltroEvento] = useState('');
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');

  const cargarBitacora = useCallback(async () => {
    setCargando(true);
    setError('');

    const jwt =
      token ||
      localStorage.getItem('token') ||
      localStorage.getItem('access_token') ||
      '';

    const params = new URLSearchParams({ limite: '100' });
    if (filtroUsuario.trim()) {
      params.set('usuario', filtroUsuario.trim());
    }
    if (filtroEvento) {
      params.set('evento', filtroEvento);
    }

    try {
      const respuesta = await fetch(
        `${apiBaseUrl}/api/v1/auth/bitacora?${params.toString()}`,
        {
          headers: {
            Authorization: `Bearer ${jwt}`,
          },
        }
      );

      const cuerpo = await respuesta.json().catch(() => null);

      if (!respuesta.ok || !cuerpo?.ok) {
        throw new Error(
          cuerpo?.mensaje || 'No fue posible consultar la bitácora.'
        );
      }

      setRegistros(Array.isArray(cuerpo.data) ? cuerpo.data : []);
    } catch (err) {
      setError(err.message || 'Error de conexión con el servidor.');
      setRegistros([]);
    } finally {
      setCargando(false);
    }
  }, [apiBaseUrl, filtroEvento, filtroUsuario, token]);

  useEffect(() => {
    cargarBitacora();
  }, [cargarBitacora]);

  function manejarBuscar(e) {
    e.preventDefault();
    cargarBitacora();
  }

  return (
    <section className="space-y-4">
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-md bg-slate-950 border border-slate-800 text-cyan-400">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold text-slate-100">
                Bitácora de accesos
              </h1>
              <p className="text-sm text-slate-400">
                Registro de inicios, cierres de sesión, intentos fallidos y
                cambios de cuentas.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={cargarBitacora}
            disabled={cargando}
            className="inline-flex items-center justify-center gap-2 px-3.5 py-2 text-sm font-medium text-slate-100 bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 rounded-md transition-colors cursor-pointer"
          >
            <RefreshCw
              className={`w-4 h-4 ${cargando ? 'animate-spin' : ''}`}
            />
            Actualizar
          </button>
        </div>

        <form
          onSubmit={manejarBuscar}
          className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3"
        >
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={filtroUsuario}
              onChange={(e) => setFiltroUsuario(e.target.value)}
              placeholder="Filtrar por usuario..."
              className="w-full pl-9 pr-3 py-2 text-sm font-mono bg-slate-950 border border-slate-800 rounded-md text-slate-100 placeholder:text-slate-400 focus:outline-none focus:border-cyan-500"
            />
          </div>

          <select
            value={filtroEvento}
            onChange={(e) => setFiltroEvento(e.target.value)}
            className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-800 rounded-md text-slate-100 focus:outline-none focus:border-cyan-500"
          >
            {OPCIONES_EVENTO.map((op) => (
              <option key={op.valor || 'todos'} value={op.valor}>
                {op.etiqueta}
              </option>
            ))}
          </select>

          <button
            type="submit"
            className="inline-flex items-center justify-center gap-2 px-4 py-2 text-sm font-medium text-slate-100 bg-cyan-600 hover:bg-cyan-500 rounded-md transition-colors cursor-pointer"
          >
            <Search className="w-4 h-4" />
            Filtrar registros
          </button>
        </form>
      </div>

      {error && (
        <div className="bg-red-950/50 border border-red-800 rounded-lg p-4 flex items-center gap-3 text-sm text-red-200">
          <AlertCircle className="w-5 h-5 text-red-400 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="bg-slate-900 border border-slate-800 rounded-lg overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-800 flex items-center justify-between">
          <span className="text-sm font-medium text-slate-100">
            Eventos registrados
          </span>
          <span className="text-xs text-slate-400">
            {registros.length} resultado{registros.length === 1 ? '' : 's'}
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-800 bg-slate-950/60 text-xs uppercase tracking-wider text-slate-400">
                <th className="py-3 px-4">ID</th>
                <th className="py-3 px-4">ID Usuario</th>
                <th className="py-3 px-4">Usuario</th>
                <th className="py-3 px-4">Evento</th>
                <th className="py-3 px-4">Fecha</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 text-sm">
              {cargando ? (
                <tr>
                  <td
                    colSpan={5}
                    className="py-10 px-4 text-center text-slate-400"
                  >
                    Cargando registros de bitácora...
                  </td>
                </tr>
              ) : registros.length === 0 ? (
                <tr>
                  <td
                    colSpan={5}
                    className="py-10 px-4 text-center text-slate-400"
                  >
                    No hay eventos que coincidan con el filtro actual.
                  </td>
                </tr>
              ) : (
                registros.map((item) => (
                  <tr
                    key={item.id_bitacora}
                    className="hover:bg-slate-800/40 transition-colors"
                  >
                    <td className="py-3 px-4 font-mono text-xs text-slate-400">
                      #{item.id_bitacora}
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-400">
                      {item.id_usuario ?? '—'}
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-100">
                      {item.usuario}
                    </td>
                    <td className="py-3 px-4">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-medium border ${obtenerEstilosEvento(
                          item.evento
                        )}`}
                      >
                        {item.evento}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-slate-400 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1.5 font-mono text-xs">
                        <Clock className="w-3.5 h-3.5 text-slate-500" />
                        {formatearFecha(item.fecha)}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
