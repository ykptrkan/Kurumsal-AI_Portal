import pandas as pd
import io
import base64 # YENİ: Resimleri Base64 koduna çevirmek için

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

try:
    import PyPDF2
except ImportError:
    PyPDF2 = None

try:
    import docx
except ImportError:
    docx = None

try:
    from pptx import Presentation
except ImportError:
    Presentation = None

def safe_to_markdown(data):
    if not data or len(data) < 2:
        return ""
    try:
        columns = [str(c).replace('\n', ' ').strip() if c else f"Sütun_{i}" for i, c in enumerate(data[0])]
        seen = set()
        unique_columns = []
        for col in columns:
            new_col = col
            count = 1
            while new_col in seen:
                new_col = f"{col}_{count}"
                count += 1
            seen.add(new_col)
            unique_columns.append(new_col)

        df = pd.DataFrame(data[1:], columns=unique_columns)
        return df.to_markdown(index=False)
    except Exception as e:
        print(f"Tablo Markdown Çeviri Hatası: {e}")
        return ""

# ==========================================
# YENİ: GÖRÜNTÜ İŞLEME (VISION) ÇEVİRİCİSİ
# ==========================================
def encode_image_to_base64(file_obj, ext):
    """Görüntü dosyalarını Base64 formatına çevirir ve modelin anlayacağı Mime Type'ı döndürür."""
    mime_types = {
        'jpg': 'image/jpeg',
        'jpeg': 'image/jpeg',
        'png': 'image/png',
        'webp': 'image/webp',
        'gif': 'image/gif'
    }
    mime_type = mime_types.get(ext.lower(), 'image/jpeg')
    
    if hasattr(file_obj, 'seek'):
        file_obj.seek(0)
    
    try:
        encoded_string = base64.b64encode(file_obj.read()).decode('utf-8')
        return {"mime_type": mime_type, "base64": encoded_string}
    except Exception as e:
        print(f"Resim Base64 Çeviri Hatası: {e}")
        return None

def extract_text_from_file(file_obj, file_extension):
    ext = file_extension.lower().replace('.', '')
    text_content = ""

    try:
        if ext == 'pdf':
            if pdfplumber:
                with pdfplumber.open(file_obj) as pdf:
                    for i, page in enumerate(pdf.pages):
                        text = page.extract_text()
                        if text: text_content += f"\n--- Sayfa {i+1} ---\n{text}\n"
                        for table in page.extract_tables():
                            md_table = safe_to_markdown(table)
                            if md_table: text_content += f"\n[Tablo]\n{md_table}\n"
            elif PyPDF2:
                reader = PyPDF2.PdfReader(file_obj)
                for page in reader.pages:
                    extracted = page.extract_text()
                    if extracted: text_content += extracted + "\n"
            else:
                return "[Sistem Notu: PDF okuyucu kütüphaneler eksik.]"

        elif ext in ['docx', 'doc']:
            if docx:
                doc = docx.Document(file_obj)
                for para in doc.paragraphs:
                    if para.text.strip(): text_content += para.text + "\n"
                for table in doc.tables:
                    data = [[cell.text.replace('\n', ' ').strip() for cell in row.cells] for row in table.rows]
                    md_table = safe_to_markdown(data)
                    if md_table: text_content += f"\n[Tablo]\n{md_table}\n"

        elif ext in ['pptx', 'ppt']:
            if Presentation:
                prs = Presentation(file_obj)
                for i, slide in enumerate(prs.slides):
                    for shape in slide.shapes:
                        if hasattr(shape, "text") and shape.text.strip():
                            text_content += shape.text + "\n"
                        if shape.has_table:
                            data = [[cell.text_frame.text.replace('\n', ' ').strip() for cell in row.cells] for row in shape.table.rows]
                            md_table = safe_to_markdown(data)
                            if md_table: text_content += f"\n[Tablo]\n{md_table}\n"

        elif ext in ['xlsx', 'xls', 'csv']:
            if hasattr(file_obj, 'seek'):
                file_obj.seek(0)
            try:
                if ext == 'csv':
                    df = pd.read_csv(file_obj, dtype=str)
                    if len(df.columns) == 1: 
                        file_obj.seek(0)
                        df = pd.read_csv(file_obj, sep=';', dtype=str)
                else:
                    sheet_dict = pd.read_excel(file_obj, sheet_name=None, dtype=str)
                    df = pd.concat(sheet_dict.values(), ignore_index=True)
            except Exception:
                if hasattr(file_obj, 'seek'): file_obj.seek(0)
                df = pd.read_excel(file_obj) if 'xls' in ext else pd.read_csv(file_obj)
                df = df.astype(str)
                
            df = df.fillna("")
            columns = list(df.columns)
            for _, row in df.iterrows():
                row_items = []
                for col_name, val in zip(columns, row.values):
                    val_str = str(val).strip()
                    if val_str.endswith('.0'): val_str = val_str[:-2] 
                    if val_str and val_str.lower() not in ['nan', 'nat', 'none', '-']:
                        row_items.append(f"{col_name}: {val_str}")
                if row_items:
                    text_content += " ► " + " | ".join(row_items) + "\n"

        elif ext in ['txt', 'py', 'js', 'html', 'css', 'json', 'md', 'sql']:
            if hasattr(file_obj, 'seek'): file_obj.seek(0)
            text_content = file_obj.read().decode('utf-8', errors='ignore')

        # ========================================================
        # YENİ: RESİM DOSYALARINI GÖZ ARDI ETME
        # ========================================================
        elif ext in ['jpg', 'jpeg', 'png', 'webp', 'gif']:
            # Resimlerden metin çıkmaz. Veritabanına bu notu düşüyoruz ki
            # views.py bu resmi gördüğünde Base64 kodlaması yapması gerektiğini anlasın.
            return f"[SİSTEM NOTU: Bu bir görüntü dosyasıdır ({ext.upper()}). İçeriği yapay zekaya GÖRSEL (Vision) payload olarak iletilmiştir.]"

        else:
            text_content = f"[Sistem Notu: '{ext}' uzantılı dosya desteklenmiyor.]"

        max_chars = 15000000 
        if len(text_content) > max_chars:
            text_content = text_content[:max_chars] + "\n\n[DİKKAT: Dosya 15.000.000 karakterden sonrası kırpıldı.]"

        return text_content.strip()

    except Exception as e:
        print(f"Parser Genel Hatası: {e}")
        return f"[Dosya Ayrıştırma Hatası: {str(e)}]"