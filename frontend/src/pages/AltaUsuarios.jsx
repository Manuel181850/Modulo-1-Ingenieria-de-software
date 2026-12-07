import { useMemo, useState } from 'react';
import { Check, Eye, EyeOff, ShieldAlert, UserX } from 'lucide-react';
import SelectField from '../components/SelectField';
import {
  ROLES_DIRECTORIO_OPTIONS,
  ROLES_OPERATIVOS_OPTIONS,
} from '../data/mockUdintData';
import { evaluatePasswordRules } from '../hooks/useUdintAdmin';

const PASSWORD_RULE_ITEMS = [
  { key: 'minLength', label: '8+ caracteres' },
  { key: 'hasUpper', label: 'Mayúscula' },
  { key: 'hasLower', label: 'Minúscula' },
  { key: 'hasNumber', label: 'Número' },
  { key: 'hasSpecial', label: 'Símbolo' },
];

export default function AltaUsuarios({
  usuarios,
  isBackendOnline = false,
  usuariosApiStatus = 'fallback',
  currentSessionUserId = null,
  isSubmitting = false,
  onCrearUsuario,
  onCambiarRolUsuario,
  onDarBajaUsuario,
}) {
  const [nuevoUsuarioForm, setNuevoUsuarioForm] = useState({
    nombre_completo: '',
    usuario: '',
    correo: '',
    password: '',
    rol: 'CAPTURISTA',
  });
  const [showPassword, setShowPassword] = useState(false);
  const [confirmBajaId, setConfirmBajaId] = useState(null);

  const passwordRules = useMemo(
    () => evaluatePasswordRules(nuevoUsuarioForm.password),
    [nuevoUsuarioForm.password]
  );

  async function handleSubmit(event) {
    event.preventDefault();
    const created = await onCrearUsuario(nuevoUsuarioForm);
    if (created) {
      setNuevoUsuarioForm({
        nombre_completo: '',
        usuario: '',
        correo: '',
        password: '',
        rol: 'CAPTURISTA',
      });
      setShowPassword(false);
    }
  }

  return (
    <section className="space-y-5 rounded-lg border border-slate-800 bg-slate-900 p-5 sm:p-6">
      {/* Encabezado de Registro de Usuarios */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-bold uppercase tracking-wide text-slate-100 sm:text-lg">
            REGISTRO OBLIGATORIO DE USUARIOS INSTITUCIONALES
          </h2>
          <p className="mt-1 text-xs text-slate-400 sm:text-sm">
            Alta y gestión de roles vía API del Equipo 2 (
            <span className="font-mono text-xs">/api/v1/auth/usuarios</span>),
            exclusivo para dominio{' '}
            <span className="font-mono text-xs">@upslp.edu.mx</span>.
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
            ? 'API Eq.02 conectada'
            : usuariosApiStatus === 'auth_required'
              ? 'Requiere login Admin'
              : 'Fallback local'}
        </span>
      </div>

      {isBackendOnline && usuariosApiStatus === 'auth_required' && (
        <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/35 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <p>
            Los endpoints de Equipo 2 requieren un JWT con rol{' '}
            <span className="font-mono font-semibold">ADMINISTRADOR</span>.
            Inicia sesión en{' '}
            <span className="font-mono font-semibold">/login</span> y vuelve a
            intentarlo.
          </p>
        </div>
      )}

      {/* Formulario de Alta de Credenciales */}
      <form
        onSubmit={handleSubmit}
        className="space-y-4 rounded-lg border border-slate-800 bg-slate-950/75 p-4 sm:p-6"
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label
              htmlFor="usuario-nombre"
              className="mb-1.5 block text-xs font-medium text-slate-400"
            >
              Nombre Completo del Servidor
            </label>
            <input
              id="usuario-nombre"
              type="text"
              required
              minLength={2}
              maxLength={120}
              value={nuevoUsuarioForm.nombre_completo}
              onChange={(event) =>
                setNuevoUsuarioForm((prev) => ({
                  ...prev,
                  nombre_completo: event.target.value,
                }))
              }
              placeholder="Ej. Dr. Armando Sifuentes"
              className="w-full rounded-md border border-slate-800 bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="usuario-username"
              className="mb-1.5 block text-xs font-medium text-slate-400"
            >
              Nombre de Usuario (login)
            </label>
            <input
              id="usuario-username"
              type="text"
              required
              minLength={3}
              maxLength={50}
              value={nuevoUsuarioForm.usuario}
              onChange={(event) =>
                setNuevoUsuarioForm((prev) => ({
                  ...prev,
                  usuario: event.target.value,
                }))
              }
              placeholder="ej. armando.sifuentes"
              className="w-full rounded-md border border-slate-800 bg-slate-900 px-3 py-2 font-mono text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label
              htmlFor="usuario-correo"
              className="mb-1.5 block text-xs font-medium text-slate-400"
            >
              Correo Electrónico Institucional (Estricto)
            </label>
            <input
              id="usuario-correo"
              type="email"
              required
              value={nuevoUsuarioForm.correo}
              onChange={(event) =>
                setNuevoUsuarioForm((prev) => ({
                  ...prev,
                  correo: event.target.value,
                }))
              }
              placeholder="usuario@upslp.edu.mx"
              className="w-full rounded-md border border-slate-800 bg-slate-900 px-3 py-2 font-mono text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="usuario-password"
              className="mb-1.5 block text-xs font-medium text-slate-400"
            >
              Contraseña Temporal Segura
            </label>
            <div className="relative">
              <input
                id="usuario-password"
                type={showPassword ? 'text' : 'password'}
                required
                minLength={8}
                maxLength={128}
                autoComplete="new-password"
                value={nuevoUsuarioForm.password}
                onChange={(event) =>
                  setNuevoUsuarioForm((prev) => ({
                    ...prev,
                    password: event.target.value,
                  }))
                }
                placeholder="Ej. ClaveSegura1!"
                className="w-full rounded-md border border-slate-800 bg-slate-900 py-2 pl-3 pr-10 font-mono text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none"
              />
              <button
                type="button"
                aria-label={
                  showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'
                }
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-slate-200"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" />
                ) : (
                  <Eye className="h-4 w-4" />
                )}
              </button>
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {PASSWORD_RULE_ITEMS.map((rule) => {
                const ok = passwordRules[rule.key];
                return (
                  <span
                    key={rule.key}
                    className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                      ok
                        ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                        : 'border-slate-800 bg-slate-900 text-slate-500'
                    }`}
                  >
                    {ok ? <Check className="h-2.5 w-2.5" /> : null}
                    {rule.label}
                  </span>
                );
              })}
            </div>
          </div>
        </div>

        <div className="space-y-1">
          <SelectField
            id="usuario-rol"
            label="Rol en Plataforma (Catálogo oficial Equipo 2)"
            value={nuevoUsuarioForm.rol}
            options={ROLES_OPERATIVOS_OPTIONS}
            onChange={(event) =>
              setNuevoUsuarioForm((prev) => ({
                ...prev,
                rol: event.target.value,
              }))
            }
          />
          <p className="text-[11px] text-slate-400">
            El rol <span className="font-mono text-slate-300">INVESTIGADOR</span>{' '}
            es contextual por expediente y se asigna en la pestaña{' '}
            <span className="font-medium text-slate-300">
              3. Gestión de Personal
            </span>
            .
          </p>
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full rounded-md bg-cyan-600 px-4 py-2.5 text-sm font-semibold text-slate-100 transition-colors hover:bg-cyan-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/70 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isSubmitting ? 'Registrando...' : 'Dar de Alta Credenciales'}
        </button>
      </form>

      {/* Directorio de Credenciales */}
      <div className="space-y-3 pt-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-100 sm:text-sm">
            DIRECTORIO DE CREDENCIALES ({usuarios.length})
          </h3>
          <span className="text-xs text-slate-400">
            Cambia el rol en línea o aplica baja lógica
          </span>
        </div>

        <div className="divide-y divide-slate-800/80 rounded-lg border border-slate-800 bg-slate-950/70">
          {usuarios.map((usuario) => {
            const isSelf =
              currentSessionUserId !== null &&
              usuario.id_usuario === currentSessionUserId;
            const isConfirmingBaja = confirmBajaId === usuario.id_usuario;

            return (
              <div
                key={usuario.id_usuario}
                className={`flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 ${
                  usuario.activo ? '' : 'opacity-60'
                }`}
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-bold text-slate-100">
                      {usuario.nombre_completo}
                    </p>
                    {usuario.usuario ? (
                      <span className="font-mono text-xs text-cyan-400/90">
                        @{usuario.usuario}
                      </span>
                    ) : null}
                    {!usuario.activo && (
                      <span className="rounded border border-rose-500/30 bg-rose-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-rose-300">
                        Inactivo
                      </span>
                    )}
                    {isSelf && (
                      <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 font-mono text-[10px] text-cyan-300">
                        Sesión actual
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 font-mono text-xs text-slate-400">
                    {usuario.correo || 'Sin correo institucional registrado'}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {usuario.activo ? (
                    <>
                      <div className="w-40">
                        <SelectField
                          id={`rol-usuario-${usuario.id_usuario}`}
                          ariaLabel={`Rol de ${usuario.nombre_completo}`}
                          value={usuario.rol}
                          disabled={isSubmitting || isSelf}
                          options={ROLES_DIRECTORIO_OPTIONS}
                          buttonClassName="border-slate-700/80 bg-slate-900 py-1.5 text-xs"
                          valueClassName="font-mono text-[11px] font-semibold uppercase tracking-wide text-cyan-400"
                          optionClassName="font-mono text-xs uppercase"
                          onChange={(event) =>
                            onCambiarRolUsuario(
                              usuario.id_usuario,
                              event.target.value
                            )
                          }
                        />
                      </div>

                      {!isSelf &&
                        (isConfirmingBaja ? (
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={isSubmitting}
                              onClick={async () => {
                                await onDarBajaUsuario(usuario.id_usuario);
                                setConfirmBajaId(null);
                              }}
                              className="rounded-md border border-rose-500/50 bg-rose-600/20 px-2.5 py-1.5 text-xs font-semibold text-rose-200 transition-colors hover:bg-rose-600/35 disabled:opacity-50"
                            >
                              Confirmar
                            </button>
                            <button
                              type="button"
                              disabled={isSubmitting}
                              onClick={() => setConfirmBajaId(null)}
                              className="rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
                            >
                              Cancelar
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            disabled={isSubmitting}
                            title="Baja lógica (activo = false)"
                            onClick={() => setConfirmBajaId(usuario.id_usuario)}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-slate-400 transition-colors hover:border-rose-500/40 hover:text-rose-300 disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            <UserX className="h-3.5 w-3.5" />
                            <span>Baja</span>
                          </button>
                        ))}
                    </>
                  ) : (
                    <span className="shrink-0 rounded-md border border-slate-800 bg-slate-900 px-3 py-1 font-mono text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                      {usuario.rol}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
