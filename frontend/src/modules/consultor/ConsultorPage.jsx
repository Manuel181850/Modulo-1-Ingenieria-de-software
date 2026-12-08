// Equipo 7 · Módulo Consultor (solo lectura).
// Solo muestra los casos y campos autorizados por el Administrador; cada consulta queda en la bitácora.
import { useCallback, useEffect, useState } from "react";
import { Bell, Download, Eye, FileLock2, Search, Send, ShieldCheck } from "lucide-react";

const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
const P = `${API_BASE}/api/v1/consultor`;

const CAMPOS = {
  titulo: "Título", descripcion: "Descripción", entidad_afectada: "Entidad afectada",
  categoria_delito: "Categoría del delito", prioridad: "Prioridad", estatus: "Estatus",
  fecha_apertura: "Fecha de apertura", fecha_cierre: "Fecha de cierre", evidencia: "Evidencia",
};
const CAMPOS_CASO = Object.keys(CAMPOS).filter((c) => c !== "evidencia");

const leerToken = () => {
  try {
    return window.localStorage.getItem("udint_token") || import.meta.env.VITE_DEV_JWT_TOKEN || "";
  } catch {
    return import.meta.env.VITE_DEV_JWT_TOKEN || "";
  }
};

const fecha = (v) => (v ? new Date(v).toLocaleString("es-MX", { dateStyle: "medium", timeStyle: v.length > 10 ? "short" : undefined }) : "—");

const tarjeta = "bg-slate-900 border border-slate-800 rounded-lg p-5";
const input = "w-full bg-slate-950 border border-slate-700 rounded-md px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-cyan-500";
const btn = "inline-flex items-center gap-1.5 px-3 py-2 rounded-md text-xs font-semibold transition";
const btnPrim = `${btn} bg-cyan-600 hover:bg-cyan-500 text-white`;
const btnSec = `${btn} border border-slate-700 text-slate-300 hover:bg-slate-800`;

export default function ConsultorPage() {
  const [token, setToken] = useState(leerToken());
  const [vista, setVista] = useState("casos");
  const [casos, setCasos] = useState([]);
  const [tituloLista, setTituloLista] = useState("Mis casos autorizados");
  const [filtros, setFiltros] = useState({ numero: "", persona: "", entidad: "" });
  const [ficha, setFicha] = useState(null);
  const [solicitudes, setSolicitudes] = useState([]);
  const [notificaciones, setNotificaciones] = useState([]);
  const [nueva, setNueva] = useState({ numero_caso: "", justificacion: "", campos_solicitados: ["titulo", "estatus"] });
  const [idDev, setIdDev] = useState("");
  const [error, setError] = useState("");
  const [mensaje, setMensaje] = useState("");

  const api = useCallback(async (ruta, opciones = {}) => {
    const r = await fetch(`${P}${ruta}`, {
      ...opciones,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });
    if (!r.ok) {
      let msg = `Error ${r.status}`;
      try {
        const d = await r.json();
        msg = Array.isArray(d.detail) ? d.detail.map((x) => x.msg).join("; ") : d.detail || msg;
      } catch { /* sin cuerpo JSON */ }
      if (r.status === 401) msg = "Inicie sesión con una cuenta de rol Consultor.";
      throw new Error(msg);
    }
    return r;
  }, [token]);

  const ejecutar = async (fn) => {
    setError(""); setMensaje("");
    try { await fn(); } catch (e) { setError(e.message); }
  };

  const cargarCasos = useCallback(() => ejecutar(async () => {
    setCasos(await (await api("/casos")).json());
    setTituloLista("Mis casos autorizados");
  }), [api]);

  const cargarNotificaciones = useCallback(async () => {
    try { setNotificaciones(await (await api("/notificaciones")).json()); } catch { setNotificaciones([]); }
  }, [api]);

  useEffect(() => {
    if (!token) return undefined;
    let vigente = true;
    (async () => {
      try {
        const lista = await (await api("/casos")).json();
        if (vigente) setCasos(lista);
      } catch (e) {
        if (vigente) setError(e.message);
      }
      cargarNotificaciones();
    })();
    return () => { vigente = false; };
  }, [token, api, cargarNotificaciones]);

  const buscar = (e) => {
    e.preventDefault();
    const q = new URLSearchParams(Object.entries(filtros).filter(([, v]) => v.trim()).map(([k, v]) => [k, v.trim()]));
    if (![...q.keys()].length) return cargarCasos();
    ejecutar(async () => {
      setCasos(await (await api(`/casos?${q}`)).json());
      setTituloLista("Resultados de la búsqueda");
    });
  };

  const verFicha = (numero) => ejecutar(async () => {
    setFicha(await (await api(`/casos/${encodeURIComponent(numero)}`)).json());
    setVista("ficha");
  });

  const descargarPdf = () => ejecutar(async () => {
    const blob = await (await api(`/casos/${encodeURIComponent(ficha.numero_caso)}/ficha.pdf`)).blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `ficha_${ficha.numero_caso}.pdf`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  });

  const abrirSolicitudes = (numero = "") => ejecutar(async () => {
    if (numero) setNueva((n) => ({ ...n, numero_caso: numero }));
    setSolicitudes(await (await api("/solicitudes/mias")).json());
    setVista("solicitudes");
  });

  const enviarSolicitud = (e) => {
    e.preventDefault();
    ejecutar(async () => {
      await api("/solicitudes", { method: "POST", body: JSON.stringify(nueva) });
      setNueva({ numero_caso: "", justificacion: "", campos_solicitados: ["titulo", "estatus"] });
      setSolicitudes(await (await api("/solicitudes/mias")).json());
      setMensaje("Solicitud enviada. El Administrador la revisará.");
    });
  };

  const tokenDesarrollo = () => ejecutar(async () => {
    const r = await fetch(`${P}/dev/token`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id_usuario: Number(idDev) }),
    });
    if (!r.ok) throw new Error("El token de desarrollo no está disponible (JWT_AUTH_ENABLED=true).");
    const d = await r.json();
    try { window.localStorage.setItem("udint_token", d.access_token); } catch { /* sin almacenamiento */ }
    setToken(d.access_token);
  });

  const salir = () => {
    try { window.localStorage.removeItem("udint_token"); } catch { /* sin almacenamiento */ }
    setToken(""); setCasos([]); setFicha(null); setVista("casos");
  };

  const aviso = (
    <>
      {error && <p className="text-sm text-rose-400 mt-3" role="alert">{error}</p>}
      {mensaje && <p className="text-sm text-emerald-400 mt-3" role="status">{mensaje}</p>}
    </>
  );

  if (!token) {
    return (
      <div className="max-w-md mx-auto mt-10 px-4">
        <div className={tarjeta}>
          <h1 className="text-lg font-semibold text-cyan-400 flex items-center gap-2"><FileLock2 size={18} /> Módulo Consultor</h1>
          <p className="text-sm text-slate-400 mt-2">
            Acceso exclusivo para el rol <strong>Consultor</strong>. Inicie sesión desde el módulo de Login (Equipo 2).
          </p>
          <div className="mt-4 border-t border-slate-800 pt-4">
            <p className="text-xs text-slate-500 mb-2">Modo desarrollo: generar token de consultor de prueba</p>
            <div className="flex gap-2">
              <input className={input} placeholder="id_usuario (p. ej. 701)" value={idDev} onChange={(e) => setIdDev(e.target.value)} />
              <button className={btnPrim} onClick={tokenDesarrollo} disabled={!idDev}>Entrar</button>
            </div>
          </div>
          {aviso}
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-lg font-semibold text-cyan-400 flex items-center gap-2"><ShieldCheck size={18} /> Módulo Consultor · solo lectura</h1>
        <div className="flex flex-wrap gap-1.5">
          <button className={btnSec} onClick={() => { setVista("casos"); cargarCasos(); }}>Inicio</button>
          <button className={btnSec} onClick={() => abrirSolicitudes()}>Mis solicitudes</button>
          <button className={btnSec} onClick={() => { cargarNotificaciones(); setVista("notificaciones"); }}>
            <Bell size={14} /> Notificaciones
            {notificaciones.length > 0 && <span className="ml-1 rounded-full bg-rose-500 px-1.5 text-[10px] text-white">{notificaciones.length}</span>}
          </button>
          <button className={`${btn} border border-rose-800 text-rose-300 hover:bg-rose-950`} onClick={salir}>Salir</button>
        </div>
      </div>

      {vista === "casos" && (
        <>
          <form onSubmit={buscar} className={`${tarjeta} grid gap-3 md:grid-cols-4`}>
            <input className={input} placeholder="Número de caso (UDINT-2026-0001)" value={filtros.numero} onChange={(e) => setFiltros({ ...filtros, numero: e.target.value })} />
            <input className={input} placeholder="Persona (nombre o alias)" value={filtros.persona} onChange={(e) => setFiltros({ ...filtros, persona: e.target.value })} />
            <input className={input} placeholder="Entidad (organización, dominio…)" value={filtros.entidad} onChange={(e) => setFiltros({ ...filtros, entidad: e.target.value })} />
            <div className="flex gap-2">
              <button className={btnPrim} type="submit"><Search size={14} /> Buscar</button>
              <button className={btnSec} type="button" onClick={() => { setFiltros({ numero: "", persona: "", entidad: "" }); cargarCasos(); }}>Ver mis casos</button>
            </div>
          </form>
          <div className={tarjeta}>
            <h2 className="text-sm font-semibold text-slate-200 mb-3">{tituloLista}</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-slate-400 border-b border-slate-800">
                  <tr><th className="py-2 pr-3">Número</th><th className="pr-3">Título</th><th className="pr-3">Estatus</th><th className="pr-3">Prioridad</th><th /></tr>
                </thead>
                <tbody>
                  {casos.map((c) => (
                    <tr key={c.numero_caso} className="border-b border-slate-800/60">
                      <td className="py-2 pr-3 font-mono text-xs">{c.numero_caso}</td>
                      <td className="pr-3">{c.titulo ?? "—"}</td>
                      <td className="pr-3">{c.estatus ?? "—"}</td>
                      <td className="pr-3">{c.prioridad ?? "—"}</td>
                      <td className="text-right"><button className={btnSec} onClick={() => verFicha(c.numero_caso)}><Eye size={14} /> Ver ficha</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {casos.length === 0 && (
              <p className="text-sm text-slate-400 mt-3">
                Sin resultados entre sus casos autorizados.{" "}
                <button className="text-cyan-400 underline" onClick={() => abrirSolicitudes(filtros.numero.trim())}>Solicitar acceso</button>
              </p>
            )}
            {aviso}
          </div>
        </>
      )}

      {vista === "ficha" && ficha && (
        <div className={tarjeta}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-100">Caso {ficha.numero_caso}</h2>
              <span className={`inline-block mt-1 text-[11px] font-semibold px-2 py-0.5 rounded ${ficha.datos_enmascarados ? "bg-slate-800 text-slate-300" : "bg-amber-500/10 text-amber-400"}`}>
                {ficha.datos_enmascarados ? "Datos sensibles enmascarados" : "Consulta sensible (sin máscara)"}
              </span>
            </div>
            <div className="flex gap-2">
              <button className={btnPrim} onClick={descargarPdf}><Download size={14} /> Descargar ficha (PDF)</button>
              <button className={btnSec} onClick={() => setVista("casos")}>Volver</button>
            </div>
          </div>
          <p className="text-xs text-slate-500 mt-3">Vista de solo lectura. Solo se muestran los campos que el Administrador autorizó.</p>
          <dl className="grid md:grid-cols-[200px_1fr] gap-x-4 gap-y-2 mt-3 text-sm">
            {CAMPOS_CASO.filter((k) => k in ficha).map((k) => (
              <div key={k} className="contents">
                <dt className="text-slate-400 font-semibold">{CAMPOS[k]}</dt>
                <dd className="text-slate-100">{k.startsWith("fecha") ? fecha(ficha[k]) : ficha[k] ?? "—"}</dd>
              </div>
            ))}
          </dl>
          {ficha.evidencia && (
            <div className="mt-5 overflow-x-auto">
              <h3 className="text-sm font-semibold text-slate-200 mb-2">Evidencia</h3>
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-slate-400 border-b border-slate-800">
                  <tr><th className="py-2 pr-3">Tipo</th><th className="pr-3">Valor</th><th className="pr-3">Fuente</th><th>Obtenida</th></tr>
                </thead>
                <tbody>
                  {ficha.evidencia.map((ev, i) => (
                    <tr key={i} className="border-b border-slate-800/60">
                      <td className="py-2 pr-3">{ev.tipo}</td><td className="pr-3 font-mono text-xs">{ev.valor_principal}</td>
                      <td className="pr-3">{ev.fuente}</td><td>{fecha(ev.fecha_obtencion)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {aviso}
        </div>
      )}

      {vista === "solicitudes" && (
        <>
          <form onSubmit={enviarSolicitud} className={`${tarjeta} space-y-3`}>
            <h2 className="text-sm font-semibold text-slate-200">Solicitar acceso a un caso</h2>
            <input className={input} required placeholder="Número de caso" value={nueva.numero_caso} onChange={(e) => setNueva({ ...nueva, numero_caso: e.target.value })} />
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-300">
              {Object.entries(CAMPOS).map(([k, v]) => (
                <label key={k} className="flex items-center gap-1.5">
                  <input type="checkbox" checked={nueva.campos_solicitados.includes(k)}
                    onChange={(e) => setNueva({ ...nueva, campos_solicitados: e.target.checked ? [...nueva.campos_solicitados, k] : nueva.campos_solicitados.filter((x) => x !== k) })} />
                  {v}
                </label>
              ))}
            </div>
            <textarea className={input} required minLength={20} maxLength={1000} rows={3} placeholder="Justificación (mínimo 20 caracteres)"
              value={nueva.justificacion} onChange={(e) => setNueva({ ...nueva, justificacion: e.target.value })} />
            <button className={btnPrim} type="submit"><Send size={14} /> Enviar solicitud</button>
            {aviso}
          </form>
          <div className={tarjeta}>
            <h2 className="text-sm font-semibold text-slate-200 mb-3">Mis solicitudes</h2>
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-slate-400 border-b border-slate-800">
                <tr><th className="py-2 pr-3">Caso</th><th className="pr-3">Fecha</th><th className="pr-3">Estado</th><th>Respuesta</th></tr>
              </thead>
              <tbody>
                {solicitudes.map((s) => (
                  <tr key={s.id_solicitud} className="border-b border-slate-800/60">
                    <td className="py-2 pr-3 font-mono text-xs">{s.numero_caso}</td><td className="pr-3">{fecha(s.fecha_solicitud)}</td>
                    <td className={`pr-3 font-semibold ${s.estado === "APROBADA" ? "text-emerald-400" : s.estado === "RECHAZADA" ? "text-rose-400" : "text-amber-400"}`}>{s.estado}</td>
                    <td>{s.motivo_resolucion ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {vista === "notificaciones" && (
        <div className={tarjeta}>
          <h2 className="text-sm font-semibold text-slate-200 mb-3">Notificaciones</h2>
          {notificaciones.length === 0 ? <p className="text-sm text-slate-400">No tiene notificaciones.</p> : (
            <ul className="divide-y divide-slate-800 text-sm">
              {notificaciones.map((n, i) => <li key={i} className="py-2">{fecha(n.fecha)} · {n.mensaje}</li>)}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
