# Routers package

from .auth import router as auth_router
from .users import router as users_router
from .homes import router as homes_router
from .rooms import router as rooms_router
from .devices import router as devices_router
from .telemetry import router as telemetry_router
from .device_control import router as device_control_router
from .seed import router as seed_router
from .automation import router as automation_router
from .alerts import router as alerts_router
from .voice import router as voice_router