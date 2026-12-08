import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  CATEGORIAS_CATALOGO_BASE,
  ESTATUS_TRANSICIONES_PERMITIDAS,
  INITIAL_AUDITORIA,
  INITIAL_CASOS,
  INITIAL_USUARIOS,
  PAGE_SIZE,
  PRIORITY_LABELS,
  ROLE_DEFAULT_AREAS,
  formatCurrentTimestamp,
  getShortUserName,
} from '../data/mockUdintData';
import {
  API_BASE_URL,
  ApiError,
  actualizarEstatusCaso,
  asignarUsuarioCaso,
  cambiarRolUsuarioApi,
  checkBackendHealth,
  consultaGeneral,
  crearCaso,
  crearNotificacionApi,
  crearUsuarioApi,
  darBajaUsuarioApi,
  desasignarUsuarioCaso,
  listarCasos,
  listarUsuarios,
  normalizeBackendCaso,
  normalizeBackendTimelineEvent,
  normalizeBackendUsuario,
  obtenerCasoPorFolio,
  obtenerIndicadores,
  obtenerTimeline,
} from '../services/udintApi';

const EMPTY_PANEL_FILTERS = {
  estatus: '',
  prioridad: '',
  categoria: '',
  investigador: '',
};

const VALID_GLOBAL_ROLES = new Set([
  'ADMINISTRADOR',
  'CAPTURISTA',
  'CONSULTOR',
]);

export function evaluatePasswordRules(password) {
  const value = String(password || '');
  return {
    minLength: value.length >= 8,
    hasUpper: /[A-Z]/.test(value),
    hasLower: /[a-z]/.test(value),
    hasNumber: /\d/.test(value),
    hasSpecial: /[^A-Za-z0-9]/.test(value),
  };
}

function getPasswordMissingLabels(password) {
  const rules = evaluatePasswordRules(password);
  const missing = [];
  if (!rules.minLength) {
    missing.push('al menos 8 caracteres');
  }
  if (!rules.hasUpper) {
    missing.push('una letra mayúscula');
  }
  if (!rules.hasLower) {
    missing.push('una letra minúscula');
  }
  if (!rules.hasNumber) {
    missing.push('un número');
  }
  if (!rules.hasSpecial) {
    missing.push('un carácter especial');
  }
  return missing;
}

function buildAssignmentNotifications(caso, prevActive, nextActive) {
  const prevByUser = new Map();
  prevActive.forEach((asig) => {
    const uid = Number(asig.id_usuario);
    if (!prevByUser.has(uid)) {
      prevByUser.set(uid, new Set());
    }
    prevByUser.get(uid).add(asig.rol_en_caso);
  });

  const nextByUser = new Map();
  nextActive.forEach((asig) => {
    const uid = Number(asig.id_usuario);
    if (!nextByUser.has(uid)) {
      nextByUser.set(uid, new Set());
    }
    nextByUser.get(uid).add(asig.rol_en_caso);
  });

  const allUserIds = new Set([...prevByUser.keys(), ...nextByUser.keys()]);
  const notifications = [];

  allUserIds.forEach((uid) => {
    const prevRoles = Array.from(prevByUser.get(uid) || []).sort();
    const nextRoles = Array.from(nextByUser.get(uid) || []).sort();

    if (prevRoles.join(',') === nextRoles.join(',')) {
      return;
    }

    if (prevRoles.length === 0 && nextRoles.length > 0) {
      notifications.push({
        id_usuario: uid,
        titulo: `Asignación al caso ${caso.numero_caso}`,
        mensaje: `Fuiste asignado como ${nextRoles.join(' y ')} en el expediente ${caso.numero_caso}: ${caso.titulo}.`,
      });
    } else if (prevRoles.length > 0 && nextRoles.length === 0) {
      notifications.push({
        id_usuario: uid,
        titulo: `Desasignación del caso ${caso.numero_caso}`,
        mensaje: `Se retiró tu asignación operativa (${prevRoles.join(', ')}) del expediente ${caso.numero_caso}: ${caso.titulo}.`,
      });
    } else {
      notifications.push({
        id_usuario: uid,
        titulo: `Reasignación en caso ${caso.numero_caso}`,
        mensaje: `Tu rol en el expediente ${caso.numero_caso} (${caso.titulo}) cambió de ${prevRoles.join(', ')} a ${nextRoles.join(', ')}.`,
      });
    }
  });

  return notifications;
}

function mergeCasosList(baseList, incomingList) {
  const merged = new Map();
  baseList.forEach((item) => {
    merged.set(item.id_caso, item);
  });
  incomingList.forEach((item) => {
    const prev = merged.get(item.id_caso);
    if (!prev) {
      merged.set(item.id_caso, item);
      return;
    }
    if (prev._isHydrated && !item._isHydrated) {
      merged.set(item.id_caso, {
        ...prev,
        ...item,
        descripcion: prev.descripcion,
        asignaciones: prev.asignaciones,
        historial_estatus: prev.historial_estatus,
        evidencias_count: item.has_evidencias_metric
          ? item.evidencias_count
          : prev.evidencias_count,
        resumen_evidencias:
          item.resumen_evidencias?.length > 0
            ? item.resumen_evidencias
            : prev.resumen_evidencias,
        _isHydrated: true,
      });
      return;
    }
    merged.set(item.id_caso, item);
  });
  return Array.from(merged.values());
}

async function hydrateResumenes(resumenes, existingById) {
  if (!resumenes.length) {
    return [];
  }
  const detalles = await Promise.allSettled(
    resumenes.map((item) => obtenerCasoPorFolio(item.numero_caso))
  );
  return resumenes.map((resumen, index) => {
    const result = detalles[index];
    const existing = existingById.get(resumen.id_caso);
    if (result?.status === 'fulfilled' && result.value) {
      return normalizeBackendCaso(result.value, existing, { isDetail: true });
    }
    return normalizeBackendCaso(resumen, existing, { isDetail: false });
  });
}

function getCurrentSessionUserId() {
  try {
    const raw = window.localStorage.getItem('usuario_actual');
    if (!raw) {
      return null;
    }
    const parsed = JSON.parse(raw);
    return parsed?.id_usuario ? Number(parsed.id_usuario) : null;
  } catch {
    return null;
  }
}

export function useUdintAdmin() {
  const [casos, setCasos] = useState(INITIAL_CASOS);
  const [panelCasosApi, setPanelCasosApi] = useState([]);
  const [panelTotalApi, setPanelTotalApi] = useState(0);
  const [panelFilters, setPanelFilters] = useState(EMPTY_PANEL_FILTERS);
  const [panelPage, setPanelPage] = useState(1);
  const [isPanelLoading, setIsPanelLoading] = useState(false);

  const [usuarios, setUsuarios] = useState(INITIAL_USUARIOS);
  const [usuariosApiStatus, setUsuariosApiStatus] = useState('fallback');
  const [auditoria, setAuditoria] = useState(INITIAL_AUDITORIA);
  const [indicadoresApi, setIndicadoresApi] = useState(null);
  const [prioridadCriticaApi, setPrioridadCriticaApi] = useState(null);

  const [selectedCasoId, setSelectedCasoId] = useState(
    INITIAL_CASOS[0]?.id_caso ?? null
  );
  const [isNuevoExpediente, setIsNuevoExpediente] = useState(false);
  const [feedback, setFeedback] = useState({ message: '', type: 'success' });
  const [isBackendOnline, setIsBackendOnline] = useState(false);
  const [hasCheckedBackend, setHasCheckedBackend] = useState(false);
  const [isRetryingConnection, setIsRetryingConnection] = useState(false);
  const [fallbackReason, setFallbackReason] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const panelRequestSeqRef = useRef(0);
  const casosRef = useRef(casos);
  const usuariosRef = useRef(usuarios);
  const panelFiltersRef = useRef(panelFilters);
  const panelPageRef = useRef(panelPage);
  const selectedCasoIdRef = useRef(selectedCasoId);

  useEffect(() => {
    casosRef.current = casos;
  }, [casos]);

  useEffect(() => {
    usuariosRef.current = usuarios;
  }, [usuarios]);

  useEffect(() => {
    panelFiltersRef.current = panelFilters;
  }, [panelFilters]);

  useEffect(() => {
    panelPageRef.current = panelPage;
  }, [panelPage]);

  useEffect(() => {
    selectedCasoIdRef.current = selectedCasoId;
  }, [selectedCasoId]);

  const showFeedback = useCallback((message, type = 'success') => {
    setFeedback({ message, type });
  }, []);

  const clearFeedback = useCallback(() => {
    setFeedback({ message: '', type: 'success' });
  }, []);

  const usuariosMap = useMemo(() => {
    const map = new Map();
    usuarios.forEach((usuario) => {
      map.set(usuario.id_usuario, usuario);
    });
    return map;
  }, [usuarios]);

  const usuariosActivos = useMemo(
    () => usuarios.filter((usuario) => usuario.activo),
    [usuarios]
  );

  // En PostgreSQL INVESTIGADOR es rol contextual dentro del caso (asignaciones_caso),
  // por lo que cualquier usuario activo puede ser asignado como investigador o capturista.
  const investigadores = usuariosActivos;
  const capturistas = usuariosActivos;

  const currentSessionUserId = useMemo(() => getCurrentSessionUserId(), []);

  const categoriasDisponibles = useMemo(() => {
    const unique = new Set(CATEGORIAS_CATALOGO_BASE);
    casos.forEach((caso) => {
      if (caso.categoria_delito) {
        unique.add(caso.categoria_delito);
      }
    });
    panelCasosApi.forEach((caso) => {
      if (caso.categoria_delito) {
        unique.add(caso.categoria_delito);
      }
    });
    if (panelFilters.categoria) {
      unique.add(panelFilters.categoria);
    }
    return Array.from(unique);
  }, [casos, panelCasosApi, panelFilters.categoria]);

  const selectedCaso = useMemo(
    () =>
      casos.find((caso) => caso.id_caso === selectedCasoId) ||
      panelCasosApi.find((caso) => caso.id_caso === selectedCasoId) ||
      casos[0] ||
      null,
    [casos, panelCasosApi, selectedCasoId]
  );

  const localFilteredPanel = useMemo(() => {
    return casos.filter((caso) => {
      if (panelFilters.estatus && caso.estatus !== panelFilters.estatus) {
        return false;
      }
      if (panelFilters.prioridad && caso.prioridad !== panelFilters.prioridad) {
        return false;
      }
      if (
        panelFilters.categoria &&
        caso.categoria_delito !== panelFilters.categoria
      ) {
        return false;
      }
      if (panelFilters.investigador) {
        const activeInvestigadores = caso.asignaciones.filter(
          (asig) => asig.activo && asig.rol_en_caso === 'INVESTIGADOR'
        );
        if (panelFilters.investigador === 'SIN_ASIGNAR') {
          return activeInvestigadores.length === 0;
        }
        const targetId = Number(panelFilters.investigador);
        if (
          !activeInvestigadores.some((asig) => asig.id_usuario === targetId)
        ) {
          return false;
        }
      }
      return true;
    });
  }, [casos, panelFilters]);

  const panelDisplayState = useMemo(() => {
    if (isBackendOnline) {
      const isSinAsignarFilter = panelFilters.investigador === 'SIN_ASIGNAR';
      const rows = isSinAsignarFilter
        ? panelCasosApi.filter(
            (caso) =>
              !caso.asignaciones.some(
                (asig) => asig.activo && asig.rol_en_caso === 'INVESTIGADOR'
              )
          )
        : panelCasosApi;
      const total = panelTotalApi;
      const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
      const safePage = Math.min(panelPage, totalPages);
      return {
        rows,
        total,
        totalPages,
        safePage,
        isPartialSinAsignarFilter: isSinAsignarFilter && panelTotalApi > PAGE_SIZE,
      };
    }

    const total = localFilteredPanel.length;
    const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    const safePage = Math.min(panelPage, totalPages);
    const startIndex = (safePage - 1) * PAGE_SIZE;
    return {
      rows: localFilteredPanel.slice(startIndex, startIndex + PAGE_SIZE),
      total,
      totalPages,
      safePage,
      isPartialSinAsignarFilter: false,
    };
  }, [
    isBackendOnline,
    localFilteredPanel,
    panelCasosApi,
    panelFilters.investigador,
    panelPage,
    panelTotalApi,
  ]);

  const kpiStats = useMemo(() => {
    const porEstatusApi = indicadoresApi?.por_estatus || {};
    const totalExpedientes =
      isBackendOnline && indicadoresApi?.total_casos !== undefined
        ? indicadoresApi.total_casos
        : casos.length;

    const prioridadCritica =
      isBackendOnline && indicadoresApi?.prioridad_critica !== undefined
        ? indicadoresApi.prioridad_critica
        : isBackendOnline && prioridadCriticaApi !== null
          ? prioridadCriticaApi
          : casos.filter((caso) => caso.prioridad === 'CRITICA').length;

    const enInvestigacion =
      isBackendOnline && indicadoresApi
        ? (porEstatusApi['EN INVESTIGACION'] ?? 0)
        : casos.filter((caso) => caso.estatus === 'EN INVESTIGACION').length;

    const abiertos =
      isBackendOnline && indicadoresApi
        ? (porEstatusApi.ABIERTO ?? 0)
        : casos.filter((caso) => caso.estatus === 'ABIERTO').length;

    const enPausa =
      isBackendOnline && indicadoresApi
        ? (porEstatusApi['EN PAUSA'] ?? 0)
        : casos.filter((caso) => caso.estatus === 'EN PAUSA').length;

    const cerrados =
      isBackendOnline && indicadoresApi
        ? (porEstatusApi.CERRADO ?? 0)
        : casos.filter((caso) => caso.estatus === 'CERRADO').length;

    const casosSinAsignar =
      isBackendOnline && indicadoresApi?.casos_sin_asignar !== undefined
        ? indicadoresApi.casos_sin_asignar
        : casos.filter(
            (caso) =>
              caso.estatus !== 'CERRADO' &&
              !caso.asignaciones.some((asig) => asig.activo)
          ).length;

    const hasServerEvidenciasTotal =
      isBackendOnline &&
      indicadoresApi?.total_evidencias !== undefined &&
      indicadoresApi?.total_evidencias !== null;
    const hasPerCaseEvidencias = casos.some(
      (caso) => caso.has_evidencias_metric
    );
    const evidenciasTotales = hasServerEvidenciasTotal
      ? Number(indicadoresApi.total_evidencias)
      : casos.reduce((acc, caso) => acc + (caso.evidencias_count || 0), 0);

    return {
      totalExpedientes,
      prioridadCritica,
      enInvestigacion,
      abiertos,
      enPausa,
      cerrados,
      casosSinAsignar,
      evidenciasTotales,
      evidenciasPendienteBackend:
        isBackendOnline && !hasServerEvidenciasTotal && !hasPerCaseEvidencias,
    };
  }, [casos, indicadoresApi, isBackendOnline, prioridadCriticaApi]);

  const nextConsecutiveFolio = useMemo(() => {
    const nextId =
      casos.reduce((maxId, caso) => Math.max(maxId, caso.id_caso), 0) + 1;
    return `UDINT-2026-${String(nextId).padStart(4, '0')}`;
  }, [casos]);

  const registrarAuditoriaLocal = useCallback(
    ({
      tipoEvento,
      tablaAfectada,
      idRegistro,
      numeroCaso,
      accion,
      justificacion,
    }) => {
      setAuditoria((prev) => {
        const nextAuditId =
          prev.reduce(
            (maxId, item) => Math.max(maxId, item.id_auditoria),
            100
          ) + 1;
        const nuevoEvento = {
          id_auditoria: nextAuditId,
          codigo_bitacora: `BIT-${nextAuditId}`,
          id_usuario: 1,
          tipo_evento: tipoEvento,
          tabla_afectada: tablaAfectada,
          id_registro: idRegistro,
          numero_caso: numeroCaso,
          direccion_ip: '10.14.0.5',
          fecha_evento: formatCurrentTimestamp(),
          accion,
          justificacion,
          usuario_responsable: 'admin_central@upslp.edu.mx',
        };
        return [nuevoEvento, ...prev];
      });
    },
    []
  );

  const loadPanelPage = useCallback(async (page, filters) => {
    const requestSeq = ++panelRequestSeqRef.current;
    setIsPanelLoading(true);
    try {
      const response = await listarCasos({
        page,
        limit: PAGE_SIZE,
        estatus: filters.estatus || undefined,
        prioridad: filters.prioridad || undefined,
        categoria_delito: filters.categoria || undefined,
        id_usuario:
          filters.investigador && filters.investigador !== 'SIN_ASIGNAR'
            ? Number(filters.investigador)
            : undefined,
      });

      if (requestSeq !== panelRequestSeqRef.current) {
        return;
      }

      const resumenes = response?.data ?? [];
      const existingById = new Map(
        casosRef.current.map((item) => [item.id_caso, item])
      );
      const hydrated = await hydrateResumenes(resumenes, existingById);

      if (requestSeq !== panelRequestSeqRef.current) {
        return;
      }

      setPanelCasosApi(hydrated);
      setPanelTotalApi(Number(response?.total ?? hydrated.length));
      setCasos((prev) => mergeCasosList(prev, hydrated));
    } catch (error) {
      if (requestSeq !== panelRequestSeqRef.current) {
        return;
      }
      if (error instanceof ApiError && error.isNetworkError) {
        setIsBackendOnline(false);
        setFallbackReason(
          error.detail || 'Se perdió la conexión con el backend.'
        );
      }
    } finally {
      if (requestSeq === panelRequestSeqRef.current) {
        setIsPanelLoading(false);
      }
    }
  }, []);

  const refreshUsuariosFromBackend = useCallback(async () => {
    try {
      const rawUsers = await listarUsuarios();
      const list = Array.isArray(rawUsers) ? rawUsers : rawUsers?.data || [];
      const normalized = list.map(normalizeBackendUsuario);
      setUsuarios(normalized);
      setUsuariosApiStatus('connected');
      return new Map(normalized.map((u) => [u.id_usuario, u]));
    } catch (error) {
      if (
        error instanceof ApiError &&
        (error.status === 401 || error.status === 403)
      ) {
        setUsuariosApiStatus('auth_required');
      } else {
        setUsuariosApiStatus('fallback');
      }
      return new Map(usuariosRef.current.map((u) => [u.id_usuario, u]));
    }
  }, []);

  const syncFromBackend = useCallback(
    async ({
      page = panelPageRef.current,
      filters = panelFiltersRef.current,
      focusCasoId = selectedCasoIdRef.current,
      preserveExisting = true,
    } = {}) => {
      const requestSeq = ++panelRequestSeqRef.current;

      const [
        panelRes,
        catalogoRes,
        criticaRes,
        indicadoresRes,
        timelineRes,
        userMap,
      ] = await Promise.all([
        listarCasos({
          page,
          limit: PAGE_SIZE,
          estatus: filters.estatus || undefined,
          prioridad: filters.prioridad || undefined,
          categoria_delito: filters.categoria || undefined,
          id_usuario:
            filters.investigador && filters.investigador !== 'SIN_ASIGNAR'
              ? Number(filters.investigador)
              : undefined,
        }),
        listarCasos({ page: 1, limit: 50 }).catch(() => null),
        listarCasos({ page: 1, limit: 1, prioridad: 'CRITICA' }).catch(
          () => null
        ),
        obtenerIndicadores().catch(() => null),
        obtenerTimeline({ page: 1, limit: 50 }).catch(() => null),
        refreshUsuariosFromBackend(),
      ]);

      const existingById = preserveExisting
        ? new Map(casosRef.current.map((item) => [item.id_caso, item]))
        : new Map();
      const panelResumenes = panelRes?.data ?? [];
      const panelHydrated = await hydrateResumenes(panelResumenes, existingById);

      const catalogoResumenes = (catalogoRes?.data ?? []).map((item) =>
        normalizeBackendCaso(item, existingById.get(item.id_caso), {
          isDetail: false,
        })
      );

      let mergedCatalog = mergeCasosList(catalogoResumenes, panelHydrated);

      // Si hay un caso enfocado fuera de la página actual, hidratar solo ese caso
      if (focusCasoId) {
        const focused = mergedCatalog.find(
          (item) => item.id_caso === focusCasoId
        );
        if (focused && !focused._isHydrated) {
          try {
            const detalle = await obtenerCasoPorFolio(focused.numero_caso);
            if (detalle) {
              mergedCatalog = mergeCasosList(mergedCatalog, [
                normalizeBackendCaso(detalle, focused, { isDetail: true }),
              ]);
            }
          } catch {
            // Mantiene el resumen si falla el detalle puntual
          }
        }
      }

      if (requestSeq !== panelRequestSeqRef.current) {
        return mergedCatalog;
      }

      const casosById = new Map(
        mergedCatalog.map((item) => [item.id_caso, item])
      );

      setPanelCasosApi(panelHydrated);
      setPanelTotalApi(Number(panelRes?.total ?? panelHydrated.length));
      setCasos(mergedCatalog);

      if (mergedCatalog.length > 0) {
        setSelectedCasoId((prevId) => {
          const targetId = focusCasoId ?? prevId;
          return targetId && casosById.has(targetId)
            ? targetId
            : mergedCatalog[0].id_caso;
        });
      } else {
        setSelectedCasoId(null);
      }

      if (indicadoresRes) {
        setIndicadoresApi(indicadoresRes);
      }

      if (criticaRes && typeof criticaRes.total === 'number') {
        setPrioridadCriticaApi(criticaRes.total);
      }

      if (timelineRes?.data) {
        const mappedTimeline = timelineRes.data.map((evento) =>
          normalizeBackendTimelineEvent(evento, casosById, userMap)
        );
        setAuditoria(mappedTimeline);
      }

      return mergedCatalog;
    },
    [refreshUsuariosFromBackend]
  );

  const ensureCasoHydrated = useCallback(
    async (idCaso, fallbackCasoObj = null) => {
      if (!isBackendOnline || !idCaso) {
        return;
      }
      const existing =
        casosRef.current.find((item) => item.id_caso === idCaso) ||
        fallbackCasoObj;
      if (!existing || existing._isHydrated) {
        return;
      }
      try {
        const detalle = await obtenerCasoPorFolio(existing.numero_caso);
        if (!detalle) {
          return;
        }
        const normalized = normalizeBackendCaso(detalle, existing, {
          isDetail: true,
        });
        setCasos((prev) => mergeCasosList(prev, [normalized]));
        setPanelCasosApi((prev) =>
          prev.map((item) => (item.id_caso === idCaso ? normalized : item))
        );
      } catch {
        // Conserva resumen actual si falla
      }
    },
    [isBackendOnline]
  );

  // Hidratación inicial
  useEffect(() => {
    let isCancelled = false;

    async function hydrateInitial() {
      try {
        await checkBackendHealth();
        if (isCancelled) {
          return;
        }
        await syncFromBackend({
          page: 1,
          filters: EMPTY_PANEL_FILTERS,
          preserveExisting: false,
        });
        if (!isCancelled) {
          setIsBackendOnline(true);
          setFallbackReason('');
        }
      } catch (error) {
        if (!isCancelled) {
          setIsBackendOnline(false);
          setUsuariosApiStatus('fallback');
          setFallbackReason(
            error instanceof ApiError
              ? error.detail || error.message
              : 'No se pudo conectar con el servidor backend.'
          );
        }
      } finally {
        if (!isCancelled) {
          setHasCheckedBackend(true);
        }
      }
    }

    hydrateInitial();
    return () => {
      isCancelled = true;
    };
  }, [syncFromBackend]);

  const handleRetryConnection = useCallback(async () => {
    setIsRetryingConnection(true);
    try {
      await checkBackendHealth();
      await syncFromBackend({
        page: panelPageRef.current,
        filters: panelFiltersRef.current,
        preserveExisting: false,
      });
      setIsBackendOnline(true);
      setFallbackReason('');
      showFeedback(
        `Conexión restablecida con el backend (${API_BASE_URL}).`,
        'success'
      );
    } catch (error) {
      setIsBackendOnline(false);
      setUsuariosApiStatus('fallback');
      const reason =
        error instanceof ApiError
          ? error.detail || error.message
          : 'Sin respuesta del servidor.';
      setFallbackReason(reason);
      showFeedback(
        `El backend (${API_BASE_URL}) sigue sin responder: ${reason}`,
        'warning'
      );
    } finally {
      setHasCheckedBackend(true);
      setIsRetryingConnection(false);
    }
  }, [showFeedback, syncFromBackend]);

  const handleChangePanelFilter = useCallback(
    (field, value) => {
      const nextFilters = { ...panelFiltersRef.current, [field]: value };
      setPanelFilters(nextFilters);
      setPanelPage(1);
      if (isBackendOnline) {
        loadPanelPage(1, nextFilters);
      }
    },
    [isBackendOnline, loadPanelPage]
  );

  const handleChangePanelPage = useCallback(
    (nextPage) => {
      const clamped = Math.max(1, nextPage);
      setPanelPage(clamped);
      if (isBackendOnline) {
        loadPanelPage(clamped, panelFiltersRef.current);
      }
    },
    [isBackendOnline, loadPanelPage]
  );

  const handleResetPanelFilters = useCallback(() => {
    setPanelFilters(EMPTY_PANEL_FILTERS);
    setPanelPage(1);
    if (isBackendOnline) {
      loadPanelPage(1, EMPTY_PANEL_FILTERS);
    }
  }, [isBackendOnline, loadPanelPage]);

  const handleSelectCaso = useCallback(
    (idCaso, casoObj = null) => {
      setIsNuevoExpediente(false);
      if (casoObj) {
        setCasos((prev) => mergeCasosList(prev, [casoObj]));
      }
      setSelectedCasoId(idCaso);
      clearFeedback();
      ensureCasoHydrated(idCaso, casoObj);
    },
    [clearFeedback, ensureCasoHydrated]
  );

  const handleGenerarConsecutivo = useCallback(() => {
    setIsNuevoExpediente(true);
    clearFeedback();
  }, [clearFeedback]);

  const handleGuardarExpediente = useCallback(
    async ({
      categoria,
      entidad_afectada,
      estatus,
      prioridad,
      titulo,
      descripcion,
      justificacion,
    }) => {
      const categoriaLimpia = categoria.trim();
      const entidadLimpia = (entidad_afectada || '').trim();
      const tituloLimpio = titulo.trim();
      const descripcionLimpia = descripcion.trim();
      const justificacionLimpia = justificacion.trim();

      if (categoriaLimpia.length < 3) {
        showFeedback(
          'Ingresa una Categoría Operativa válida (mínimo 3 caracteres).',
          'error'
        );
        return false;
      }
      if (entidadLimpia.length > 100) {
        showFeedback(
          'La Entidad o Sector Afectado no debe exceder 100 caracteres.',
          'error'
        );
        return false;
      }
      if (tituloLimpio.length < 5) {
        showFeedback(
          'Ingresa un Título Descriptivo del Caso válido (mínimo 5 caracteres).',
          'error'
        );
        return false;
      }
      if (descripcionLimpia.length < 10) {
        showFeedback(
          'Ingresa una Descripción Detallada / Hallazgos Técnicos (mínimo 10 caracteres).',
          'error'
        );
        return false;
      }
      if (justificacionLimpia.length < 5) {
        showFeedback(
          'La justificación obligatoria del cambio o registro debe tener al menos 5 caracteres.',
          'error'
        );
        return false;
      }

      const nowIso = new Date().toISOString();
      setIsSubmitting(true);

      try {
        if (isNuevoExpediente) {
          if (estatus === 'EN INVESTIGACION') {
            showFeedback(
              'Un expediente nuevo debe crearse en ABIERTO y asignar al menos un usuario en "3. Gestión de Personal" antes de pasar a EN INVESTIGACION (§4.2).',
              'error'
            );
            return false;
          }
          if (estatus === 'EN PAUSA') {
            showFeedback(
              'Transición no permitida (§4.2): un expediente nuevo no puede pasar directamente de ABIERTO a EN PAUSA.',
              'error'
            );
            return false;
          }

          if (isBackendOnline) {
            let creadoApi = null;
            try {
              creadoApi = await crearCaso({
                titulo: tituloLimpio,
                descripcion: descripcionLimpia,
                entidad_afectada: entidadLimpia || null,
                categoria_delito: categoriaLimpia,
                prioridad,
              });
            } catch (error) {
              if (error instanceof ApiError && !error.isNetworkError) {
                showFeedback(`Error del servidor: ${error.detail}`, 'error');
                return false;
              }
              setIsBackendOnline(false);
              setFallbackReason(
                error instanceof ApiError ? error.detail : 'Error de red'
              );
            }

            if (creadoApi) {
              let casoFinal = creadoApi;
              let patchErrorDetail = '';

              if (estatus !== 'ABIERTO' && creadoApi.id_caso) {
                try {
                  casoFinal = await actualizarEstatusCaso(creadoApi.id_caso, {
                    estatus_nuevo: estatus,
                    motivo_cambio: justificacionLimpia,
                  });
                } catch (patchError) {
                  patchErrorDetail =
                    patchError instanceof ApiError
                      ? patchError.detail || patchError.message
                      : 'No se pudo actualizar el estatus.';
                }
              }

              // Salir siempre de modo "nuevo" porque el POST ya persistió el caso (evita duplicados)
              setIsNuevoExpediente(false);
              if (casoFinal?.id_caso) {
                setSelectedCasoId(casoFinal.id_caso);
              }
              await syncFromBackend({
                page: 1,
                filters: panelFiltersRef.current,
                focusCasoId: casoFinal?.id_caso,
              }).catch(() => null);
              setPanelPage(1);

              if (patchErrorDetail) {
                showFeedback(
                  `Expediente ${creadoApi.numero_caso || ''} creado en ABIERTO, pero no se pudo cambiar a ${estatus}: ${patchErrorDetail}.`,
                  'warning'
                );
                return false;
              }

              showFeedback(
                `Expediente ${casoFinal?.numero_caso || ''} registrado en backend y bitácora.`,
                'success'
              );
              return true;
            }
          }

          // Fallback en memoria (backend desconectado)
          const nextId =
            casos.reduce((maxId, caso) => Math.max(maxId, caso.id_caso), 0) + 1;
          const folio = `UDINT-2026-${String(nextId).padStart(4, '0')}`;

          const nuevoCaso = {
            id_caso: nextId,
            numero_caso: folio,
            titulo: tituloLimpio,
            descripcion: descripcionLimpia,
            entidad_afectada: entidadLimpia || null,
            categoria_delito: categoriaLimpia,
            prioridad,
            estatus,
            fecha_apertura: nowIso,
            fecha_cierre: estatus === 'CERRADO' ? nowIso : null,
            id_usuario_creador: 1,
            fecha_ultima_modificacion: nowIso,
            evidencias_count: 0,
            has_evidencias_metric: true,
            resumen_evidencias: [],
            direccion_ip: '',
            correo_relacionado: '',
            asignaciones: [],
            historial_estatus: [
              {
                id_historial: nextId * 100 + 1,
                estatus_anterior: null,
                estatus_nuevo: estatus,
                motivo_cambio: justificacionLimpia,
                fecha_cambio: nowIso,
                id_usuario_modifico: 1,
              },
            ],
            _isHydrated: true,
          };

          setCasos((prev) => [nuevoCaso, ...prev]);
          registrarAuditoriaLocal({
            tipoEvento: 'CREACION_CASO',
            tablaAfectada: 'casos',
            idRegistro: nextId,
            numeroCaso: folio,
            accion: `Alta de Expediente: ${estatus} (Prioridad ${PRIORITY_LABELS[prioridad]})`,
            justificacion: justificacionLimpia,
          });
          setIsNuevoExpediente(false);
          setSelectedCasoId(nextId);
          setPanelPage(1);
          showFeedback(
            `Expediente ${folio} registrado en bitácora y guardado (fallback local).`,
            'warning'
          );
          return true;
        }

        if (!selectedCaso) {
          showFeedback(
            'No hay ningún expediente seleccionado. Crea uno con "+ Generar Consecutivo".',
            'warning'
          );
          return false;
        }

        const estatusAnterior = selectedCaso.estatus;
        const cambioEstatus = estatusAnterior !== estatus;

        if (estatusAnterior === 'CERRADO' && !cambioEstatus) {
          showFeedback(
            'El expediente está CERRADO (solo lectura). Selecciona EN INVESTIGACION para realizar una reapertura extraordinaria con motivo.',
            'warning'
          );
          return false;
        }

        if (cambioEstatus) {
          const permitidos =
            ESTATUS_TRANSICIONES_PERMITIDAS[estatusAnterior] || [];
          if (!permitidos.includes(estatus)) {
            showFeedback(
              `Transición no permitida por la máquina de estados (§4.2): ${estatusAnterior} → ${estatus}.`,
              'error'
            );
            return false;
          }
          if (
            estatusAnterior === 'ABIERTO' &&
            estatus === 'EN INVESTIGACION' &&
            !selectedCaso.asignaciones.some((asig) => asig.activo)
          ) {
            showFeedback(
              'Regla de negocio (§4.2): para pasar de ABIERTO a EN INVESTIGACION debes asignar al menos un usuario en "3. Gestión de Personal".',
              'error'
            );
            return false;
          }
        }

        const cambioMetadatos =
          selectedCaso.titulo !== tituloLimpio ||
          selectedCaso.descripcion !== descripcionLimpia ||
          selectedCaso.categoria_delito !== categoriaLimpia ||
          (selectedCaso.entidad_afectada || '') !== entidadLimpia ||
          selectedCaso.prioridad !== prioridad;

        let syncedStatusWithApi = false;

        if (isBackendOnline && cambioEstatus) {
          try {
            const updatedApi = await actualizarEstatusCaso(
              selectedCaso.id_caso,
              {
                estatus_nuevo: estatus,
                motivo_cambio: justificacionLimpia,
              }
            );
            syncedStatusWithApi = true;
            const normalizedUpdated = normalizeBackendCaso(
              updatedApi,
              selectedCaso,
              { isDetail: true }
            );
            setCasos((prev) => mergeCasosList(prev, [normalizedUpdated]));
            setPanelCasosApi((prev) =>
              prev.map((item) =>
                item.id_caso === selectedCaso.id_caso
                  ? {
                      ...normalizedUpdated,
                      categoria_delito:
                        estatusAnterior === 'CERRADO'
                          ? normalizedUpdated.categoria_delito
                          : categoriaLimpia,
                      entidad_afectada:
                        estatusAnterior === 'CERRADO'
                          ? normalizedUpdated.entidad_afectada
                          : entidadLimpia || null,
                      prioridad:
                        estatusAnterior === 'CERRADO'
                          ? normalizedUpdated.prioridad
                          : prioridad,
                      titulo:
                        estatusAnterior === 'CERRADO'
                          ? normalizedUpdated.titulo
                          : tituloLimpio,
                      descripcion:
                        estatusAnterior === 'CERRADO'
                          ? normalizedUpdated.descripcion
                          : descripcionLimpia,
                    }
                  : item
              )
            );

            const [indicadoresRes, timelineRes] = await Promise.all([
              obtenerIndicadores().catch(() => null),
              obtenerTimeline({ page: 1, limit: 50 }).catch(() => null),
            ]);
            if (indicadoresRes) {
              setIndicadoresApi(indicadoresRes);
            }
            if (timelineRes?.data) {
              const casosById = new Map(
                casosRef.current.map((item) => [item.id_caso, item])
              );
              casosById.set(normalizedUpdated.id_caso, normalizedUpdated);
              setAuditoria(
                timelineRes.data.map((evento) =>
                  normalizeBackendTimelineEvent(evento, casosById, usuariosMap)
                )
              );
            }
          } catch (error) {
            if (error instanceof ApiError && !error.isNetworkError) {
              showFeedback(`Error del servidor: ${error.detail}`, 'error');
              return false;
            }
            setIsBackendOnline(false);
            setFallbackReason(
              error instanceof ApiError ? error.detail : 'Error de red'
            );
          }
        }

        // Si el caso estaba CERRADO y se reabre, conservar sus metadatos originales (solo lectura)
        const aplicarMetadatos = estatusAnterior !== 'CERRADO';

        if (!syncedStatusWithApi || (aplicarMetadatos && cambioMetadatos)) {
          setCasos((prev) =>
            prev.map((caso) => {
              if (caso.id_caso !== selectedCaso.id_caso) {
                return caso;
              }
              return {
                ...caso,
                ...(aplicarMetadatos
                  ? {
                      categoria_delito: categoriaLimpia,
                      entidad_afectada: entidadLimpia || null,
                      prioridad,
                      titulo: tituloLimpio,
                      descripcion: descripcionLimpia,
                    }
                  : {}),
                estatus,
                fecha_cierre: estatus === 'CERRADO' ? nowIso : null,
                fecha_ultima_modificacion: nowIso,
                historial_estatus: syncedStatusWithApi
                  ? caso.historial_estatus
                  : [
                      {
                        id_historial:
                          caso.historial_estatus.reduce(
                            (maxId, item) => Math.max(maxId, item.id_historial),
                            100
                          ) + 1,
                        estatus_anterior: estatusAnterior,
                        estatus_nuevo: estatus,
                        motivo_cambio: justificacionLimpia,
                        fecha_cambio: nowIso,
                        id_usuario_modifico: 1,
                      },
                      ...caso.historial_estatus,
                    ],
              };
            })
          );
        }

        if (!syncedStatusWithApi) {
          registrarAuditoriaLocal({
            tipoEvento: cambioEstatus ? 'CAMBIO_ESTATUS' : 'EDICION_CASO',
            tablaAfectada: 'casos',
            idRegistro: selectedCaso.id_caso,
            numeroCaso: selectedCaso.numero_caso,
            accion: cambioEstatus
              ? `Cambio de Estatus: ${estatusAnterior} -> ${estatus}`
              : `Edición de Expediente: Prioridad ${PRIORITY_LABELS[prioridad]}`,
            justificacion: justificacionLimpia,
          });
        }

        if (syncedStatusWithApi && aplicarMetadatos && cambioMetadatos) {
          showFeedback(
            `Estatus de ${selectedCaso.numero_caso} guardado en backend; los metadatos quedaron solo en memoria (falta PUT/PATCH /casos/{id} en backend).`,
            'warning'
          );
        } else if (syncedStatusWithApi) {
          const actionLabel =
            estatusAnterior === 'CERRADO'
              ? `Reapertura de ${selectedCaso.numero_caso} registrada en backend y bitácora.`
              : `Estatus de ${selectedCaso.numero_caso} actualizado en backend y bitácora.`;
          showFeedback(actionLabel, 'success');
        } else if (isBackendOnline && !cambioEstatus && cambioMetadatos) {
          showFeedback(
            `Metadatos de ${selectedCaso.numero_caso} actualizados solo en memoria (el backend aún no expone PUT/PATCH /api/v1/casos/{id}).`,
            'warning'
          );
        } else if (isBackendOnline && !cambioEstatus && !cambioMetadatos) {
          showFeedback(
            `No se detectaron cambios en ${selectedCaso.numero_caso}.`,
            'warning'
          );
        } else {
          showFeedback(
            `Cambios en ${selectedCaso.numero_caso} guardados en fallback local.`,
            'warning'
          );
        }

        return true;
      } finally {
        setIsSubmitting(false);
      }
    },
    [
      casos,
      isBackendOnline,
      isNuevoExpediente,
      registrarAuditoriaLocal,
      selectedCaso,
      showFeedback,
      syncFromBackend,
      usuariosMap,
    ]
  );

  const handleActualizarResponsables = useCallback(
    async ({ investigadorId, capturistaId }) => {
      if (!selectedCaso) {
        return;
      }

      const invId = investigadorId ? Number(investigadorId) : null;
      const capId = capturistaId ? Number(capturistaId) : null;

      const nuevasAsignaciones = [];
      if (invId) {
        nuevasAsignaciones.push({
          id_usuario: invId,
          rol_en_caso: 'INVESTIGADOR',
          activo: true,
        });
      }
      if (capId) {
        nuevasAsignaciones.push({
          id_usuario: capId,
          rol_en_caso: 'CAPTURISTA',
          activo: true,
        });
      }

      const prevActive = selectedCaso.asignaciones.filter(
        (asig) => asig.activo
      );
      const pendingNotifications = buildAssignmentNotifications(
        selectedCaso,
        prevActive,
        nuevasAsignaciones
      );

      if (pendingNotifications.length === 0) {
        showFeedback(
          `No se detectaron cambios en los responsables de ${selectedCaso.numero_caso}.`,
          'warning'
        );
        return;
      }

      setIsSubmitting(true);
      try {
        let syncedWithApi = false;
        let notifSent = 0;
        let notifFailed = 0;

        if (isBackendOnline) {
          try {
            const prevUserIds = new Set(
              prevActive.map((asig) => asig.id_usuario)
            );
            const nextUserIds = new Set(
              nuevasAsignaciones.map((asig) => asig.id_usuario)
            );

            const usersToDelete = new Set();
            prevUserIds.forEach((uid) => {
              if (!nextUserIds.has(uid)) {
                usersToDelete.add(uid);
              }
            });
            prevActive.forEach((prevAsig) => {
              const stillSameRole = nuevasAsignaciones.some(
                (nextAsig) =>
                  nextAsig.id_usuario === prevAsig.id_usuario &&
                  nextAsig.rol_en_caso === prevAsig.rol_en_caso
              );
              if (!stillSameRole) {
                usersToDelete.add(prevAsig.id_usuario);
              }
            });

            for (const uid of usersToDelete) {
              try {
                await desasignarUsuarioCaso(selectedCaso.id_caso, uid);
              } catch (error) {
                if (!(error instanceof ApiError && error.status === 404)) {
                  throw error;
                }
              }
            }

            for (const asig of nuevasAsignaciones) {
              const alreadyExistsUnchanged =
                !usersToDelete.has(asig.id_usuario) &&
                prevActive.some(
                  (prevAsig) =>
                    prevAsig.id_usuario === asig.id_usuario &&
                    prevAsig.rol_en_caso === asig.rol_en_caso
                );

              if (!alreadyExistsUnchanged) {
                try {
                  await asignarUsuarioCaso(selectedCaso.id_caso, {
                    id_usuario: asig.id_usuario,
                    rol_en_caso: asig.rol_en_caso,
                  });
                } catch (error) {
                  if (!(error instanceof ApiError && error.status === 409)) {
                    throw error;
                  }
                }
              }
            }

            syncedWithApi = true;

            // Enviar notificaciones vía API del Equipo 2 (POST /api/v1/notificaciones/mensajes) en modo best-effort
            const notifResults = await Promise.allSettled(
              pendingNotifications.map((notif) => crearNotificacionApi(notif))
            );
            notifResults.forEach((res) => {
              if (res.status === 'fulfilled') {
                notifSent += 1;
              } else {
                notifFailed += 1;
              }
            });

            await syncFromBackend({
              page: panelPageRef.current,
              filters: panelFiltersRef.current,
              focusCasoId: selectedCaso.id_caso,
            });
          } catch (error) {
            if (error instanceof ApiError && !error.isNetworkError) {
              showFeedback(`Error del servidor: ${error.detail}`, 'error');
              return;
            }
            setIsBackendOnline(false);
            setFallbackReason(
              error instanceof ApiError ? error.detail : 'Error de red'
            );
          }
        }

        if (!syncedWithApi) {
          setCasos((prev) =>
            prev.map((caso) =>
              caso.id_caso === selectedCaso.id_caso
                ? {
                    ...caso,
                    asignaciones: nuevasAsignaciones,
                    fecha_ultima_modificacion: new Date().toISOString(),
                  }
                : caso
            )
          );

          const invNombre = invId
            ? usuariosMap.get(invId)?.nombre_completo || `Usuario #${invId}`
            : 'Sin asignar';
          const capNombre = capId
            ? usuariosMap.get(capId)?.nombre_completo || `Usuario #${capId}`
            : 'Sin asignar';

          registrarAuditoriaLocal({
            tipoEvento:
              nuevasAsignaciones.length > 0
                ? 'ASIGNACION_CASO'
                : 'DESASIGNACION_CASO',
            tablaAfectada: 'asignaciones_caso',
            idRegistro: selectedCaso.id_caso,
            numeroCaso: selectedCaso.numero_caso,
            accion: `Actualización de Responsables: Inv. ${invNombre} / Cap. ${capNombre}`,
            justificacion: `Reasignación operativa de personal autorizado para el folio ${selectedCaso.numero_caso}.`,
          });
          showFeedback(
            `Responsables de ${selectedCaso.numero_caso} actualizados en fallback local (sin envío de notificaciones offline).`,
            'warning'
          );
          return;
        }

        if (notifFailed === 0 && notifSent > 0) {
          showFeedback(
            `Responsables de ${selectedCaso.numero_caso} actualizados en backend y ${notifSent} notificación(es) enviada(s) vía Equipo 2.`,
            'success'
          );
        } else if (notifSent > 0 && notifFailed > 0) {
          showFeedback(
            `Responsables de ${selectedCaso.numero_caso} actualizados: ${notifSent} notificación(es) enviada(s), ${notifFailed} no pudieron enviarse.`,
            'warning'
          );
        } else {
          showFeedback(
            `Responsables de ${selectedCaso.numero_caso} actualizados en backend (no se pudo enviar la notificación vía /api/v1/notificaciones/mensajes).`,
            'warning'
          );
        }
      } finally {
        setIsSubmitting(false);
      }
    },
    [
      isBackendOnline,
      registrarAuditoriaLocal,
      selectedCaso,
      showFeedback,
      syncFromBackend,
      usuariosMap,
    ]
  );

  // Consulta general (texto, estatus, rango de fechas)
  const buscarCasosFullText = useCallback(
    async ({ q = '', estatus = '', fecha_inicio = '', fecha_fin = '' } = {}) => {
      const cleaned = q.trim();
      const hasAnyFilter = Boolean(
        cleaned || estatus || fecha_inicio || fecha_fin
      );

      if (!hasAnyFilter) {
        return {
          items: casosRef.current,
          total: isBackendOnline
            ? (indicadoresApi?.total_casos ?? casosRef.current.length)
            : casosRef.current.length,
        };
      }

      if (isBackendOnline) {
        try {
          const response = await consultaGeneral({
            q: cleaned || undefined,
            estatus: estatus || undefined,
            fecha_inicio: fecha_inicio
              ? `${fecha_inicio}T00:00:00`
              : undefined,
            fecha_fin: fecha_fin ? `${fecha_fin}T23:59:59` : undefined,
            page: 1,
            limit: 24,
          });
          const existingById = new Map(
            casosRef.current.map((item) => [item.id_caso, item])
          );
          const items = (response?.data || []).map((item) =>
            normalizeBackendCaso(item, existingById.get(item.id_caso))
          );
          return {
            items,
            total: Number(response?.total ?? items.length),
          };
        } catch (error) {
          if (error instanceof ApiError && error.isNetworkError) {
            setIsBackendOnline(false);
            setFallbackReason(error.detail || 'Error de red');
          }
        }
      }

      const normalized = cleaned.toLowerCase();
      const startMs = fecha_inicio
        ? new Date(`${fecha_inicio}T00:00:00`).getTime()
        : null;
      const endMs = fecha_fin
        ? new Date(`${fecha_fin}T23:59:59.999`).getTime()
        : null;

      const filtered = casosRef.current.filter((caso) => {
        if (estatus && caso.estatus !== estatus) {
          return false;
        }
        if (startMs !== null || endMs !== null) {
          const casoMs = caso.fecha_apertura
            ? new Date(caso.fecha_apertura).getTime()
            : Number.NaN;
          if (Number.isNaN(casoMs)) {
            return false;
          }
          if (startMs !== null && casoMs < startMs) {
            return false;
          }
          if (endMs !== null && casoMs > endMs) {
            return false;
          }
        }
        if (!normalized) {
          return true;
        }
        const assignedNamesMatch = caso.asignaciones
          .filter((asig) => asig.activo)
          .some((asig) => {
            const u = usuariosMap.get(asig.id_usuario);
            if (!u) {
              return false;
            }
            return (
              (u.nombre_completo || '').toLowerCase().includes(normalized) ||
              (u.usuario || '').toLowerCase().includes(normalized) ||
              (u.correo || '').toLowerCase().includes(normalized)
            );
          });

        return (
          caso.numero_caso.toLowerCase().includes(normalized) ||
          caso.titulo.toLowerCase().includes(normalized) ||
          caso.descripcion.toLowerCase().includes(normalized) ||
          (caso.entidad_afectada || '').toLowerCase().includes(normalized) ||
          caso.categoria_delito.toLowerCase().includes(normalized) ||
          (caso.direccion_ip || '').toLowerCase().includes(normalized) ||
          (caso.correo_relacionado || '').toLowerCase().includes(normalized) ||
          assignedNamesMatch
        );
      });

      return { items: filtered, total: filtered.length };
    },
    [indicadoresApi?.total_casos, isBackendOnline, usuariosMap]
  );

  // Alta de usuarios conectada a API Equipo 2 (POST /api/v1/auth/usuarios)
  const handleCrearUsuario = useCallback(
    async ({ usuario, nombre_completo, correo, password, rol }) => {
      const usuarioLimpio = (usuario || '').trim().toLowerCase();
      const nombreLimpio = (nombre_completo || '').trim();
      const correoLimpio = (correo || '').trim().toLowerCase();
      const rolNorm = String(rol || '').toUpperCase();

      if (
        usuarioLimpio.length < 3 ||
        usuarioLimpio.length > 50 ||
        !/^[a-zA-Z0-9._-]+$/.test(usuarioLimpio)
      ) {
        showFeedback(
          'El Nombre de Usuario debe tener entre 3 y 50 caracteres (solo letras, números, ".", "_" o "-").',
          'error'
        );
        return false;
      }

      if (nombreLimpio.length < 2 || nombreLimpio.length > 120) {
        showFeedback(
          'Ingresa el Nombre Completo del Servidor (mínimo 2 caracteres).',
          'error'
        );
        return false;
      }

      if (!/^[^\s@]+@upslp\.edu\.mx$/i.test(correoLimpio)) {
        showFeedback(
          'Solo se permiten correos institucionales verificados con dominio @upslp.edu.mx.',
          'error'
        );
        return false;
      }

      const missingPwd = getPasswordMissingLabels(password);
      if (missingPwd.length > 0) {
        showFeedback(
          `La contraseña debe incluir: ${missingPwd.join(', ')}.`,
          'error'
        );
        return false;
      }

      if (!VALID_GLOBAL_ROLES.has(rolNorm)) {
        showFeedback(
          'Rol no permitido por Equipo 2. Usa ADMINISTRADOR, CAPTURISTA o CONSULTOR.',
          'error'
        );
        return false;
      }

      if (isBackendOnline) {
        setIsSubmitting(true);
        try {
          await crearUsuarioApi({
            usuario: usuarioLimpio,
            nombre: nombreLimpio,
            correo: correoLimpio,
            password,
            rol: rolNorm,
          });
          await refreshUsuariosFromBackend();
          showFeedback(
            `Usuario @${usuarioLimpio} (${rolNorm}) creado en la API del Equipo 2.`,
            'success'
          );
          return true;
        } catch (error) {
          if (error instanceof ApiError && !error.isNetworkError) {
            if (error.status === 409) {
              showFeedback(
                error.detail ||
                  'Ya existe un usuario o correo registrado con esos datos (409 Conflict).',
                'error'
              );
            } else if (error.status === 401 || error.status === 403) {
              setUsuariosApiStatus('auth_required');
              showFeedback(
                'Se requiere iniciar sesión en /login con un usuario ADMINISTRADOR para gestionar cuentas.',
                'error'
              );
            } else {
              showFeedback(`Error del servidor: ${error.detail}`, 'error');
            }
            return false;
          }
          setIsBackendOnline(false);
          setUsuariosApiStatus('fallback');
          setFallbackReason(
            error instanceof ApiError ? error.detail : 'Error de red'
          );
        } finally {
          setIsSubmitting(false);
        }
      }

      // Fallback local en memoria (sin almacenar contraseña en claro)
      if (
        usuarios.some(
          (item) =>
            (item.correo || '').toLowerCase() === correoLimpio ||
            (item.usuario || '').toLowerCase() === usuarioLimpio
        )
      ) {
        showFeedback(
          'Ya existe un usuario registrado con ese nombre de usuario o correo (409).',
          'error'
        );
        return false;
      }

      const nextUserId =
        usuarios.reduce(
          (maxId, item) => Math.max(maxId, item.id_usuario),
          0
        ) + 1;

      const nuevoUsuario = {
        id_usuario: nextUserId,
        usuario: usuarioLimpio,
        nombre_completo: nombreLimpio,
        nombre_corto: getShortUserName(nombreLimpio),
        correo: correoLimpio,
        rol: rolNorm,
        area: ROLE_DEFAULT_AREAS[rolNorm] || 'Unidad UDINT',
        activo: true,
      };

      setUsuarios((prev) => [...prev, nuevoUsuario]);
      registrarAuditoriaLocal({
        tipoEvento: 'ALTA_USUARIO',
        tablaAfectada: 'usuarios',
        idRegistro: nextUserId,
        numeroCaso: 'SISTEMA-USUARIOS',
        accion: `Alta de Credenciales: ${nombreLimpio} (@${usuarioLimpio} · ${rolNorm})`,
        justificacion: `Registro institucional validado de la cuenta ${correoLimpio} (fallback local).`,
      });
      showFeedback(
        `Credenciales de ${nombreLimpio} (@${usuarioLimpio}) guardadas en fallback local.`,
        'warning'
      );
      return true;
    },
    [
      isBackendOnline,
      refreshUsuariosFromBackend,
      registrarAuditoriaLocal,
      showFeedback,
      usuarios,
    ]
  );

  // Cambio de rol conectado a API Equipo 2 (PATCH /api/v1/auth/usuarios/{id}/rol)
  const handleCambiarRolUsuario = useCallback(
    async (idUsuario, nuevoRol) => {
      const rolNorm = String(nuevoRol || '').toUpperCase();
      if (!VALID_GLOBAL_ROLES.has(rolNorm)) {
        showFeedback('Rol inválido.', 'error');
        return false;
      }

      const target = usuariosMap.get(Number(idUsuario));
      if (!target || target.rol === rolNorm) {
        return false;
      }

      if (isBackendOnline) {
        setIsSubmitting(true);
        try {
          await cambiarRolUsuarioApi(idUsuario, rolNorm);
          await refreshUsuariosFromBackend();
          showFeedback(
            `Rol de ${target.nombre_completo} actualizado de ${target.rol} a ${rolNorm} en Equipo 2.`,
            'success'
          );
          return true;
        } catch (error) {
          if (error instanceof ApiError && !error.isNetworkError) {
            if (error.status === 401 || error.status === 403) {
              setUsuariosApiStatus('auth_required');
            }
            showFeedback(`No se pudo cambiar el rol: ${error.detail}`, 'error');
            return false;
          }
          setIsBackendOnline(false);
          setUsuariosApiStatus('fallback');
          setFallbackReason(
            error instanceof ApiError ? error.detail : 'Error de red'
          );
        } finally {
          setIsSubmitting(false);
        }
      }

      setUsuarios((prev) =>
        prev.map((item) =>
          item.id_usuario === Number(idUsuario)
            ? {
                ...item,
                rol: rolNorm,
                area: ROLE_DEFAULT_AREAS[rolNorm] || item.area,
              }
            : item
        )
      );
      registrarAuditoriaLocal({
        tipoEvento: 'ROL_ACTUALIZADO',
        tablaAfectada: 'usuarios',
        idRegistro: Number(idUsuario),
        numeroCaso: 'SISTEMA-USUARIOS',
        accion: `Cambio de Rol: ${target.nombre_completo} (${target.rol} -> ${rolNorm})`,
        justificacion: 'Actualización de rol operativo en fallback local.',
      });
      showFeedback(
        `Rol de ${target.nombre_completo} actualizado a ${rolNorm} (fallback local).`,
        'warning'
      );
      return true;
    },
    [
      isBackendOnline,
      refreshUsuariosFromBackend,
      registrarAuditoriaLocal,
      showFeedback,
      usuariosMap,
    ]
  );

  // Baja lógica conectada a API Equipo 2 (DELETE /api/v1/auth/usuarios/{id})
  const handleDarBajaUsuario = useCallback(
    async (idUsuario) => {
      const target = usuariosMap.get(Number(idUsuario));
      if (!target || !target.activo) {
        return false;
      }

      if (isBackendOnline) {
        setIsSubmitting(true);
        try {
          await darBajaUsuarioApi(idUsuario);
          await refreshUsuariosFromBackend();
          showFeedback(
            `Usuario ${target.nombre_completo} dado de baja lógicamente en Equipo 2.`,
            'success'
          );
          return true;
        } catch (error) {
          if (error instanceof ApiError && !error.isNetworkError) {
            if (error.status === 401 || error.status === 403) {
              setUsuariosApiStatus('auth_required');
            }
            showFeedback(
              `No se pudo dar de baja al usuario: ${error.detail}`,
              'error'
            );
            return false;
          }
          setIsBackendOnline(false);
          setUsuariosApiStatus('fallback');
          setFallbackReason(
            error instanceof ApiError ? error.detail : 'Error de red'
          );
        } finally {
          setIsSubmitting(false);
        }
      }

      setUsuarios((prev) =>
        prev.map((item) =>
          item.id_usuario === Number(idUsuario)
            ? { ...item, activo: false }
            : item
        )
      );
      registrarAuditoriaLocal({
        tipoEvento: 'USUARIO_BAJA',
        tablaAfectada: 'usuarios',
        idRegistro: Number(idUsuario),
        numeroCaso: 'SISTEMA-USUARIOS',
        accion: `Baja lógica: ${target.nombre_completo}`,
        justificacion: 'Desactivación lógica de cuenta en fallback local.',
      });
      showFeedback(
        `Usuario ${target.nombre_completo} desactivado en fallback local.`,
        'warning'
      );
      return true;
    },
    [
      isBackendOnline,
      refreshUsuariosFromBackend,
      registrarAuditoriaLocal,
      showFeedback,
      usuariosMap,
    ]
  );

  return {
    apiBaseUrl: API_BASE_URL,
    isBackendOnline,
    hasCheckedBackend,
    isRetryingConnection,
    fallbackReason,
    isSubmitting,
    isPanelLoading,
    casos,
    panelCasos: panelDisplayState.rows,
    panelTotal: panelDisplayState.total,
    panelTotalPages: panelDisplayState.totalPages,
    panelPage: panelDisplayState.safePage,
    isPartialSinAsignarFilter: panelDisplayState.isPartialSinAsignarFilter,
    panelFilters,
    categoriasDisponibles,
    usuarios,
    usuariosActivos,
    usuariosApiStatus,
    currentSessionUserId,
    auditoria,
    usuariosMap,
    investigadores,
    capturistas,
    selectedCaso,
    isNuevoExpediente,
    nextConsecutiveFolio,
    kpiStats,
    feedbackMessage: feedback.message,
    feedbackType: feedback.type,
    clearFeedback,
    handleRetryConnection,
    handleChangePanelFilter,
    handleChangePanelPage,
    handleResetPanelFilters,
    handleSelectCaso,
    ensureCasoHydrated,
    handleGenerarConsecutivo,
    handleGuardarExpediente,
    handleActualizarResponsables,
    handleCrearUsuario,
    handleCambiarRolUsuario,
    handleDarBajaUsuario,
    buscarCasosFullText,
  };
}
