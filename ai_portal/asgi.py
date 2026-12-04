"""
ASGI config for ai_portal project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/asgi/
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ai_portal.settings')

# ÖNEMLİ: Django uygulamasını, channels yönlendirmelerini içe aktarmadan ÖNCE başlatmalıyız!
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
import support.routing

application = ProtocolTypeRouter({
    # Tarayıcıdan gelen normal HTTP istekleri (Sayfalar, formlar, AJAX)
    "http": django_asgi_app,
    
    # Anlık iletişim için WebSocket (Zil bildirimleri) istekleri
    "websocket": AuthMiddlewareStack(
        URLRouter(
            support.routing.websocket_urlpatterns
        )
    ),
})