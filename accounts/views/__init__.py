# accounts/views/__init__.py

from .auth_views import login_view, logout_view
from .profile_views import profile_view, update_theme, update_font
from .device_views import active_sessions_view, terminate_device_session