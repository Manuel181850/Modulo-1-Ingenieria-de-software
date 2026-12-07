import { BrowserRouter, Routes, Route, Navigate, NavLink } from 'react-router-dom';
import AdminPage from './modules/admin/AdminPage';
import CapturistaPage from './modules/capturas/CapturistaPage';
import ConsultorPage from './modules/consultor/ConsultorPage';
import HerramientasPage from './modules/herramientas/HerramientasPage';
import ReportesPage from './modules/reportes/ReportesPage';
import IaPage from './modules/ia/IaPage';
import LoginPage from './modules/login/LoginPage';
import AlexaPage from './modules/alexa/AlexaPage';

const ModuloPendiente = ({ equipo, titulo }) => (
  <div className="max-w-4xl mx-auto mt-10 p-6 bg-slate-900 border border-slate-800 rounded-lg text-slate-200">
    <h2 className="text-lg font-semibold text-cyan-400 mb-1">{titulo}</h2>
    <p className="text-sm text-slate-400">
      Espacio reservado para el <strong>Equipo {equipo}</strong>. Montar componente en{' '}
      <code className="text-slate-300">frontend/src/modules/</code>.
    </p>
  </div>
);

function NavbarGlobal() {
  const linkClass = ({ isActive }) =>
    `px-3 py-1.5 rounded-md text-xs font-semibold transition ${
      isActive
        ? 'bg-cyan-600 text-white'
        : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800'
    }`;

  return (
    <header className="sticky top-0 z-40 bg-slate-950/95 backdrop-blur border-b border-slate-800 px-6 py-2.5">
      <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
        <span className="text-xs font-mono font-bold tracking-wider text-cyan-400">
          UDINT // PLATAFORMA OSINT
        </span>
        <nav className="flex flex-wrap items-center gap-1.5">
          <NavLink to="/admin" className={linkClass}>
            Admin y Casos
          </NavLink>
          <NavLink to="/capturista" className={linkClass}>
            Capturista
          </NavLink>
          <NavLink to="/herramientas" className={linkClass}>
            Herramientas
          </NavLink>
          <NavLink to="/consultor" className={linkClass}>
            Consultor
          </NavLink>
          <NavLink to="/reportes" className={linkClass}>
            Reportes
          </NavLink>
          <NavLink to="/ia" className={linkClass}>
            Asistente IA
          </NavLink>
          <NavLink to="/alexa" className={linkClass}>
            Alexa
          </NavLink>
          <NavLink to="/login" className={linkClass}>
            Login
          </NavLink>
        </nav>
      </div>
    </header>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-950 text-slate-100">
        <NavbarGlobal />
        <main>
          <Routes>
            <Route path="/" element={<Navigate to="/admin" replace />} />
            <Route path="/admin/*" element={<AdminPage />} />
            <Route path="/herramientas" element={<HerramientasPage />} />
            <Route path="/reportes" element={<ReportesPage />} />
            <Route path="/capturista" element={<CapturistaPage />} />
            <Route
              path="/consultor"
              element={<ModuloPendiente equipo="7" titulo="Módulo Consultor (Solo Lectura)" />}
            />
            <Route
              path="/capturista"
              element={<ModuloPendiente equipo="4 y 5" titulo="Módulo Capturista y Plantillas OSINT" />}
            />
            <Route path="/consultor" element={<ConsultorPage />} />
            <Route path="/ia" element={<IaPage />} />
            <Route path="/alexa" element={<AlexaPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="*" element={<Navigate to="/admin" replace />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
