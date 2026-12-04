# rag/document_service.py
import os
import json
from django.conf import settings
from .models import Document
from .rag_service import rag_service
from filelock import FileLock

# Gelişmiş Dosya Okuyucu Kütüphaneler
# Terminalde kurmayı unutmayın: pip install PyMuPDF python-docx openpyxl python-pptx
import fitz  # PyMuPDF (PyPDF2 yerine bunu kullanıyoruz)
import docx
import openpyxl
from pptx import Presentation

class DocumentService:
    def split_text(self, text, chunk_size=1500, overlap=300):
        """
        Uzun metinleri, yapay zekanın anlayabileceği ve arayabileceği küçük parçalara (chunk) böler.
        (Micro-Chunking için optimize edildi: 1500 karakter boyut, 300 örtüşme)
        """
        if not 0 <= overlap < chunk_size:
            raise ValueError("Örtüşme, parça boyutundan küçük ve negatif olmayan bir sayı olmalıdır.")
        if not text:
            return []
            
        chunks = []
        start = 0
        text_len = len(text)
        
        while start < text_len:
            end = start + chunk_size
            chunk = text[start:end]
            chunks.append(chunk)
            if end >= text_len:
                break
            start += chunk_size - overlap
            
        return chunks

    def process_document(self, document_id):
        gem_id = Document.objects.filter(pk=document_id).values_list('gem_id', flat=True).first()
        if gem_id is None:
            return False, "Belge bulunamadı."
        # İndeks yazımı ve işlenmiş kaydı, silme temizliğine karşı tek işlemdir.
        lock = rag_service._get_store_base_path(gem_id) + '.lifecycle.lock'
        with FileLock(lock):
            return self._process_document(document_id)

    def _process_document(self, document_id):
        """
        Veritabanına eklenen bir Document objesini alır, uzantısına göre metnini (ve PDF ise görsellerini) çıkarır, 
        parçalar ve RAG (Vektör Veritabanı) sistemine ekler.
        """
        try:
            doc = Document.objects.get(id=document_id)
            if doc.is_processed:
                return True, "Bu belge zaten işlenmiş."
                
            # Dosya yolunu ve uzantısını al
            file_path = doc.file.path
            ext = doc.file_type.lower() if doc.file_type else doc.original_filename.split('.')[-1].lower()
            
            # 1. AKILLI METİN VE GÖRSEL ÇIKARICI (EXTRACTOR)
            text = ""
            is_structured = False  # YENİ: Verinin JSON formatında (Görsel+Metin) gelip gelmediğini anlamak için
            
            try:
                if ext == 'pdf':
                    # PDF ise hem metin hem resim çıkarılıp JSON string olarak dönecek
                    text = self._extract_pdf(file_path, doc.id)
                    is_structured = True
                elif ext in ['doc', 'docx']:
                    text = self._extract_docx(file_path)
                elif ext in ['xls', 'xlsx']:
                    text = self._extract_excel(file_path)
                elif ext in ['ppt', 'pptx']:
                    text = self._extract_pptx(file_path)
                elif ext == 'json':
                    text = self._extract_json(file_path)
                elif ext in ['txt', 'md', 'csv']:
                    text = self._extract_txt(file_path)
                else:
                    doc.processing_error = f"Desteklenmeyen dosya formatı: {ext}"
                    doc.save(force_update=True)
                    return False, doc.processing_error
            except Exception as read_err:
                doc.processing_error = f"Dosya okunurken hata oluştu: {str(read_err)}"
                doc.save(force_update=True)
                return False, f"Okuma Hatası: {str(read_err)}"

            # İçerik Kontrolü
            if not text or len(text.strip()) == 0 or text.strip() == "[]":
                doc.processing_error = "Belgeden metin çıkarılamadı (Dosya boş veya salt görsel olabilir)."
                doc.save(force_update=True)
                return False, "Metin çıkarılamadı."
                
            # Celery Task (QA Üretimi) için zenginleştirilmiş metni/JSON'u veritabanına kaydet
            if hasattr(doc, 'extracted_text'):
                doc.extracted_text = text.strip()
                
            # 2. METNİ PARÇALARA AYIR (CHUNKING - SADECE FAISS İÇİN)
            chunks = []
            if is_structured:
                # PDF'ten gelen JSON formatındaki yapıyı çözüp parçalara ayırıyoruz
                pages_data = json.loads(text)
                for p in pages_data:
                    # Sadece metin kısımlarını FAISS vektör veritabanına eklemek üzere parçalıyoruz
                    page_chunks = self.split_text(p['text'])
                    chunks.extend(page_chunks)
            else:
                # Normal dosyalar için standart parçalama
                chunks = self.split_text(text)
            
            # 3. VEKTÖR VERİTABANINA (FAISS) EKLE
            success = rag_service.add_documents(gem_id=doc.gem.id, new_chunks=chunks, document_id=doc.pk)
            
            if success:
                doc.is_processed = True
                doc.chunk_count = len(chunks)
                doc.processing_error = None # Varsa eski hatayı temizle
                doc.save(force_update=True)
                return True, f"{len(chunks)} metin parçası başarıyla RAG hafızasına eklendi."
            else:
                doc.processing_error = "Vektör veritabanına kayıt sırasında bir hata oluştu."
                doc.save(force_update=True)
                return False, "Vektör veritabanına kayıt sırasında bir hata oluştu."
                
        except Exception as e:
            return False, f"Sistem hatası: {str(e)}"

    # ==========================================
    # ÖZEL FORMAT AYRIŞTIRICILARI (PARSERS)
    # ==========================================

    def _extract_pdf(self, file_path, document_id):
        """
        PyMuPDF kullanarak PDF'i sayfa sayfa okur.
        YENİ: Sayfanın tamamının fotoğrafını çekmek YERİNE, sayfa içindeki gömülü (minik) 
        ekran görüntülerini tek tek çıkarır ve bir liste halinde döndürür.
        """
        pages_data = []
        
        # Resimlerin kaydedileceği klasörü oluştur
        image_dir = os.path.join(settings.MEDIA_ROOT, 'rag_images')
        os.makedirs(image_dir, exist_ok=True)
        
        doc = fitz.open(file_path)
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text = page.get_text("text").strip()
            
            if not text:
                continue
                
            extracted_images = []
            
            # SAYFA İÇİNE GÖMÜLÜ TÜM RESİMLERİ BUL
            image_list = page.get_images(full=True)
            
            for img_index, img_info in enumerate(image_list):
                xref = img_info[0]
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                image_ext = base_image["ext"]
                
                # ÇOK KÜÇÜK RESİMLERİ ATLA (Sayfa kenarlıkları, 1x1 pikseller, logolar vb.)
                width, height = base_image.get("width", 0), base_image.get("height", 0)
                if width < 50 or height < 50:
                    continue
                    
                # Resmi kaydet
                image_name = f"doc_{document_id}_p{page_num + 1}_i{img_index}.{image_ext}"
                image_path = os.path.join(image_dir, image_name)
                
                with open(image_path, "wb") as f:
                    f.write(image_bytes)
                    
                # Kaydedilen minik resmin yolunu diziye ekle
                extracted_images.append(f"rag_images/{image_name}")
            
            # Artık image_path string değil, images adında bir liste dönecek
            pages_data.append({
                "page": page_num + 1,
                "text": text,
                "images": extracted_images
            })
            
        return json.dumps(pages_data, ensure_ascii=False)

    def _extract_docx(self, file_path):
        doc = docx.Document(file_path)
        return "\n".join([paragraph.text for paragraph in doc.paragraphs])

    def _extract_excel(self, file_path):
        text = ""
        # data_only=True formülleri değil, formülün sonucunu (değeri) alır
        wb = openpyxl.load_workbook(file_path, data_only=True)
        for sheet in wb.worksheets:
            text += f"\n--- SAYFA: {sheet.title} ---\n"
            for row in sheet.iter_rows(values_only=True):
                # Sadece boş olmayan hücreleri araya | koyarak birleştir
                row_text = " | ".join([str(cell) for cell in row if cell is not None])
                if row_text:
                    text += row_text + "\n"
        return text

    def _extract_pptx(self, file_path):
        text = ""
        prs = Presentation(file_path)
        for i, slide in enumerate(prs.slides):
            text += f"\n--- SLAYT {i+1} ---\n"
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    text += shape.text + "\n"
        return text

    def _extract_json(self, file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            # JSON yapısını AI'ın okuyabileceği yapısal düz metne çeviriyoruz
            return json.dumps(data, indent=2, ensure_ascii=False)

    def _extract_txt(self, file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()

# Servisi başlat
document_service = DocumentService()
