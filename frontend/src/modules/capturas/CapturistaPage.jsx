import { useEffect, useMemo, useState } from "react";
import {
  FileDown,
  FileText,
  FolderKanban,
  Layers,
  Link2,
  Lock,
  Save,
  ShieldCheck,
} from "lucide-react";

import indiceData from "./data/Plantillas_OSINT_Equipo5/json/00_indice.json";
import p01Persona from "./data/Plantillas_OSINT_Equipo5/json/01_persona.json";
import p02Cuenta from "./data/Plantillas_OSINT_Equipo5/json/02_cuenta.json";
import p03Correo from "./data/Plantillas_OSINT_Equipo5/json/03_correo.json";
import p04Telefono from "./data/Plantillas_OSINT_Equipo5/json/04_telefono.json";
import p05DominioIp from "./data/Plantillas_OSINT_Equipo5/json/05_dominio_ip.json";
import p06Organizacion from "./data/Plantillas_OSINT_Equipo5/json/06_organizacion.json";
import p07Ubicacion from "./data/Plantillas_OSINT_Equipo5/json/07_ubicacion.json";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
const CAPTURISTA_API = `${API_BASE}/api/v1/capturista`;

const PLANTILLAS_BASE = [
  p01Persona,
  p02Cuenta,
  p03Correo,
  p04Telefono,
  p05DominioIp,
  p06Organizacion,
  p07Ubicacion,
];

const normalizarCaptura = (captura) => ({
  ...captura,
  id: captura.id ?? captura.id_captura,
  vinculos: captura.vinculos ?? captura.vinculos_json ?? [],
  evidencias: captura.evidencias ?? captura.evidencias_json ?? [],
});

const CASOS_DEMO = [
  {
    id_caso: 1,
    numero_caso: "UDINT-2026-0001",
    titulo: "Phishing bancario masivo vía SMS",
    categoria_delito: "Phishing",
    prioridad: "ALTA",
    estatus: "EN INVESTIGACION",
  },
  {
    id_caso: 2,
    numero_caso: "UDINT-2026-0002",
    titulo: "Suplantación de perfil comercial en redes",
    categoria_delito: "Fraude digital",
    prioridad: "MEDIA",
    estatus: "ABIERTO",
  },
];

const obtenerTokenJwt = () => {
  if (typeof window === "undefined") return "";
  return (
    window.localStorage.getItem("udint_token") ||
    window.localStorage.getItem("token") ||
    import.meta.env.VITE_DEV_JWT_TOKEN ||
    ""
  );
};

const construirHeaders = (extra = {}) => {
  const token = obtenerTokenJwt();
  return token ? { ...extra, Authorization: `Bearer ${token}` } : { ...extra };
};

const escaparPdf = (texto = "") =>
  String(texto)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\\/g, "\\\\")
    .replace(/\(/g, "\\(")
    .replace(/\)/g, "\\)")
    .replace(/[^\x20-\x7E]/g, " ");

const crearPdfBasicoBlob = (titulo, lineas) => {
  const contenidoLineas = [
    `BT /F1 14 Tf 40 750 Td (${escaparPdf(titulo)}) Tj ET`,
    "BT /F1 9 Tf 40 730 Td (Generado por Modulo Capturista - Equipo 5 UDINT) Tj ET",
  ];

  let y = 705;
  for (const linea of lineas.slice(0, 48)) {
    if (y < 55) break;
    contenidoLineas.push(
      `BT /F1 9 Tf 40 ${y} Td (${escaparPdf(linea).slice(0, 95)}) Tj ET`
    );
    y -= 13;
  }

  const stream = contenidoLineas.join("\n");
  const objetos = [
    "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj",
    "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj",
    "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj",
    `4 0 obj << /Length ${stream.length} >> stream\n${stream}\nendstream endobj`,
    "5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj",
  ];

  let pdf = "%PDF-1.4\n";
  const offsets = [0];
  for (const obj of objetos) {
    offsets.push(pdf.length);
    pdf += `${obj}\n`;
  }
  const xrefPos = pdf.length;
  pdf += `xref\n0 ${objetos.length + 1}\n0000000000 65535 f \n`;
  for (let i = 1; i <= objetos.length; i++) {
    pdf += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer << /Size ${objetos.length + 1} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF`;
  return new Blob([pdf], { type: "application/pdf" });
};

const construirMarkdownCaptura = (captura, plantilla, caso) => {
  const valores = captura.datos_json || {};
  const vinculos = (captura.vinculos || [])
    .map((v) => `- [[${v}]]`)
    .join("\n");
  const evidencias = (captura.evidencias || [])
    .map((e) => `- Evidencia #${e}`)
    .join("\n");

  const camposOrdenados = [...(plantilla?.campos || [])].sort(
    (a, b) => (a.orden || 0) - (b.orden || 0)
  );

  const cuerpoCampos = camposOrdenados
    .filter((c) => !c.oculto)
    .map((c) => {
      const val = valores[c.nombre];
      const textoVal = Array.isArray(val)
        ? val.length
          ? val.join(", ")
          : "—"
        : val !== undefined && val !== null && String(val) !== ""
        ? String(val)
        : "—";
      return `| **${c.etiqueta}** | ${textoVal} |`;
    })
    .join("\n");

  return [
    "---",
    `tipo_entidad: "${plantilla?.tipo_entidad || captura.plantilla_id}"`,
    `plantilla: "${plantilla?.nombre || captura.plantilla_id}"`,
    `caso: "${caso?.numero_caso || valores.numero_caso || "SIN-FOLIO"}"`,
    `estado_captura: "${captura.estado}"`,
    `fecha_captura: "${valores.fecha_captura || new Date().toISOString().slice(0, 10)}"`,
    `licencia: "${plantilla?.licencia || "CC BY-SA 4.0"}"`,
    "---",
    "",
    `# ${captura.titulo || plantilla?.nombre || "Captura OSINT"}`,
    "",
    `- **Caso:** ${caso?.numero_caso || ""} — ${caso?.titulo || ""}`,
    `- **Estatus del caso:** ${caso?.estatus || ""}`,
    `- **Estado de captura:** ${captura.estado}`,
    "",
    "## Datos capturados",
    "| Campo | Valor |",
    "| --- | --- |",
    cuerpoCampos,
    "",
    "## Vínculos Obsidian",
    vinculos || "- Sin vínculos registrados",
    "",
    "## Evidencias referenciadas",
    evidencias || "- Sin evidencias asociadas",
    "",
    `_Atribución: ${plantilla?.atribucion || "Basada en obsidian-osint-templates (CC BY-SA 4.0)"}_`,
  ].join("\n");
};

export default function CapturistaPage() {
  const [plantillas] = useState(PLANTILLAS_BASE);
  const [plantillaActivaId, setPlantillaActivaId] = useState("persona");
  const [casos, setCasos] = useState(CASOS_DEMO);
  const [casoSeleccionadoId, setCasoSeleccionadoId] = useState(1);
  const [valores, setValores] = useState({});
  const [tituloCaptura, setTituloCaptura] = useState("");
  const [estadoCaptura, setEstadoCaptura] = useState("borrador");
  const [vinculosInput, setVinculosInput] = useState("");
  const [evidenciasInput, setEvidenciasInput] = useState("");
  const [capturasGuardadas, setCapturasGuardadas] = useState([]);
  const [erroresCampo, setErroresCampo] = useState({});
  const [mensaje, setMensaje] = useState("");
  const [errorBanner, setErrorBanner] = useState("");
  const [vistaPreviaMd, setVistaPreviaMd] = useState("");

  const plantillaActual = useMemo(
    () => plantillas.find((p) => p.id === plantillaActivaId) || plantillas[0],
    [plantillas, plantillaActivaId]
  );

  const casoActual = useMemo(
    () => casos.find((c) => Number(c.id_caso) === Number(casoSeleccionadoId)) || casos[0],
    [casos, casoSeleccionadoId]
  );

  const camposPorSeccion = useMemo(() => {
    const mapa = new Map();
    const ordenados = [...(plantillaActual?.campos || [])].sort(
      (a, b) => (a.orden || 0) - (b.orden || 0)
    );
    for (const campo of ordenados) {
      if (campo.oculto) continue;
      const sec = campo.seccion || "General";
      if (!mapa.has(sec)) mapa.set(sec, []);
      mapa.get(sec).push(campo);
    }
    return Array.from(mapa.entries());
  }, [plantillaActual]);

  useEffect(() => {
    const cargarCasosExternos = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/v1/casos`, {
          headers: construirHeaders(),
        });
        if (!res.ok) return;
        const data = await res.json();
        const lista = Array.isArray(data) ? data : data.data || data.data?.data || [];
        if (lista.length > 0) {
          setCasos(lista);
          setCasoSeleccionadoId(lista[0].id_caso);
        }
      } catch {
        // Mantiene CASOS_DEMO si el servicio de casos no está activo en local
      }
    };
    cargarCasosExternos();
  }, []);

  useEffect(() => {
    if (!casoActual?.id_caso) return undefined;
    let cancelado = false;

    const cargarCapturas = async () => {
      try {
        const res = await fetch(
          `${CAPTURISTA_API}/capturas?id_caso=${casoActual.id_caso}`,
          { headers: construirHeaders() }
        );
        const respuesta = await res.json();
        if (!res.ok) {
          throw new Error(respuesta.detail || "No se pudieron cargar las capturas.");
        }
        if (!cancelado) {
          setCapturasGuardadas(
            (respuesta.data || []).map((captura) => normalizarCaptura(captura))
          );
        }
      } catch (error) {
        if (!cancelado) {
          setCapturasGuardadas([]);
          setErrorBanner(`No se pudieron cargar las capturas del servidor: ${error.message}`);
        }
      }
    };

    cargarCapturas();
    return () => {
      cancelado = true;
    };
  }, [casoActual?.id_caso]);

  useEffect(() => {
    const hoy = new Date().toISOString().slice(0, 10);
    setValores({
      id_caso: casoActual?.id_caso ?? 1,
      numero_caso: casoActual?.numero_caso ?? "UDINT-2026-0001",
      titulo_caso: casoActual?.titulo ?? "",
      categoria_delito: casoActual?.categoria_delito ?? "",
      prioridad_caso: casoActual?.prioridad ?? "MEDIA",
      estatus_caso: casoActual?.estatus ?? "ABIERTO",
      fecha_captura: hoy,
      id_capturista: 1,
      nivel_confianza: "Sin verificar",
    });
    setTituloCaptura(`${plantillaActual.nombre} — ${casoActual?.numero_caso || ""}`);
    setEstadoCaptura("borrador");
    setErroresCampo({});
  }, [plantillaActual, casoActual]);

  const actualizarCampo = (nombreCampo, valor) => {
    setValores((prev) => ({ ...prev, [nombreCampo]: valor }));
    setErroresCampo((prev) => {
      if (!prev[nombreCampo]) return prev;
      const copia = { ...prev };
      delete copia[nombreCampo];
      return copia;
    });
  };

  const validarFormulario = () => {
    const nuevosErrores = {};
    for (const campo of plantillaActual.campos || []) {
      if (campo.oculto || campo.solo_lectura) continue;
      const val = valores[campo.nombre];
      const vacio =
        val === undefined ||
        val === null ||
        (Array.isArray(val) ? val.length === 0 : String(val).trim() === "");

      if (campo.obligatorio && vacio) {
        nuevosErrores[campo.nombre] = "Este campo es obligatorio.";
        continue;
      }

      if (!vacio && campo.validacion) {
        try {
          const regex = new RegExp(campo.validacion);
          const items = Array.isArray(val) ? val : [val];
          const invalido = items.some((item) => !regex.test(String(item).trim()));
          if (invalido) {
            nuevosErrores[campo.nombre] = "El formato ingresado no es válido.";
          }
        } catch {
          // Ignora regex malformada
        }
      }
    }
    setErroresCampo(nuevosErrores);
    return Object.keys(nuevosErrores).length === 0;
  };

  const guardarCaptura = async (estadoDestino = "borrador") => {
    setMensaje("");
    setErrorBanner("");

    if (estadoCaptura === "final") {
      setErrorBanner("Esta captura ya está en estado FINAL y no puede modificarse.");
      return;
    }

    if (estadoDestino === "final" && !validarFormulario()) {
      setErrorBanner("Corrige los campos marcados antes de marcar la captura como final.");
      return;
    }

    const vinculos = vinculosInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const evidencias = evidenciasInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    const payload = {
      id_caso: casoActual?.id_caso,
      plantilla_slug: plantillaActual.id,
      tipo_entidad: plantillaActual.tipo_entidad,
      titulo: tituloCaptura.trim() || `${plantillaActual.nombre} — ${casoActual?.numero_caso}`,
      estado: estadoDestino,
      datos_json: {
        ...valores,
        id_caso: casoActual?.id_caso,
        numero_caso: casoActual?.numero_caso,
      },
      vinculos_json: vinculos,
      evidencias_json: evidencias,
    };

    try {
      const res = await fetch(`${CAPTURISTA_API}/capturas`, {
        method: "POST",
        headers: construirHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(payload),
      });
      const respData = await res.json();
      if (!res.ok) {
        setErrorBanner(respData.detail || "El servidor rechazó la captura.");
        return;
      }
      const guardada = normalizarCaptura({
        ...payload,
        ...respData.data,
        id: respData.data?.id_captura,
        local: false,
      });
      setCapturasGuardadas((prev) => [guardada, ...prev]);
      setEstadoCaptura(estadoDestino);
      setMensaje(`Captura guardada en servidor (${estadoDestino}).`);
      return;
    } catch {
      setMensaje("Backend no disponible; la captura solo estará guardada en esta sesión.");
    }

    const registroLocal = { ...payload, id: Date.now(), local: true };
    setCapturasGuardadas((prev) => [registroLocal, ...prev]);
    setEstadoCaptura(estadoDestino);
    setVistaPreviaMd(construirMarkdownCaptura(registroLocal, plantillaActual, casoActual));
    setMensaje(
      `Captura registrada localmente en estado "${estadoDestino}" (lista para exportar).`
    );
  };

  const exportarMarkdown = async (captura) => {
    setErrorBanner("");
    try {
      const idCaptura = captura.local ? null : Number(captura.id_captura ?? captura.id);
      const capturaFallback = {
        ...captura,
        id_caso: captura.id_caso ?? casoActual?.id_caso,
        tipo_entidad: captura.tipo_entidad ?? plantillaActual.tipo_entidad,
        vinculos_json: captura.vinculos_json ?? captura.vinculos ?? [],
        evidencias_json: captura.evidencias_json ?? captura.evidencias ?? [],
      };
      const res = await fetch(`${CAPTURISTA_API}/exportar`, {
        method: "POST",
        headers: construirHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          id_captura: Number.isSafeInteger(idCaptura) ? idCaptura : null,
          id_caso: captura.id_caso ?? casoActual?.id_caso,
          formato: "md",
          captura_fallback: capturaFallback,
        }),
      });
      if (res.ok) {
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${plantillaActual.id}_${casoActual?.numero_caso || "caso"}.md`;
        a.click();
        window.URL.revokeObjectURL(url);
        return;
      }
    } catch {
      // Fallback local a Markdown
    }

    const md = construirMarkdownCaptura(captura, plantillaActual, casoActual);
    setVistaPreviaMd(md);
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${plantillaActual.id}_${casoActual?.numero_caso || "caso"}.md`;
    a.click();
    window.URL.revokeObjectURL(url);
  };

  const exportarPdf = async (captura) => {
    setErrorBanner("");
    try {
      const idCaptura = captura.local ? null : Number(captura.id_captura ?? captura.id);
      const capturaFallback = {
        ...captura,
        id_caso: captura.id_caso ?? casoActual?.id_caso,
        tipo_entidad: captura.tipo_entidad ?? plantillaActual.tipo_entidad,
        vinculos_json: captura.vinculos_json ?? captura.vinculos ?? [],
        evidencias_json: captura.evidencias_json ?? captura.evidencias ?? [],
      };
      const res = await fetch(`${CAPTURISTA_API}/exportar`, {
        method: "POST",
        headers: construirHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          id_captura: Number.isSafeInteger(idCaptura) ? idCaptura : null,
          id_caso: captura.id_caso ?? casoActual?.id_caso,
          formato: "pdf",
          captura_fallback: capturaFallback,
        }),
      });
      if (res.ok) {
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${plantillaActual.id}_${casoActual?.numero_caso || "caso"}.pdf`;
        a.click();
        window.URL.revokeObjectURL(url);
        return;
      }
    } catch {
      // Fallback local a PDF
    }

    const mdLineas = construirMarkdownCaptura(captura, plantillaActual, casoActual).split("\n");
    const blob = crearPdfBasicoBlob(
      `Reporte de Captura OSINT - ${casoActual?.numero_caso || ""}`,
      mdLineas
    );
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${plantillaActual.id}_${casoActual?.numero_caso || "caso"}.pdf`;
    a.click();
    window.URL.revokeObjectURL(url);
  };

  const renderControl = (campo) => {
    const bloqueado = estadoCaptura === "final" || campo.solo_lectura;
    const valorActual = valores[campo.nombre] ?? (campo.multiple ? [] : "");
    const errMsg = erroresCampo[campo.nombre];
    const claseBase = `w-full rounded-md bg-slate-950 border px-3 py-2 text-sm text-slate-100 focus:outline-none ${
      errMsg ? "border-rose-500" : "border-slate-800 focus:border-cyan-500"
    } ${bloqueado ? "opacity-75 cursor-not-allowed" : ""}`;

    if (campo.tipo_dato === "lista" && Array.isArray(campo.opciones)) {
      return (
        <select
          disabled={bloqueado}
          value={valorActual}
          onChange={(e) => actualizarCampo(campo.nombre, e.target.value)}
          className={claseBase}
        >
          <option value="">Selecciona una opción...</option>
          {campo.opciones.map((op) => (
            <option key={op} value={op}>
              {op}
            </option>
          ))}
        </select>
      );
    }

    if (campo.tipo_dato === "texto_largo") {
      return (
        <textarea
          rows={3}
          disabled={bloqueado}
          value={valorActual}
          onChange={(e) => actualizarCampo(campo.nombre, e.target.value)}
          className={claseBase}
        />
      );
    }

    if (campo.tipo_dato === "fecha") {
      return (
        <input
          type="date"
          disabled={bloqueado}
          value={valorActual}
          onChange={(e) => actualizarCampo(campo.nombre, e.target.value)}
          className={claseBase}
        />
      );
    }

    const textoMostrar = Array.isArray(valorActual)
      ? valorActual.join(", ")
      : valorActual;

    return (
      <input
        type="text"
        disabled={bloqueado}
        value={textoMostrar}
        placeholder={campo.ayuda || ""}
        onChange={(e) =>
          actualizarCampo(
            campo.nombre,
            campo.multiple
              ? e.target.value.split(",").map((item) => item.trim())
              : e.target.value
          )
        }
        className={claseBase}
      />
    );
  };

  const capturaActivaParaExportar = capturasGuardadas[0] || {
    id: "borrador-actual",
    titulo: tituloCaptura,
    estado: estadoCaptura,
    datos_json: valores,
    vinculos: vinculosInput.split(",").map((s) => s.trim()).filter(Boolean),
    evidencias: evidenciasInput.split(",").map((s) => s.trim()).filter(Boolean),
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 px-6 py-5">
      <div className="max-w-7xl mx-auto space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <div>
            <h1 className="text-xl font-bold text-slate-100 flex items-center gap-2">
              <Layers className="w-5 h-5 text-cyan-400" />
              Módulo Capturista — Plantillas OSINT y Reportes
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              {indiceData.plantillas.length} plantillas cargadas · Formato Obsidian (MD) y PDF
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-mono px-2.5 py-1 rounded-md bg-slate-900 border border-slate-800 text-cyan-400">
              Estado: {estadoCaptura.toUpperCase()}
            </span>
            <button
              onClick={() => exportarMarkdown(capturaActivaParaExportar)}
              className="inline-flex items-center gap-1.5 bg-slate-900 hover:bg-slate-800 border border-slate-700 text-cyan-300 text-xs font-semibold px-3 py-2 rounded-md transition"
            >
              <FileText className="w-4 h-4" />
              Exportar MD
            </button>
            <button
              onClick={() => exportarPdf(capturaActivaParaExportar)}
              className="inline-flex items-center gap-1.5 bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold px-3 py-2 rounded-md transition"
            >
              <FileDown className="w-4 h-4" />
              Exportar PDF
            </button>
          </div>
        </div>

        {mensaje && (
          <div className="rounded-md bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 px-4 py-2.5 text-sm">
            {mensaje}
          </div>
        )}
        {errorBanner && (
          <div className="rounded-md bg-rose-500/10 border border-rose-500/30 text-rose-300 px-4 py-2.5 text-sm">
            {errorBanner}
          </div>
        )}

        <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1 flex items-center gap-1.5">
              <FolderKanban className="w-3.5 h-3.5 text-cyan-400" />
              Caso asignado
            </label>
            <select
              value={casoSeleccionadoId}
              onChange={(e) => setCasoSeleccionadoId(Number(e.target.value))}
              className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-slate-100"
            >
              {casos.map((c) => (
                <option key={c.id_caso} value={c.id_caso}>
                  {c.numero_caso} — {c.titulo} ({c.estatus})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1">
              Plantilla OSINT (tipo de entidad)
            </label>
            <select
              value={plantillaActivaId}
              onChange={(e) => setPlantillaActivaId(e.target.value)}
              className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-slate-100"
            >
              {plantillas.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nombre} ({p.campos.length} campos · v{p.version})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1">
              Título de la captura
            </label>
            <input
              type="text"
              disabled={estadoCaptura === "final"}
              value={tituloCaptura}
              onChange={(e) => setTituloCaptura(e.target.value)}
              className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-slate-100"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-5">
            <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-slate-100">{plantillaActual.nombre}</h2>
                <span className="text-xs font-mono text-cyan-400">
                  {plantillaActual.licencia || "CC BY-SA 4.0"}
                </span>
              </div>
              <p className="text-xs text-slate-400">{plantillaActual.descripcion}</p>
            </div>

            {camposPorSeccion.map(([seccion, campos]) => (
              <div
                key={seccion}
                className="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-4"
              >
                <h3 className="text-sm font-semibold text-cyan-400 border-b border-slate-800 pb-2">
                  {seccion}
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {campos.map((campo) => (
                    <div
                      key={campo.nombre}
                      className={campo.tipo_dato === "texto_largo" ? "md:col-span-2" : ""}
                    >
                      <label className="block text-xs font-medium text-slate-300 mb-1">
                        {campo.etiqueta}
                        {campo.obligatorio && (
                          <span className="text-rose-400 ml-1">*</span>
                        )}
                      </label>
                      {renderControl(campo)}
                      {erroresCampo[campo.nombre] && (
                        <p className="text-xs text-rose-400 mt-1">
                          {erroresCampo[campo.nombre]}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            ))}

            <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1 flex items-center gap-1.5">
                  <Link2 className="w-3.5 h-3.5 text-cyan-400" />
                  Vínculos entre capturas (separados por coma)
                </label>
                <input
                  type="text"
                  disabled={estadoCaptura === "final"}
                  value={vinculosInput}
                  onChange={(e) => setVinculosInput(e.target.value)}
                  placeholder="ej. Dominio phishing, Correo atacante"
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-slate-100"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1 flex items-center gap-1.5">
                  <ShieldCheck className="w-3.5 h-3.5 text-cyan-400" />
                  IDs de evidencia (Equipo 4, separados por coma)
                </label>
                <input
                  type="text"
                  disabled={estadoCaptura === "final"}
                  value={evidenciasInput}
                  onChange={(e) => setEvidenciasInput(e.target.value)}
                  placeholder="ej. 101, 102"
                  className="w-full rounded-md bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-slate-100"
                />
              </div>
            </div>

            <div className="flex flex-wrap gap-3">
              <button
                disabled={estadoCaptura === "final"}
                onClick={() => guardarCaptura("borrador")}
                className="inline-flex items-center gap-1.5 bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-slate-100 text-sm font-medium px-4 py-2 rounded-md transition"
              >
                <Save className="w-4 h-4 text-cyan-400" />
                Guardar borrador
              </button>
              <button
                disabled={estadoCaptura === "final"}
                onClick={() => guardarCaptura("final")}
                className="inline-flex items-center gap-1.5 bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white text-sm font-medium px-4 py-2 rounded-md transition"
              >
                <Lock className="w-4 h-4" />
                Marcar como final
              </button>
            </div>
          </div>

          <div className="space-y-4">
            <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-2">
              <h3 className="text-sm font-semibold text-slate-100">
                Vista previa Markdown (Obsidian)
              </h3>
              <pre className="text-xs font-mono bg-slate-950 border border-slate-800 rounded-md p-3 max-h-80 overflow-y-auto text-slate-300 whitespace-pre-wrap">
                {vistaPreviaMd ||
                  construirMarkdownCaptura(
                    capturaActivaParaExportar,
                    plantillaActual,
                    casoActual
                  )}
              </pre>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 space-y-2">
              <h3 className="text-sm font-semibold text-slate-100">
                Capturas registradas ({capturasGuardadas.length})
              </h3>
              {capturasGuardadas.length === 0 ? (
                <p className="text-xs text-slate-400">
                  Aún no has guardado capturas en esta sesión.
                </p>
              ) : (
                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {capturasGuardadas.map((cap) => (
                    <div
                      key={cap.id}
                      className="bg-slate-950 border border-slate-800 rounded-md p-2.5 flex items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-slate-100 truncate">
                          {cap.titulo}
                        </p>
                        <p className="text-[11px] font-mono text-cyan-400">
                          {cap.plantilla_id} · {cap.estado}
                        </p>
                      </div>
                      <div className="flex gap-1.5 shrink-0">
                        <button
                          onClick={() => exportarMarkdown(cap)}
                          className="text-[11px] px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-cyan-300"
                        >
                          MD
                        </button>
                        <button
                          onClick={() => exportarPdf(cap)}
                          className="text-[11px] px-2 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white"
                        >
                          PDF
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}