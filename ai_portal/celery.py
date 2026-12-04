import os
from celery import Celery

# Django'nun settings modülünü Celery için varsayılan olarak ayarla
# 'projenin_adi' yazan yeri kendi ana proje klasörünün adıyla değiştir!
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ai_portal.settings')

app = Celery('ai_portal')

# Celery ayarlarını Django settings dosyasından çek ('CELERY_' önekiyle)
app.config_from_object('django.conf:settings', namespace='CELERY')

# Yüklü tüm Django app'lerindeki (örn: rag) tasks.py dosyalarını otomatik bul
app.autodiscover_tasks()

@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f'Request: {self.request!r}')