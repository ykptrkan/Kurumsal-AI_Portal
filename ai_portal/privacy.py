"""Tarayıcının üçüncü taraflara otomatik kaynak isteği göndermesini sınırlar."""
from django.conf import settings


class PrivacyHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", "script-src 'self' 'unsafe-inline'; "
                            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                            "media-src 'self' blob:; connect-src 'self'; "
                            "font-src 'self' data:; object-src 'none'; "
                            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'")
        response["Referrer-Policy"] = "same-origin"
        if not settings.PORTAL_ALLOW_SPEECH:
            response["Permissions-Policy"] = "microphone=(), camera=(), geolocation=()"
        return response
