"""Model çağrıları için varsayılan yerel erişim politikası."""
from urllib.parse import urlsplit
import requests

from django.conf import settings


def post_local(url, **kwargs):
    """Yerel metni ortamın HTTP proxy'sine veya yönlendirmeye göndermez."""
    with requests.Session() as session:
        session.trust_env = False
        kwargs["allow_redirects"] = False
        return session.post(url, **kwargs)


def provider_allowed(provider, url):
    if provider not in {"ollama", "openai", "groq", "gemini", "openrouter"}:
        return False
    if settings.PORTAL_ALLOW_EXTERNAL_AI:
        return True
    if provider != "ollama":
        return False
    try:
        target = urlsplit(url or "")
        return (target.scheme in {"http", "https"}
                and target.hostname in {"localhost", "127.0.0.1", "::1"}
                and not target.username and not target.password)
    except ValueError:
        return False
