"""
Updated main application with ThingsBoard integration and CRUD routers.
Uses Firebase Firestore as the database.
"""

import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import get_settings
from app.core.database import get_firebase_app, get_firestore_client
from app.integrations.thingsboard_service import get_thingsboard_service

from loguru import logger
import os

# Configure Loguru to avoid runaway disk usage.
# By default Loguru also logs to stderr; we additionally write to a rotating log file.
# NOTE: In production, set GEMINI_API_KEY and other secrets via environment variables.
os.environ.setdefault("GEMINI_API_KEY", "xxxx")

LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "logs")
os.makedirs(LOG_DIR, exist_ok=True)
logger.remove()  # remove default handler
logger.add(
    lambda msg: print(msg, end=""),
    level=os.getenv("LOG_LEVEL", "INFO"),
)
logger.add(
    os.path.join(LOG_DIR, "app.log"),
    rotation="10 MB",
    retention="7 days",
    compression="zip",
    level=os.getenv("LOG_LEVEL", "INFO"),
    enqueue=True,
)
# Import routers
from app.routers import auth, users, homes, rooms, devices, telemetry, device_control, seed, automation, alerts, voice
from app.routers.admin import router as admin_router
from app.routers.voice_device import router as voice_device_router
from app.routers.voice_llm import router as voice_llm_router

settings = get_settings()

# Background task for rule evaluation
_rule_evaluation_task = None
_alert_evaluation_task = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    """
    # Startup
    print("Starting up Smart Home API...")

    # Initialize Firebase
    get_firebase_app()
    print("Firebase initialized")

    # Initialize Firestore client
    get_firestore_client()
    print("Firestore client initialized")

    # Initialize ThingsBoard service (will authenticate on first use)
    tb_service = get_thingsboard_service()
    print("ThingsBoard service initialized")

    # Start background rule evaluation task
    global _rule_evaluation_task
    from app.services.automation_service import run_rule_evaluation_loop
    db = get_firestore_client()
    _rule_evaluation_task = asyncio.create_task(run_rule_evaluation_loop(db))
    print("Automation rule evaluation task started")

    # Start background alert evaluation task
    global _alert_evaluation_task
    from app.services.alert_loop import run_alert_evaluation_loop
    _alert_evaluation_task = asyncio.create_task(run_alert_evaluation_loop(db))
    print("Alert evaluation task started")

    yield

    # Shutdown
    print("Shutting down Smart Home API...")

    # Cancel rule evaluation task
    if _rule_evaluation_task:
        _rule_evaluation_task.cancel()
        try:
            await _rule_evaluation_task
        except asyncio.CancelledError:
            pass
        print("Automation rule evaluation task stopped")

    # Cancel alert evaluation task
    if _alert_evaluation_task:
        _alert_evaluation_task.cancel()
        try:
            await _alert_evaluation_task
        except asyncio.CancelledError:
            pass
        print("Alert evaluation task stopped")

    await tb_service.close()
    print("ThingsBoard service closed")


app = FastAPI(
    title=settings.app_name,
    description="Smart Home API with ThingsBoard Integration and Complete CRUD",
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",  # Vite default port
        "http://localhost:8080",  # ThingsBoard
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Register routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(homes.router)
app.include_router(rooms.router)
app.include_router(devices.router)
app.include_router(telemetry.router)
app.include_router(device_control.router)
app.include_router(voice.router)
app.include_router(voice_device_router)
app.include_router(voice_llm_router)
app.include_router(automation.router)
app.include_router(alerts.router)
app.include_router(admin_router)

# Development-only routes (seeding, etc.)
if settings.debug:
    app.include_router(seed.router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Welcome to Smart Home API",
        "version": settings.app_version,
        "docs": "/docs",
        "features": [
            "User authentication (JWT)",
            "Home management",
            "Room management",
            "Device management",
            "ThingsBoard integration",
            "Real-time telemetry",
            "Light control via RPC",
            "Automation rules engine"
        ]
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "smart-home-api",
        "version": settings.app_version
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug
    )
