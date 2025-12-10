from .start import router as start_router
from .user import router as user_router
from .admin import router as admin_router
from .superadmin import router as superadmin_router

routers = [start_router, user_router, admin_router, superadmin_router]