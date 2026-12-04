from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import admin, casos, reportes, herramientas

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
)

app.include_router(casos.router)
app.include_router(admin.router)
app.include_router(reportes.router)
app.include_router(herramientas.router)


@app.get("/health", tags=["Sistema"])
def health_check():
    return {"status": "ok", "modulos": ["casos", "admin", "reportes","herramientas"]}
