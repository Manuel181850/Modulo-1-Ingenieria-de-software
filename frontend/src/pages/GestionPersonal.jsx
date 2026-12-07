import { useState } from 'react';
import { Bell, ShieldAlert } from 'lucide-react';
import SelectField from '../components/SelectField';
import { formatEmailDomainTag } from '../data/mockUdintData';

function formatUserOptionLabel(usuario) {
  const tag = usuario.correo
    ? formatEmailDomainTag(usuario.correo)
    : usuario.usuario
      ? `@${usuario.usuario}`
      : `ID ${usuario.id_usuario}`;
  const inactiveTag = usuario.activo ? '' : ' · Inactivo';
  return `${usuario.nombre_completo} (${tag} · ${usuario.rol}${inactiveTag})`;
}

function buildStaffOptions(list, currentId, usuariosMap) {
  const options = [
    { value: '', label: 'Sin asignar' },
    ...list.map((usuario) => ({
      value: String(usuario.id_usuario),
      label: formatUserOptionLabel(usuario),
    })),
  ];

  if (
    currentId &&
    !options.some((opt) => String(opt.value) === String(currentId))
  ) {
    const existing = usuariosMap?.get(Number(currentId));
    options.push({
      value: String(currentId),
      label: existing
        ? formatUserOptionLabel(existing)
        : `Usuario #${currentId} (actual)`,
    });
  }

  return options;
}

export default function GestionPersonal({
  casos,
  selectedCaso,
  investigadores,
  capturistas,
  usuariosMap,
  isBackendOnline = false,
  usuariosApiStatus = 'fallback',
  isSubmitting = false,
  onSelectCaso,
  onActualizarResponsables,
}) {
  const [personalInvestigadorId, setPersonalInvestigadorId] = useState(() => {
    const activeInv = selectedCaso?.asignaciones.find(
      (asig) => asig.activo && asig.rol_en_caso === 'INVESTIGADOR'
    );
    return activeInv ? String(activeInv.id_usuario) : '';
  });

  const [personalCapturistaId, setPersonalCapturistaId] = useState(() => {
    const activeCap = selectedCaso?.asignaciones.find(
      (asig) => asig.activo && asig.rol_en_caso === 'CAPTURISTA'
    );
    return activeCap ? String(activeCap.id_usuario) : '';
  });

  const folioOptions = casos.map((caso) => ({
    value: String(caso.id_caso),
    label: `${caso.numero_caso} — ${caso.titulo}`,
  }));

  const investigadorOptions = buildStaffOptions(
    investigadores,
    personalInvestigadorId,
    usuariosMap
  );
  const capturistaOptions = buildStaffOptions(
    capturistas,
    personalCapturistaId,
    usuariosMap
  );

  async function handleSubmit(event) {
    event.preventDefault();
    await onActualizarResponsables({
      investigadorId: personalInvestigadorId,
      capturistaId: personalCapturistaId,
    });
  }

  return (
    <section className="space-y-5 rounded-lg border border-slate-800 bg-slate-900 p-5 sm:p-6">
      {/* Encabezado de Gestión de Personal */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-bold uppercase tracking-wide text-slate-100 sm:text-lg">
            GESTIÓN OPERATIVA DE PERSONAL ASIGNADO
          </h2>
          <p className="mt-1 text-xs text-slate-400 sm:text-sm">
            Asigne el rol contextual de investigador o capturista autorizado a
            cada folio activo.
          </p>
        </div>

        <span
          className={`shrink-0 rounded-md border px-2.5 py-1 font-mono text-[11px] font-semibold ${
            usuariosApiStatus === 'connected'
              ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
              : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
          }`}
        >
          {usuariosApiStatus === 'connected'
            ? 'Catálogo real Eq.02'
            : usuariosApiStatus === 'auth_required'
              ? 'Requiere login Admin'
              : 'Catálogo local'}
        </span>
      </div>

      {isBackendOnline && usuariosApiStatus === 'auth_required' && (
        <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/35 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <p>
            No se pudo cargar el catálogo real de usuarios (401/403). Inicia
            sesión en <span className="font-mono font-semibold">/login</span>{' '}
            con una cuenta{' '}
            <span className="font-mono font-semibold">ADMINISTRADOR</span> para
            listar los usuarios registrados en PostgreSQL.
          </p>
        </div>
      )}

      {!selectedCaso ? (
        <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-8 text-center text-sm text-slate-400">
          No hay expedientes disponibles para asignar personal.
        </div>
      ) : (
        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-lg border border-slate-800 bg-slate-950/70 p-4 sm:p-6"
        >
          <SelectField
            id="selector-folio-personal"
            label="Seleccionar Folio de Caso"
            value={String(selectedCaso?.id_caso || '')}
            options={folioOptions}
            buttonClassName="border-cyan-500/30 bg-slate-900/90"
            valueClassName="font-mono text-xs font-semibold text-cyan-400 sm:text-sm"
            chevronClassName="text-cyan-400"
            optionClassName="font-mono text-xs sm:text-sm"
            onChange={(event) => onSelectCaso(Number(event.target.value))}
          />

          <SelectField
            id="investigador-cargo"
            label="Investigador a Cargo (Rol contextual en expediente)"
            value={personalInvestigadorId}
            options={investigadorOptions}
            onChange={(event) => setPersonalInvestigadorId(event.target.value)}
          />

          <SelectField
            id="capturista-auxiliar"
            label="Capturista Auxiliar Autorizado"
            value={personalCapturistaId}
            options={capturistaOptions}
            onChange={(event) => setPersonalCapturistaId(event.target.value)}
          />

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-md bg-cyan-600 px-4 py-2.5 text-sm font-semibold text-slate-100 transition-colors hover:bg-cyan-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/70 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSubmitting
              ? 'Actualizando y notificando...'
              : 'Actualizar Responsables del Expediente'}
          </button>

          <p className="flex items-center gap-2 text-xs text-slate-400">
            <Bell className="h-3.5 w-3.5 shrink-0 text-cyan-400" />
            <span>
              {isBackendOnline
                ? 'Al guardar cambios se envía notificación automática a cada usuario afectado mediante /api/v1/notificaciones/mensajes (Equipo 2).'
                : 'En modo fallback local las asignaciones se guardan en memoria sin enviar notificaciones al servidor.'}
            </span>
          </p>
        </form>
      )}

      {/* Resumen de Personal Activo */}
      <div className="space-y-2.5 rounded-lg border border-slate-800 bg-slate-950/60 px-4 py-3.5">
        <h3 className="text-xs font-bold text-slate-100">
          Personal Activo Disponible ({investigadores.length}):
        </h3>
        {investigadores.length > 0 ? (
          <ul className="space-y-1.5 text-xs text-slate-400">
            {investigadores.map((usuario) => (
              <li
                key={usuario.id_usuario}
                className="flex flex-wrap items-center justify-between gap-2"
              >
                <span>
                  •{' '}
                  <span className="font-medium text-slate-200">
                    {usuario.nombre_completo}
                  </span>{' '}
                  <span className="font-mono text-[11px] text-slate-400">
                    ({usuario.correo || `@${usuario.usuario}`})
                  </span>
                </span>
                <span className="rounded border border-slate-800 bg-slate-900 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-cyan-400">
                  {usuario.rol}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-xs text-slate-400">
            No hay usuarios activos registrados.
          </p>
        )}
      </div>
    </section>
  );
}
