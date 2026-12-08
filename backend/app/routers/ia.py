import os
import json
import math
import httpx
import psycopg
from psycopg.rows import dict_row
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/ia", tags=["Módulo IA (Equipo 9)"])

class ConsultaIARequest(BaseModel):
    pregunta: str
    id_caso: int | None = None
    id_usuario: int | None = None
    canal: str = "WEB"

def get_db_connection():
    # Soporta DATABASE_URL o las variables individuales del docker-compose
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        # Normalizar si viene como postgresql+psycopg://
        db_url = db_url.replace("postgresql+psycopg://", "postgresql://")
        return psycopg.connect(db_url, row_factory=dict_row)

    return psycopg.connect(
        host=os.getenv("DB_HOST", "db"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "udint_db"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres"),
        row_factory=dict_row
    )

def similitud_coseno_texto(texto1: str, texto2: str) -> float:
    palabras1 = set(texto1.lower().split())
    palabras2 = set(texto2.lower().split())
    if not palabras1 or not palabras2:
        return 0.0
    interseccion = palabras1.intersection(palabras2)
    return len(interseccion) / math.sqrt(len(palabras1) * len(palabras2))

def llamar_llm_gratuito(pregunta: str, contexto: str) -> str:
    system_prompt = (
        "Eres el asistente de inteligencia OSINT de la UDINT.\n"
        "REGLAS ESTRICTAS:\n"
        "1. Responde ÚNICAMENTE con base en el CONTEXTO proporcionado.\n"
        "2. Si el contexto está vacío o no contiene la respuesta, responde exactamente: "
        "'No tengo información suficiente en los registros autorizados para responder a esa consulta.'\n"
        "3. Cita obligatoriamente los identificadores de evidencia (ej. EV-1) o nombres de herramientas.\n"
        "4. Nunca inventes datos, personas, dominios ni expedientes."
    )
    mensaje_usuario = f"CONTEXTO RECUPERADO:\n{contexto}\n\nPREGUNTA:\n{pregunta}"

    proveedores = [
        {
            "url": "https://api.groq.com/openai/v1/chat/completions",
            "key": os.getenv("GROQ_API_KEY"),
            "model": "llama-3.1-8b-instant"
        },
        {
            "url": "http://host.docker.internal:11434/v1/chat/completions",
            "key": "ollama",
            "model": "llama3.1"
        }
    ]

    for prov in proveedores:
        if not prov["key"]:
            continue
        try:
            with httpx.Client(timeout=15.0) as client:
                res = client.post(
                    prov["url"],
                    headers={"Authorization": f"Bearer {prov['key']}"},
                    json={
                        "model": prov["model"],
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": mensaje_usuario}
                        ],
                        "temperature": 0.1
                    }
                )
                if res.status_code == 200:
                    return res.json()["choices"][0]["message"]["content"]
        except Exception:
            continue

    return f"Resumen basado en los registros recuperados:\n{contexto}"

@router.post("/consultar")
def consultar_agente_rag(req: ConsultaIARequest):
    if not req.pregunta.strip():
        raise HTTPException(status_code=400, detail="La pregunta no puede estar vacía.")

    conn = get_db_connection()
    cur = conn.cursor()
    contexto_partes = []
    citas = []

    try:
        # 1. Recuperación de Caso y Evidencias (Equipos 3 y 4)
        if req.id_caso:
            cur.execute("""
                SELECT id_caso, numero_caso, titulo, descripcion, categoria_delito, estatus
                FROM casos WHERE id_caso = %s;
            """, (req.id_caso,))
            caso = cur.fetchone()

            if caso:
                contexto_partes.append(
                    f"[CASO {caso['numero_caso']} (ID: {caso['id_caso']})]: {caso['titulo']} | "
                    f"Categoría: {caso['categoria_delito']} | Estatus: {caso['estatus']} | "
                    f"Descripción: {caso['descripcion']}"
                )
                citas.append({"tipo": "caso", "id": caso["id_caso"], "folio": caso["numero_caso"]})

                cur.execute("""
                    SELECT e.id_evidencia, t.nombre AS tipo_entidad, e.valor_principal,
                           e.atributos, e.fuente, e.herramienta, e.fecha_obtencion, e.notas
                    FROM evidencias e
                    JOIN cap_tipos_entidad t ON e.id_tipo_entidad = t.id_tipo_entidad
                    WHERE e.id_caso = %s AND e.activo = TRUE;
                """, (req.id_caso,))
                evidencias = cur.fetchall()

                for ev in evidencias:
                    texto_ev = (
                        f"[Evidencia EV-{ev['id_evidencia']} | Tipo: {ev['tipo_entidad']} | "
                        f"Herramienta: {ev['herramienta']} | Fuente: {ev['fuente']}]: "
                        f"{ev['valor_principal']} - Atributos: {json.dumps(ev['atributos'], ensure_ascii=False)} "
                        f"- Notas: {ev['notas'] or 'Sin notas'}"
                    )
                    contexto_partes.append(texto_ev)
                    citas.append({
                        "tipo": "evidencia",
                        "id": ev["id_evidencia"],
                        "entidad": ev["tipo_entidad"],
                        "valor": ev["valor_principal"]
                    })

        # 2. Recuperación de Herramientas OSINT (Equipo 6)
        cur.execute("""
            SELECT id_herramienta, nombre, descripcion, categoria, tipo_dato_entrada, url, modelo_costo
            FROM herramientas_osint
            WHERE activa = TRUE;
        """)
        herramientas = cur.fetchall()

        herramientas_rankeadas = []
        for h in herramientas:
            texto_h = f"{h['nombre']} {h['categoria']} {h['tipo_dato_entrada']} {h['descripcion']}"
            score = similitud_coseno_texto(req.pregunta, texto_h)
            if score > 0.05:
                herramientas_rankeadas.append((score, h))

        herramientas_rankeadas.sort(key=lambda x: x[0], reverse=True)
        for _, h in herramientas_rankeadas[:4]:
            contexto_partes.append(
                f"[Herramienta H-{h['id_herramienta']}: {h['nombre']} ({h['modelo_costo']})]: "
                f"Sirve para datos tipo '{h['tipo_dato_entrada']}' ({h['categoria']}). "
                f"{h['descripcion']} URL: {h['url']}"
            )
            citas.append({"tipo": "herramienta", "id": h["id_herramienta"], "nombre": h["nombre"]})

        # 3. Generación Aumentada (LLM) o rechazo por falta de datos
        contexto_final = "\n".join(contexto_partes)
        if not contexto_final:
            respuesta = "No tengo información suficiente en los registros autorizados para responder a esa consulta."
            sin_info = True
        else:
            respuesta = llamar_llm_gratuito(req.pregunta, contexto_final)
            sin_info = "no tengo información" in respuesta.lower()

        # 4. Registro en bitácora propia (ia_mensajes)
        cur.execute("""
            INSERT INTO ia_mensajes (id_usuario, id_caso, canal, pregunta, respuesta, citas, sin_informacion)
            VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
            RETURNING id_mensaje;
        """, (
            req.id_usuario, req.id_caso, req.canal,
            req.pregunta, respuesta, json.dumps(citas, ensure_ascii=False), sin_info
        ))
        id_msg = cur.fetchone()["id_mensaje"]
        conn.commit()

        return {
            "id_mensaje": id_msg,
            "respuesta": respuesta,
            "citas": citas,
            "sin_informacion": sin_info
        }
    finally:
        cur.close()
        conn.close()