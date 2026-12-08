import { useState, useEffect, useRef } from 'react';

const API_BASE = 'http://127.0.0.1:8000/api/v1/reportes';

const obtenerHeadersAuth = () => {
  const token =
    localStorage.getItem('token') ||
    localStorage.getItem('access_token') ||
    localStorage.getItem('udint_token');
  return token ? { Authorization: `Bearer ${token}` } : {};
};

export default function App() {
  const [dashboard, setDashboard] = useState({
    abiertos: 0,
    en_proceso: 0,
    cerrados: 0,
    tiempo_promedio_atencion_dias: 0,
  });
  const [casos, setCasos] = useState([]);
  const [evidencias, setEvidencias] = useState({
    total_evidencias: 0,
    por_tipo_entidad: [],
    por_capturista: [],
  });
  const [herramientas, setHerramientas] = useState([]);
  const [canales, setCanales] = useState([]);
  const [auditoria, setAuditoria] = useState([]);
  const [tabActiva, setTabActiva] = useState('casos');

  const [fechaInicio, setFechaInicio] = useState('');
  const [fechaFin, setFechaFin] = useState('');
  const [prioridad, setPrioridad] = useState('');
  const [estatus, setEstatus] = useState('');
  const [idCapturista, setIdCapturista] = useState('');
  const [idUsuarioAudit, setIdUsuarioAudit] = useState('');
  const [categoriaHerr, setCategoriaHerr] = useState('');
  const [listaCapturistas, setListaCapturistas] = useState([]);

  const canvasCasosRef = useRef(null);
  const canvasEvidenciasRef = useRef(null);
  const chartCasosInstance = useRef(null);
  const chartEvidenciasInstance = useRef(null);
  const abortControllerRef = useRef(null);

  const sinDatosCasos = dashboard.abiertos + dashboard.en_proceso + dashboard.cerrados === 0;

  const [categoriasDisponibles, setCategoriasDisponibles] = useState([]);
  
  const construirQuery = (tipo = 'casos') => {
    const params = new URLSearchParams();
    if (fechaInicio) params.append('fecha_inicio', fechaInicio);
    if (fechaFin) params.append('fecha_fin', fechaFin);

    if (tipo === 'casos') {
      if (prioridad) params.append('prioridad', prioridad);
      if (estatus) params.append('estatus', estatus);
      if (idCapturista) params.append('id_capturista', idCapturista);
    }else if (tipo === 'captura') {
      if (idCapturista) params.append('id_capturista', idCapturista);
      if (prioridad) params.append('prioridad', prioridad);
      if (estatus) params.append('estatus', estatus);
    } else if (tipo === 'herramientas') {
      if (categoriaHerr) params.append('categoria', categoriaHerr);
    } else if (tipo === 'auditoria') {
      if (idUsuarioAudit) params.append('id_usuario', idUsuarioAudit);
    }

    const qs = params.toString();
    return qs ? `?${qs}` : '';
  };

  const cargarDatos = async () => {
  if (abortControllerRef.current) {
    abortControllerRef.current.abort();
  }
  const controller = new AbortController();
  abortControllerRef.current = controller;

  try {
    const headers = obtenerHeadersAuth();
    const signal = controller.signal;
    const qsCasos = construirQuery('casos');
    const qsCaptura = construirQuery('captura');
    const qsHerr = construirQuery('herramientas');
    const qsCanales = construirQuery('canales');
    const qsAudit = construirQuery('auditoria');

    const [resDash, resCasos, resEvid, resHerr, resCan, resAudit] =
      await Promise.all([
        fetch(`${API_BASE}/dashboard${qsCasos}`, { headers, signal }),
        fetch(`${API_BASE}/casos${qsCasos}`, { headers, signal }),
        fetch(`${API_BASE}/estadisticas/evidencias${qsCaptura}`, { headers, signal }),
        fetch(`${API_BASE}/herramientas${qsHerr}`, { headers, signal }),
        fetch(`${API_BASE}/canales${qsCanales}`, { headers, signal }),
        fetch(`${API_BASE}/auditoria${qsAudit}`, { headers, signal }),
      ]);

    if ([resDash, resCasos, resEvid, resHerr, resCan, resAudit].some((r) => r.status === 401)) {
      console.warn('Sesión no autorizada o token expirado');
      return;
    }

    const [dataDash, dataCasos, dataEvid, dataHerr, dataCan, dataAudit] =
      await Promise.all([
        resDash.json(),
        resCasos.json(),
        resEvid.json(),
        resHerr.json(),
        resCan.json(),
        resAudit.json(),
      ]);

    if (dataDash.ok) setDashboard(dataDash.data.casos);
    if (dataCasos.ok) setCasos(Array.isArray(dataCasos.data) ? dataCasos.data : []);
    if (dataEvid.ok) setEvidencias(dataEvid.data);
    if (dataCasos.ok || dataEvid.ok) {
      setListaCapturistas((prev) => {
        const mapa = new Map(prev.map((c) => [String(c.id_capturista), c]));

        if (dataEvid.ok && Array.isArray(dataEvid.data.por_capturista)) {
          dataEvid.data.por_capturista.forEach((cap) => {
            if (cap.id_capturista) {
              mapa.set(String(cap.id_capturista), {
                id_capturista: cap.id_capturista,
                nombre: cap.nombre || `Capturista #${cap.id_capturista}`,
              });
            }
          });
        }

        if (dataCasos.ok && Array.isArray(dataCasos.data)) {
          dataCasos.data.forEach((c) => {
            if (c.id_capturista && !mapa.has(String(c.id_capturista))) {
              mapa.set(String(c.id_capturista), {
                id_capturista: c.id_capturista,
                nombre: `Capturista #${c.id_capturista}`,
              });
            }
          });
        }

        return Array.from(mapa.values()).sort(
          (a, b) => Number(a.id_capturista) - Number(b.id_capturista)
        );
      });
    }
    if (dataHerr.ok) setHerramientas(Array.isArray(dataHerr.data) ? dataHerr.data : []);
    if (dataHerr.ok && Array.isArray(dataHerr.data)) {
      setHerramientas(dataHerr.data);
      setCategoriasDisponibles((prev) =>
        [...new Set([...prev, ...dataHerr.data.map((h) => h.categoria).filter(Boolean)])].sort()
      );
    }
    if (dataCan.ok) setCanales(Array.isArray(dataCan.data) ? dataCan.data : []);
    if (dataAudit.ok) setAuditoria(Array.isArray(dataAudit.data) ? dataAudit.data : []);
  } catch (error) {
    if (error.name !== 'AbortError') {
      console.error('Error conectando con FastAPI:', error);
    }
  }
};

  useEffect(() => {
    cargarDatos();
  }, []);

  useEffect(() => {
    if (!window.Chart) return;

    if (chartCasosInstance.current) chartCasosInstance.current.destroy();
    if (canvasCasosRef.current && !sinDatosCasos) {
      chartCasosInstance.current = new window.Chart(canvasCasosRef.current, {
        type: 'doughnut',
        data: {
          labels: ['Abiertos', 'En Proceso', 'Cerrados'],
          datasets: [
            {
              data: [
                dashboard.abiertos,
                dashboard.en_proceso,
                dashboard.cerrados,
              ],
              backgroundColor: ['#10b981', '#0ea5e9', '#64748b'],
              borderColor: '#0f172a',
              borderWidth: 2,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { labels: { color: '#cbd5e1' } },
          },
        },
      });
    }

    if (chartEvidenciasInstance.current) chartEvidenciasInstance.current.destroy();
    if (canvasEvidenciasRef.current) {
      let labels = [];
      let valores = [];
      let colores = ['#0891b2', '#6366f1', '#14b8a6', '#f59e0b'];
      let esHorizontal = false;

      if (tabActiva === 'herramientas') {
        const topHerramientas = herramientas.slice(0, 10);
        labels = topHerramientas.map((h) => h.nombre);
        valores = topHerramientas.map((h) => h.consultas);
        esHorizontal = true;
      } else if (tabActiva === 'canales') {
        labels = canales.map((c) => c.canal);
        valores = canales.map((c) => c.consultas_totales);
      } else {
        labels = evidencias.por_tipo_entidad.map((e) => e.tipo);
        valores = evidencias.por_tipo_entidad.map((e) => e.cantidad);
      }

      if (labels.length > 0) {
        chartEvidenciasInstance.current = new window.Chart(
          canvasEvidenciasRef.current,
          {
            type: 'bar',
            data: {
              labels,
              datasets: [
                {
                  label: 'Total',
                  data: valores,
                  backgroundColor: colores,
                  borderRadius: 6,
                },
              ],
            },
            options: {
              indexAxis: esHorizontal ? 'y' : 'x',
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { display: false } },
              scales: {
                x: {
                  beginAtZero: true,
                  ticks: { color: '#94a3b8' },
                  grid: { color: '#1e293b' },
                },
                y: {
                  beginAtZero: true,
                  ticks: { color: '#94a3b8' },
                  grid: { color: '#1e293b' },
                },
              },
            },
          }
        );
      }
    }
  }, [dashboard, evidencias,herramientas,canales,tabActiva]);

  const descargarArchivo = async (formato) => {
    const params = new URLSearchParams();
    params.append('tipo_reporte', tabActiva.toUpperCase());
    if (fechaInicio) params.append('fecha_inicio', fechaInicio);
    if (fechaFin) params.append('fecha_fin', fechaFin);
    if (prioridad) params.append('prioridad', prioridad);
    if (estatus) params.append('estatus', estatus);
    if (idCapturista) params.append('id_capturista', idCapturista);
    if (idUsuarioAudit) params.append('id_usuario', idUsuarioAudit);
    if (categoriaHerr) params.append('categoria', categoriaHerr);

    const ext = formato === 'excel' ? 'xlsx' : 'pdf';
    const url = `${API_BASE}/exportar/${formato}?${params.toString()}`;

    try {
      const resp = await fetch(url, { headers: obtenerHeadersAuth() });
      if (!resp.ok) {
        alert(`No se pudo descargar el reporte (${resp.status})`);
        return;
      }

      const blob = await resp.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = `reporte_${tabActiva.toLowerCase()}_udint.${ext}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(blobUrl);
    } catch (error) {
      console.error(`Error descargando ${formato}:`, error);
    }
  };

  const badgePrioridad = (p) => {
    const map = {
      BAJA: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
      MEDIA: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
      ALTA: 'bg-orange-500/10 text-orange-400 border-orange-500/30',
      CRITICA: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
    };
    return `inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
      map[p] || map.BAJA
    }`;
  };

  const badgeEstatus = (e) => {
    const map = {
      ABIERTO: 'bg-emerald-500/10 text-emerald-400',
      'EN INVESTIGACION': 'bg-sky-500/10 text-sky-400',
      'EN PAUSA': 'bg-amber-500/10 text-amber-400',
      CERRADO: 'bg-slate-700/40 text-slate-300',
    };
    return `inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${
      map[e] || map.ABIERTO
    }`;
  };

  const sinDatosSegundaGrafica =
    tabActiva === 'herramientas'
      ? herramientas.length === 0
      : tabActiva === 'canales'
      ? canales.length === 0
      : evidencias.por_tipo_entidad.length === 0;

  const tabs = [
    { id: 'casos', label: `Casos (${casos.length})` },
    { id: 'captura', label: 'Captura' },
    { id: 'herramientas', label: 'Herramientas OSINT' },
    { id: 'canales', label: 'Canales' },
    { id: 'auditoria', label: `Auditoría (${auditoria.length})` },
  ];

  return (
    <div translate='no' className="min-h-screen bg-slate-950 text-slate-100 px-6 py-5">
      <div className="w-full space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
          <div className="flex items-center gap-3">
            <div>
              <h1 className="text-xl font-bold text-slate-100">
                Módulo de Reportes
              </h1>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
          <div className="bg-slate-900 rounded-lg border border-slate-800 p-4 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">Casos Abiertos</div>
              <div className="text-3xl font-bold text-emerald-400 mt-1">
                {dashboard.abiertos}
              </div>
            </div>
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-400"></span>
          </div>
          <div className="bg-slate-900 rounded-lg border border-slate-800 p-4 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">Casos en Proceso</div>
              <div className="text-3xl font-bold text-sky-400 mt-1">
                {dashboard.en_proceso}
              </div>
            </div>
            <span className="w-2.5 h-2.5 rounded-full bg-sky-400"></span>
          </div>
          <div className="bg-slate-900 rounded-lg border border-slate-800 p-4 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">Casos Cerrados</div>
              <div className="text-3xl font-bold text-slate-300 mt-1">
                {dashboard.cerrados}
              </div>
            </div>
            <span className="w-2.5 h-2.5 rounded-full bg-slate-500"></span>
          </div>
          <div className="bg-slate-900 rounded-lg border border-slate-800 p-4 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">Evidencias Activas</div>
              <div className="text-3xl font-bold text-indigo-400 mt-1">
                {evidencias.total_evidencias}
              </div>
            </div>
            <span className="w-2.5 h-2.5 rounded-full bg-indigo-400"></span>
          </div>
          <div className="bg-slate-900 rounded-lg border border-slate-800 p-4 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">
                Tiempo Promedio Atención
              </div>
              <div className="text-3xl font-bold text-cyan-400 mt-1">
                {dashboard.tiempo_promedio_atencion_dias > 0
                  ? `${dashboard.tiempo_promedio_atencion_dias} días`
                  : 'Sin cierres'}
              </div>
            </div>
            <span className="w-2.5 h-2.5 rounded-full bg-cyan-400"></span>
          </div>
        </div>

        <div className="bg-slate-900 rounded-lg border border-slate-800 p-4">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
            <div className="md:col-span-2">
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Fecha Inicio
              </label>
              <input
                type="date"
                value={fechaInicio}
                onChange={(e) => setFechaInicio(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 text-slate-100 rounded-md px-2.5 py-1.5 text-sm focus:outline-none focus:border-cyan-500"
              />
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Fecha Fin
              </label>
              <input
                type="date"
                value={fechaFin}
                onChange={(e) => setFechaFin(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 text-slate-100 rounded-md px-2.5 py-1.5 text-sm focus:outline-none focus:border-cyan-500"
              />
            </div>

            {tabActiva === 'auditoria' ? (
              <div className="md:col-span-4">
                <label className="block text-xs font-medium text-slate-400 mb-1">
                  Usuario / UUID (Auditoría)
                </label>
                <input
                  type="text"
                  placeholder="ID, UUID o usuario"
                  value={idUsuarioAudit}
                  onChange={(e) => setIdUsuarioAudit(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-100 rounded-md px-2.5 py-1.5 text-sm focus:outline-none focus:border-cyan-500"
                />
              </div>
            ) : tabActiva === 'herramientas' ? (
              <div className="md:col-span-4">
                <label className="block text-xs font-medium text-slate-400 mb-1">
                  Categoría OSINT
                </label>
                <select
                  value={categoriaHerr}
                  onChange={(e) => setCategoriaHerr(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-100 rounded-md px-2.5 py-1.5 text-sm focus:outline-none focus:border-cyan-500"
                >
                  <option value="">Todas las categorías</option>
                  {categoriasDisponibles.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <>
                <div className="md:col-span-1">
                  <label className="block text-xs font-medium text-slate-400 mb-1">
                    Prioridad
                  </label>
                  <select
                    value={prioridad}
                    onChange={(e) => setPrioridad(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 text-slate-100 rounded-md px-2.5 py-1.5 text-sm focus:outline-none focus:border-cyan-500"
                  >
                    <option value="">Todas</option>
                    <option value="ALTA">Alta</option>
                    <option value="CRITICA">Crítica</option>
                    <option value="MEDIA">Media</option>
                    <option value="BAJA">Baja</option>
                  </select>
                </div>
                <div className="md:col-span-2">
                  <label className="block text-xs font-medium text-slate-400 mb-1">
                    Estatus
                  </label>
                  <select
                    value={estatus}
                    onChange={(e) => setEstatus(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 text-slate-100 rounded-md px-2.5 py-1.5 text-sm focus:outline-none focus:border-cyan-500"
                  >
                    <option value="">Todos</option>
                    <option value="ABIERTO">Abierto</option>
                    <option value="EN INVESTIGACION">En Investigación</option>
                    <option value="EN PAUSA">En Pausa</option>
                    <option value="CERRADO">Cerrado</option>
                  </select>
                </div>
                <div className="md:col-span-1">
                  <label className="block text-xs font-medium text-slate-400 mb-1">
                    Capturista
                  </label>
                  <select
                    value={idCapturista}
                    onChange={(e) => setIdCapturista(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 text-slate-100 rounded-md px-2.5 py-1.5 text-sm focus:outline-none focus:border-cyan-500"
                  >
                    <option value="">Todos</option>
                    {listaCapturistas.map((cap) => (
                      <option key={cap.id_capturista} value={cap.id_capturista}>
                        {cap.nombre}
                      </option>
                    ))}
                  </select>
                </div>
              </>
            )}

            <div className="md:col-span-4 flex flex-wrap justify-start md:justify-end gap-2">
              <button
                onClick={cargarDatos}
                className="inline-flex items-center gap-1.5 bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold px-3 py-2 rounded-md transition"
              >
                Aplicar Filtros
              </button>
              <button
                onClick={() => descargarArchivo('pdf')}
                className="inline-flex items-center gap-1.5 bg-rose-600/90 hover:bg-rose-500 text-white text-xs font-semibold px-3 py-2 rounded-md transition"
              >
                Descargar PDF
              </button>
              <button
                onClick={() => descargarArchivo('excel')}
                className="inline-flex items-center gap-1.5 bg-emerald-600/90 hover:bg-emerald-500 text-white text-xs font-semibold px-3 py-2 rounded-md transition"
              >
                Descargar Excel
              </button>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
          <div className="md:col-span-5 bg-slate-900 rounded-lg border border-slate-800 p-4">
            <h6 className="text-sm font-semibold text-center text-slate-200 mb-3">
              Distribución de Casos por Estatus
            </h6>
            <div className="h-56 flex items-center justify-center">
              {sinDatosCasos && (
                <p className="text-xs text-slate-400 text-center">
                  Sin casos para mostrar con los filtros aplicados.
                </p>
              )}
              <canvas
                ref={canvasCasosRef}
                className={sinDatosCasos ? 'hidden' : ''}
              ></canvas>
            </div>
          </div>
          <div className="md:col-span-7 bg-slate-900 rounded-lg border border-slate-800 p-4">
            <h6 className="text-sm font-semibold text-center text-slate-200 mb-3">
              {tabActiva === 'herramientas'
                ? 'Top 10 Herramientas OSINT Más Utilizadas'
                : tabActiva === 'canales'
                ? 'Comparativa de Consultas por Canal Externo'
                : `Evidencias Recolectadas por Tipo de Entidad (Total: ${evidencias.total_evidencias})`}
            </h6>
            <div className="h-56 flex items-center justify-center">
              {sinDatosSegundaGrafica && (
                <p className="text-xs text-slate-400 text-center">
                  Sin datos estadísticos para mostrar con los filtros aplicados.
                </p>
              )}
              <canvas
                ref={canvasEvidenciasRef}
                className={sinDatosSegundaGrafica ? 'hidden' : ''}
              ></canvas>
            </div>
          </div>
        </div>

        <div className="bg-slate-900 rounded-lg border border-slate-800 p-4">
          <div className="flex flex-wrap justify-between items-center gap-3 mb-4">
            <h6 className="text-sm font-semibold text-slate-200">
              Vista Previa del Reporte
            </h6>
            <div className="flex flex-wrap gap-1.5">
              {tabs.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setTabActiva(t.id)}
                  className={`px-3 py-1 rounded-md text-xs font-semibold transition ${
                    tabActiva === t.id
                      ? 'bg-cyan-600 text-white'
                      : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          <div
            key={`contenedor-tabla-${tabActiva}-${casos.length}-${prioridad}-${estatus}-${idCapturista}`}
            className="overflow-x-auto max-h-60 overflow-y-auto rounded-md border border-slate-800/70"
          >
            {tabActiva === 'casos' && (
              <table className="w-full text-left border-collapse text-sm">
                <thead className="sticky top-0 bg-slate-950 z-10">
                  <tr className="text-slate-400 border-b border-slate-800 text-xs uppercase">
                    <th className="py-2.5 px-3">Número de Caso</th>
                    <th className="py-2.5 px-3">Título de Investigación</th>
                    <th className="py-2.5 px-3">Prioridad</th>
                    <th className="py-2.5 px-3">Estatus</th>
                    <th className="py-2.5 px-3">Capturista</th>
                    <th className="py-2.5 px-3">Fecha Creación</th>
                  </tr>
                </thead>
                <tbody
                  key={`casos-body-${casos.length}-${prioridad}-${estatus}-${idCapturista}`}
                  className="divide-y divide-slate-800"
                >
                  {casos.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-slate-400 text-xs">
                        No se encontraron casos con los filtros seleccionados.
                      </td>
                    </tr>
                  ) : (
                    casos.map((c,idx) => (
                      <tr key={`${c.id_caso}-${c.id_capturista ?? 'na'}-${idx}`}
                          className="hover:bg-slate-800/40">
                        <td className="py-2.5 px-3 font-mono font-semibold text-cyan-400">
                          {c.numero_caso}
                        </td>
                        <td className="py-2.5 px-3 text-slate-100">{c.titulo}</td>
                        <td className="py-2.5 px-3">
                          <span className={badgePrioridad(c.prioridad)}>
                            {c.prioridad}
                          </span>
                        </td>
                        <td className="py-2.5 px-3">
                          <span className={badgeEstatus(c.estatus)}>
                            {c.estatus}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 text-slate-300">
                          {c.id_capturista
                            ? `Capturista #${c.id_capturista}`
                            : 'Sin asignar'}
                        </td>
                        <td className="py-2.5 px-3 font-mono text-xs text-slate-400">
                          {String(c.fecha_apertura || '').replace('T', ' ').slice(0, 16)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            )}

            {tabActiva === 'captura' && (
              <table className="w-full text-left border-collapse text-sm">
                <thead className="sticky top-0 bg-slate-950 z-10">
                  <tr className="text-slate-400 border-b border-slate-800 text-xs uppercase">
                    <th className="py-2.5 px-3">ID Capturista</th>
                    <th className="py-2.5 px-3">Capturista</th>
                    <th className="py-2.5 px-3">Total Capturas</th>
                    <th className="py-2.5 px-3">SHA-256</th>
                    <th className="py-2.5 px-3">Imágenes</th>
                    <th className="py-2.5 px-3">Documentos</th>
                    <th className="py-2.5 px-3">Audios</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {evidencias.por_capturista.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-slate-400 text-xs">
                        No hay registros de captura para los filtros seleccionados.
                      </td>
                    </tr>
                  ) : (
                    evidencias.por_capturista.map((cap) => (
                      <tr key={cap.id_capturista} className="hover:bg-slate-800/40">
                        <td className="py-2.5 px-3 font-mono text-cyan-400">
                          #{cap.id_capturista}
                        </td>
                        <td className="py-2.5 px-3">{cap.nombre}</td>
                        <td className="py-2.5 px-3 font-semibold">{cap.capturas}</td>
                        <td className="py-2.5 px-3 font-mono text-xs text-slate-300">
                          {cap.archivos_sha256}
                        </td>
                        <td className="py-2.5 px-3 text-sky-400">{cap.imagenes ?? 0}</td>
                        <td className="py-2.5 px-3 text-indigo-400">{cap.documentos ?? 0}</td>
                        <td className="py-2.5 px-3 text-emerald-400">{cap.audios ?? 0}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            )}

            {tabActiva === 'herramientas' && (
              <table className="w-full text-left border-collapse text-sm">
                <thead className="sticky top-0 bg-slate-950 z-10">
                  <tr className="text-slate-400 border-b border-slate-800 text-xs uppercase">
                    <th className="py-2.5 px-3">Herramienta OSINT</th>
                    <th className="py-2.5 px-3">Categoría</th>
                    <th className="py-2.5 px-3">Frecuencia de Uso</th>
                    <th className="py-2.5 px-3">Última Ejecución</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {herramientas.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="py-8 text-center text-slate-400 text-xs">
                        No hay herramientas OSINT que coincidan con el filtro aplicado.
                      </td>
                    </tr>
                  ) : (
                    herramientas.map((h) => (
                      <tr key={h.id_herramienta} className="hover:bg-slate-800/40">
                        <td className="py-2.5 px-3 font-semibold text-cyan-400">
                          {h.nombre}
                        </td>
                        <td className="py-2.5 px-3 text-slate-300">{h.categoria}</td>
                        <td className="py-2.5 px-3">{h.consultas} consultas</td>
                        <td className="py-2.5 px-3 font-mono text-xs text-slate-400">
                          {h.ultima_ejecucion}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            )}

            {tabActiva === 'canales' && (
              canales.length === 0 ? (
                <div className="py-8 text-center text-slate-400 text-xs">
                  No se encontraron registros de canales externos en la base de datos.
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                    {canales.map((can, idx) => (
                      <div
                        key={idx}
                        className="bg-slate-950/70 border border-slate-800 rounded-lg p-3"
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-semibold text-cyan-400">
                            {can.canal}
                          </span>
                          <span className="text-xs font-mono text-slate-400">
                            {can.porcentaje_uso ?? 0}%
                          </span>
                        </div>
                        <div className="text-2xl font-bold text-slate-100 mt-1">
                          {can.consultas_totales}
                        </div>
                        <div className="flex gap-3 text-xs mt-1.5">
                          <span className="text-emerald-400">
                            ✓ {can.consultas_exitosas ?? 0} exitosas
                          </span>
                          <span className="text-rose-400">
                            ✕ {can.consultas_fallidas ?? 0} fallidas
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>

                  <table className="w-full text-left border-collapse text-sm">
                    <thead className="sticky top-0 bg-slate-950 z-10">
                      <tr className="text-slate-400 border-b border-slate-800 text-xs uppercase">
                        <th className="py-2.5 px-3">Canal Externo</th>
                        <th className="py-2.5 px-3">Totales</th>
                        <th className="py-2.5 px-3">Exitosas</th>
                        <th className="py-2.5 px-3">Fallidas</th>
                        <th className="py-2.5 px-3">% Uso</th>
                        <th className="py-2.5 px-3">Usuarios</th>
                        <th className="py-2.5 px-3">Latencia</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {canales.map((can, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/40">
                          <td className="py-2.5 px-3 font-semibold text-cyan-400">
                            {can.canal}
                          </td>
                          <td className="py-2.5 px-3 font-semibold">
                            {can.consultas_totales}
                          </td>
                          <td className="py-2.5 px-3 text-emerald-400">
                            {can.consultas_exitosas ?? 0}
                          </td>
                          <td className="py-2.5 px-3 text-rose-400">
                            {can.consultas_fallidas ?? 0}
                          </td>
                          <td className="py-2.5 px-3 font-mono text-xs text-slate-300">
                            {can.porcentaje_uso ?? 0}%
                          </td>
                          <td className="py-2.5 px-3">{can.usuarios_vinculados}</td>
                          <td className="py-2.5 px-3 font-mono text-xs text-slate-300">
                            {can.tiempo_respuesta_ms} ms
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )
            )}

            {tabActiva === 'auditoria' && (
              <table className="w-full text-left border-collapse text-sm">
                <thead className="sticky top-0 bg-slate-950 z-10">
                  <tr className="text-slate-400 border-b border-slate-800 text-xs uppercase">
                    <th className="py-2.5 px-3">Fecha / Hora</th>
                    <th className="py-2.5 px-3">Usuario ID</th>
                    <th className="py-2.5 px-3">Módulo</th>
                    <th className="py-2.5 px-3">Acción</th>
                    <th className="py-2.5 px-3">Entidad</th>
                    <th className="py-2.5 px-3">IP Origen</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {auditoria.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-slate-400 text-xs">
                        No se encontraron eventos de auditoría para los filtros seleccionados.
                      </td>
                    </tr>
                  ) : (
                    auditoria.map((log) => (
                      <tr key={log.id_bitacora} className="hover:bg-slate-800/40">
                        <td className="py-2.5 px-3 font-mono text-xs text-slate-400">
                          {String(log.fecha_evento || '').replace('T', ' ').slice(0, 19)}
                        </td>
                        <td className="py-2.5 px-3 font-semibold">
                          {log.id_usuario
                            ? /^\d+$/.test(String(log.id_usuario))
                              ? `Usuario #${log.id_usuario}`
                              : String(log.id_usuario)
                            : 'N/A'}
                        </td>
                        <td className="py-2.5 px-3">
                          <span className="bg-slate-800 text-cyan-400 px-2 py-0.5 rounded text-xs font-mono">
                            {log.modulo}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 text-slate-200">{log.accion}</td>
                        <td className="py-2.5 px-3 text-slate-400">
                          {log.entidad || '—'}
                        </td>
                        <td className="py-2.5 px-3 font-mono text-xs text-slate-400">
                          {log.ip_origen ? String(log.ip_origen).replace('/32', '') : '—'}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}