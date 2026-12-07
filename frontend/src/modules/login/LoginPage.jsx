import {
  Eye,
  EyeOff,
  Fingerprint,
  LoaderCircle,
  Lock,
  LogIn,
  LogOut,
  ShieldCheck,
  ShieldHalf,
  TriangleAlert,
  User,
} from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const CARACTERISTICAS = [
  { icono: Lock, texto: 'Contraseñas protegidas con Argon2' },
  { icono: Fingerprint, texto: 'Permisos por rol validados en el servidor' },
  { icono: ShieldCheck, texto: 'Bloqueo automático ante intentos fallidos' },
];

const campo =
  'w-full rounded-md border border-slate-800 bg-slate-900 py-2.5 pl-10 text-sm text-slate-100 placeholder:text-slate-600 outline-none transition focus:border-cyan-500 focus:ring-2 focus:ring-cyan-500/20';

const cuadricula = {
  backgroundImage:
    'linear-gradient(to right, rgb(30 41 59 / 0.5) 1px, transparent 1px), linear-gradient(to bottom, rgb(30 41 59 / 0.5) 1px, transparent 1px)',
  backgroundSize: '44px 44px',
};

const RUTA_POR_ROL = {
  ADMINISTRADOR: '/admin',
  CAPTURISTA: '/capturista',
  CONSULTOR: '/consultor',
};

function LogoUdint({ className = '' }) {
  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-cyan-500/10 ring-1 ring-cyan-500/40">
        <ShieldHalf className="h-5 w-5 text-cyan-400" />
      </div>
      <div>
        <p className="font-semibold leading-tight tracking-wide text-slate-100">
          UDINT
        </p>
        <p className="text-xs text-slate-400">Unidad de Delitos Informáticos</p>
      </div>
    </div>
  );
}

export default function LoginPage() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ usuario: '', password: '' });
  const [verPassword, setVerPassword] = useState(false);
  const [error, setError] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [sesionActiva, setSesionActiva] = useState(() => {
    try {
      const guardado = localStorage.getItem('usuario_actual');
      return guardado ? JSON.parse(guardado) : null;
    } catch {
      return null;
    }
  });

  const cambiar = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function enviar(e) {
    e.preventDefault();
    setError('');
    setEnviando(true);
    try {
      const res = await fetch(`${API_URL}/api/v1/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      });
      const json = await res.json().catch(() => null);
      if (!res.ok || !json?.ok) {
        throw new Error(
          json?.mensaje || json?.detail || 'Usuario o contraseña incorrectos'
        );
      }

      const token = json.data.token || json.data.access_token;
      const usuario = json.data.usuario;
      localStorage.setItem('token', token);
      sessionStorage.setItem('token', token);
      localStorage.setItem('usuario_actual', JSON.stringify(usuario));
      setSesionActiva(usuario);

      const destino = RUTA_POR_ROL[usuario?.rol] || '/admin';
      navigate(destino);
    } catch (err) {
      setError(err.message || 'No hay conexión con el servidor');
    } finally {
      setEnviando(false);
    }
  }

  async function cerrarSesion() {
    const token =
      localStorage.getItem('token') || sessionStorage.getItem('token') || '';
    try {
      if (token) {
        await fetch(`${API_URL}/api/v1/auth/logout`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
        });
      }
    } finally {
      localStorage.removeItem('token');
      sessionStorage.removeItem('token');
      localStorage.removeItem('usuario_actual');
      setSesionActiva(null);
    }
  }

  return (
    <div className="grid min-h-[calc(100vh-3.25rem)] lg:grid-cols-2">
      <aside className="relative hidden flex-col justify-between overflow-hidden border-r border-slate-800 bg-slate-900 p-12 lg:flex">
        <div aria-hidden className="absolute inset-0" style={cuadricula} />
        <div
          aria-hidden
          className="absolute -left-40 -top-40 h-[28rem] w-[28rem] rounded-full bg-cyan-500/10 blur-3xl"
        />
        <LogoUdint className="relative" />

        <div className="relative max-w-md">
          <h2 className="text-3xl font-semibold leading-tight text-slate-100">
            Plataforma de Inteligencia de la Unidad de Delitos Informáticos
          </h2>
          <p className="mt-4 text-slate-400">
            Control y seguimiento de casos de investigación OSINT en un solo lugar.
          </p>
          <ul className="mt-8 space-y-4">
            {CARACTERISTICAS.map(({ icono: Icono, texto }) => (
              <li
                key={texto}
                className="flex items-center gap-3 text-sm text-slate-300"
              >
                <span className="flex h-8 w-8 items-center justify-center rounded-md bg-cyan-500/10 text-cyan-400">
                  <Icono className="h-4 w-4" />
                </span>
                {texto}
              </li>
            ))}
          </ul>
        </div>

        <p className="relative font-mono text-xs text-slate-500">
          UPSLP · Acceso restringido a personal autorizado
        </p>
      </aside>

      <main className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          <LogoUdint className="mb-10 lg:hidden" />

          {sesionActiva ? (
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-6 space-y-4">
              <div>
                <p className="text-xs font-mono text-cyan-400">SESIÓN ACTIVA</p>
                <h1 className="mt-1 text-xl font-semibold text-slate-100">
                  {sesionActiva.nombre}
                </h1>
                <p className="text-sm font-mono text-slate-400">
                  {sesionActiva.usuario} · {sesionActiva.rol}
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() =>
                    navigate(RUTA_POR_ROL[sesionActiva.rol] || '/admin')
                  }
                  className="flex-1 rounded-md bg-cyan-600 py-2 text-sm font-medium text-white transition hover:bg-cyan-500"
                >
                  Ir a mi módulo
                </button>
                <button
                  type="button"
                  onClick={cerrarSesion}
                  className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-slate-100 transition hover:bg-slate-700"
                >
                  <LogOut className="h-4 w-4" />
                  Salir
                </button>
              </div>
            </div>
          ) : (
            <>
              <h1 className="text-2xl font-semibold text-slate-100">
                Iniciar sesión
              </h1>
              <p className="mt-1 text-sm text-slate-400">
                Ingresa tus credenciales para continuar.
              </p>

              <form onSubmit={enviar} className="mt-8 space-y-5">
                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium text-slate-300">
                    Usuario
                  </span>
                  <div className="relative">
                    <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                    <input
                      name="usuario"
                      value={form.usuario}
                      onChange={cambiar}
                      autoComplete="username"
                      autoFocus
                      required
                      placeholder="Tu usuario"
                      className={`${campo} pr-3 font-mono`}
                    />
                  </div>
                </label>

                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium text-slate-300">
                    Contraseña
                  </span>
                  <div className="relative">
                    <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                    <input
                      name="password"
                      type={verPassword ? 'text' : 'password'}
                      value={form.password}
                      onChange={cambiar}
                      autoComplete="current-password"
                      required
                      placeholder="••••••••••"
                      className={`${campo} pr-11`}
                    />
                    <button
                      type="button"
                      onClick={() => setVerPassword(!verPassword)}
                      aria-label={
                        verPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'
                      }
                      className="absolute right-1.5 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-slate-500 transition hover:text-slate-200"
                    >
                      {verPassword ? (
                        <EyeOff className="h-4 w-4" />
                      ) : (
                        <Eye className="h-4 w-4" />
                      )}
                    </button>
                  </div>
                </label>

                {error && (
                  <div
                    role="alert"
                    className="flex items-start gap-2 rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-2.5 text-sm text-rose-300"
                  >
                    <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
                    {error}
                  </div>
                )}

                <button
                  type="submit"
                  disabled={enviando}
                  className="flex w-full items-center justify-center gap-2 rounded-md bg-cyan-600 py-2.5 text-sm font-medium text-white transition hover:bg-cyan-500 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {enviando ? (
                    <LoaderCircle className="h-4 w-4 animate-spin" />
                  ) : (
                    <LogIn className="h-4 w-4" />
                  )}
                  {enviando ? 'Verificando...' : 'Entrar'}
                </button>
              </form>

              <p className="mt-8 text-center text-xs text-slate-500">
                ¿Problemas para entrar? Contacta al administrador de la plataforma.
              </p>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
