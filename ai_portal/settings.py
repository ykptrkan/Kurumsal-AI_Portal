# ai_portal/settings.py
from pathlib import Path
import os
from dotenv import load_dotenv

# .env dosyasını yükle
load_dotenv()
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("DO_NOT_TRACK", "1")
PORTAL_ALLOW_EXTERNAL_AI = os.getenv("PORTAL_ALLOW_EXTERNAL_AI", "0") == "1"
PORTAL_ALLOW_WEB_ACCESS = os.getenv("PORTAL_ALLOW_WEB_ACCESS", "0") == "1"
PORTAL_ALLOW_SPEECH = os.getenv("PORTAL_ALLOW_SPEECH", "0") == "1"

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

from django.core.exceptions import ImproperlyConfigured

DEMO_MODE = os.getenv('PORTAL_DEMO', '0') == '1'
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY')
if not SECRET_KEY and os.getenv('PORTAL_WORKSTATION'):
    key_path = Path(os.getenv('PORTAL_DATA', '/data')) / 'config' / 'secret.key'
    if key_path.is_file():
        SECRET_KEY = key_path.read_text().strip()
if not SECRET_KEY:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY tanımlayın veya python start_demo.py çalıştırın.')
DEBUG = os.getenv('DJANGO_DEBUG', '0') == '1'
ALLOWED_HOSTS = [host.strip() for host in os.getenv('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,[::1]').split(',') if host.strip()]
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
DATA_DIR = Path(os.getenv('PORTAL_DATA', BASE_DIR / '.portal-data'))

# Application definition
INSTALLED_APPS = [
    'daphne', # YENİ: WebSocket sunucusu için MUTLAKA en üste eklenmeli!
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Üçüncü Parti Kütüphaneler
    'channels', # YENİ: Django Channels (WebSocket) Kütüphanesi
    
    # Bizim Geliştirdiğimiz App'ler
    'accounts',
    'gems',
    'chats',
    'llm_gateway',
    'support',  
    'backoffice',
    'rag',
    'config_manager',
    'bookcase',
    # 'notifications',
]

# Varsayılan kullanıcı modeli yerine kendi modelimizi kullanacağımızı belirtiyoruz
AUTH_USER_MODEL = 'accounts.CustomUser'

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'ai_portal.privacy.PrivacyHeadersMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'backoffice.middleware.UserActivityLogMiddleware',
    'backoffice.middleware.ErrorLoggingMiddleware',
    'accounts.middleware.UserDeviceSessionMiddleware',
]

ROOT_URLCONF = 'ai_portal.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'], # Şablonların aranacağı ana klasör
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'chats.context_processors.sidebar_sessions',
                'config_manager.context_processors.config_processor',
                'support.context_processors.support_notifications',
            ],
        },
    },
]

# ==========================================
# SUNUCU VE WEBSOCKET (REDİS) AYARLARI
# ==========================================
WSGI_APPLICATION = 'ai_portal.wsgi.application'
ASGI_APPLICATION = 'ai_portal.asgi.application' # YENİ: Asenkron sunucu yönlendirmesi

# YENİ: Redis (Memurai) Bağlantı Ayarları
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [REDIS_URL], # Memurai varsayılan adresi ve portu
        },
    },
}


# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DB_NAME'),
        'USER': os.getenv('DB_USER'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': os.getenv('DB_HOST'),
        'PORT': os.getenv('DB_PORT'),
    }
}


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',},
]


# Internationalization (Türkçe ve Türkiye Saati Olarak Güncellendi)
LANGUAGE_CODE = 'tr-tr'
TIME_ZONE = 'Europe/Istanbul'
USE_I18N = True
USE_TZ = True


# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static'] # Proje içindeki ana static klasörü

# YENİ: Kullanıcıların Yüklediği Dosyalar İçin Media Ayarları (Dosya Yükleme ve Çekmece İçin)
MEDIA_URL = '/media/'
MEDIA_ROOT = DATA_DIR / 'media' if DEMO_MODE or os.getenv('PORTAL_WORKSTATION') else BASE_DIR / 'media'
VECTOR_STORE_PATH = DATA_DIR / 'vector_stores' if os.getenv('PORTAL_WORKSTATION') else MEDIA_ROOT / 'vector_stores'


# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# API Anahtarları
POOL_API_KEY = os.getenv('POOL_API_KEY')
POOL_API_URL = os.getenv('POOL_API_URL', 'https://openrouter.ai/api/v1/chat/completions')

GROQ_API_KEY = os.getenv('GROQ_API_KEY')
GROQ_URL = os.getenv('GROQ_URL', 'https://api.groq.com/openai/v1/chat/completions')

GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')


# Yönlendirme ve Giriş Ayarları
LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/chat/'   # Giriş sonrası ana sohbet alanına gider
LOGOUT_REDIRECT_URL = '/login/' # Çıkış sonrası giriş ekranına döner


# CELERY VE REDIS AYARLARI
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE # Django'nun time zone'unu kullanır
if DEMO_MODE:
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': DATA_DIR / 'portal.sqlite3'}}
    CHANNEL_LAYERS = {'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}}
    CELERY_TASK_ALWAYS_EAGER = True

OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
OPENAI_URL = os.getenv('OPENAI_URL', 'https://api.openai.com/v1/chat/completions')
OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://localhost:11434/v1/chat/completions')
