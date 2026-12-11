from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import materiels, attributions, telephonie, factures, employees, auth, templates, export_global, planning, licences, projets, demandes
from .routers import import_licences, import_parc, import_flotte, licences_edition

app = FastAPI(
    title="Parc IT — Camusat Sénégal",
    description="Gestion du parc informatique & flotte téléphonique",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(materiels.router)
app.include_router(attributions.router)
app.include_router(telephonie.router)
app.include_router(factures.router)
app.include_router(employees.router)
app.include_router(templates.router)
app.include_router(export_global.router)
app.include_router(planning.router)
app.include_router(licences_edition.router)
app.include_router(licences.router)
app.include_router(projets.router)
app.include_router(demandes.router)
app.include_router(import_licences.router)
app.include_router(import_parc.router)
app.include_router(import_flotte.router)


@app.get("/")
def root():
    return {"message": "Parc IT API — OK", "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "ok"}
