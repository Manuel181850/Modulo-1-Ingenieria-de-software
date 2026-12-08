import { useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  WifiOff,
} from 'lucide-react';
import { NAVIGATION_TABS } from '../../data/mockUdintData';
import { useUdintAdmin } from '../../hooks/useUdintAdmin';
import AltaEdicionEstados from '../../pages/AltaEdicionEstados';
import AltaUsuarios from '../../pages/AltaUsuarios';
import ConsultaAuditoria from '../../pages/ConsultaAuditoria';
import GestionPersonal from '../../pages/GestionPersonal';
import PanelCasos from '../../pages/PanelCasos';

const FEEDBACK_STYLES = {
  success: {
    box: 'border-cyan-500/30 bg-cyan-600/10 text-cyan-300',
    iconClass: 'text-cyan-400',
    Icon: CheckCircle2,
    role: 'status',
  },
  warning: {
    box: 'border-amber-500/35 bg-amber-500/10 text-amber-200',
    iconClass: 'text-amber-400',
    Icon: AlertTriangle,
    role: 'status',
  },
  error: {
    box: 'border-rose-500/40 bg-rose-500/10 text-rose-200',
    iconClass: 'text-rose-400',
    Icon: AlertCircle,
    role: 'alert',
  },
};

export function AdminPage() {
  const [activeTab, setActiveTab] = useState('panel-casos');
  const {
    apiBaseUrl,
    isBackendOnline,
    hasCheckedBackend,
    isRetryingConnection,
    fallbackReason,
    isSubmitting,
    isPanelLoading,
    casos,
    panelCasos,
    panelTotal,
    panelTotalPages,
    panelPage,
    isPartialSinAsignarFilter,
    panelFilters,
    categoriasDisponibles,
    usuarios,
    usuariosApiStatus,
    currentSessionUserId,
    auditoria,
    usuariosMap,
    investigadores,
    capturistas,
    selectedCaso,
    isNuevoExpediente,
    nextConsecutiveFolio,
    kpiStats,
    feedbackMessage,
    feedbackType,
    clearFeedback,
    handleRetryConnection,
    handleChangePanelFilter,
    handleChangePanelPage,
    handleResetPanelFilters,
    handleSelectCaso,
    ensureCasoHydrated,
    handleGenerarConsecutivo,
    handleGuardarExpediente,
    handleActualizarResponsables,
    handleCrearUsuario,
    handleCambiarRolUsuario,
    handleDarBajaUsuario,
    buscarCasosFullText,
  } = useUdintAdmin();

  function handleGestionarCaso(idCaso, casoObj = null) {
    handleSelectCaso(idCaso, casoObj);
    setActiveTab('alta-edicion');
  }

  function handleSwitchTab(tabId) {
    setActiveTab(tabId);
    clearFeedback();
    if (
      (tabId === 'alta-edicion' || tabId === 'gestion-personal') &&
      selectedCaso?.id_caso
    ) {
      ensureCasoHydrated(selectedCaso.id_caso, selectedCaso);
    }
  }

  const activeFeedbackStyle =
    FEEDBACK_STYLES[feedbackType] || FEEDBACK_STYLES.success;
  const FeedbackIcon = activeFeedbackStyle.Icon;

  const selectedCasoKey = `${selectedCaso?.id_caso ?? 'empty'}-${
    selectedCaso?._isHydrated ? 'h' : 's'
  }`;

  return (
    <div className="w-full bg-slate-950 font-sans text-slate-100">
      <div className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6 lg:px-8">
        {/* Encabezado del Módulo (sin duplicar Sidebar ni Navbar globales) */}
        <header className="flex flex-col gap-4 rounded-lg border border-slate-800 bg-slate-900 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div className="flex items-start gap-3">
            <span
              className="mt-2 h-2 w-2 shrink-0 rounded-full bg-cyan-400"
              aria-hidden="true"
            />
            <div>
              <h1 className="text-base font-bold uppercase tracking-wide text-slate-100 sm:text-lg lg:text-xl">
                MÓDULO ADMINISTRADOR UDINT — CONTROL CENTRAL
              </h1>
              <p className="mt-1 text-xs text-slate-400 sm:text-sm">
                Unidad de Delitos Informáticos y Tecnológicos • Prototipo
                Oficial Homologado
              </p>
            </div>
          </div>

          <div
            data-api-mode={isBackendOnline ? 'connected' : 'fallback'}
            title={
              isBackendOnline
                ? `Conectado a backend FastAPI (${apiBaseUrl})`
                : `Backend no disponible (${apiBaseUrl}) — operando con fallback en memoria`
            }
            className="shrink-0 self-start rounded-md border border-slate-800 bg-slate-950 px-4 py-2 text-right sm:self-center"
          >
            <p className="font-mono text-xs font-medium text-cyan-400">
              Entorno Operativo:
            </p>
            <p className="mt-0.5 font-mono text-xs font-bold uppercase tracking-wider text-slate-100">
              OSINT DARK
            </p>
          </div>
        </header>

        {/* Banner discreto cuando opera en fallback en memoria (CU-03.01 A2) */}
        {hasCheckedBackend && !isBackendOnline && (
          <div
            role="status"
            className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-500/35 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200 sm:text-sm"
          >
            <div className="flex min-w-0 items-center gap-2.5">
              <WifiOff className="h-4 w-4 shrink-0 text-amber-400" />
              <p className="min-w-0">
                <span className="font-semibold text-amber-100">
                  Modo fallback local:
                </span>{' '}
                no hay conexión con el backend (
                <span className="font-mono text-xs">{apiBaseUrl}</span>). Los
                cambios no se guardan en PostgreSQL.
                {fallbackReason ? (
                  <span className="ml-1 text-xs text-amber-300/90">
                    ({fallbackReason})
                  </span>
                ) : null}
              </p>
            </div>
            <button
              type="button"
              disabled={isRetryingConnection}
              onClick={handleRetryConnection}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-amber-400/40 bg-slate-900/90 px-3 py-1.5 text-xs font-semibold text-amber-200 transition-colors hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${
                  isRetryingConnection ? 'animate-spin' : ''
                }`}
              />
              {isRetryingConnection ? 'Reconectando...' : 'Reintentar'}
            </button>
          </div>
        )}

        {/* Panel superior con 4 tarjetas indicadoras (KPIs - RF-03.08) */}
        <section
          aria-label="Indicadores principales de expedientes"
          className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          <article className="rounded-lg border border-slate-800 bg-slate-900 px-5 py-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              TOTAL EXPEDIENTES
            </p>
            <p className="mt-2.5 text-2xl font-bold text-slate-100">
              {kpiStats.totalExpedientes}
            </p>
            <p className="mt-1.5 font-mono text-[11px] text-slate-400">
              Sin asignar:{' '}
              <span
                className={
                  kpiStats.casosSinAsignar > 0
                    ? 'font-semibold text-amber-400'
                    : 'font-semibold text-slate-200'
                }
              >
                {kpiStats.casosSinAsignar}
              </span>
            </p>
          </article>

          <article className="rounded-lg border border-slate-800 bg-slate-900 px-5 py-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-rose-400">
              PRIORIDAD CRÍTICA
            </p>
            <p className="mt-2.5 text-2xl font-bold text-rose-400">
              {kpiStats.prioridadCritica}
            </p>
            <p className="mt-1.5 font-mono text-[11px] text-slate-400">
              {isBackendOnline ? 'Conteo global en servidor' : 'Vista local'}
            </p>
          </article>

          <article className="rounded-lg border border-slate-800 bg-slate-900 px-5 py-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-sky-400">
              EN INVESTIGACIÓN
            </p>
            <p className="mt-2.5 text-2xl font-bold text-sky-400">
              {kpiStats.enInvestigacion}
            </p>
            <p className="mt-1.5 font-mono text-[11px] text-slate-400">
              Ab:{' '}
              <span className="text-slate-200">{kpiStats.abiertos}</span> • Pau:{' '}
              <span className="text-slate-200">{kpiStats.enPausa}</span> • Cer:{' '}
              <span className="text-slate-200">{kpiStats.cerrados}</span>
            </p>
          </article>

          <article className="rounded-lg border border-slate-800 bg-slate-900 px-5 py-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
              EVIDENCIAS TOTALES
            </p>
            <div className="mt-2.5 flex items-baseline gap-2">
              <span className="text-2xl font-bold text-emerald-400">
                {kpiStats.evidenciasTotales}
              </span>
              <span className="text-xs text-slate-400">ítems</span>
            </div>
            <p className="mt-1.5 font-mono text-[11px] text-slate-400">
              {!isBackendOnline
                ? 'Vista local'
                : kpiStats.evidenciasPendienteBackend
                  ? 'Conteo Eq.04 pendiente en API'
                  : 'Resumen Eq.04 integrado'}
            </p>
          </article>
        </section>

        {/* Barra de navegación horizontal por pestañas */}
        <nav
          aria-label="Secciones del Módulo Administrador UDINT"
          className="rounded-lg border border-slate-800 bg-slate-900 p-2"
        >
          <div role="tablist" className="flex flex-wrap items-center gap-1">
            {NAVIGATION_TABS.map((tab) => {
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => handleSwitchTab(tab.id)}
                  className={`whitespace-nowrap rounded-md px-3 py-2 text-xs font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/70 sm:text-sm ${
                    isActive
                      ? 'bg-cyan-600 text-slate-100 hover:bg-cyan-500'
                      : 'font-medium text-slate-400 hover:bg-slate-800/70 hover:text-slate-100'
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        </nav>

        {/* Banner de confirmación / alerta operativa */}
        {feedbackMessage && (
          <div
            role={activeFeedbackStyle.role}
            className={`flex items-center justify-between gap-3 rounded-lg border px-4 py-3 text-sm ${activeFeedbackStyle.box}`}
          >
            <div className="flex items-center gap-2">
              <FeedbackIcon
                className={`h-4 w-4 shrink-0 ${activeFeedbackStyle.iconClass}`}
              />
              <span>{feedbackMessage}</span>
            </div>
            <button
              type="button"
              onClick={clearFeedback}
              className="shrink-0 text-xs font-medium text-slate-300 hover:text-slate-100"
            >
              Cerrar
            </button>
          </div>
        )}

        {/* Área de contenido principal conectando las 5 pantallas */}
        <div role="tabpanel">
          {activeTab === 'panel-casos' && (
            <PanelCasos
              casos={panelCasos}
              total={panelTotal}
              totalPages={panelTotalPages}
              currentPage={panelPage}
              filters={panelFilters}
              categoriasDisponibles={categoriasDisponibles}
              investigadores={investigadores}
              usuariosMap={usuariosMap}
              isBackendOnline={isBackendOnline}
              isLoading={isPanelLoading}
              isPartialSinAsignarFilter={isPartialSinAsignarFilter}
              onChangeFilter={handleChangePanelFilter}
              onChangePage={handleChangePanelPage}
              onResetFilters={handleResetPanelFilters}
              onGestionarCaso={handleGestionarCaso}
            />
          )}

          {activeTab === 'alta-edicion' && (
            <AltaEdicionEstados
              key={isNuevoExpediente ? 'nuevo' : selectedCasoKey}
              casos={casos}
              selectedCaso={selectedCaso}
              isNuevoExpediente={isNuevoExpediente}
              nextConsecutiveFolio={nextConsecutiveFolio}
              isSubmitting={isSubmitting}
              onSelectCaso={handleSelectCaso}
              onGenerarConsecutivo={handleGenerarConsecutivo}
              onGuardarExpediente={handleGuardarExpediente}
              onRegresarPanel={() => handleSwitchTab('panel-casos')}
            />
          )}

          {activeTab === 'gestion-personal' && (
            <GestionPersonal
              key={selectedCasoKey}
              casos={casos}
              selectedCaso={selectedCaso}
              investigadores={investigadores}
              capturistas={capturistas}
              usuariosMap={usuariosMap}
              isBackendOnline={isBackendOnline}
              usuariosApiStatus={usuariosApiStatus}
              isSubmitting={isSubmitting}
              onSelectCaso={handleSelectCaso}
              onActualizarResponsables={handleActualizarResponsables}
            />
          )}

          {activeTab === 'consulta-auditoria' && (
            <ConsultaAuditoria
              casos={casos}
              totalCasosCatalogo={kpiStats.totalExpedientes}
              auditoria={auditoria}
              usuariosMap={usuariosMap}
              isBackendOnline={isBackendOnline}
              onBuscarFullText={buscarCasosFullText}
              onGestionarCaso={handleGestionarCaso}
            />
          )}

          {activeTab === 'alta-usuarios' && (
            <AltaUsuarios
              usuarios={usuarios}
              isBackendOnline={isBackendOnline}
              usuariosApiStatus={usuariosApiStatus}
              currentSessionUserId={currentSessionUserId}
              isSubmitting={isSubmitting}
              onCrearUsuario={handleCrearUsuario}
              onCambiarRolUsuario={handleCambiarRolUsuario}
              onDarBajaUsuario={handleDarBajaUsuario}
            />
          )}
        </div>
      </div>
    </div>
  );
}

export default AdminPage;
