"""Conversión de modelos a diccionarios para las respuestas de la API."""

from app.models_evidencias import (
    ArchivoEvidencia,
    Evidencia,
    MovimientoCustodia,
    RelacionEvidencia,
)


from app.services.plantillas import (
    clasificar_metadatos_plantilla,
    sanitizar_atributos_cliente,
)


def referencia_evidencia(evidencia: Evidencia) -> dict | None:
    estado, referencia = clasificar_metadatos_plantilla(evidencia.atributos)
    if estado == "INVALIDA":
        return None
    if estado == "SIN_REFERENCIA":
        return {"origen": "SIN_REFERENCIA"}
    return referencia


def archivo_a_dict(archivo: ArchivoEvidencia) -> dict:
    return {
        "id_archivo": archivo.id_archivo,
        "id_evidencia": archivo.id_evidencia,
        "nombre_original": archivo.nombre_original,
        "tipo_mime": archivo.tipo_mime,
        "tamano_bytes": archivo.tamano_bytes,
        "hash_sha256": archivo.hash_sha256,
        "id_usuario_carga": archivo.id_usuario_carga,
        "fecha_carga": archivo.fecha_carga,
        "url_descarga": f"/api/v1/capturista/archivos/{archivo.id_archivo}/descarga",
    }


def evidencia_resumen(evidencia: Evidencia) -> dict:
    archivos = [a for a in evidencia.archivos if a.activo]
    return {
        "id_evidencia": evidencia.id_evidencia,
        "id_caso": evidencia.id_caso,
        "tipo": {
            "id_tipo_entidad": evidencia.tipo.id_tipo_entidad,
            "clave": evidencia.tipo.clave,
            "nombre": evidencia.tipo.nombre,
        },
        "valor_principal": evidencia.valor_principal,
        "referencia_plantilla": referencia_evidencia(evidencia),
        "fuente": evidencia.fuente,
        "herramienta": evidencia.herramienta,
        "fecha_obtencion": evidencia.fecha_obtencion,
        "id_capturista": evidencia.id_capturista,
        "version": evidencia.version,
        "activo": evidencia.activo,
        "fecha_registro": evidencia.fecha_registro,
        "fecha_ultima_modificacion": evidencia.fecha_ultima_modificacion,
        "total_archivos": len(archivos),
        "pendiente_archivo": evidencia.tipo.requiere_archivo and not archivos,
        "etiquetas": [
            {"id_etiqueta": e.id_etiqueta, "nombre": e.nombre, "color": e.color}
            for e in sorted(evidencia.etiquetas, key=lambda e: e.nombre)
        ],
    }


def evidencia_detalle(
    evidencia: Evidencia, relaciones: list[RelacionEvidencia],
    *,
    definicion_plantilla: dict | None,
    edicion_habilitada: bool = True,
    error_plantilla_historica: str | None = None,
) -> dict:
    datos = evidencia_resumen(evidencia)
    datos.update(
        {
            # La referencia técnica viaja por separado; no altera la persistencia.
            "atributos": sanitizar_atributos_cliente(evidencia.atributos),
            "notas": evidencia.notas,
            "definicion_plantilla": definicion_plantilla,
            "edicion_habilitada": edicion_habilitada,
            "error_plantilla_historica": error_plantilla_historica,
            "archivos": [archivo_a_dict(a) for a in evidencia.archivos if a.activo],
            "relaciones": [
                relacion_a_dict(r, evidencia.id_evidencia) for r in relaciones
            ],
        }
    )
    return datos


def relacion_a_dict(relacion: RelacionEvidencia, desde: int | None = None) -> dict:
    otra = (
        relacion.destino if relacion.id_evidencia_origen == desde else relacion.origen
    )
    datos = {
        "id_relacion": relacion.id_relacion,
        "id_evidencia_origen": relacion.id_evidencia_origen,
        "id_evidencia_destino": relacion.id_evidencia_destino,
        "tipo_relacion": relacion.tipo_relacion,
        "descripcion": relacion.descripcion,
        "id_usuario": relacion.id_usuario,
        "fecha_registro": relacion.fecha_registro,
    }
    if desde is not None and otra is not None:
        datos["direccion"] = (
            "SALIENTE" if relacion.id_evidencia_origen == desde else "ENTRANTE"
        )
        datos["evidencia_relacionada"] = {
            "id_evidencia": otra.id_evidencia,
            "tipo": otra.tipo.clave,
            "valor_principal": otra.valor_principal,
        }
    return datos


def movimiento_a_dict(movimiento: MovimientoCustodia) -> dict:
    return {
        "id_movimiento": movimiento.id_movimiento,
        "accion": movimiento.accion,
        "version": movimiento.version,
        "datos_anteriores": movimiento.datos_anteriores,
        "datos_nuevos": movimiento.datos_nuevos,
        "motivo": movimiento.motivo,
        "id_usuario": movimiento.id_usuario,
        "ip_origen": (
            None if movimiento.ip_origen is None else str(movimiento.ip_origen)
        ),
        "fecha_movimiento": movimiento.fecha_movimiento,
    }
