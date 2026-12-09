from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import (
    admin,
    auth,
    capturista,
    casos,
    consultor,
    credenciales,
    herramientas,
    ia,
    notificaciones,
    reportes,
    usuarios,
)

app = FastAPI(
    title="UDINT - Plataforma de Inteligencia OSINT",
    version="1.0.0",
    description="API REST integrada de casos, administracion y reportes analiticos.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Hash-SHA256"],
)

app.include_router(auth.router)
app.include_router(casos.router)
app.include_router(admin.router)
app.include_router(capturista.router)
app.include_router(reportes.router)
app.include_router(herramientas.router)
app.include_router(consultor.router)
app.include_router(usuarios.router)
app.include_router(ia.router)
app.include_router(notificaciones.router)
app.include_router(credenciales.router)



# Equipo 4: Módulo Capturista de Evidencias
from app.routers import (
    archivos_evidencia,
    casos_asignados,
    evidencias,
    evidencias_integracion,
    plantillas_compat_demo,
    relaciones,
)

for router_eq04 in (
    casos_asignados,
    evidencias,
    archivos_evidencia,
    relaciones,
    evidencias_integracion,
):
    app.include_router(router_eq04.router)

app.include_router(plantillas_compat_demo.router)


@app.get("/health", tags=["Sistema"])
def health_check():
    return {
        "status": "ok",
        "modulos": [
            "auth",
            "casos",
            "admin",
            "capturista",
            "reportes",
            "herramientas",
            "consultor",
            "usuarios",
            "ia",
            "notificaciones",
            "credenciales",
        ],
    }