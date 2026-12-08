from app.auth_jwt import requerir_roles
from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, inspect, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AsignacionCaso, BitacoraAuditoria, Caso, HerramientaOsint
from app.services.exportacion import (
    generar_excel_reporte,
    generar_pdf_reporte,
    registrar_historial_reporte,
)

router = APIRouter(
    prefix="/api/v1/reportes",
    tags=["Reportes"],
    dependencies=[Depends(requerir_roles(["ADMINISTRADOR", "CONSULTOR"]))],
)


def _consultar_casos_filtrados(
    db: Session,
    fecha_inicio: Optional[str] = None,
    fecha_fin: Optional[str] = None,
    prioridad: Optional[str] = None,
    estatus: Optional[str] = None,
    id_capturista: Optional[int] = None,
) -> list[dict]:
    query = (
        db.query(Caso, AsignacionCaso.id_usuario.label("id_capturista"))
        .outerjoin(
            AsignacionCaso,
            (Caso.id_caso == AsignacionCaso.id_caso)
            & (AsignacionCaso.activo.is_(True)),
        )
    )

    if fecha_inicio:
        query = query.filter(func.date(Caso.fecha_apertura) >= date.fromisoformat(str(fecha_inicio)[:10]))
    if fecha_fin:
        query = query.filter(func.date(Caso.fecha_apertura) <= date.fromisoformat(str(fecha_fin)[:10]))
    if prioridad:
        query = query.filter(Caso.prioridad == prioridad.upper())
    if estatus:
        query = query.filter(Caso.estatus == estatus.upper())
    if id_capturista is not None:
        query = query.filter(AsignacionCaso.id_usuario == id_capturista)

    resultados = query.order_by(Caso.fecha_apertura.desc()).all()

    casos_lista = []
    for caso, capturista in resultados:
        casos_lista.append(
            {
                "id_caso": caso.id_caso,
                "numero_caso": caso.numero_caso,
                "titulo": caso.titulo,
                "categoria_delito": caso.categoria_delito,
                "prioridad": caso.prioridad,
                "estatus": caso.estatus,
                "fecha_apertura": (
                    caso.fecha_apertura.isoformat() if caso.fecha_apertura else ""
                ),
                "fecha_cierre": (
                    caso.fecha_cierre.isoformat() if caso.fecha_cierre else None
                ),
                "id_capturista": capturista,
            }
        )
    return casos_lista


@router.get("/dashboard")
def obtener_dashboard(
    fecha_inicio: Optional[str] = Query(None),
    fecha_fin: Optional[str] = Query(None),
    prioridad: Optional[str] = Query(None),
    estatus: Optional[str] = Query(None),
    id_capturista: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    casos = _consultar_casos_filtrados(db, fecha_inicio, fecha_fin, prioridad, estatus, id_capturista)
    abiertos = sum(1 for c in casos if c["estatus"] == "ABIERTO")
    en_proceso = sum(
        1 for c in casos if c["estatus"] in ("EN INVESTIGACION", "EN PAUSA")
    )
    cerrados = sum(1 for c in casos if c["estatus"] == "CERRADO")

    tiempos_dias = []
    for c in casos:
        if c["estatus"] == "CERRADO" and c["fecha_apertura"] and c["fecha_cierre"]:
            inicio = datetime.fromisoformat(c["fecha_apertura"])
            fin = datetime.fromisoformat(c["fecha_cierre"])
            tiempos_dias.append(max((fin - inicio).total_seconds() / 86400.0, 0.1))

    promedio_dias = (
        round(sum(tiempos_dias) / len(tiempos_dias), 1)
        if tiempos_dias
        else 0.0
    )

    return {
        "ok": True,
        "data": {
            "casos": {
                "abiertos": abiertos,
                "en_proceso": en_proceso,
                "cerrados": cerrados,
                "total": len(casos),
                "tiempo_promedio_atencion_dias": promedio_dias,
            }
        },
        "mensaje": "Metricas del tablero obtenidas correctamente",
    }


@router.get("/casos")
def listar_casos(
    fecha_inicio: Optional[str] = Query(None),
    fecha_fin: Optional[str] = Query(None),
    prioridad: Optional[str] = Query(None),
    estatus: Optional[str] = Query(None),
    id_capturista: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    casos = _consultar_casos_filtrados(db, fecha_inicio, fecha_fin, prioridad, estatus, id_capturista)
    return {
        "ok": True,
        "data": casos,
        "mensaje": "Listado de casos obtenido correctamente",
    }


@router.get("/estadisticas/evidencias")
def estadisticas_evidencias(
    id_capturista: Optional[int] = Query(None),
    fecha_inicio: Optional[str] = Query(None),
    fecha_fin: Optional[str] = Query(None),
    prioridad: Optional[str] = Query(None),
    estatus: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    inspector = inspect(db.get_bind())
    tablas = set(inspector.get_table_names())

    if {"evidencias", "cap_tipos_entidad", "cap_archivos_evidencia"}.issubset(tablas):
        params = {}
        condiciones = ["e.activo IS TRUE"]
        condiciones_arch = ["a.activo IS TRUE"]
        join_casos = ""

        if id_capturista is not None:
            condiciones.append("e.id_capturista = :id_capturista")
            params["id_capturista"] = id_capturista
        if fecha_inicio:
            condiciones.append("DATE(e.fecha_registro) >= :fecha_inicio")
            condiciones_arch.append("DATE(a.fecha_carga) >= :fecha_inicio")
            params["fecha_inicio"] = fecha_inicio
        if fecha_fin:
            condiciones.append("DATE(e.fecha_registro) <= :fecha_fin")
            condiciones_arch.append("DATE(a.fecha_carga) <= :fecha_fin")
            params["fecha_fin"] = fecha_fin

        if (prioridad or estatus) and "casos" in tablas:
            join_casos = "JOIN casos c ON c.id_caso = e.id_caso"
            if prioridad:
                condiciones.append("UPPER(c.prioridad) = :prioridad")
                params["prioridad"] = prioridad.upper()
            if estatus:
                condiciones.append("UPPER(c.estatus) = :estatus")
                params["estatus"] = estatus.upper()

        where_evid = " WHERE " + " AND ".join(condiciones)
        on_arch = " AND ".join(condiciones_arch)

        filas_entidad = db.execute(
            text(
                f"""
                SELECT t.nombre AS tipo, COUNT(*) AS cantidad
                FROM evidencias e
                JOIN cap_tipos_entidad t ON t.id_tipo_entidad = e.id_tipo_entidad
                {join_casos}
                {where_evid}
                GROUP BY t.nombre
                ORDER BY cantidad DESC
                """
            ),
            params,
        ).mappings().all()

        filas_cap = db.execute(
            text(
                f"""
                SELECT
                    e.id_capturista,
                    COUNT(DISTINCT e.id_evidencia) AS capturas,
                    COUNT(DISTINCT a.id_archivo) AS archivos_sha256,
                    COUNT(DISTINCT CASE WHEN a.tipo_mime LIKE 'image/%' THEN a.id_archivo END) AS imagenes,
                    COUNT(DISTINCT CASE WHEN a.tipo_mime LIKE 'application/%' OR a.tipo_mime LIKE 'text/%' THEN a.id_archivo END) AS documentos,
                    COUNT(DISTINCT CASE WHEN a.tipo_mime LIKE 'audio/%' THEN a.id_archivo END) AS audios
                FROM evidencias e
                {join_casos}
                LEFT JOIN cap_archivos_evidencia a
                       ON a.id_evidencia = e.id_evidencia
                      AND {on_arch}
                {where_evid}
                GROUP BY e.id_capturista
                ORDER BY capturas DESC
                """
            ),
            params,
        ).mappings().all()

        por_capturista = [
            {
                "id_capturista": r["id_capturista"],
                "nombre": f"Capturista #{r['id_capturista']}",
                "capturas": int(r["capturas"]),
                "archivos_sha256": int(r["archivos_sha256"]),
                "imagenes": int(r["imagenes"]),
                "documentos": int(r["documentos"]),
                "audios": int(r["audios"]),
            }
            for r in filas_cap
        ]
        return {
            "ok": True,
            "data": {
                "total_evidencias": sum(c["capturas"] for c in por_capturista),
                "por_tipo_entidad": [
                    {"tipo": r["tipo"], "cantidad": int(r["cantidad"])}
                    for r in filas_entidad
                ],
                "por_capturista": por_capturista,
            },
            "mensaje": "Estadisticas de evidencias obtenidas desde PostgreSQL (Equipo 4)",
        }

    return {
        "ok": True,
        "data": {
            "total_evidencias": 0,
            "por_tipo_entidad": [],
            "por_capturista": [],
        },
        "mensaje": "Estadisticas de evidencias obtenidas correctamente",
    }

@router.get("/herramientas")
def ranking_herramientas(
    categoria: Optional[str] = Query(None),
    fecha_inicio: Optional[str] = Query(None),
    fecha_fin: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    inspector = inspect(db.get_bind())
    tablas = set(inspector.get_table_names())

    if "herramientas_osint" in tablas:
        herramientas_catalogo = (
            db.query(HerramientaOsint)
            .filter(HerramientaOsint.activa.is_(True))
            .all()
        )
        if herramientas_catalogo:
            uso_por_nombre = {}
            if "evidencias" in tablas:
                sql_uso = """
                    SELECT LOWER(TRIM(herramienta)) AS nombre_norm,
                           COUNT(*) AS total,
                           MAX(fecha_registro) AS ultima_fecha
                    FROM evidencias
                    WHERE activo IS TRUE
                      AND herramienta IS NOT NULL
                      AND TRIM(herramienta) <> ''
                """
                params_uso = {}
                if fecha_inicio:
                    sql_uso += " AND DATE(fecha_registro) >= :fecha_inicio"
                    params_uso["fecha_inicio"] = fecha_inicio
                if fecha_fin:
                    sql_uso += " AND DATE(fecha_registro) <= :fecha_fin"
                    params_uso["fecha_fin"] = fecha_fin
                sql_uso += " GROUP BY LOWER(TRIM(herramienta))"

                for row in db.execute(text(sql_uso), params_uso).mappings().all():
                    uso_por_nombre[row["nombre_norm"]] = {
                        "consultas": int(row["total"]),
                        "ultima_ejecucion": (
                            row["ultima_fecha"].strftime("%Y-%m-%d %H:%M:%S")
                            if row["ultima_fecha"]
                            else "Sin registros"
                        ),
                    }

            resultado = []
            for h in herramientas_catalogo:
                if categoria and categoria.lower() not in h.categoria.lower():
                    continue
                stats = uso_por_nombre.get(h.nombre.strip().lower(), {})
                consultas = stats.get("consultas", 0)
                ultima = stats.get(
                    "ultima_ejecucion",
                    h.fecha_actualizacion.strftime("%Y-%m-%d %H:%M:%S")
                    if h.fecha_actualizacion
                    else "-",
                )
                resultado.append(
                    {
                        "id_herramienta": h.id_herramienta,
                        "nombre": h.nombre,
                        "categoria": h.categoria,
                        "consultas": consultas,
                        "ultima_ejecucion": ultima,
                    }
                )

            resultado.sort(key=lambda x: (-x["consultas"], x["nombre"]))
            return {
                "ok": True,
                "data": resultado,
                "mensaje": "Ranking de herramientas OSINT obtenido desde PostgreSQL (Equipo 6)",
            }

    return {
        "ok": True,
        "data": [],
        "mensaje": "Ranking de herramientas OSINT obtenido correctamente",
    }

@router.get("/canales")
def estadisticas_canales(
    canal: Optional[str] = Query(None),
    fecha_inicio: Optional[str] = Query(None),
    fecha_fin: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    tablas = set(inspect(db.get_bind()).get_table_names())
    canales_db = []

    if {"chatbot_bitacora_consultas", "chatbot_sesiones"}.issubset(tablas):
        sql = """
            SELECT
                UPPER(COALESCE(b.canal, 'TELEGRAM')) AS canal,
                COUNT(b.bitacora_id) AS consultas_totales,
                COUNT(b.bitacora_id) FILTER (
                    WHERE UPPER(COALESCE(b.resultado, '')) IN ('EXITO', 'EXITOSA', 'OK', 'COMPLETADO')
                ) AS consultas_exitosas,
                COUNT(b.bitacora_id) FILTER (
                    WHERE UPPER(COALESCE(b.resultado, '')) NOT IN ('EXITO', 'EXITOSA', 'OK', 'COMPLETADO')
                ) AS consultas_fallidas,
                COUNT(DISTINCT s.sesion_id) FILTER (WHERE s.activa IS TRUE) AS usuarios_vinculados
            FROM chatbot_bitacora_consultas b
            LEFT JOIN chatbot_sesiones s ON s.sesion_id = b.sesion_id
            WHERE 1=1
        """
        params = {}
        if fecha_inicio:
            sql += " AND DATE(b.created_at) >= :fecha_inicio"
            params["fecha_inicio"] = fecha_inicio
        if fecha_fin:
            sql += " AND DATE(b.created_at) <= :fecha_fin"
            params["fecha_fin"] = fecha_fin
        sql += " GROUP BY UPPER(COALESCE(b.canal, 'TELEGRAM')) ORDER BY consultas_totales DESC"

        filas = db.execute(text(sql), params).mappings().all()
        canales_db = [
            {
                "canal": r["canal"],
                "consultas_totales": int(r["consultas_totales"]),
                "consultas_exitosas": int(r["consultas_exitosas"]),
                "consultas_fallidas": int(r["consultas_fallidas"]),
                "usuarios_vinculados": int(r["usuarios_vinculados"]),
                "tiempo_respuesta_ms": 350,
            }
            for r in filas
        ]
    elif {"chatbot_mensajes", "chatbot_sesiones", "chatbot_vinculaciones"}.issubset(tablas):
        sql = """
            SELECT
                v.canal,
                COUNT(m.id_mensaje) AS consultas_totales,
                COUNT(m.id_mensaje) FILTER (WHERE m.id_caso_consultado IS NOT NULL) AS consultas_exitosas,
                COUNT(m.id_mensaje) FILTER (WHERE m.id_caso_consultado IS NULL) AS consultas_fallidas,
                COUNT(DISTINCT v.id_usuario) AS usuarios_vinculados
            FROM chatbot_mensajes m
            JOIN chatbot_sesiones s ON s.id_sesion = m.id_sesion
            JOIN chatbot_vinculaciones v ON v.id_vinculacion = s.id_vinculacion
            WHERE m.origen = 'USUARIO'
        """
        params = {}
        if fecha_inicio:
            sql += " AND DATE(m.fecha_mensaje) >= :fecha_inicio"
            params["fecha_inicio"] = fecha_inicio
        if fecha_fin:
            sql += " AND DATE(m.fecha_mensaje) <= :fecha_fin"
            params["fecha_fin"] = fecha_fin
        sql += " GROUP BY v.canal ORDER BY consultas_totales DESC"

        filas = db.execute(text(sql), params).mappings().all()
        canales_db = [
            {
                "canal": r["canal"],
                "consultas_totales": int(r["consultas_totales"]),
                "consultas_exitosas": int(r["consultas_exitosas"]),
                "consultas_fallidas": int(r["consultas_fallidas"]),
                "usuarios_vinculados": int(r["usuarios_vinculados"]),
                "tiempo_respuesta_ms": 350,
            }
            for r in filas
        ]

    if not canales_db and "ia_mensajes" in tablas:
        sql_eq9 = """
            SELECT
                UPPER(COALESCE(canal, 'WEB')) AS canal,
                COUNT(id_mensaje) AS consultas_totales,
                COUNT(id_mensaje) FILTER (WHERE sin_informacion IS FALSE) AS consultas_exitosas,
                COUNT(id_mensaje) FILTER (WHERE sin_informacion IS TRUE) AS consultas_fallidas,
                COUNT(DISTINCT id_usuario) AS usuarios_vinculados
            FROM ia_mensajes
            WHERE 1=1
        """
        params_eq9 = {}
        if fecha_inicio:
            sql_eq9 += " AND DATE(fecha_registro) >= :fecha_inicio"
            params_eq9["fecha_inicio"] = fecha_inicio
        if fecha_fin:
            sql_eq9 += " AND DATE(fecha_registro) <= :fecha_fin"
            params_eq9["fecha_fin"] = fecha_fin
        sql_eq9 += " GROUP BY UPPER(COALESCE(canal, 'WEB')) ORDER BY consultas_totales DESC"

        filas_eq9 = db.execute(text(sql_eq9), params_eq9).mappings().all()
        canales_db = [
            {
                "canal": r["canal"],
                "consultas_totales": int(r["consultas_totales"]),
                "consultas_exitosas": int(r["consultas_exitosas"]),
                "consultas_fallidas": int(r["consultas_fallidas"]),
                "usuarios_vinculados": int(r["usuarios_vinculados"]),
                "tiempo_respuesta_ms": 420,
            }
            for r in filas_eq9
        ]

    if canal:
        canales_db = [c for c in canales_db if canal.lower() in c["canal"].lower()]
    total_global = sum(c["consultas_totales"] for c in canales_db) or 1
    for c in canales_db:
        c["porcentaje_uso"] = round((c["consultas_totales"] / total_global) * 100, 1)

    return {
        "ok": True,
        "data": canales_db,
        "mensaje": "Metricas de canales obtenidas desde PostgreSQL",
    }

@router.get("/auditoria", dependencies=[Depends(requerir_roles(["ADMINISTRADOR"]))])
def consultar_auditoria(
    fecha_inicio: Optional[str] = Query(None),
    fecha_fin: Optional[str] = Query(None),
    id_usuario: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    inspector = inspect(db.get_bind())
    tablas = set(inspector.get_table_names())
    logs = []

    if "bitacora_accesos" in tablas:
        sql_eq2 = """
            SELECT id_bitacora, fecha, CAST(id_usuario AS TEXT) AS id_usuario,
                   usuario, evento
            FROM bitacora_accesos
            WHERE 1=1
        """
        params_eq2 = {}
        if fecha_inicio:
            sql_eq2 += " AND DATE(fecha) >= :fecha_inicio"
            params_eq2["fecha_inicio"] = fecha_inicio
        if fecha_fin:
            sql_eq2 += " AND DATE(fecha) <= :fecha_fin"
            params_eq2["fecha_fin"] = fecha_fin
        if id_usuario:
            val = id_usuario.strip()
            if val.isdigit():
                sql_eq2 += " AND CAST(id_usuario AS TEXT) = :id_usuario"
                params_eq2["id_usuario"] = val
            else:
                sql_eq2 += " AND (CAST(id_usuario AS TEXT) = :id_usuario OR usuario ILIKE :usuario_like)"
                params_eq2["id_usuario"] = val
                params_eq2["usuario_like"] = f"%{val}%"
        sql_eq2 += " ORDER BY fecha DESC"

        filas_eq2 = db.execute(text(sql_eq2), params_eq2).mappings().all()
        for r in filas_eq2:
            logs.append(
                {
                    "id_bitacora": f"acc-{r['id_bitacora']}",
                    "fecha_evento": r["fecha"].isoformat() if hasattr(r["fecha"], "isoformat") else (str(r["fecha"]) if r["fecha"] else ""),
                    "id_usuario": r["id_usuario"] or r["usuario"],
                    "modulo": "AUTH / ACCESOS",
                    "accion": r["evento"],
                    "entidad": r["usuario"],
                    "id_entidad": None,
                    "id_caso": None,
                    "ip_origen": "-",
                    "descripcion": f"Evento de acceso: {r['evento']} ({r['usuario']})",
                }
            )

    if "bitacora_auditoria" in tablas:
        columnas = {c["name"] for c in inspector.get_columns("bitacora_auditoria")}
        if "id_bitacora" in columnas:
            sql = """
                SELECT id_bitacora, fecha_evento, CAST(id_usuario AS TEXT) AS id_usuario,
                       modulo, accion, entidad, id_entidad, id_caso,
                       CAST(ip_origen AS TEXT) AS ip_origen,
                       CAST(detalle AS TEXT) AS descripcion
                FROM bitacora_auditoria
                WHERE 1=1
            """
            params = {}
            if fecha_inicio:
                sql += " AND DATE(fecha_evento) >= :fecha_inicio"
                params["fecha_inicio"] = fecha_inicio
            if fecha_fin:
                sql += " AND DATE(fecha_evento) <= :fecha_fin"
                params["fecha_fin"] = fecha_fin
            if id_usuario:
                sql += " AND CAST(id_usuario AS TEXT) = :id_usuario"
                params["id_usuario"] = id_usuario.strip()
            sql += " ORDER BY fecha_evento DESC"
            filas = db.execute(text(sql), params).mappings().all()
            for r in filas:
                logs.append(
                    {
                        "id_bitacora": r["id_bitacora"],
                        "fecha_evento": r["fecha_evento"].isoformat() if hasattr(r["fecha_evento"], "isoformat") else (str(r["fecha_evento"]) if r["fecha_evento"] else ""),
                        "id_usuario": r["id_usuario"],
                        "modulo": r["modulo"],
                        "accion": r["accion"],
                        "entidad": r["entidad"],
                        "id_entidad": r["id_entidad"],
                        "id_caso": r["id_caso"],
                        "ip_origen": (r["ip_origen"] or "127.0.0.1").replace("/32", ""),
                        "descripcion": r["descripcion"] or "",
                    }
                )
        else:
            query = db.query(BitacoraAuditoria)
            if fecha_inicio:
                query = query.filter(func.date(BitacoraAuditoria.fecha_evento) >= date.fromisoformat(str(fecha_inicio)[:10]))
            if fecha_fin:
                query = query.filter(func.date(BitacoraAuditoria.fecha_evento) <= date.fromisoformat(str(fecha_fin)[:10]))
            if id_usuario and id_usuario.strip().isdigit():
                query = query.filter(BitacoraAuditoria.id_usuario == int(id_usuario.strip()))
            elif id_usuario:
                query = query.filter(False)
            registros = query.order_by(BitacoraAuditoria.fecha_evento.desc()).all()
            for r in registros:
                logs.append(
                    {
                        "id_bitacora": r.id_auditoria,
                        "fecha_evento": r.fecha_evento.isoformat() if r.fecha_evento else "",
                        "id_usuario": r.id_usuario,
                        "modulo": r.tabla_afectada.upper() if r.tabla_afectada else "SISTEMA",
                        "accion": r.tipo_evento,
                        "entidad": r.tabla_afectada,
                        "id_entidad": str(r.id_registro) if r.id_registro is not None else None,
                        "id_caso": r.id_registro if r.tabla_afectada == "casos" else None,
                        "ip_origen": r.direccion_ip or "127.0.0.1",
                        "descripcion": r.descripcion,
                    }
                )

    logs.sort(key=lambda x: x["fecha_evento"], reverse=True)

    return {
        "ok": True,
        "data": logs,
        "mensaje": "Registros de auditoria obtenidos correctamente",
    }

def _obtener_datos_para_exportar(
    tipo_reporte: str,
    db: Session,
    fecha_inicio: Optional[str],
    fecha_fin: Optional[str],
    prioridad: Optional[str],
    estatus: Optional[str],
    id_capturista: Optional[int],
    id_usuario: Optional[str],
    categoria: Optional[str],
) -> list[dict]:
    tipo = tipo_reporte.upper()
    if tipo == "CAPTURA":
        return estadisticas_evidencias(id_capturista, fecha_inicio, fecha_fin, prioridad, estatus, db)["data"]["por_capturista"]
    if tipo == "HERRAMIENTAS":
     return ranking_herramientas(categoria, fecha_inicio, fecha_fin, db)["data"]
    if tipo == "CANALES":
        return estadisticas_canales(None, fecha_inicio, fecha_fin, db)["data"]
    if tipo == "AUDITORIA":
        return consultar_auditoria(fecha_inicio, fecha_fin, id_usuario, db)["data"]
    return _consultar_casos_filtrados(db, fecha_inicio, fecha_fin, prioridad, estatus, id_capturista)


@router.get("/exportar/pdf")
def exportar_pdf(
    tipo_reporte: str = Query("CASOS"),
    fecha_inicio: Optional[str] = Query(None),
    fecha_fin: Optional[str] = Query(None),
    prioridad: Optional[str] = Query(None),
    estatus: Optional[str] = Query(None),
    id_capturista: Optional[int] = Query(None),
    id_usuario: Optional[str] = Query(None),
    categoria: Optional[str] = Query(None),
    id_usuario_solicitante: int = Query(1),
    db: Session = Depends(get_db),
):
    tipo = tipo_reporte.upper()
    registros = _obtener_datos_para_exportar(tipo, db, fecha_inicio, fecha_fin, prioridad, estatus, id_capturista, id_usuario, categoria)
    filtros = {
        "tipo_reporte": tipo,
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin,
        "prioridad": prioridad,
        "estatus": estatus,
        "id_capturista": id_capturista,
        "id_usuario": id_usuario,
        "categoria": categoria,
    }
    registrar_historial_reporte(db, id_usuario_solicitante, tipo, "PDF", filtros)
    buffer = generar_pdf_reporte(tipo, registros, filtros)
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=reporte_{tipo.lower()}_udint.pdf"
        },
    )


@router.get("/exportar/excel")
def exportar_excel(
    tipo_reporte: str = Query("CASOS"),
    fecha_inicio: Optional[str] = Query(None),
    fecha_fin: Optional[str] = Query(None),
    prioridad: Optional[str] = Query(None),
    estatus: Optional[str] = Query(None),
    id_capturista: Optional[int] = Query(None),
    id_usuario: Optional[str] = Query(None),
    categoria: Optional[str] = Query(None),
    id_usuario_solicitante: int = Query(1),
    db: Session = Depends(get_db),
):
    tipo = tipo_reporte.upper()
    registros = _obtener_datos_para_exportar(
        tipo, db, fecha_inicio, fecha_fin, prioridad, estatus, id_capturista, id_usuario, categoria
    )
    filtros = {
        "tipo_reporte": tipo,
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin,
        "prioridad": prioridad,
        "estatus": estatus,
        "id_capturista": id_capturista,
        "id_usuario": id_usuario,
        "categoria": categoria,
    }
    registrar_historial_reporte(db, id_usuario_solicitante, tipo, "EXCEL", filtros)
    buffer = generar_excel_reporte(tipo, registros)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename=reporte_{tipo.lower()}_udint.xlsx"
        },
    )