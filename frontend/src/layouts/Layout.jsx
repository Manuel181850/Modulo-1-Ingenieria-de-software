// Portal común del Equipo 2: barra lateral + barra superior con menú según el rol (RF-02.06)

import { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { Home, Bell, ScrollText, Key, LogOut, Menu, X } from 'lucide-react';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// roles: null = todos los roles autenticados.
const OPCIONES_MENU = [
  { ruta: '/', etiqueta: 'Inicio', icono: Home, roles: null, exacta: true },
  { ruta: '/notificaciones', etiqueta: 'Notificaciones', icono: Bell, roles: null },
  { ruta: '/bitacora', etiqueta: 'Bitácora', icono: ScrollText, roles: ['ADMINISTRADOR'] },
  { ruta: '/credenciales', etiqueta: 'API Keys', icono: Key, roles: ['ADMINISTRADOR'] },
];

function obtenerUsuarioGuardado() {
  try {
    const guardado = localStorage.getItem('usuario_actual');
    return guardado ? JSON.parse(guardado) : null;
  } catch {
    return null;
  }
}

function Layout() {
  const [usuario, setUsuario] = useState(obtenerUsuarioGuardado);
  const navigate = useNavigate();
  const [menuAbierto, setMenuAbierto] = useState(false);

  const opciones = OPCIONES_MENU.filter(
    (opcion) => opcion.roles === null || opcion.roles.includes(usuario?.rol)
  );

  const salir = async () => {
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
      setUsuario(null);
      navigate('/login', { replace: true });
    }
  };

  const claseEnlace = ({ isActive }) =>
    [
      'flex items-center gap-3 rounded-md px-3 py-2 text-sm',
      isActive
        ? 'bg-slate-800 text-slate-100'
        : 'text-slate-400 hover:bg-slate-800 hover:text-slate-100',
    ].join(' ');

  return (
    <div className='min-h-screen bg-slate-950 font-sans text-slate-100'>
      {/* Fondo oscuro al abrir el menú en celular */}
      {menuAbierto && (
        <div
          className='fixed inset-0 z-30 bg-black/60 md:hidden'
          onClick={() => setMenuAbierto(false)}
        />
      )}

      {/* Barra lateral */}
      <aside
        className={[
          'fixed inset-y-0 left-0 z-40 w-64 border-r border-slate-800 bg-slate-900 p-4',
          'transform transition-transform md:translate-x-0',
          menuAbierto ? 'translate-x-0' : '-translate-x-full',
        ].join(' ')}
      >
        <div className='mb-6 flex items-center justify-between'>
          <span className='text-lg font-semibold'>UDINT</span>
          <button
            type='button'
            className='rounded-md p-1 text-slate-400 hover:text-slate-100 md:hidden'
            onClick={() => setMenuAbierto(false)}
            aria-label='Cerrar menú'
          >
            <X className='h-5 w-5' />
          </button>
        </div>

        <nav className='flex flex-col gap-1'>
          {opciones.map(({ ruta, etiqueta, icono: Icono, exacta }) => (
            <NavLink
              key={ruta}
              to={ruta}
              end={exacta}
              className={claseEnlace}
              onClick={() => setMenuAbierto(false)}
            >
              <Icono className='h-5 w-5' />
              {etiqueta}
            </NavLink>
          ))}
        </nav>
      </aside>

      {/* Contenido */}
      <div className='md:pl-64'>
        <header className='flex items-center justify-between border-b border-slate-800 bg-slate-900 px-4 py-3'>
          <button
            type='button'
            className='rounded-md p-1 text-slate-400 hover:text-slate-100 md:hidden'
            onClick={() => setMenuAbierto(true)}
            aria-label='Abrir menú'
          >
            <Menu className='h-5 w-5' />
          </button>

          <div className='ml-auto flex items-center gap-4'>
            <div className='text-right'>
              <p className='font-mono text-sm text-slate-100'>
                {usuario?.correo || usuario?.usuario || 'Sin sesión'}
              </p>
              <p className='text-xs text-slate-400'>{usuario?.rol || '—'}</p>
            </div>
            <button
              type='button'
              onClick={salir}
              className='flex items-center gap-2 rounded-md bg-cyan-600 px-3 py-2 text-sm font-medium text-white hover:bg-cyan-500'
            >
              <LogOut className='h-4 w-4' />
              Salir
            </button>
          </div>
        </header>

        <main className='p-4 md:p-6'>
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export default Layout;
