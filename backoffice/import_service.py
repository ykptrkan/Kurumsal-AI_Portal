# backoffice/import_service.py
import threading
import pandas as pd
from django.utils import timezone
from django.apps import apps
from django.contrib.auth.hashers import make_password
from .models import BulkImportTask

def process_import_in_background(task_id):
    try:
        task = BulkImportTask.objects.get(id=task_id)
        task.status = 'PROCESSING'
        task.save()
    except BulkImportTask.DoesNotExist:
        return 

    log_msgs = []
    success = 0
    error = 0

    try:
        app_label = 'backoffice'
        model_name = task.target_model.lower()

        if model_name in ['department', 'customuser']: 
            app_label = 'accounts'
        elif model_name == 'gem': 
            app_label = 'gems'
        elif model_name == 'qapair': 
            app_label = 'rag'
        elif model_name in ['theme', 'font']: 
            app_label = 'config_manager'

        ModelClass = apps.get_model(app_label=app_label, model_name=model_name)
        hashed_fields = getattr(ModelClass, 'HASHED_FIELDS', ['password'])

        # --- YENİ: HANGİ ALANA GÖRE GÜNCELLEME YAPACAĞIZ? (BENZERSİZ ANAHTARLAR) ---
        # Eğer bu alan veritabanında varsa, hata vermek yerine kaydı güncelleyeceğiz.
        unique_keys = {
            'customuser': 'username',
            'department': 'name',
            'gem': 'name',
            'qapair': 'question',
            'theme': 'code',
            'font': 'name'
        }
        unique_field = unique_keys.get(model_name)
        # -------------------------------------------------------------------------

        file_path = task.file.path
        if file_path.endswith('.xlsx') or file_path.endswith('.xls'):
            df = pd.read_excel(file_path)
        elif file_path.endswith('.json'):
            df = pd.read_json(file_path)
        else:
            raise ValueError("Sadece .xlsx, .xls ve .json dosyaları desteklenir.")

        df = df.where(pd.notnull(df), None)
        records = df.to_dict('records')
        task.total_rows = len(records)
        
        for index, row_data in enumerate(records):
            try:
                # 1. Şifreleme Kontrolü
                for h_field in hashed_fields:
                    if h_field in row_data and row_data[h_field]:
                        row_data[h_field] = make_password(str(row_data[h_field]))

                # 2. ÜSTÜNE YAZMA (UPSERT) MANTIĞI
                if unique_field and unique_field in row_data:
                    # Kullanıcıyı bul, varsa sadece güncellenen değerleri (ve yeni şifreyi) üstüne yaz
                    lookup = {unique_field: row_data[unique_field]}
                    ModelClass.objects.update_or_create(**lookup, defaults=row_data)
                else:
                    # Benzersiz alan yoksa doğrudan yeni kayıt oluştur
                    ModelClass.objects.create(**row_data)
                    
                success += 1
            except Exception as e:
                error += 1
                log_msgs.append(f"Satır {index+1} Hatası: {str(e)}")

        task.status = 'COMPLETED'

    except Exception as e:
        task.status = 'FAILED'
        log_msgs.append(f"SİSTEM HATASI: {str(e)}")

    finally:
        task.success_count = success
        task.error_count = error
        task.log_messages = "\n".join(log_msgs)
        task.completed_at = timezone.now()
        task.save()

def start_bulk_import_thread(task_id):
    thread = threading.Thread(target=process_import_in_background, args=(task_id,))
    thread.daemon = True 
    thread.start()