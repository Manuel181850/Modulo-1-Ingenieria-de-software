import { useEffect, useState } from 'react';
import {
  consultarEvidencia,
  consultarCustodia,
  cargarArchivo,
  verificarIntegridadArchivo,
  descargarArchivo,
  relacionarEvidencias,
  quitarRelacion,
  etiquetarEvidencia,
  quitarEtiqueta,
  darDeBajaEvidencia,
} from '../services/capturistaApi';
import FormularioEntidadDinamico from './FormularioEntidadDinamico';

const COLORES_ETIQUETA = {
  cyan: 'bg-cyan-950 text-cyan-300 border-cyan-800',
  emerald: 'bg-emerald-950 text-emerald-300 border-emerald-800',
  amber: 'bg-amber-950 text-amber-300 border-amber-800',
  rose: 'bg-rose-950 text-rose-300 border-rose-800',
  violet: 'bg-violet-950 text-violet-300 border-violet-800',
  sky: 'bg-sky-950 text-sky-300 border-sky-800',
  slate: 'bg-slate-800 text-slate-300 border-slate-700',
};

export default function DetalleEvidenciaPanel({
  idEvidencia,
  idCaso,
  puedeEscribir,
  puedeVerSensible,
  tiposEntidad = [],
  evidenciasCaso = [],
  catalogoEtiquetas = [],
  tiposRelacion = [],
  onCerrar,
  onActualizado,
  onSeleccionarOtraEvidencia,
}) {
  const [evidencia, setEvidencia] = useState(null);
  const [custodia, setCustodia] = useState([]);
  const [tab, setTab] = useState('general'); // general | archivos | relaciones | custodia
  const [cargando, setCargando] = useState(true);
  const [mensaje, setMensaje] = useState('');
  const [error, setError] = useState('');
  const [modoEditar, setModoEditar] = useState(false);

  // Estados de formularios secundarios
  const [archivoSeleccionado, setArchivoSeleccionado] = useState(null);
  const [subiendoArchivo, setSubiendoArchivo] = useState(false);
  const [verificaciones, setVerificaciones] = useState({});

  const [destinoRelacion, setDestinoRelacion] = useState('');
  const [tipoRelacion, setTipoRelacion] = useState(tiposRelacion[0] || 'RELACIONADO_CON');
  const [descRelacion, setDescRelacion] = useState('');

  const [nombreEtiqueta, setNombreEtiqueta] = useState('');
  const [colorEtiqueta, setColorEtiqueta] = useState('cyan');

  const [mostrarBaja, setMostrarBaja] = useState(false);
  const [motivoBaja, setMotivoBaja] = useState('');

  const escrituraHabilitada = Boolean(puedeEscribir && evidencia?.activo);

  const cargarTodo = async () => {
    setCargando(true);
    setError('');
    try {
      const det = await consultarEvidencia(idEvidencia);
      setEvidencia(det);
      if (puedeVerSensible) {
        try {
          const hist = await consultarCustodia(idEvidencia);
          setCustodia(Array.isArray(hist) ? hist : []);
        } catch {
          setCustodia([]);
        }
      }
    } catch (err) {
      setError(err.message || 'No se pudo cargar la evidencia.');
    } finally {
      setCargando(false);
    }
  };

  useEffect(() => {
    setModoEditar(false);
    setMostrarBaja(false);
    setMensaje('');
    setVerificaciones({});
    cargarTodo();
  }, [idEvidencia, puedeVerSensible]);

  useEffect(() => {
    if (tiposRelacion.length > 0 && !tipoRelacion) {
      setTipoRelacion(tiposRelacion[0]);
    }
  }, [tiposRelacion]);

  const handleSubirArchivo = async (e) => {
    e.preventDefault();
    if (!archivoSeleccionado) return;
    setError('');
    setMensaje('');
    setSubiendoArchivo(true);
    try {
      await cargarArchivo(idEvidencia, archivoSeleccionado, evidencia?.tipo?.clave);
      setArchivoSeleccionado(null);
      e.target.reset();
      setMensaje('Archivo cargado y registrado con SHA-256.');
      await cargarTodo();
      onActualizado?.();
    } catch (err) {
      setError(err.message || 'Error al subir archivo.');
    } finally {
      setSubiendoArchivo(false);
    }
  };

  const handleVerificarHash = async (idArchivo) => {
    setError('');
    try {
      const res = await verificarIntegridadArchivo(idArchivo);
      setVerificaciones((prev) => ({ ...prev, [idArchivo]: res }));
      if (puedeVerSensible) {
        const hist = await consultarCustodia(idEvidencia);
        setCustodia(hist || []);
      }
    } catch (err) {
      setError(err.message || 'No se pudo verificar el hash SHA-256.');
    }
  };

  const handleDescargar = async (archivo) => {
    setError('');
    try {
      const { hashSha256 } = await descargarArchivo(
        archivo.id_archivo,
        archivo.nombre_original
      );
      setMensaje(
        `Descarga verificada: ${archivo.nombre_original}${
          hashSha256 ? ` (SHA-256: ${hashSha256.slice(0, 16)}...)` : ''
        }`
      );
    } catch (err) {
      setError(err.message || 'No se pudo descargar el archivo.');
    }
  };

  const handleCrearRelacion = async (e) => {
    e.preventDefault();
    if (!destinoRelacion) return;
    setError('');
    setMensaje('');
    try {
      await relacionarEvidencias(idEvidencia, {
        id_evidencia_destino: Number(destinoRelacion),
        tipo_relacion: tipoRelacion.trim(),
        descripcion: descRelacion.trim() ? descRelacion.trim() : null,
      });
      setDestinoRelacion('');
      setDescRelacion('');
      setMensaje('Relación registrada en cadena de custodia.');
      await cargarTodo();
      onActualizado?.();
    } catch (err) {
      setError(err.message || 'No se pudo crear la relación.');
    }
  };

  const handleBajaRelacion = async (idRelacion) => {
    const motivo = window.prompt('Motivo para dar de baja la relación (mín. 5 caracteres):');
    if (!motivo || motivo.trim().length < 5) return;
    setError('');
    try {
      await quitarRelacion(idRelacion, motivo.trim());
      setMensaje('Relación dada de baja.');
      await cargarTodo();
      onActualizado?.();
    } catch (err) {
      setError(err.message || 'No se pudo dar de baja la relación.');
    }
  };

  const handleAgregarEtiqueta = async (e) => {
    e.preventDefault();
    if (!nombreEtiqueta.trim()) return;
    setError('');
    try {
      await etiquetarEvidencia(idEvidencia, {
        nombre: nombreEtiqueta.trim(),
        color: colorEtiqueta,
      });
      setNombreEtiqueta('');
      setMensaje('Etiqueta asignada.');
      await cargarTodo();
      onActualizado?.();
    } catch (err) {
      setError(err.message || 'No se pudo asignar la etiqueta.');
    }
  };

  const handleQuitarEtiqueta = async (idEtiqueta) => {
    setError('');
    try {
      await quitarEtiqueta(idEvidencia, idEtiqueta);
      setMensaje('Etiqueta retirada.');
      await cargarTodo();
      onActualizado?.();
    } catch (err) {
      setError(err.message || 'No se pudo quitar la etiqueta.');
    }
  };

  const handleBajaLogicaEvidencia = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await darDeBajaEvidencia(idEvidencia, motivoBaja.trim());
      setMostrarBaja(false);
      setMotivoBaja('');
      setMensaje('Evidencia dada de baja lógicamente (conservada en historial).');
      await cargarTodo();
      onActualizado?.();
    } catch (err) {
      setError(err.message || 'No se pudo dar de baja la evidencia.');
    }
  };

  if (cargando) {
    return (
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-6 text-sm text-slate-400">
        Cargando detalle de evidencia #{idEvidencia}...
      </div>
    );
  }

  if (!evidencia) {
    return (
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-6 text-sm text-rose-300">
        {error || 'No se encontró la evidencia.'}
      </div>
    );
  }

  if (modoEditar && escrituraHabilitada) {
    return (
      <FormularioEntidadDinamico
        idCaso={idCaso}
        tiposEntidad={tiposEntidad}
        evidenciaEditar={evidencia}
        onGuardado={async () => {
          setModoEditar(false);
          setMensaje('Evidencia actualizada correctamente.');
          await cargarTodo();
          onActualizado?.();
        }}
        onCancelar={() => setModoEditar(false)}
      />
    );
  }

  const otrasEvidencias = evidenciasCaso.filter(
    (ev) => ev.activo && ev.id_evidencia !== evidencia.id_evidencia
  );

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-lg p-5 space-y-4">
      {/* Encabezado */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-800">
              {evidencia.tipo?.clave}
            </span>
            <span className="text-xs font-mono text-slate-400">
              #{evidencia.id_evidencia} • v{evidencia.version}
            </span>
            {!evidencia.activo && (
              <span className="text-xs font-semibold px-2 py-0.5 rounded bg-rose-950 text-rose-300 border border-rose-800">
                BAJA LÓGICA
              </span>
            )}
            {evidencia.pendiente_archivo && evidencia.activo && (
              <span className="text-xs font-semibold px-2 py-0.5 rounded bg-amber-950 text-amber-300 border border-amber-800">
                Pendiente de archivo
              </span>
            )}
          </div>
          <h3 className="text-lg font-semibold text-slate-100 mt-1 break-all">
            {evidencia.valor_principal}
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {escrituraHabilitada && (
            <>
              <button
                type="button"
                onClick={() => setModoEditar(true)}
                className="px-3 py-1.5 rounded text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 text-white"
              >
                Editar
              </button>
              <button
                type="button"
                onClick={() => setMostrarBaja((v) => !v)}
                className="px-3 py-1.5 rounded text-xs font-semibold bg-rose-950 hover:bg-rose-900 text-rose-200 border border-rose-800"
              >
                Baja lógica
              </button>
            </>
          )}
          <button
            type="button"
            onClick={onCerrar}
            className="px-3 py-1.5 rounded text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-300"
          >
            Cerrar
          </button>
        </div>
      </div>

      {mensaje && (
        <div className="p-2.5 rounded bg-emerald-950/60 border border-emerald-800 text-emerald-200 text-xs">
          {mensaje}
        </div>
      )}
      {error && (
        <div className="p-2.5 rounded bg-rose-950/60 border border-rose-800 text-rose-200 text-xs">
          {error}
        </div>
      )}

      {/* Confirmación de baja lógica */}
      {mostrarBaja && escrituraHabilitada && (
        <form
          onSubmit={handleBajaLogicaEvidencia}
          className="p-3.5 rounded bg-rose-950/30 border border-rose-800 space-y-2"
        >
          <p className="text-xs font-semibold text-rose-200">
            Confirmar baja lógica (no elimina registros ni historial)
          </p>
          <input
            type="text"
            required
            minLength={5}
            maxLength={500}
            value={motivoBaja}
            onChange={(e) => setMotivoBaja(e.target.value)}
            placeholder="Motivo obligatorio (5–500 caracteres)..."
            className="w-full bg-slate-950 border border-rose-800 rounded px-3 py-1.5 text-xs text-slate-100"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setMostrarBaja(false)}
              className="px-3 py-1 text-xs rounded bg-slate-800 text-slate-300"
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="px-3 py-1 text-xs font-semibold rounded bg-rose-600 hover:bg-rose-500 text-white"
            >
              Confirmar baja
            </button>
          </div>
        </form>
      )}

      {/* Sub-navegación del detalle */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-800 pb-2">
        {[
          { id: 'general', label: 'Atributos y Etiquetas' },
          { id: 'archivos', label: `Archivos y SHA-256 (${evidencia.archivos?.length || 0})` },
          { id: 'relaciones', label: `Relaciones (${evidencia.relaciones?.length || 0})` },
          { id: 'custodia', label: `Cadena de Custodia (${custodia.length})` },
        ].map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={`px-3 py-1 rounded text-xs font-semibold transition ${
              tab === item.id
                ? 'bg-cyan-600 text-white'
                : 'bg-slate-950 text-slate-400 hover:text-slate-200'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {/* TAB 1: GENERAL Y ETIQUETAS */}
      {tab === 'general' && (
        <div className="space-y-4 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 bg-slate-950/60 p-3.5 rounded border border-slate-800">
            <div>
              <span className="text-slate-400 block">Fuente</span>
              <span className="text-slate-100 font-medium">{evidencia.fuente}</span>
            </div>
            <div>
              <span className="text-slate-400 block">Herramienta</span>
              <span className="text-slate-100 font-medium">{evidencia.herramienta}</span>
            </div>
            <div>
              <span className="text-slate-400 block">Fecha obtención</span>
              <span className="text-slate-100 font-mono">
                {new Date(evidencia.fecha_obtencion).toLocaleString()}
              </span>
            </div>
          </div>

          <div className="bg-slate-950/60 p-3.5 rounded border border-slate-800 space-y-2">
            <p className="font-semibold text-slate-300 uppercase tracking-wider">
              Atributos registrados
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {Object.entries(evidencia.atributos || {}).map(([k, v]) => (
                <div key={k} className="bg-slate-900 px-3 py-2 rounded border border-slate-800">
                  <span className="text-slate-400 block">{k}</span>
                  <span className="text-slate-100 font-mono break-all">
                    {Array.isArray(v) ? v.join(', ') : String(v)}
                  </span>
                </div>
              ))}
            </div>
            {evidencia.notas && (
              <div className="pt-2 border-t border-slate-800">
                <span className="text-slate-400 block">Notas</span>
                <p className="text-slate-200 whitespace-pre-wrap mt-0.5">{evidencia.notas}</p>
              </div>
            )}
          </div>

          {/* Etiquetas */}
          <div className="bg-slate-950/60 p-3.5 rounded border border-slate-800 space-y-3">
            <p className="font-semibold text-slate-300 uppercase tracking-wider">Etiquetas</p>
            <div className="flex flex-wrap gap-2">
              {(evidencia.etiquetas || []).length === 0 && (
                <span className="text-slate-500">Sin etiquetas asignadas.</span>
              )}
              {(evidencia.etiquetas || []).map((et) => (
                <span
                  key={et.id_etiqueta}
                  className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border text-xs ${
                    COLORES_ETIQUETA[et.color] || COLORES_ETIQUETA.cyan
                  }`}
                >
                  #{et.nombre}
                  {escrituraHabilitada && (
                    <button
                      type="button"
                      onClick={() => handleQuitarEtiqueta(et.id_etiqueta)}
                      className="hover:text-white font-bold ml-1"
                      title="Quitar etiqueta"
                    >
                      ×
                    </button>
                  )}
                </span>
              ))}
            </div>

            {escrituraHabilitada && (
              <form onSubmit={handleAgregarEtiqueta} className="flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  list="etiquetas-sugeridas"
                  minLength={2}
                  maxLength={40}
                  value={nombreEtiqueta}
                  onChange={(e) => setNombreEtiqueta(e.target.value)}
                  placeholder="Nueva o existente (2–40 chars)"
                  className="bg-slate-900 border border-slate-700 rounded px-2.5 py-1 text-xs text-slate-100"
                />
                <datalist id="etiquetas-sugeridas">
                  {catalogoEtiquetas.map((et) => (
                    <option key={et.id_etiqueta} value={et.nombre} />
                  ))}
                </datalist>
                <select
                  value={colorEtiqueta}
                  onChange={(e) => setColorEtiqueta(e.target.value)}
                  className="bg-slate-900 border border-slate-700 rounded px-2 py-1 text-xs text-slate-100"
                >
                  {Object.keys(COLORES_ETIQUETA).map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  className="px-3 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold"
                >
                  Asignar
                </button>
              </form>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: ARCHIVOS Y SHA-256 */}
      {tab === 'archivos' && (
        <div className="space-y-4 text-xs">
          {!puedeVerSensible ? (
            <div className="p-3 rounded bg-amber-950/50 border border-amber-800 text-amber-200">
              Tu rol actual no tiene permiso de lectura sensible para consultar o descargar archivos.
            </div>
          ) : (
            <>
              {escrituraHabilitada && (
                <form
                  onSubmit={handleSubirArchivo}
                  className="flex flex-wrap items-center gap-3 bg-slate-950/60 p-3.5 rounded border border-slate-800"
                >
                  <input
                    type="file"
                    onChange={(e) => setArchivoSeleccionado(e.target.files?.[0] || null)}
                    className="text-slate-300 file:mr-3 file:py-1 file:px-3 file:rounded file:border-0 file:text-xs file:font-semibold file:bg-slate-800 file:text-cyan-300"
                  />
                  <button
                    type="submit"
                    disabled={!archivoSeleccionado || subiendoArchivo}
                    className="px-3.5 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold disabled:opacity-50"
                  >
                    {subiendoArchivo ? 'Subiendo...' : 'Subir archivo (máx. 20 MB)'}
                  </button>
                </form>
              )}

              <div className="space-y-2">
                {(evidencia.archivos || []).length === 0 && (
                  <p className="text-slate-400">No hay archivos adjuntos en esta evidencia.</p>
                )}
                {(evidencia.archivos || []).map((arch) => {
                  const verif = verificaciones[arch.id_archivo];
                  return (
                    <div
                      key={arch.id_archivo}
                      className="p-3 rounded bg-slate-950/60 border border-slate-800 space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <p className="font-semibold text-slate-100">{arch.nombre_original}</p>
                          <p className="text-slate-400">
                            {arch.tipo_mime} • {(arch.tamano_bytes / 1024).toFixed(1)} KB
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => handleVerificarHash(arch.id_archivo)}
                            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-cyan-300 font-semibold"
                          >
                            Verificar SHA-256
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDescargar(arch)}
                            className="px-2.5 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold"
                          >
                            Descargar
                          </button>
                        </div>
                      </div>
                      <div className="font-mono text-[11px] text-slate-400 break-all bg-slate-900 p-2 rounded">
                        SHA-256: {arch.hash_sha256}
                      </div>
                      {verif && (
                        <div
                          className={`p-2 rounded border ${
                            verif.integro
                              ? 'bg-emerald-950/60 border-emerald-800 text-emerald-200'
                              : 'bg-rose-950/70 border-rose-700 text-rose-200'
                          }`}
                        >
                          {verif.integro
                            ? 'Íntegro: el hash en disco coincide exactamente con la base de datos.'
                            : 'ALERTA: el hash actual NO coincide con el registrado.'}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 3: RELACIONES */}
      {tab === 'relaciones' && (
        <div className="space-y-4 text-xs">
          {escrituraHabilitada && (
            <form
              onSubmit={handleCrearRelacion}
              className="grid grid-cols-1 md:grid-cols-4 gap-2 bg-slate-950/60 p-3.5 rounded border border-slate-800"
            >
              <select
                required
                value={destinoRelacion}
                onChange={(e) => setDestinoRelacion(e.target.value)}
                className="bg-slate-900 border border-slate-700 rounded px-2.5 py-1.5 text-slate-100"
              >
                <option value="">Evidencia destino...</option>
                {otrasEvidencias.map((ev) => (
                  <option key={ev.id_evidencia} value={ev.id_evidencia}>
                    #{ev.id_evidencia} [{ev.tipo?.clave}] {ev.valor_principal}
                  </option>
                ))}
              </select>

              <input
                type="text"
                list="tipos-relacion-list"
                required
                minLength={3}
                maxLength={50}
                value={tipoRelacion}
                onChange={(e) => setTipoRelacion(e.target.value)}
                placeholder="Tipo relación (ej. USA_CORREO)"
                className="bg-slate-900 border border-slate-700 rounded px-2.5 py-1.5 text-slate-100"
              />
              <datalist id="tipos-relacion-list">
                {tiposRelacion.map((tr) => (
                  <option key={tr} value={tr} />
                ))}
              </datalist>

              <input
                type="text"
                maxLength={1000}
                value={descRelacion}
                onChange={(e) => setDescRelacion(e.target.value)}
                placeholder="Descripción opcional..."
                className="bg-slate-900 border border-slate-700 rounded px-2.5 py-1.5 text-slate-100"
              />

              <button
                type="submit"
                className="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold"
              >
                Vincular
              </button>
            </form>
          )}

          <div className="space-y-2">
            {(evidencia.relaciones || []).length === 0 && (
              <p className="text-slate-400">Sin relaciones activas registradas.</p>
            )}
            {(evidencia.relaciones || []).map((rel) => (
              <div
                key={rel.id_relacion}
                className="flex flex-wrap items-center justify-between gap-2 p-3 rounded bg-slate-950/60 border border-slate-800"
              >
                <div>
                  <span className="font-mono text-cyan-400 font-semibold">
                    {rel.direccion === 'SALIENTE' ? '→' : '←'} {rel.tipo_relacion}
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      onSeleccionarOtraEvidencia?.(rel.evidencia_relacionada.id_evidencia)
                    }
                    className="ml-2 text-slate-100 hover:text-cyan-300 underline"
                  >
                    #{rel.evidencia_relacionada.id_evidencia} [{rel.evidencia_relacionada.tipo}]{' '}
                    {rel.evidencia_relacionada.valor_principal}
                  </button>
                  {rel.descripcion && (
                    <p className="text-slate-400 mt-0.5">{rel.descripcion}</p>
                  )}
                </div>
                {escrituraHabilitada && (
                  <button
                    type="button"
                    onClick={() => handleBajaRelacion(rel.id_relacion)}
                    className="px-2.5 py-1 rounded bg-slate-800 hover:bg-rose-900/70 text-rose-300"
                  >
                    Quitar relación
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: CADENA DE CUSTODIA */}
      {tab === 'custodia' && (
        <div className="space-y-2 text-xs">
          {!puedeVerSensible ? (
            <div className="p-3 rounded bg-amber-950/50 border border-amber-800 text-amber-200">
              La cadena de custodia está restringida a ADMINISTRADOR y CAPTURISTA asignado.
            </div>
          ) : custodia.length === 0 ? (
            <p className="text-slate-400">No hay movimientos de custodia registrados.</p>
          ) : (
            custodia.map((mov) => (
              <div
                key={mov.id_movimiento}
                className="p-3 rounded bg-slate-950/60 border border-slate-800 space-y-1"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-cyan-400">
                    {mov.accion} (v{mov.version})
                  </span>
                  <span className="font-mono text-slate-400">
                    Usuario #{mov.id_usuario} • {new Date(mov.fecha_movimiento).toLocaleString()}
                  </span>
                </div>
                {mov.motivo && <p className="text-slate-200">Motivo: {mov.motivo}</p>}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
