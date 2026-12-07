import { useEffect, useRef, useState } from 'react';
import { AlertCircle, BookOpenText, Bot, FileSearch, LoaderCircle, MessageSquareText, RotateCcw, Send, ShieldCheck, Sparkles, Wrench } from 'lucide-react';
import { consultarAgente } from './iaApi';

const bienvenida = {
  id: 'bienvenida',
  rol: 'asistente',
  texto: 'Bienvenido al Asistente IA de UDINT. Puedes consultar información de casos y evidencias indicando un ID de caso, o pedir recomendaciones de herramientas OSINT. Las respuestas se obtienen del módulo IA conectado a la plataforma.',
  citas: [],
};

function etiquetaFuente(cita) {
  if (cita.tipo === 'caso') return `Caso ${cita.folio || cita.id}`;
  if (cita.tipo === 'evidencia') return `Evidencia EV-${cita.id}`;
  if (cita.tipo === 'herramienta') return `Herramienta: ${cita.nombre || cita.id}`;
  return `Fuente ${cita.id ?? ''}`.trim();
}

function Fuentes({ citas }) {
  if (!citas?.length) return null;
  return (
    <div className="mt-4 border-t border-slate-700/70 pt-3">
      <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-400">
        <BookOpenText size={14} /> Referencias recuperadas ({citas.length})
      </p>
      <div className="flex flex-wrap gap-2">
        {citas.map((cita, idx) => (
          <span key={`${cita.tipo}-${cita.id}-${idx}`} title={cita.valor || cita.entidad || cita.nombre || ''} className="rounded-md border border-cyan-900/80 bg-cyan-950/40 px-2.5 py-1 text-xs text-cyan-200">
            {etiquetaFuente(cita)}
          </span>
        ))}
      </div>
    </div>
  );
}

export default function IaPage() {
  const [pregunta, setPregunta] = useState('');
  const [idCaso, setIdCaso] = useState('');
  const [mensajes, setMensajes] = useState([bienvenida]);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState('');
  const finRef = useRef(null);
  const abortRef = useRef(null);
  useEffect(() => { finRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [mensajes, cargando]);
  useEffect(() => () => abortRef.current?.abort(), []);

  async function enviar(event) {
    event?.preventDefault();
    const texto = pregunta.trim();
    if (!texto || cargando) return;
    if (idCaso !== '' && (!Number.isSafeInteger(Number(idCaso)) || Number(idCaso) <= 0)) {
      setError('El ID de caso debe ser un número entero positivo.');
      return;
    }
    setError('');
    setPregunta('');
    const casoConsulta = idCaso;
    setMensajes((prev) => [...prev, { id: `pregunta-${Date.now()}`, rol: 'usuario', texto, caso: casoConsulta }]);
    setCargando(true);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const data = await consultarAgente({ pregunta: texto, idCaso: casoConsulta, signal: controller.signal });
      setMensajes((prev) => [...prev, {
        id: `respuesta-${data.id_mensaje || Date.now()}`,
        rol: 'asistente', texto: data.respuesta, citas: data.citas,
        sinInfo: Boolean(data.sin_informacion), registro: data.id_mensaje,
      }]);
    } catch (err) {
      if (err.name !== 'AbortError') {
        setError(err instanceof TypeError ? 'No se pudo conectar con el backend. Comprueba que FastAPI esté iniciado y que la URL de la API sea correcta.' : err.message);
        setPregunta(texto); // Permite reintentar sin volver a escribir.
      }
    } finally {
      setCargando(false);
      abortRef.current = null;
    }
  }

  function limpiar() {
    abortRef.current?.abort();
    setMensajes([bienvenida]);
    setPregunta('');
    setIdCaso('');
    setError('');
    setCargando(false);
  }

  return (
    <div className="min-h-[calc(100vh-60px)] bg-slate-950 px-4 py-6 text-slate-100 sm:px-6">
      <div className="mx-auto max-w-6xl space-y-5">
        <header className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-slate-800 bg-slate-900 px-5 py-4">
          <div className="flex items-center gap-3">
            <span className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 p-2.5 text-cyan-400"><Bot size={23} /></span>
            <div>
              <h1 className="text-lg font-bold tracking-wide sm:text-xl">Asistente IA · UDINT</h1>
              <p className="mt-1 text-xs text-slate-400 sm:text-sm">Equipo 9 · Consultas de casos, evidencias y herramientas OSINT</p>
            </div>
          </div>
          <button type="button" onClick={limpiar} className="inline-flex items-center gap-2 rounded-md border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:bg-slate-800"><RotateCcw size={14} /> Nueva conversación</button>
        </header>

        <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)]">
          <aside className="space-y-4">
            <section className="rounded-lg border border-slate-800 bg-slate-900 p-4">
              <label htmlFor="ia-caso" className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-200"><FileSearch size={16} className="text-cyan-400" /> ID del caso</label>
              <input id="ia-caso" type="number" min="1" step="1" inputMode="numeric" value={idCaso} onChange={(e) => setIdCaso(e.target.value)} placeholder="Opcional, ej. ID numérico" className="w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm outline-none placeholder:text-slate-500 focus:border-cyan-500" />
              <p className="mt-2 text-xs leading-relaxed text-slate-400">Usa el <strong>ID numérico de la base de datos</strong>, no el folio del expediente. Déjalo vacío para consultar herramientas OSINT.</p>
            </section>
            <section className="rounded-lg border border-slate-800 bg-slate-900 p-4">
              <h2 className="mb-3 text-sm font-semibold text-slate-200">Funciones disponibles</h2>
              <div className="space-y-3 text-xs leading-relaxed text-slate-400">
                <p className="flex gap-2"><FileSearch size={16} className="shrink-0 text-cyan-400" /> Consultar casos y evidencias vinculadas.</p>
                <p className="flex gap-2"><Wrench size={16} className="shrink-0 text-cyan-400" /> Recomendar herramientas OSINT.</p>
                <p className="flex gap-2"><ShieldCheck size={16} className="shrink-0 text-cyan-400" /> Mostrar referencias devueltas por el servicio.</p>
              </div>
            </section>
          </aside>

          <section aria-label="Conversación con el asistente" className="flex min-h-[600px] flex-col overflow-hidden rounded-lg border border-slate-800 bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-3">
              <span className="flex items-center gap-2 text-sm font-semibold"><MessageSquareText size={17} className="text-cyan-400" /> Conversación</span>
              <span className="text-xs text-slate-400">API del módulo 9</span>
            </div>
            <div className="max-h-[650px] min-h-[410px] flex-1 space-y-5 overflow-y-auto p-4 sm:p-6" aria-live="polite">
              {mensajes.map((mensaje) => (
                <article key={mensaje.id} className={`flex ${mensaje.rol === 'usuario' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-[95%] rounded-xl px-4 py-3 text-sm leading-7 sm:max-w-[85%] ${mensaje.rol === 'usuario' ? 'bg-cyan-700 text-white' : 'border border-slate-700 bg-slate-950 text-slate-200'}`}>
                    {mensaje.rol === 'asistente' && <div className="mb-1.5 flex items-center gap-2 text-xs font-semibold text-cyan-400"><Sparkles size={13} /> Asistente IA</div>}
                    <p className="whitespace-pre-wrap break-words">{mensaje.texto}</p>
                    {mensaje.rol === 'usuario' && mensaje.caso !== '' && <div className="mt-2 text-xs text-cyan-100">ID de caso: {mensaje.caso}</div>}
                    {mensaje.sinInfo && <p className="mt-2 text-xs text-amber-300">El servicio indicó información insuficiente.</p>}
                    <Fuentes citas={mensaje.citas} />
                  </div>
                </article>
              ))}
              {cargando && <div className="flex items-center gap-2 text-sm text-slate-400" role="status"><LoaderCircle size={17} className="animate-spin text-cyan-400" /> Consultando los registros…</div>}
              <div ref={finRef} />
            </div>
            <div className="border-t border-slate-800 p-4">
              {error && <div role="alert" className="mb-3 flex items-start gap-2 rounded-md border border-rose-800 bg-rose-950/40 px-3 py-2 text-xs text-rose-300"><AlertCircle size={16} className="shrink-0" />{error}</div>}
              <form onSubmit={enviar} className="flex items-end gap-2">
                <label htmlFor="ia-pregunta" className="sr-only">Escribe tu consulta</label>
                <textarea id="ia-pregunta" value={pregunta} onChange={(e) => setPregunta(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); if (pregunta.trim()) enviar(); } }} placeholder="Escribe una pregunta sobre un caso o solicita herramientas OSINT…" rows={2} maxLength={3000} className="min-h-[64px] flex-1 resize-y rounded-md border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm outline-none placeholder:text-slate-500 focus:border-cyan-500" />
                <button type="submit" disabled={cargando || !pregunta.trim()} aria-label="Enviar consulta" className="flex h-11 items-center gap-2 rounded-md bg-cyan-600 px-4 text-sm font-semibold text-white hover:bg-cyan-500 disabled:cursor-not-allowed disabled:opacity-40"><Send size={16} /><span className="hidden sm:inline">Enviar</span></button>
              </form>
              <p className="mt-2 text-xs text-slate-500">Enter para enviar · Shift + Enter para salto de línea. Las respuestas dependen de los registros disponibles en la base de datos.</p>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
