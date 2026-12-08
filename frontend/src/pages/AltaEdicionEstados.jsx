import { useMemo, useState } from 'react';
import { Lock } from 'lucide-react';
import SelectField from '../components/SelectField';
import StatusBadge from '../components/StatusBadge';
import {
  ESTATUS_STATE_MACHINE_OPTIONS,
  ESTATUS_TRANSICIONES_PERMITIDAS,
  PRIORIDADES,
} from '../data/mockUdintData';

export default function AltaEdicionEstados({
  casos,
  selectedCaso,
  isNuevoExpediente,
  nextConsecutiveFolio,
  isSubmitting = false,
  onSelectCaso,
  onGenerarConsecutivo,
  onGuardarExpediente,
  onRegresarPanel,
}) {
  const [formCategoria, setFormCategoria] = useState(() =>
    isNuevoExpediente ? '' : selectedCaso?.categoria_delito || ''
  );
  const [formEntidad, setFormEntidad] = useState(() =>
    isNuevoExpediente ? '' : selectedCaso?.entidad_afectada || ''
  );
  const [formEstatus, setFormEstatus] = useState(() =>
    isNuevoExpediente ? 'ABIERTO' : selectedCaso?.estatus || 'ABIERTO'
  );
  const [formPrioridad, setFormPrioridad] = useState(() =>
    isNuevoExpediente ? 'MEDIA' : selectedCaso?.prioridad || 'MEDIA'
  );
  const [formTitulo, setFormTitulo] = useState(() =>
    isNuevoExpediente ? '' : selectedCaso?.titulo || ''
  );
  const [formDescripcion, setFormDescripcion] = useState(() =>
    isNuevoExpediente ? '' : selectedCaso?.descripcion || ''
  );
  const [formJustificacion, setFormJustificacion] = useState('');
  const [attemptedSubmit, setAttemptedSubmit] = useState(false);

  const isClosedCase = !isNuevoExpediente && selectedCaso?.estatus === 'CERRADO';
  const isReopening = isClosedCase && formEstatus === 'EN INVESTIGACION';
  const hasAsignados = Boolean(
    selectedCaso?.asignaciones?.some((asig) => asig.activo)
  );

  const statusOptions = useMemo(() => {
    if (isNuevoExpediente) {
      return ESTATUS_STATE_MACHINE_OPTIONS.map((option) => {
        if (option.value === 'ABIERTO') {
          return { ...option, hint: '(estatus inicial recomendado)' };
        }
        if (option.value === 'EN INVESTIGACION') {
          return {
            ...option,
            disabled: true,
            hint: '(asigna personal primero en Tab 3)',
          };
        }
        if (option.value === 'EN PAUSA') {
          return {
            ...option,
            disabled: true,
            hint: '(no permitido desde ABIERTO)',
          };
        }
        return { ...option, hint: '(cierre/cancelación)' };
      });
    }

    const currentStatus = selectedCaso?.estatus || 'ABIERTO';
    const allowedTargets = ESTATUS_TRANSICIONES_PERMITIDAS[currentStatus] || [];

    return ESTATUS_STATE_MACHINE_OPTIONS.map((option) => {
      if (option.value === currentStatus) {
        return { ...option, hint: '(actual)' };
      }
      if (!allowedTargets.includes(option.value)) {
        return {
          ...option,
          disabled: true,
          hint: '(no permitida §4.2)',
        };
      }
      if (
        currentStatus === 'ABIERTO' &&
        option.value === 'EN INVESTIGACION' &&
        !hasAsignados
      ) {
        return {
          ...option,
          disabled: true,
          hint: '(requiere ≥1 asignado en Tab 3)',
        };
      }
      if (currentStatus === 'CERRADO' && option.value === 'EN INVESTIGACION') {
        return {
          ...option,
          hint: '(reapertura extraordinaria admin)',
        };
      }
      return option;
    });
  }, [hasAsignados, isNuevoExpediente, selectedCaso?.estatus]);

  const expedienteOptions = [
    ...(isNuevoExpediente
      ? [
          {
            value: 'NUEVO',
            label: `${nextConsecutiveFolio} - [Nuevo Expediente]`,
          },
        ]
      : []),
    ...casos.map((caso) => ({
      value: String(caso.id_caso),
      label: `${caso.numero_caso} - ${caso.titulo}`,
    })),
  ];

  const fieldErrors = {
    categoria: attemptedSubmit && formCategoria.trim().length < 3,
    titulo: attemptedSubmit && formTitulo.trim().length < 5,
    descripcion: attemptedSubmit && formDescripcion.trim().length < 10,
    justificacion: attemptedSubmit && formJustificacion.trim().length < 5,
  };

  async function handleSubmit(event) {
    event.preventDefault();
    setAttemptedSubmit(true);
    const saved = await onGuardarExpediente({
      categoria: formCategoria,
      entidad_afectada: formEntidad,
      estatus: formEstatus,
      prioridad: formPrioridad,
      titulo: formTitulo,
      descripcion: formDescripcion,
      justificacion: formJustificacion,
    });
    if (saved) {
      setFormJustificacion('');
      setAttemptedSubmit(false);
    }
  }

  return (
    <section className="space-y-5 rounded-lg border border-slate-800 bg-slate-900 p-5 sm:p-6">
      {/* Encabezado de Máquina de Estados */}
      <div className="flex flex-col gap-4 border-b border-slate-800 pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-bold uppercase tracking-wide text-slate-100 sm:text-lg">
            MÁQUINA DE ESTADOS E INTEGRACIÓN DE EXPEDIENTE
          </h2>
          <p className="mt-1 text-xs text-slate-400 sm:text-sm">
            La justificación quedará registrada de forma irrevocable en la
            auditoría.
          </p>
        </div>

        <button
          type="button"
          onClick={onGenerarConsecutivo}
          className="shrink-0 self-start rounded-md border border-slate-700 bg-slate-800/80 px-4 py-2 text-xs font-semibold text-cyan-400 transition-colors hover:border-cyan-500/50 hover:bg-slate-800 hover:text-cyan-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/70 sm:self-center sm:text-sm"
        >
          + Generar Consecutivo
        </button>
      </div>

      {!isNuevoExpediente && !selectedCaso ? (
        <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-8 text-center text-sm text-slate-400">
          <p>No hay expedientes registrados todavía.</p>
          <button
            type="button"
            onClick={onGenerarConsecutivo}
            className="mt-3 rounded-md bg-cyan-600 px-4 py-2 text-xs font-semibold text-slate-100 transition-colors hover:bg-cyan-500"
          >
            + Crear primer expediente
          </button>
        </div>
      ) : (
        <form
          onSubmit={handleSubmit}
          noValidate
          className="space-y-5 rounded-lg border border-slate-800 bg-slate-950/70 p-4 sm:p-6"
        >
          {/* Aviso de solo lectura cuando el caso está CERRADO (§4.2) */}
          {isClosedCase && (
            <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/35 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
              <Lock className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              <p>
                <span className="font-semibold text-amber-100">
                  Expediente CERRADO (modo solo lectura):
                </span>{' '}
                sus metadatos están bloqueados. Para reactivarlo, cambia el
                estatus a{' '}
                <span className="font-mono font-semibold">
                  EN INVESTIGACION
                </span>{' '}
                e ingresa el motivo de reapertura extraordinaria.
              </p>
            </div>
          )}

          {/* Fila 1: Seleccionar Expediente Activo + Entidad o Sector Afectado */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <SelectField
              id="selector-expediente-activo"
              label="Seleccionar Expediente Activo"
              value={
                isNuevoExpediente ? 'NUEVO' : String(selectedCaso?.id_caso || '')
              }
              options={expedienteOptions}
              buttonClassName="border-cyan-500/30 bg-slate-900/90"
              valueClassName="font-mono text-xs font-semibold text-cyan-400 sm:text-sm"
              chevronClassName="text-cyan-400"
              optionClassName="font-mono text-xs sm:text-sm"
              onChange={(event) => {
                if (event.target.value === 'NUEVO') {
                  onGenerarConsecutivo();
                  return;
                }
                onSelectCaso(Number(event.target.value));
              }}
            />

            <div>
              <label
                htmlFor="entidad-afectada"
                className="mb-1.5 block text-xs font-medium text-slate-400"
              >
                Entidad o Sector Afectado{' '}
                <span className="text-slate-500">(opcional)</span>
              </label>
              <input
                id="entidad-afectada"
                type="text"
                maxLength={100}
                disabled={isClosedCase}
                value={formEntidad}
                onChange={(event) => setFormEntidad(event.target.value)}
                placeholder="Ej. Servidor Central UPSLP, Financiera del Centro..."
                className="w-full rounded-md border border-slate-800 bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none disabled:cursor-not-allowed disabled:opacity-55"
              />
            </div>
          </div>

          {/* Fila 2: Categoría Operativa + Nivel de Prioridad Asignada */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label
                htmlFor="categoria-operativa"
                className="mb-1.5 block text-xs font-medium text-slate-400"
              >
                Categoría Operativa
              </label>
              <input
                id="categoria-operativa"
                type="text"
                required
                disabled={isClosedCase}
                value={formCategoria}
                onChange={(event) => setFormCategoria(event.target.value)}
                placeholder="Ej. Extorsión / Phishing, Fuga de Información..."
                className={`w-full rounded-md border bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none disabled:cursor-not-allowed disabled:opacity-55 ${
                  fieldErrors.categoria
                    ? 'border-rose-500/80'
                    : 'border-slate-800'
                }`}
              />
            </div>

            <SelectField
              id="nivel-prioridad-asignada"
              label="Nivel de Prioridad Asignada"
              value={formPrioridad}
              disabled={isClosedCase}
              options={PRIORIDADES}
              valueClassName="font-semibold uppercase"
              optionClassName="font-semibold uppercase"
              onChange={(event) => setFormPrioridad(event.target.value)}
            />
          </div>

          {/* Fila 3: Estado de la Investigación (Máquina de Estados §4.2) */}
          <div className="space-y-1.5">
            <SelectField
              id="estado-maquina"
              label="Estado de la Investigación (Máquina de Estados §4.2)"
              value={formEstatus}
              options={statusOptions}
              valueClassName="font-mono text-xs sm:text-sm"
              optionClassName="font-mono text-xs sm:text-sm"
              onChange={(event) => setFormEstatus(event.target.value)}
            />
            {!isNuevoExpediente && selectedCaso && (
              <div className="flex flex-wrap items-center gap-2 pt-0.5 text-[11px] text-slate-400">
                <span>Actual:</span>
                <StatusBadge estatus={selectedCaso.estatus} />
                <span className="font-mono">
                  • Transiciones permitidas:{' '}
                  {(
                    ESTATUS_TRANSICIONES_PERMITIDAS[selectedCaso.estatus] || []
                  ).join(' / ')}
                </span>
                {selectedCaso.estatus === 'ABIERTO' && !hasAsignados && (
                  <span className="text-amber-400">
                    • Sin personal asignado
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Fila 4: Título Descriptivo del Caso */}
          <div>
            <label
              htmlFor="titulo-descriptivo-caso"
              className="mb-1.5 block text-xs font-medium text-slate-400"
            >
              Título Descriptivo del Caso
            </label>
            <input
              id="titulo-descriptivo-caso"
              type="text"
              required
              disabled={isClosedCase}
              value={formTitulo}
              onChange={(event) => setFormTitulo(event.target.value)}
              placeholder="Ej. Campaña masiva de Phishing dirigida a directivos"
              className={`w-full rounded-md border bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none disabled:cursor-not-allowed disabled:opacity-55 ${
                fieldErrors.titulo ? 'border-rose-500/80' : 'border-slate-800'
              }`}
            />
          </div>

          {/* Fila 5: Descripción Detallada / Hallazgos Técnicos */}
          <div>
            <label
              htmlFor="descripcion-hallazgos"
              className="mb-1.5 block text-xs font-medium text-slate-400"
            >
              Descripción Detallada / Hallazgos Técnicos
            </label>
            <textarea
              id="descripcion-hallazgos"
              rows={3}
              required
              disabled={isClosedCase}
              value={formDescripcion}
              onChange={(event) => setFormDescripcion(event.target.value)}
              placeholder="Describa los hallazgos técnicos, vectores identificados y alcance del incidente..."
              className={`w-full rounded-md border bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none disabled:cursor-not-allowed disabled:opacity-55 ${
                fieldErrors.descripcion
                  ? 'border-rose-500/80'
                  : 'border-slate-800'
              }`}
            />
          </div>

          {/* Fila 6: Justificación Obligatoria del Cambio o Registro */}
          <div className="space-y-2.5 rounded-lg border border-cyan-500/30 bg-sky-950/20 p-4">
            <label
              htmlFor="justificacion-obligatoria"
              className="block text-xs font-bold uppercase tracking-wider text-cyan-400"
            >
              * JUSTIFICACIÓN OBLIGATORIA DEL CAMBIO O REGISTRO
            </label>
            <p className="text-xs text-slate-400">
              {isReopening
                ? 'Fundamente el motivo extraordinario para reabrir este expediente cerrado:'
                : 'Fundamente la alteración del estado de fuerza u orden de prioridad para la bitácora institucional:'}
            </p>
            <input
              id="justificacion-obligatoria"
              type="text"
              required
              disabled={isClosedCase && !isReopening}
              value={formJustificacion}
              onChange={(event) => setFormJustificacion(event.target.value)}
              placeholder="Ej. Se encontraron nuevos elementos probatorios en el log Eq.04 de la IP institucional."
              className={`w-full rounded-md border bg-slate-950 px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none disabled:cursor-not-allowed disabled:opacity-55 ${
                fieldErrors.justificacion
                  ? 'border-rose-500/80'
                  : 'border-slate-800'
              }`}
            />
          </div>

          {/* Fila 7: Botones de acción */}
          <div className="flex flex-wrap items-center justify-end gap-3 pt-1">
            <button
              type="button"
              onClick={onRegresarPanel}
              className="rounded-md border border-slate-700 bg-slate-800 px-4 py-2 text-xs font-semibold text-slate-200 transition-colors hover:bg-slate-700 hover:text-slate-100 sm:text-sm"
            >
              Regresar al Panel
            </button>
            <button
              type="submit"
              disabled={isSubmitting || (isClosedCase && !isReopening)}
              className="rounded-md bg-cyan-600 px-5 py-2 text-xs font-semibold text-slate-100 transition-colors hover:bg-cyan-500 disabled:cursor-not-allowed disabled:opacity-55 sm:text-sm"
            >
              {isSubmitting
                ? 'Guardando...'
                : isReopening
                  ? 'Autorizar Reapertura y Guardar'
                  : 'Registrar en Bitácora y Guardar'}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
