from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.geocoding import router as geocoding_router
from app.routes.routing import router as routing_router

app = FastAPI(
    title="SafeRoute AI API",
    description="Safety-aware navigation and journey support",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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

