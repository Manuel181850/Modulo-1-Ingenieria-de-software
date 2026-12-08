import { useEffect, useMemo, useState } from 'react';
import { Calendar, RotateCcw } from 'lucide-react';
import SelectField from '../components/SelectField';
import StatusBadge from '../components/StatusBadge';
import { ESTATUS_LIST } from '../data/mockUdintData';

export default function ConsultaAuditoria({
  casos,
  totalCasosCatalogo,
  auditoria,
  usuariosMap,
  isBackendOnline = false,
  onBuscarFullText,
  onGestionarCaso,
}) {
  const [fullTextQuery, setFullTextQuery] = useState('');
  const [filterEstatus, setFilterEstatus] = useState('');
  const [fechaInicio, setFechaInicio] = useState('');
  const [fechaFin, setFechaFin] = useState('');
  const [apiSearchResult, setApiSearchResult] = useState(null);

  const trimmedQuery = fullTextQuery.trim();
  const isDateRangeInvalid = Boolean(
    fechaInicio && fechaFin && fechaInicio > fechaFin
  );
  const hasAnyFilter = Boolean(
    trimmedQuery || filterEstatus || fechaInicio || fechaFin
  );
  const searchKey = `${trimmedQuery}|${filterEstatus}|${fechaInicio}|${fechaFin}`;

  useEffect(() => {
    if (
      !isBackendOnline ||
      !hasAnyFilter ||
      isDateRangeInvalid ||
      !onBuscarFullText
    ) {
      return undefined;
    }

    let isCancelled = false;
    const debounceId = window.setTimeout(async () => {
      const response = await onBuscarFullText({
        q: trimmedQuery,
        estatus: filterEstatus,
        fecha_inicio: fechaInicio,
        fecha_fin: fechaFin,
      });
      if (!isCancelled) {
        setApiSearchResult({
          key: searchKey,
          items: response?.items || [],
          total: Number(response?.total ?? response?.items?.length ?? 0),
        });
      }
    }, 250);

    return () => {
      isCancelled = true;
      window.clearTimeout(debounceId);
    };
  }, [
    fechaFin,
    fechaInicio,
    filterEstatus,
    hasAnyFilter,
    isBackendOnline,
    isDateRangeInvalid,
    onBuscarFullText,
    searchKey,
    trimmedQuery,
  ]);

  const localResultados = useMemo(() => {
    if (isDateRangeInvalid) {
      return [];
    }
    if (!hasAnyFilter) {
      return casos;
    }
    const normalized = trimmedQuery.toLowerCase();
    const startMs = fechaInicio
      ? new Date(`${fechaInicio}T00:00:00`).getTime()
      : null;
    const endMs = fechaFin
      ? new Date(`${fechaFin}T23:59:59.999`).getTime()
      : null;

    return casos.filter((caso) => {
      if (filterEstatus && caso.estatus !== filterEstatus) {
        return false;
      }
      if (startMs !== null || endMs !== null) {
        const casoMs = caso.fecha_apertura
          ? new Date(caso.fecha_apertura).getTime()
          : Number.NaN;
        if (Number.isNaN(casoMs)) {
          return false;
        }
        if (startMs !== null && casoMs < startMs) {
          return false;
        }
        if (endMs !== null && casoMs > endMs) {
          return false;
        }
      }
      if (!normalized) {
        return true;
      }
      const assignedMatch = caso.asignaciones
        .filter((asig) => asig.activo)
        .some((asig) => {
          const u = usuariosMap?.get(asig.id_usuario);
          if (!u) {
            return false;
          }
          return (
            (u.nombre_completo || '').toLowerCase().includes(normalized) ||
            (u.usuario || '').toLowerCase().includes(normalized) ||
            (u.correo || '').toLowerCase().includes(normalized)
          );
        });

      return (
        caso.numero_caso.toLowerCase().includes(normalized) ||
        caso.titulo.toLowerCase().includes(normalized) ||
        caso.descripcion.toLowerCase().includes(normalized) ||
        (caso.entidad_afectada || '').toLowerCase().includes(normalized) ||
        caso.categoria_delito.toLowerCase().includes(normalized) ||
        (caso.direccion_ip || '').toLowerCase().includes(normalized) ||
        (caso.correo_relacionado || '').toLowerCase().includes(normalized) ||
        assignedMatch
      );
    });
  }, [
    casos,
    fechaFin,
    fechaInicio,
    filterEstatus,
    hasAnyFilter,
    isDateRangeInvalid,
    trimmedQuery,
    usuariosMap,
  ]);

  const isWaitingApi =
    isBackendOnline &&
    hasAnyFilter &&
    !isDateRangeInvalid &&
    apiSearchResult?.key !== searchKey;

  const usingApiResults =
    isBackendOnline &&
    hasAnyFilter &&
    !isDateRangeInvalid &&
    apiSearchResult?.key === searchKey;

  const fullTextResultados = usingApiResults
    ? apiSearchResult.items
    : localResultados;
  const totalCoincidencias = usingApiResults
    ? apiSearchResult.total
    : !hasAnyFilter && isBackendOnline
      ? (totalCasosCatalogo ?? localResultados.length)
      : localResultados.length;

  const estatusOptions = [
    { value: '', label: 'Todos los Estatus' },
    ...ESTATUS_LIST,
  ];

  function handleResetFilters() {
    setFullTextQuery('');
    setFilterEstatus('');
    setFechaInicio('');
    setFechaFin('');
    setApiSearchResult(null);
  }

  return (
    <section className="space-y-5 rounded-lg border border-slate-800 bg-slate-900 p-4 sm:p-5">
      {/* Motor de Consulta Full-Text + Rango de Fechas (RF-03.07) */}
      <div className="space-y-4 rounded-lg border border-slate-800 bg-slate-950/75 p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-100 sm:text-base">
              CONSULTA MOTOR CENTRAL FULL-TEXT
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Búsqueda por folio, palabras clave, entidad afectada, personal
              asignado, estatus o rango de fechas de apertura.
            </p>
          </div>
          <span className="font-mono text-xs text-slate-400">
            {isWaitingApi
              ? 'Buscando en servidor...'
              : `${fullTextResultados.length} de ${totalCoincidencias} expediente(s)`}
          </span>
        </div>

        <input
          id="fulltext-search"
          type="text"
          aria-label="Consulta motor central full-text"
          value={fullTextQuery}
          onChange={(event) => setFullTextQuery(event.target.value)}
          placeholder="Folio (ej. UDINT-2026-0001), texto, entidad, persona asignada o patrón IP..."
          className="w-full rounded-md border border-slate-800 bg-slate-900 px-3.5 py-2.5 font-mono text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none sm:text-sm"
        />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <SelectField
            id="consulta-filtro-estatus"
            label="Estatus"
            value={filterEstatus}
            options={estatusOptions}
            onChange={(event) => setFilterEstatus(event.target.value)}
          />

          <div>
            <label
              htmlFor="consulta-fecha-inicio"
              className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-slate-400"
            >
              <Calendar className="h-3.5 w-3.5 text-slate-400" />
              <span>Fecha inicio</span>
            </label>
            <input
              id="consulta-fecha-inicio"
              type="date"
              value={fechaInicio}
              onChange={(event) => setFechaInicio(event.target.value)}
              className="w-full rounded-md border border-slate-800 bg-slate-900 px-3 py-2 font-mono text-xs text-slate-100 [color-scheme:dark] focus:border-cyan-500 focus:outline-none sm:text-sm"
            />
          </div>

          <div>
            <label
              htmlFor="consulta-fecha-fin"
              className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-slate-400"
            >
              <Calendar className="h-3.5 w-3.5 text-slate-400" />
              <span>Fecha fin</span>
            </label>
            <input
              id="consulta-fecha-fin"
              type="date"
              value={fechaFin}
              onChange={(event) => setFechaFin(event.target.value)}
              className="w-full rounded-md border border-slate-800 bg-slate-900 px-3 py-2 font-mono text-xs text-slate-100 [color-scheme:dark] focus:border-cyan-500 focus:outline-none sm:text-sm"
            />
          </div>

          <div className="flex items-end">
            <button
              type="button"
              disabled={!hasAnyFilter}
              onClick={handleResetFilters}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 transition-colors hover:bg-slate-800 hover:text-slate-100 disabled:cursor-not-allowed disabled:opacity-40 sm:text-sm"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Limpiar filtros
            </button>
          </div>
        </div>

        {isDateRangeInvalid && (
          <p role="alert" className="text-xs text-rose-400">
            El rango de fechas no es válido: la fecha inicio debe ser anterior o
            igual a la fecha fin.
          </p>
        )}
      </div>

      {/* Cuadrícula de resultados de expedientes */}
      {fullTextResultados.length > 0 ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {fullTextResultados.map((caso) => (
            <button
              key={caso.id_caso}
              type="button"
              onClick={() => onGestionarCaso(caso.id_caso, caso)}
              className="flex flex-col justify-between rounded-lg border border-slate-800 bg-slate-950/75 p-4 text-left transition-colors hover:border-cyan-500/40 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/70"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <span className="font-mono text-sm font-bold text-cyan-400">
                    {caso.numero_caso}
                  </span>
                  <span className="shrink-0 rounded-md border border-slate-800 bg-slate-900 px-2.5 py-1 font-mono text-xs text-slate-300">
                    Evidencias Eq.04:{' '}
                    <span className="font-semibold text-cyan-400">
                      {caso.evidencias_count}
                    </span>
                  </span>
                </div>

                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <StatusBadge estatus={caso.estatus} />
                  {caso.entidad_afectada ? (
                    <span className="truncate text-[11px] text-slate-400">
                      {caso.entidad_afectada}
                    </span>
                  ) : null}
                </div>

                <h3 className="mt-2.5 text-sm font-bold leading-snug text-slate-100">
                  {caso.titulo}
                </h3>
                <p className="mt-1.5 line-clamp-3 text-xs leading-relaxed text-slate-400">
                  {caso.descripcion}
                </p>
              </div>

              {caso.resumen_evidencias?.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-800/80 pt-2.5">
                  {caso.resumen_evidencias.map((ev) => (
                    <span
                      key={ev.tipo}
                      className="rounded border border-slate-800 bg-slate-900 px-2 py-0.5 font-mono text-[10px] text-slate-300"
                    >
                      {ev.tipo}:{' '}
                      <span className="font-semibold text-cyan-400">
                        {ev.total}
                      </span>
                    </span>
                  ))}
                </div>
              )}
            </button>
          ))}
        </div>
      ) : (
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-6 text-center text-sm text-slate-400">
          {isDateRangeInvalid
            ? 'Corrige el rango de fechas para ejecutar la búsqueda.'
            : isWaitingApi
              ? 'Buscando expedientes...'
              : 'No se encontraron expedientes que coincidan con los criterios seleccionados.'}
        </div>
      )}

      {/* Bitácora de Auditoría Inmutable */}
      <div className="space-y-3 pt-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-100 sm:text-sm">
            BITÁCORA DE AUDITORÍA INMUTABLE (HISTORIAL DE CAMBIOS)
          </h3>
          <span className="font-mono text-xs text-slate-400">
            {auditoria.length} evento(s)
          </span>
        </div>

        <div className="max-h-72 divide-y divide-slate-800/80 overflow-y-auto rounded-lg border border-slate-800 bg-slate-950/80">
          {auditoria.length > 0 ? (
            auditoria.map((evento) => {
              const justificacionLimpia = (evento.justificacion || '').trim();
              const accionLimpia = (evento.accion || '').trim();
              const mostrarJustificacion =
                Boolean(justificacionLimpia) &&
                justificacionLimpia.toLowerCase() !==
                  accionLimpia.toLowerCase();

              return (
                <article key={evento.id_auditoria} className="space-y-2.5 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-xs">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-slate-400">
                        [ {evento.fecha_evento} ]
                      </span>
                      <span className="text-slate-600">•</span>
                      <span className="font-semibold text-cyan-400">
                        {evento.numero_caso}
                      </span>
                      {evento.tipo_evento ? (
                        <span className="rounded border border-slate-800 bg-slate-900 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-300">
                          {evento.tipo_evento}
                        </span>
                      ) : null}
                    </div>
                    <span className="text-slate-400">
                      {evento.codigo_bitacora}
                    </span>
                  </div>

                  <p className="text-xs font-semibold text-slate-100 sm:text-sm">
                    {evento.accion}
                  </p>

                  {mostrarJustificacion && (
                    <div className="rounded-md border border-slate-800 bg-slate-900/90 px-3.5 py-2.5">
                      <p className="font-mono text-xs italic text-slate-300">
                        Justificación oficial: &ldquo;{justificacionLimpia}
                        &rdquo;
                      </p>
                    </div>
                  )}

                  <p className="text-right font-mono text-[11px] text-slate-400">
                    Usuario responsable: {evento.usuario_responsable}
                  </p>
                </article>
              );
            })
          ) : (
            <div className="p-6 text-center text-xs text-slate-400">
              No hay eventos de auditoría registrados todavía.
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
