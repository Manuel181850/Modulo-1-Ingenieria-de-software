import { useEffect, useState } from "react";
import {
  BookOpen,
  ExternalLink,
  Plus,
  Search,
  ShieldAlert,
  Sparkles,
  Upload,
  Wrench,
  X,
} from "lucide-react";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

const COSTO_BADGE = {
  Gratuita: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
  Freemium: "bg-cyan-500/10 text-cyan-400 border-cyan-500/30",
  "De pago": "bg-amber-500/10 text-amber-400 border-amber-500/30",
};

const FORM_INICIAL = {
  nombre: "",
  descripcion: "",
  categoria: "Dominios",
  url: "https://",
  tipo_dato_entrada: "",  
  modelo_costo: "Gratuita",
  notas_uso_etico_legal: "",
};

const MATERIAL_INICIAL = {
  titulo: "",
  tipo_material: "GUIA",
  descripcion: "",
  url_o_ruta: "",
  categoria_relacionada: "",
};

const obtenerTokenJwt = () => {
  if (typeof window !== "undefined") {
    try {
      return (
        window.localStorage.getItem("token") ||
        window.sessionStorage.getItem("token") ||
        window.localStorage.getItem("access_token") ||
        window.localStorage.getItem("udint_token") ||
        import.meta.env.VITE_DEV_JWT_TOKEN ||
        ""
      );
    } catch {
      return import.meta.env.VITE_DEV_JWT_TOKEN || "";
    }
  }
  return import.meta.env.VITE_DEV_JWT_TOKEN || "";
};

const construirHeaders = (extraHeaders = {}) => {
  const token = obtenerTokenJwt();
  const headers = { ...extraHeaders };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
};

const rolDesdeToken = (token) => {
  try {
    const base64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const payload = JSON.parse(atob(base64));
    return String(payload.rol || "").toUpperCase();
  } catch {
    return "";
  }
};

// Rol de la sesión: primero el del token que se envía al backend; si no se
// puede leer, el que guardó el login en localStorage.usuario_actual.
const obtenerRolActual = () => {
  const rolToken = rolDesdeToken(obtenerTokenJwt());
  if (rolToken) return rolToken;
  try {
    const guardado = window.localStorage.getItem("usuario_actual");
    return String(JSON.parse(guardado || "null")?.rol || "").toUpperCase();
  } catch {
    return "";
  }
};

const textoError = (detail, respaldo) => {
  if (!detail) return respaldo;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => d?.msg || JSON.stringify(d)).join("; ");
  }
  return respaldo;
};

const MENSAJE_SIN_PERMISO_REFERENCIA =
  "No tienes permiso para registrar referencias. Solo un administrador puede hacerlo.";

export default function App() {
  const esAdmin = obtenerRolActual() === "ADMINISTRADOR";
  const [pestana, setPestana] = useState("catalogo");
  const [herramientas, setHerramientas] = useState([]);
  const [categorias, setCategorias] = useState([]);
  const [busqueda, setBusqueda] = useState("");
  const [categoriaFiltro, setCategoriaFiltro] = useState("");
  const [tipoDatoFiltro, setTipoDatoFiltro] = useState("");
  const [modeloFiltro, setModeloFiltro] = useState("");
  const [seleccionada, setSeleccionada] = useState(null);
  const [formHerramienta, setFormHerramienta] = useState(FORM_INICIAL);
  const [editandoId, setEditandoId] = useState(null);
  const [materiales, setMateriales] = useState([]);
  const [formMaterial, setFormMaterial] = useState(MATERIAL_INICIAL);
  const [entidadRec, setEntidadRec] = useState("dominio");
  const [recomendaciones, setRecomendaciones] = useState([]);
  const [mensaje, setMensaje] = useState("");
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);
  const [importando, setImportando] = useState(false);
  const [actualizarExistentes, setActualizarExistentes] = useState(false);

  const cargarCatalogo = async () => {
    setCargando(true);
    setError("");
    try {
      const params = new URLSearchParams();
      if (busqueda.trim()) params.set("q", busqueda.trim());
      if (categoriaFiltro) params.set("categoria", categoriaFiltro);
      if (tipoDatoFiltro.trim()) params.set("tipo_dato", tipoDatoFiltro.trim());
      if (modeloFiltro) params.set("modelo_costo", modeloFiltro);
      params.set("limit", "100");

      const authHeaders = construirHeaders();
      const [resCat, resCats] = await Promise.all([
        fetch(`${API_BASE}/api/v1/herramientas?${params.toString()}`, {
          headers: authHeaders,
        }),
        fetch(`${API_BASE}/api/v1/herramientas/categorias`, {
          headers: authHeaders,
        }),
      ]);
      const dataCat = await resCat.json();
      const dataCats = await resCats.json();
      if (!resCat.ok) throw new Error(dataCat.detail || "Error al cargar catálogo");
      setHerramientas(dataCat.data?.data || []);
      setCategorias(dataCats.data || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setCargando(false);
    }
  };

  const cargarMateriales = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/herramientas/materiales`, {
        headers: construirHeaders(),
      });
      const data = await res.json();
      if (res.ok) {
        setMateriales(data.data || []);
      } else {
        setError(data.detail || "Error al cargar materiales");
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const buscarRecomendaciones = async (tipo = entidadRec) => {
    try {
      const res = await fetch(
        `${API_BASE}/api/v1/herramientas/recomendaciones?tipo_entidad=${encodeURIComponent(tipo)}`,
        { headers: construirHeaders() }
      );
      const data = await res.json();
      if (res.ok) {
        setRecomendaciones(data.data?.data || []);
      } else {
        setError(data.detail || "Error al obtener recomendaciones");
      }
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    cargarCatalogo();
  }, [categoriaFiltro, modeloFiltro]);

  useEffect(() => {
    if (pestana === "referencias") cargarMateriales();
    if (pestana === "recomendaciones") buscarRecomendaciones(entidadRec);
  }, [pestana]);

  const abrirFicha = async (id) => {
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/v1/herramientas/${id}`, {
        headers: construirHeaders(),
      });
      const data = await res.json();
      if (res.ok) {
        setSeleccionada(data.data);
      } else {
        setError(data.detail || "Error al abrir la ficha");
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const guardarHerramienta = async (e) => {
    e.preventDefault();
    setError("");
    setMensaje("");
    const url = editandoId
      ? `${API_BASE}/api/v1/herramientas/${editandoId}`
      : `${API_BASE}/api/v1/herramientas`;
    const method = editandoId ? "PUT" : "POST";
    const res = await fetch(url, {
      method,
      headers: construirHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(formHerramienta),
    });
    const data = await res.json();
    if (!res.ok) {
      setError(data.detail || "No se pudo guardar la herramienta");
      return;
    }
    setMensaje(data.mensaje || "Guardado correctamente");
    setFormHerramienta(FORM_INICIAL);
    setEditandoId(null);
    cargarCatalogo();
  };

  const darDeBaja = async (id) => {
    setError("");
    const res = await fetch(`${API_BASE}/api/v1/herramientas/${id}`, {
      method: "DELETE",
      headers: construirHeaders(),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      setError(data.detail || "No se pudo dar de baja la herramienta");
      return;
    }
    setMensaje("Herramienta dada de baja");
    if (seleccionada?.id_herramienta === id) setSeleccionada(null);
    cargarCatalogo();
  };

  const subirCsv = async (e) => {
    const input = e.target;
    const archivo = input.files?.[0];
    if (!archivo) return;
    setError("");
    setMensaje("");
    if (!archivo.name.toLowerCase().endsWith(".csv")) {
      setError("El archivo debe tener extensión .csv");
      input.value = "";
      return;
    }
    setImportando(true);
    try {
      const formData = new FormData();
      formData.append("archivo", archivo);
      const params = new URLSearchParams();
      if (actualizarExistentes) params.set("actualizar_existentes", "true");
      const consulta = params.toString() ? `?${params.toString()}` : "";
      const res = await fetch(
        `${API_BASE}/api/v1/herramientas/importar-csv${consulta}`,
        {
          method: "POST",
          headers: construirHeaders(),
          body: formData,
        }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(
          textoError(data.detail, `Error al importar CSV (HTTP ${res.status})`)
        );
        return;
      }
      const r = data.data || {};
      setMensaje(
        `CSV importado: ${r.insertadas ?? 0} nuevas, ${r.actualizadas ?? 0} actualizadas, ${r.omitidas ?? 0} omitidas`
      );
      await cargarCatalogo();
    } catch {
      setError("No se pudo conectar con el servidor para importar el CSV");
    } finally {
      setImportando(false);
      input.value = ""; // permite volver a elegir el mismo archivo
    }
  };

  const guardarMaterial = async (e) => {
    e.preventDefault();
    setError("");
    setMensaje("");
    if (!esAdmin) {
      setError(MENSAJE_SIN_PERMISO_REFERENCIA);
      return;
    }
    try {
      const res = await fetch(`${API_BASE}/api/v1/herramientas/materiales`, {
        method: "POST",
        headers: construirHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          ...formMaterial,
          categoria_relacionada: formMaterial.categoria_relacionada || null,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.status === 401) {
        setError("Tu sesión expiró o no es válida. Inicia sesión de nuevo.");
        return;
      }
      if (res.status === 403) {
        setError(MENSAJE_SIN_PERMISO_REFERENCIA);
        return;
      }
      if (!res.ok) {
        setError(textoError(data.detail, "No se pudo registrar el material"));
        return;
      }
      setFormMaterial(MATERIAL_INICIAL);
      setMensaje("Material de referencia agregado");
      cargarMateriales();
    } catch {
      setError("No se pudo conectar con el servidor para registrar la referencia");
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-6">
      <div className="max-w-7xl mx-auto space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <div>
            <h1 className="text-xl font-semibold text-slate-100 flex items-center gap-2">
              <Wrench className="w-5 h-5 text-cyan-400" />
              Herramientas y Referencias OSINT
            </h1>
            <p className="text-sm text-slate-400">
              Catálogo consultable de herramientas, lineamientos éticos y material de apoyo UDINT
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {[
              { id: "catalogo", label: "Catálogo", icon: Search },
              { id: "referencias", label: "Referencias", icon: BookOpen },
              { id: "recomendaciones", label: "Recomendador", icon: Sparkles },
              { id: "admin", label: "Administración", icon: Plus, soloAdmin: true },
            ]
              .filter((t) => !t.soloAdmin || esAdmin)
              .map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setPestana(id)}
                className={`px-3 py-2 rounded-md text-sm font-medium flex items-center gap-1.5 border transition ${
                  pestana === id
                    ? "bg-cyan-600 hover:bg-cyan-500 text-white border-cyan-500"
                    : "bg-slate-900 text-slate-300 border-slate-800 hover:border-slate-700"
                }`}
              >
                <Icon className="w-4 h-4" />
                {label}
              </button>
            ))}
          </div>
        </div>

        {mensaje && (
          <div className="rounded-md bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 px-4 py-2.5 text-sm">
            {mensaje}
          </div>
        )}
        {error && (
          <div className="rounded-md bg-rose-500/10 border border-rose-500/30 text-rose-300 px-4 py-2.5 text-sm">
            {error}
          </div>
        )}

        {pestana === "catalogo" && (
          <div className="space-y-5">
            <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 grid grid-cols-1 md:grid-cols-4 gap-3">
              <div className="flex gap-2">
                <input
                  type="text"
                  value={busqueda}
                  onChange={(e) => setBusqueda(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && cargarCatalogo()}
                  placeholder="Buscar herramienta..."
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-slate-100"
                />
                <button
                  onClick={cargarCatalogo}
                  className="px-3 py-2 rounded-md bg-cyan-600 hover:bg-cyan-500 text-white text-sm"
                >
                  Buscar
                </button>
              </div>
              <select
                value={categoriaFiltro}
                onChange={(e) => setCategoriaFiltro(e.target.value)}
                className="rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-slate-100"
              >
                <option value="">Todas las categorías</option>
                {categorias.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={tipoDatoFiltro}
                onChange={(e) => setTipoDatoFiltro(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && cargarCatalogo()}
                placeholder="Tipo de dato (IP, Dominio, Correo...)"
                className="rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-slate-100"
              />
              <select
                value={modeloFiltro}
                onChange={(e) => setModeloFiltro(e.target.value)}
                className="rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-slate-100"
              >
                <option value="">Todo costo</option>
                <option value="Gratuita">Gratuita</option>
                <option value="Freemium">Freemium</option>
                <option value="De pago">De pago</option>
              </select>
            </div>

            {cargando ? (
              <p className="text-sm text-slate-400">Cargando catálogo...</p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {herramientas.map((h) => (
                  <div
                    key={h.id_herramienta}
                    className="bg-slate-900 border border-slate-800 rounded-lg p-4 flex flex-col justify-between gap-3"
                  >
                    <div className="space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <h2 className="font-semibold text-slate-100">{h.nombre}</h2>
                        <span
                          className={`text-xs px-2 py-0.5 rounded-md border ${
                            COSTO_BADGE[h.modelo_costo] ||
                            "bg-slate-800 text-slate-300 border-slate-700"
                          }`}
                        >
                          {h.modelo_costo}
                        </span>
                      </div>
                      <p className="text-xs text-cyan-400 font-mono">
                        {h.categoria} · Entrada: {h.tipo_dato_entrada}
                      </p>
                      <p className="text-sm text-slate-400 line-clamp-3">
                        {h.descripcion}
                      </p>
                    </div>
                    <div className="flex items-center justify-between pt-2 border-t border-slate-800">
                      <button
                        onClick={() => abrirFicha(h.id_herramienta)}
                        className="text-xs font-medium text-cyan-400 hover:text-cyan-300"
                      >
                        Ver ficha y ética
                      </button>
                      <a
                        href={h.url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-slate-400 hover:text-slate-200 inline-flex items-center gap-1 font-mono"
                      >
                        Abrir <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {pestana === "referencias" && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <form
              onSubmit={guardarMaterial}
              className="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-3 h-fit"
            >
              <h2 className="font-semibold text-slate-100">Nuevo material de apoyo</h2>
              {!esAdmin && (
                <p className="text-xs text-amber-300">
                  Solo los administradores pueden registrar referencias.
                </p>
              )}
              <input
                required
                placeholder="Título"
                value={formMaterial.titulo}
                onChange={(e) =>
                  setFormMaterial({ ...formMaterial, titulo: e.target.value })
                }
                className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
              />
              <select
                value={formMaterial.tipo_material}
                onChange={(e) =>
                  setFormMaterial({ ...formMaterial, tipo_material: e.target.value })
                }
                className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
              >
                <option value="GUIA">GUIA</option>
                <option value="METODOLOGIA">METODOLOGIA</option>
                <option value="DOCUMENTO">DOCUMENTO</option>
                <option value="ENLACE">ENLACE</option>
              </select>
              <input
                required
                placeholder="URL o ruta del recurso"
                value={formMaterial.url_o_ruta}
                onChange={(e) =>
                  setFormMaterial({ ...formMaterial, url_o_ruta: e.target.value })
                }
                className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm font-mono"
              />
              <textarea
                required
                rows={3}
                placeholder="Descripción del documento o metodología"
                value={formMaterial.descripcion}
                onChange={(e) =>
                  setFormMaterial({ ...formMaterial, descripcion: e.target.value })
                }
                className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                onClick={(e) => {
                  // Se valida el permiso al pulsar, antes de la validación del formulario
                  if (!esAdmin) {
                    e.preventDefault();
                    setMensaje("");
                    setError(MENSAJE_SIN_PERMISO_REFERENCIA);
                  }
                }}
                className="w-full py-2 rounded-md bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-medium"
              >
                Registrar referencia
              </button>
            </form>
            <div className="lg:col-span-2 space-y-3">
              {materiales.map((m) => (
                <div
                  key={m.id_material}
                  className="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-1.5"
                >
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold text-slate-100">{m.titulo}</h3>
                    <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-cyan-400">
                      {m.tipo_material}
                    </span>
                  </div>
                  <p className="text-sm text-slate-400">{m.descripcion}</p>
                  <p className="text-xs font-mono text-slate-300 break-all">
                    {m.url_o_ruta}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {pestana === "recomendaciones" && (
          <div className="space-y-4">
            <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 flex flex-wrap items-center gap-3">
              <label className="text-sm text-slate-300">Tipo de entidad:</label>
              <select
                value={entidadRec}
                onChange={(e) => {
                  setEntidadRec(e.target.value);
                  buscarRecomendaciones(e.target.value);
                }}
                className="rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
              >
                <option value="persona">Persona / Usuario</option>
                <option value="correo">Correo electrónico</option>
                <option value="telefono">Teléfono</option>
                <option value="dominio">Dominio</option>
                <option value="ip">Dirección IP</option>
                <option value="red_social">Red social</option>
                <option value="imagen">Imagen</option>
                <option value="documento">Documento</option>
              </select>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {recomendaciones.map((h) => (
                <div
                  key={h.id_herramienta}
                  className="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-2"
                >
                  <div className="flex justify-between items-center">
                    <h3 className="font-semibold text-slate-100">{h.nombre}</h3>
                    <span className="text-xs font-mono text-cyan-400">
                      {h.categoria}
                    </span>
                  </div>
                  <p className="text-sm text-slate-400">{h.descripcion}</p>
                  <p className="text-xs font-mono text-slate-300">{h.url}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {pestana === "admin" && esAdmin && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="space-y-4">
              <form
                onSubmit={guardarHerramienta}
                className="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-3"
              >
                <h2 className="font-semibold text-slate-100">
                  {editandoId ? "Editar herramienta" : "Alta de herramienta"}
                </h2>
                <input
                  required
                  placeholder="Nombre"
                  value={formHerramienta.nombre}
                  onChange={(e) =>
                    setFormHerramienta({ ...formHerramienta, nombre: e.target.value })
                  }
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
                />
                <input
                  required
                  placeholder="Categoría"
                  value={formHerramienta.categoria}
                  onChange={(e) =>
                    setFormHerramienta({ ...formHerramienta, categoria: e.target.value })
                  }
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
                />
                <input
                  required
                  placeholder="URL (https://...)"
                  value={formHerramienta.url}
                  onChange={(e) =>
                    setFormHerramienta({ ...formHerramienta, url: e.target.value })
                  }
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm font-mono"
                />
                <input
                  required
                  placeholder="Tipo de dato de entrada"
                  value={formHerramienta.tipo_dato_entrada}
                  onChange={(e) =>
                    setFormHerramienta({
                      ...formHerramienta,
                      tipo_dato_entrada: e.target.value,
                    })
                  }
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
                />
                <select
                  value={formHerramienta.modelo_costo}
                  onChange={(e) =>
                    setFormHerramienta({
                      ...formHerramienta,
                      modelo_costo: e.target.value,
                    })
                  }
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
                >
                  <option value="Gratuita">Gratuita</option>
                  <option value="Freemium">Freemium</option>
                  <option value="De pago">De pago</option>
                </select>
                <textarea
                  required
                  rows={2}
                  placeholder="Descripción"
                  value={formHerramienta.descripcion}
                  onChange={(e) =>
                    setFormHerramienta({
                      ...formHerramienta,
                      descripcion: e.target.value,
                    })
                  }
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
                />
                <textarea
                  required
                  rows={2}
                  placeholder="Notas de uso ético y legal (LFPDPPP)"
                  value={formHerramienta.notas_uso_etico_legal}
                  onChange={(e) =>
                    setFormHerramienta({
                      ...formHerramienta,
                      notas_uso_etico_legal: e.target.value,
                    })
                  }
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm"
                />
                <div className="flex gap-2">
                  <button
                    type="submit"
                    className="flex-1 py-2 rounded-md bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-medium"
                  >
                    {editandoId ? "Actualizar" : "Guardar"}
                  </button>
                  {editandoId && (
                    <button
                      type="button"
                      onClick={() => {
                        setEditandoId(null);
                        setFormHerramienta(FORM_INICIAL);
                      }}
                      className="px-3 py-2 rounded-md bg-slate-800 text-slate-300 text-sm"
                    >
                      Cancelar
                    </button>
                  )}
                </div>
              </form>

              <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-3">
                <label
                  className={`flex items-center justify-between ${
                    importando
                      ? "opacity-60 pointer-events-none"
                      : "cursor-pointer hover:text-cyan-300"
                  }`}
                >
                  <span className="text-sm text-slate-300 flex items-center gap-2">
                    <Upload className="w-4 h-4 text-cyan-400" />
                    {importando ? "Importando…" : "Importar catálogo CSV"}
                  </span>
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    onChange={subirCsv}
                    disabled={importando}
                    className="hidden"
                  />
                </label>
                <label className="flex items-center gap-2 text-xs text-slate-400 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={actualizarExistentes}
                    onChange={(e) => setActualizarExistentes(e.target.checked)}
                    className="accent-cyan-500"
                  />
                  Actualizar las herramientas que ya existen (por nombre)
                </label>
              </div>
            </div>

            <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-lg p-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Nombre</th>
                    <th className="py-2 pr-3">Categoría</th>
                    <th className="py-2 pr-3">Costo</th>
                    <th className="py-2">Acciones</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {herramientas.map((h) => (
                    <tr key={h.id_herramienta}>
                      <td className="py-2.5 pr-3 font-medium">{h.nombre}</td>
                      <td className="py-2.5 pr-3 text-slate-400">{h.categoria}</td>
                      <td className="py-2.5 pr-3 text-slate-400">{h.modelo_costo}</td>
                      <td className="py-2.5 flex gap-3">
                        <button
                          onClick={() => {
                            setEditandoId(h.id_herramienta);
                            setFormHerramienta({
                              nombre: h.nombre,
                              descripcion: h.descripcion,
                              categoria: h.categoria,
                              url: h.url,
                              tipo_dato_entrada: h.tipo_dato_entrada,
                              modelo_costo: h.modelo_costo,
                              notas_uso_etico_legal: h.notas_uso_etico_legal,
                            });
                          }}
                          className="text-xs text-cyan-400 hover:underline"
                        >
                          Editar
                        </button>
                        <button
                          onClick={() => darDeBaja(h.id_herramienta)}
                          className="text-xs text-rose-400 hover:underline"
                        >
                          Baja
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {seleccionada && (
          <div className="fixed inset-0 bg-slate-950/80 flex items-center justify-center p-4 z-50">
            <div className="bg-slate-900 border border-slate-800 rounded-lg max-w-xl w-full p-6 space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-lg font-semibold text-slate-100">
                    {seleccionada.nombre}
                  </h2>
                  <p className="text-xs font-mono text-cyan-400">
                    {seleccionada.categoria} · {seleccionada.modelo_costo}
                  </p>
                </div>
                <button
                  onClick={() => setSeleccionada(null)}
                  className="text-slate-400 hover:text-slate-200"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
              <p className="text-sm text-slate-300">{seleccionada.descripcion}</p>
              <div className="text-xs font-mono bg-slate-950 border border-slate-800 rounded-md p-3 space-y-1">
                <div>Entrada: {seleccionada.tipo_dato_entrada}</div>
                <div className="break-all">URL: {seleccionada.url}</div>
              </div>
              <div className="rounded-md bg-amber-500/10 border border-amber-500/30 p-3 text-xs text-amber-200 space-y-1">
                <div className="font-semibold flex items-center gap-1.5">
                  <ShieldAlert className="w-4 h-4 text-amber-400" />
                  Uso ético y legal
                </div>
                <p>{seleccionada.notas_uso_etico_legal}</p>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}