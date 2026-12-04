# rag/tasks.py
import json
import re
import time
import traceback
import os
import base64
import mimetypes
from django.conf import settings
from django.contrib.auth import get_user_model
from celery import shared_task
from .models import Document, QAPair
from llm_gateway.services import AIProviderGateway
from .document_service import document_service 
from django.urls import reverse

# Bildirim sistemi için model importu
from backoffice.models import Notification, ErrorLog

User = get_user_model()

def extract_json_from_text(text):
    """Modelin ürettiği metin içinden saf JSON dizisini veya objesini söker alır."""
    text = text.strip()
    try:
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].strip()
            
        start_idx = text.find('[')
        end_idx = text.rfind(']') + 1
        
        start_obj = text.find('{')
        end_obj = text.rfind('}') + 1
        
        if start_idx != -1 and end_idx != -1 and (start_idx < start_obj or start_obj == -1):
            return text[start_idx:end_idx]
        elif start_obj != -1 and end_obj != -1:
            return text[start_obj:end_obj]
            
        return text
    except Exception:
        return text

def notify_admins(title, message, icon="fa-robot", icon_color="text-accent", url=None):
    """Sistemdeki tüm Admin kullanıcılara bildirim gönderen yardımcı fonksiyon."""
    admins = User.objects.filter(role='admin')
    for admin in admins:
        Notification.objects.create(
            user=admin,
            title=title,
            message=message,
            icon=icon,
            icon_color=icon_color,
            url=url  # Yönlendirme linki eklendi
        )

@shared_task
def generate_qa_from_document_task(document_id):
    try:
        print(f"\n{'='*60}")
        print(f"[CELERY WORKER] Belge ID: {document_id} için MULTIMODAL QA Üretimi Başladı")
        print(f"{'='*60}")

        doc = Document.objects.get(id=document_id)
        
        if not hasattr(doc, 'extracted_text') or not doc.extracted_text:
            success, msg = document_service.process_document(document_id)
            if not success:
                print(f"[KRİTİK HATA] Metin çıkarılamadı: {msg}")
                try: url_path = reverse('backoffice:qa_list') + "#documents"
                except: url_path = "/"
                notify_admins(
                    title="QA Üretim Hatası", 
                    message=f"'{doc.original_filename}' adlı belgeden metin çıkarılamadı.", 
                    icon="fa-triangle-exclamation", 
                    icon_color="text-red-500",
                    url=url_path
                )
                return
            doc.refresh_from_db()

        text = getattr(doc, 'extracted_text', '')

        if not text or len(text.strip()) == 0 or text.strip() == "[]":
            print(f"[KRİTİK HATA] Çıkarılan metin tamamen boş. İşlem iptal edildi.")
            try: url_path = reverse('backoffice:qa_list') + "#documents"
            except: url_path = "/"
            notify_admins(
                title="QA İşlem İptali", 
                message=f"'{doc.original_filename}' belgesinin içi boş görünüyor.", 
                icon="fa-file-excel", 
                icon_color="text-red-500",
                url=url_path
            )
            return

        # ==========================================
        # MULTIMODAL (GÖRSEL+METİN) VEYA DÜZ METİN AYRIMI
        # ==========================================
        is_multimodal = False
        all_chunks = []

        try:
            # Extracted text JSON mu diye kontrol ediyoruz (Yeni PDF Okuyucu Formatı)
            parsed_data = json.loads(text)
            if isinstance(parsed_data, list) and len(parsed_data) > 0 and 'page' in parsed_data[0]:
                is_multimodal = True
                all_chunks = parsed_data # [{'page': 1, 'text': '...', 'images': [...]}, ...]
                print(f"[BİLGİ] Multimodal PDF algılandı! {len(all_chunks)} sayfa detaylı olarak işlenecek.")
            else:
                raise ValueError("JSON formatı uygun değil, düz metne dönülüyor.")
        except (json.JSONDecodeError, ValueError):
            # Normal dosya (DOCX, TXT vb.) ise düz metin chunking yapıyoruz
            is_multimodal = False
            all_chunks = document_service.split_text(text)
            print(f"[BİLGİ] Düz metin algılandı. MICRO-CHUNKS ile {len(all_chunks)} parçaya bölündü.")

        # ==========================================
        # PROGRESS (KAYIT) MANTIĞI: KALINAN YERİ BUL
        # ==========================================
        progress_dir = os.path.join(settings.BASE_DIR, 'rag_progress')
        os.makedirs(progress_dir, exist_ok=True)
        progress_file = os.path.join(progress_dir, f'qa_progress_doc_{document_id}.json')
        
        start_chunk_index = 0
        
        if os.path.exists(progress_file):
            try:
                with open(progress_file, 'r', encoding='utf-8') as f:
                    progress_data = json.load(f)
                    start_chunk_index = progress_data.get('last_chunk_index', 0)
                print(f"[BİLGİ] Önceki kayıt bulundu. İşlem {start_chunk_index + 1}. parçadan devam edecek.")
            except Exception as e:
                print(f"[UYARI] İlerleme dosyası okunamadı, sıfırdan başlanıyor: {e}")

        if start_chunk_index >= len(all_chunks):
            print("[BİLGİ] Bu belge için QA üretimi zaten tamamlanmış.")
            if os.path.exists(progress_file):
                os.remove(progress_file)
            return

        chunks_to_process = all_chunks[start_chunk_index:]
        
        # YENİ EŞLEŞTİRMELİ PROMPT
        system_prompt = (
            "Sen kıdemli bir ERP (IFS) Danışmanı, Veri Mühendisi ve uzman bir dokümantasyon analistisin.\n"
            "Görevin, sana verilen metni (ve varsa ekran görüntülerini) analiz edip net soru-cevap (Q&A) çiftleri üretmektir.\n\n"
            "ZORUNLU KURALLAR:\n"
            "1. KISA VE NET CEVAPLAR: Cevaplar asla dolambaçlı olmamalıdır. (Örn: 'Sağ üstteki giriş butonuna tıklanır.')\n"
            "2. BAĞLAMLI SORULAR: 'Bu ekranda ne yapılır?' deme, 'Tesellümler ekranında ne yapılır?' de.\n"
            "3. GÖRSEL EŞLEŞTİRME (ÇOK ÖNEMLİ): Sana sırasıyla birden fazla görsel gönderilmiş olabilir. Eğer ürettiğin bir soru veya cevap, sana gönderilen görsellerden biriyle BİREBİR İLGİLİ ise, JSON çıktısına 'image_index' alanını ekle ve o görselin sırasını yaz (0, 1, 2 vb.). İlgili görsel yoksa veya emin değilsen 'image_index': null yaz.\n"
            "4. MİKTAR ZORUNLULUĞU: EN AZ 5 detaylı soru çıkar.\n"
            "5. FORMAT ZORUNLULUĞU: SADECE GEÇERLİ BİR JSON DİZİSİ DÖNDÜR. Anlamsız içerikte boş dizi dön: []\n\n"
            "Örnek Format:\n"
            "[\n"
            "  {\"q\": \"Kontrol Planı - Satınalma formunda renkli alanların anlamı nedir?\", \"a\": \"Zorunlu alanlardır.\", \"image_index\": 0},\n"
            "  {\"q\": \"Statüyü Aktif durumuna getirmek için ne yapılır?\", \"a\": \"Sağ tıklanıp 'Aktif' seçilir.\", \"image_index\": null}\n"
            "]"
        )
        
        gateway = AIProviderGateway(
            provider_name=doc.gem.api_provider,
            model_name=doc.gem.model_name,
            system_prompt=system_prompt
        )

        total_saved = 0

        # Kalan parçaları işliyoruz
        for i, chunk_data in enumerate(chunks_to_process):
            actual_index = start_chunk_index + i
            print(f"\n>>> [CELERY PARÇA {actual_index + 1}/{len(all_chunks)}] İşleniyor...")
            
            user_prompt = ""
            image_list = None
            current_images = []
            current_page = None
            
            # Gelen veri Multimodal (Sözlük) ise
            if is_multimodal:
                page_text = chunk_data.get('text', '')
                current_page = chunk_data.get('page')
                current_images = chunk_data.get('images', []) # Artık bir liste
                
                user_prompt = f"Aşağıdaki sayfa metnini ve ekteki {len(current_images)} adet ekran görüntüsünü dikkatlice incele. Hangi sorunun hangi görselle (0, 1, 2...) eşleştiğine karar ver ve JSON dizisi üret:\n\nMETİN:\n{page_text}"
                
                # Tüm resimleri sırasıyla okuyup listeye ekliyoruz
                if current_images:
                    image_list = []
                    for img_path in current_images:
                        abs_image_path = os.path.join(settings.MEDIA_ROOT, img_path)
                        if os.path.exists(abs_image_path):
                            with open(abs_image_path, "rb") as img_file:
                                encoded_string = base64.b64encode(img_file.read()).decode('utf-8')
                                mime_type, _ = mimetypes.guess_type(abs_image_path)
                                image_list.append({
                                    "mime_type": mime_type or "image/png",
                                    "base64": encoded_string
                                })
            # Gelen veri sadece Düz Metin (String) ise
            else:
                user_prompt = f"Aşağıdaki metni dikkatlice oku ve SADECE JSON dizisi olarak detaylı soru-cevaplar üret. Bulamazsan [] dön:\n\n{chunk_data}"

            max_retries = 3 
            retry_count = 0
            chunk_success = False
            
            while retry_count < max_retries:
                try:
                    # gateway'e image_list gönderiliyor (Vision Aktif)
                    response = gateway.generate_response(user_prompt, require_json=True, image_list=image_list)
                    
                    saved_count = 0
                    
                    if response['status'] == 'success':
                        raw_content = response['content'].strip()
                        
                        if raw_content == "BOŞ_YANIT":
                            raise ValueError("Yapay zeka sessiz kaldı (Boş Yanıt döndürdü).")

                        clean_json_str = extract_json_from_text(raw_content)

                        qa_list = []
                        try:
                            parsed_data = json.loads(clean_json_str)
                            if isinstance(parsed_data, dict) and "sorular" in parsed_data:
                                qa_list = parsed_data["sorular"]
                            elif isinstance(parsed_data, dict):
                                if "q" in parsed_data and "a" in parsed_data:
                                    qa_list = [parsed_data]
                                else:
                                    for key, val in parsed_data.items():
                                        if isinstance(val, list):
                                            qa_list = val
                                            break
                            elif isinstance(parsed_data, list):
                                qa_list = parsed_data
                                
                        except json.JSONDecodeError:
                            objects = re.findall(r'\{[^{}]*\}', raw_content)
                            for obj_str in objects:
                                try:
                                    qa_list.append(json.loads(obj_str, strict=False))
                                except Exception:
                                    continue
                                    
                            if not qa_list:
                                raise ValueError("Bozuk JSON - Regex kurtaramadı")

                        for item in qa_list:
                            if isinstance(item, dict):
                                q = str(item.get('q', item.get('question', ''))).strip()
                                a = str(item.get('a', item.get('answer', ''))).strip()
                                
                                if q and a and len(q) > 5 and len(a) > 5:
                                    if not QAPair.objects.filter(gem=doc.gem, question=q).exists():
                                        
                                        # YENİ: LLM'in eşleştirdiği index numarasına göre resmi bul
                                        final_image_path = None
                                        if is_multimodal and current_images:
                                            img_index = item.get('image_index')
                                            # Index gerçekten bir rakamsa ve dizide o resim varsa:
                                            if isinstance(img_index, int) and 0 <= img_index < len(current_images):
                                                final_image_path = current_images[img_index]

                                        QAPair.objects.create(
                                            gem=doc.gem, 
                                            document=doc, 
                                            question=q, 
                                            answer=a,
                                            image_path=final_image_path, # Eşleşen resim yolu
                                            page_number=current_page,
                                            source_file_name=doc.original_filename
                                        )
                                        saved_count += 1
                                        total_saved += 1
                                        
                        print(f"    [✓] Parça {actual_index + 1} tamamlandı: {saved_count} yeni soru kaydedildi.")
                        chunk_success = True
                        
                        with open(progress_file, 'w', encoding='utf-8') as f:
                            json.dump({'last_chunk_index': actual_index + 1, 'total_chunks': len(all_chunks)}, f)
                            
                        time.sleep(1) 
                        break
                    
                    else:
                        retry_count += 1
                        print(f"    [X] HATA: {response.get('message')}. Tekrar deneniyor...")
                        if retry_count < max_retries: time.sleep(3) 
                    
                except Exception as inner_e:
                    retry_count += 1
                    print(f"    [X] UYARI: {str(inner_e)}. Tekrar deneniyor...")
                    if retry_count < max_retries: time.sleep(3)

            if not chunk_success:
                print(f"\n[DURDURULDU] API Limit veya Sürekli Hata tespit edildi. {actual_index + 1}. parçada duraklatılıyor.")
                
                with open(progress_file, 'w', encoding='utf-8') as f:
                    json.dump({'last_chunk_index': actual_index, 'total_chunks': len(all_chunks)}, f)
                
                try: url_path = reverse('backoffice:qa_list') + "#documents"
                except: url_path = "/"
                
                notify_admins(
                    title="QA Üretimi Duraklatıldı (Limit)",
                    message=f"'{doc.original_filename}' belgesi işlenirken API engeline takıldı. İşlem {actual_index + 1}/{len(all_chunks)}. parçada durduruldu. Daha sonra sihirli değnek butonuna basarak devam edebilirsiniz.",
                    icon="fa-hand",
                    icon_color="text-amber-500",
                    url=url_path
                )
                return 

        print(f"\n[BİTİŞ] Celery Görevi Başarıyla Tamamlandı! Toplam {total_saved} adet soru üretildi.")
        
        if os.path.exists(progress_file):
            os.remove(progress_file)
            
        try: url_path = reverse('backoffice:qa_list') + "#documents"
        except: url_path = "/"
        
        notify_admins(
            title="QA Üretimi Tamamlandı 🎉",
            message=f"'{doc.original_filename}' belgesinin tamamı Multimodal olarak tarandı ve {total_saved} yeni soru-cevap üretildi.",
            icon="fa-wand-magic-sparkles",
            icon_color="text-green-500",
            url=url_path
        )

    except Exception as e:
        tb = traceback.format_exc()
        print(f"\n[SİSTEM HATASI] Celery QA Üretimi sırasında hata:")
        print(tb)
        
        ErrorLog.objects.create(
            error_code="CELERY_RAG_ERROR",
            error_message=str(e)[:500],
            path="Celery Worker (Multimodal QA Generation)",
            traceback_data=tb,
            task_name="rag.tasks.generate_qa_from_document_task",
            task_args={"document_id": document_id} 
        )
        
        try: url_path = reverse('backoffice:system_errors')
        except: url_path = "/"
        
        notify_admins(
            title="QA Üretimi Çöktü",
            message=f"'{doc.original_filename}' belgesi işlenirken sistem hatası oluştu: {str(e)[:100]}...",
            icon="fa-bomb",
            icon_color="text-red-500",
            url=url_path
        )