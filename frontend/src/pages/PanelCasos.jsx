import { useMemo, useState } from 'react';
import PriorityBadge from '../components/PriorityBadge';
import SelectField from '../components/SelectField';
import StatusBadge from '../components/StatusBadge';
import { ESTATUS_LIST, PAGE_SIZE, PRIORIDADES } from '../data/mockUdintData';

export default function PanelCasos({
  casos,
  investigadores,
  usuariosMap,
  onGestionarCaso,
}) {
  const [filterEstatus, setFilterEstatus] = useState('');
  const [filterPrioridad, setFilterPrioridad] = useState('');
  const [filterCategoria, setFilterCategoria] = useState('');
  const [filterInvestigador, setFilterInvestigador] = useState('');
  const [currentPage, setCurrentPage] = useState(1);

  const categoriasDisponibles = useMemo(() => {
    const unique = new Set(casos.map((caso) => caso.categoria_delito));
    return Array.from(unique);
  }, [casos]);

  const filteredCasos = useMemo(() => {
    return casos.filter((caso) => {
      if (filterEstatus && caso.estatus !== filterEstatus) {
        return false;
      }
      if (filterPrioridad && caso.prioridad !== filterPrioridad) {
        return false;
      }
      if (filterCategoria && caso.categoria_delito !== filterCategoria) {
        return false;
      }
      if (filterInvestigador) {
        const activeInvestigadores = caso.asignaciones.filter(
          (asig) => asig.activo && asig.rol_en_caso === 'INVESTIGADOR'
        );
        if (filterInvestigador === 'SIN_ASIGNAR') {
          return activeInvestigadores.length === 0;
        }
        const targetId = Number(filterInvestigador);
        if (!activeInvestigadores.some((asig) => asig.id_usuario === targetId)) {
          return false;
        }
      }
      return true;
    });
  }, [
    casos,
    filterEstatus,
    filterPrioridad,
    filterCategoria,
    filterInvestigador,
  ]);

  const totalPages = Math.max(1, Math.ceil(filteredCasos.length / PAGE_SIZE));
  const safePage = Math.min(currentPage, totalPages);

  const paginatedCasos = useMemo(() => {
    const startIndex = (safePage - 1) * PAGE_SIZE;
    return filteredCasos.slice(startIndex, startIndex + PAGE_SIZE);
  }, [filteredCasos, safePage]);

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

  function resetPanelFilters() {
    setFilterEstatus('');
    setFilterPrioridad('');
    setFilterCategoria('');
    setFilterInvestigador('');
    setCurrentPage(1);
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

  return (
    <section className="space-y-4 rounded-lg border border-slate-800 bg-slate-900 p-4 sm:p-5">
      {/* Filtros superiores */}
      <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <SelectField
            id="filtro-estatus"
            label="Filtrar por Estatus"
            value={filterEstatus}
            options={estatusOptions}
            onChange={(event) => {
              setFilterEstatus(event.target.value);
              setCurrentPage(1);
            }}
          />

          <SelectField
            id="filtro-prioridad"
            label="Filtrar por Prioridad"
            value={filterPrioridad}
            options={prioridadOptions}
            onChange={(event) => {
              setFilterPrioridad(event.target.value);
              setCurrentPage(1);
            }}
          />

          <SelectField
            id="filtro-categoria"
            label="Categoría Técnica"
            value={filterCategoria}
            options={categoriaOptions}
            onChange={(event) => {
              setFilterCategoria(event.target.value);
              setCurrentPage(1);
            }}
          />

          <SelectField
            id="filtro-investigador"
            label="Cuerpo Investigador"
            value={filterInvestigador}
            options={investigadorOptions}
            onChange={(event) => {
              setFilterInvestigador(event.target.value);
              setCurrentPage(1);
            }}
          />
        </div>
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
            {paginatedCasos.length > 0 ? (
              paginatedCasos.map((caso) => (
                <tr
                  key={caso.id_caso}
                  className="transition-colors hover:bg-slate-900/60"
                >
                  <td className="whitespace-nowrap py-3.5 pl-3 pr-2 align-middle font-mono text-xs font-semibold text-cyan-400">
                    {caso.numero_caso}
                  </td>
                  <td className="px-2 py-3.5 align-middle">
                    <div className="max-w-[265px] xl:max-w-[285px]">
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
                    <div>
                      Inv:{' '}
                      <span className="text-slate-300">
                        {getAsignadoLabel(caso, 'INVESTIGADOR')}
                      </span>
                    </div>
                    <div>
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
                      onClick={() => onGestionarCaso(caso.id_caso)}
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
                  <p>No se encontraron expedientes con los filtros actuales.</p>
                  <button
                    type="button"
                    onClick={resetPanelFilters}
                    className="mt-3 rounded-md bg-cyan-600 px-3.5 py-1.5 text-xs font-semibold text-slate-100 transition-colors hover:bg-cyan-500"
                  >
                    Limpiar filtros
                  </button>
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
          <span className="font-semibold text-slate-100">{safePage}</span> de{' '}
          <span className="font-semibold text-slate-100">{totalPages}</span> (
          {filteredCasos.length} filtrados)
        </p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={safePage <= 1}
            onClick={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
            className="rounded-md border border-slate-800 bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:bg-slate-800 hover:text-slate-100 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Anterior
          </button>
          <button
            type="button"
            disabled={safePage >= totalPages}
            onClick={() =>
              setCurrentPage((prev) => Math.min(totalPages, prev + 1))
            }
            className="rounded-md border border-slate-700 bg-slate-800 px-3.5 py-1.5 text-xs font-medium text-slate-100 transition-colors hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Siguiente
          </button>
        </div>
      </div>
    </section>
  );
}
