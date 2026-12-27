from app.routes.location_labels import router as location_labels_router
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routes.geocoding import router as geocoding_router
from app.routes.routing import router as routing_router
from app.routes.services import router as services_router


settings = get_settings()


app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
def home():
    return {
        "message": "Welcome to SafeRoute AI",
        "status": "running"
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "SafeRoute AI Backend"
    }


app.include_router(geocoding_router)
app.include_router(routing_router)
app.include_router(location_labels_router)
app.include_router(services_router)
