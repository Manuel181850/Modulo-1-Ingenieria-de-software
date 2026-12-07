import PriorityBadge from '../components/PriorityBadge';
import SelectField from '../components/SelectField';
import StatusBadge from '../components/StatusBadge';
import { ESTATUS_LIST, PRIORIDADES } from '../data/mockUdintData';

export default function PanelCasos({
  casos,
  total,
  totalPages,
  currentPage,
  filters,
  categoriasDisponibles,
  investigadores,
  usuariosMap,
  isBackendOnline = false,
  isLoading = false,
  isPartialSinAsignarFilter = false,
  onChangeFilter,
  onChangePage,
  onResetFilters,
  onGestionarCaso,
}) {
  function getAsignadoLabel(caso, rol) {
    const match = caso.asignaciones.find(
      (asig) => asig.activo && asig.rol_en_caso === rol
    );
    if (!match) {
      return 'Sin asignar';
    }
    const usuario = usuariosMap.get(match.id_usuario);
    return usuario ? usuario.nombre_corto : `Usuario #${match.id_usuario}`;
  }

  const estatusOptions = [
    { value: '', label: 'Todos los Estatus' },
    ...ESTATUS_LIST,
  ];
  const prioridadOptions = [
    { value: '', label: 'Todas las Prioridades' },
    ...PRIORIDADES,
  ];
  const categoriaOptions = [
    { value: '', label: 'Todas las Categorías' },
    ...categoriasDisponibles.map((categoria) => ({
      value: categoria,
      label: categoria,
    })),
  ];
  const investigadorOptions = [
    { value: '', label: 'Cualquier Investigador' },
    { value: 'SIN_ASIGNAR', label: 'Sin asignar' },
    ...investigadores.map((usuario) => ({
      value: String(usuario.id_usuario),
      label: usuario.nombre_completo,
    })),
  ];

  const hasActiveFilters = Boolean(
    filters.estatus ||
      filters.prioridad ||
      filters.categoria ||
      filters.investigador
  );

  return (
    <section className="space-y-4 rounded-lg border border-slate-800 bg-slate-900 p-4 sm:p-5">
      {/* Filtros superiores (paginación y filtrado en servidor cuando backend está online) */}
      <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <SelectField
            id="filtro-estatus"
            label="Filtrar por Estatus"
            value={filters.estatus}
            options={estatusOptions}
            onChange={(event) => onChangeFilter('estatus', event.target.value)}
          />

          <SelectField
            id="filtro-prioridad"
            label="Filtrar por Prioridad"
            value={filters.prioridad}
            options={prioridadOptions}
            onChange={(event) =>
              onChangeFilter('prioridad', event.target.value)
            }
          />

          <SelectField
            id="filtro-categoria"
            label="Categoría Técnica"
            value={filters.categoria}
            options={categoriaOptions}
            onChange={(event) =>
              onChangeFilter('categoria', event.target.value)
            }
          />

          <SelectField
            id="filtro-investigador"
            label="Cuerpo Investigador"
            value={filters.investigador}
            options={investigadorOptions}
            onChange={(event) =>
              onChangeFilter('investigador', event.target.value)
            }
          />
        </div>

        {isPartialSinAsignarFilter && (
          <p className="mt-3 text-xs text-amber-300/90">
            Nota: el filtro &ldquo;Sin asignar&rdquo; se aplica sobre los
            expedientes de la página actual; el conteo global aparece en la
            tarjeta Total Expedientes.
          </p>
        )}
      </div>

      {/* Tabla principal de expedientes */}
      <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-950/60">
        <table className="w-full min-w-[880px] border-collapse text-left">
          <thead>
            <tr className="border-b border-slate-800 bg-slate-900/70">
              <th className="whitespace-nowrap py-3 pl-3 pr-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                FOLIO ID
              </th>
              <th className="px-2 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                TÍTULO DEL INCIDENTE
              </th>
              <th className="whitespace-nowrap px-2 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                PRIORIDAD
              </th>
              <th className="whitespace-nowrap px-2 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                ESTATUS
              </th>
              <th className="whitespace-nowrap px-2 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                CATEGORÍA
              </th>
              <th className="whitespace-nowrap px-2 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                ASIGNADO A
              </th>
              <th className="whitespace-nowrap px-2 py-3 text-center text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                EVIDENCIAS
              </th>
              <th className="whitespace-nowrap py-3 pl-2 pr-3 text-right text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                ACCIÓN
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {casos.length > 0 ? (
              casos.map((caso) => (
                <tr
                  key={caso.id_caso}
                  className="transition-colors hover:bg-slate-900/60"
                >
                  <td className="whitespace-nowrap py-3.5 pl-3 pr-2 align-middle font-mono text-xs font-semibold text-cyan-400">
                    {caso.numero_caso}
                  </td>
                  <td className="px-2 py-3.5 align-middle">
                    <div className="max-w-[235px] xl:max-w-[260px]">
                      <p className="text-sm font-semibold leading-snug text-slate-100">
                        {caso.titulo}
                      </p>
                      <p className="mt-0.5 truncate text-xs text-slate-400">
                        {caso.descripcion}
                      </p>
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-2 py-3.5 align-middle">
                    <PriorityBadge prioridad={caso.prioridad} />
                  </td>
                  <td className="whitespace-nowrap px-2 py-3.5 align-middle">
                    <StatusBadge estatus={caso.estatus} />
                  </td>
                  <td className="whitespace-nowrap px-2 py-3.5 align-middle text-xs font-medium text-slate-200">
                    {caso.categoria_delito}
                  </td>
                  <td className="whitespace-nowrap px-2 py-3.5 align-middle text-xs leading-relaxed text-slate-400">
                    <div
                      className="max-w-[145px] truncate"
                      title={`Inv: ${getAsignadoLabel(caso, 'INVESTIGADOR')}`}
                    >
                      Inv:{' '}
                      <span className="text-slate-300">
                        {getAsignadoLabel(caso, 'INVESTIGADOR')}
                      </span>
                    </div>
                    <div
                      className="max-w-[145px] truncate"
                      title={`Cap: ${getAsignadoLabel(caso, 'CAPTURISTA')}`}
                    >
                      Cap:{' '}
                      <span className="text-slate-300">
                        {getAsignadoLabel(caso, 'CAPTURISTA')}
                      </span>
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-2 py-3.5 text-center align-middle font-mono text-sm font-semibold text-slate-100">
                    {caso.evidencias_count}
                  </td>
                  <td className="whitespace-nowrap py-3.5 pl-2 pr-3 text-right align-middle">
                    <button
                      type="button"
                      onClick={() => onGestionarCaso(caso.id_caso, caso)}
                      className="rounded-md bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-slate-100 transition-colors hover:bg-cyan-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/70"
                    >
                      Gestionar
                    </button>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td
                  colSpan={8}
                  className="px-4 py-10 text-center text-sm text-slate-400"
                >
                  <p>
                    {isLoading
                      ? 'Cargando expedientes desde el servidor...'
                      : 'No se encontraron expedientes con los filtros actuales.'}
                  </p>
                  {hasActiveFilters && !isLoading && (
                    <button
                      type="button"
                      onClick={onResetFilters}
                      className="mt-3 rounded-md bg-cyan-600 px-3.5 py-1.5 text-xs font-semibold text-slate-100 transition-colors hover:bg-cyan-500"
                    >
                      Limpiar filtros
                    </button>
                  )}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Paginación inferior */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-950/70 px-4 py-3">
        <p className="text-xs text-slate-400 sm:text-sm">
          Mostrando página{' '}
          <span className="font-semibold text-slate-100">{currentPage}</span> de{' '}
          <span className="font-semibold text-slate-100">{totalPages}</span> (
          {total} {isBackendOnline ? 'en servidor' : 'filtrados'})
          {isLoading ? (
            <span className="ml-2 font-mono text-xs text-cyan-400">
              • Actualizando...
            </span>
          ) : null}
        </p>
        <div className="flex items-center gap-2">
          {hasActiveFilters && (
            <button
              type="button"
              disabled={isLoading}
              onClick={onResetFilters}
              className="rounded-md border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-400 transition-colors hover:bg-slate-800 hover:text-slate-100 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Limpiar
            </button>
          )}
          <button
            type="button"
            disabled={isLoading || currentPage <= 1}
            onClick={() => onChangePage(Math.max(1, currentPage - 1))}
            className="rounded-md border border-slate-800 bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:bg-slate-800 hover:text-slate-100 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Anterior
          </button>
          <button
            type="button"
            disabled={isLoading || currentPage >= totalPages}
            onClick={() => onChangePage(Math.min(totalPages, currentPage + 1))}
            className="rounded-md border border-slate-700 bg-slate-800 px-3.5 py-1.5 text-xs font-medium text-slate-100 transition-colors hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Siguiente
          </button>
        </div>
      </div>
    </section>
  );
}
