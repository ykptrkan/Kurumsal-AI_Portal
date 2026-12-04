# rag/rag_service.py
import os
import pickle
import json
import tempfile
from pathlib import Path
from filelock import FileLock
import numpy as np
import threading
from django.conf import settings
from django.db.models import Q
from llm_gateway.privacy import post_local

try:
    import faiss
    RAG_AVAILABLE = True
except ImportError as e:
    print(f"RAG Load Error: {e}")
    RAG_AVAILABLE = False

class SharedMiniLM:
    def encode(self, texts, **options):
        import requests
        batches = []
        for start in range(0, len(texts), 32):
            response = post_local("http://127.0.0.1:8766/encode", json=texts[start:start + 32],
                                     headers={"X-Embedding-Priority": options.get("priority", "background")}, timeout=(5, 180))
            response.raise_for_status()
            batches.extend(response.json())
        return np.asarray(batches, dtype='float32')


class RAGService:
    """Belge vektörlerini oluşturan, eşzamanlı erişime (Thread-Safe) karşı korumalı ve Kosinüs Benzerliği ile arama yapan servis."""
    
    def __init__(self):
        self.model = None
        self.snapshots = {}
        self._initialized = False
        self._lock = threading.Lock() # Eşzamanlı işlemlerde veritabanının bozulmasını önler
        
    def _ensure_initialized(self):
        """Modeli sadece ihtiyaç duyulduğunda (Lazy Load) belleğe alır."""
        if self._initialized:
            return True
            
        if not RAG_AVAILABLE:
            print("[RAG Error] FAISS veya sentence-transformers kütüphaneleri bulunamadı.")
            return False
            
        with self._lock:
            # Lock içinde tekrar kontrol ediyoruz (Double-checked locking)
            if self._initialized:
                return True
                
            try:
                model_name = getattr(settings, 'EMBEDDING_MODEL', 'paraphrase-multilingual-MiniLM-L12-v2')
                print(f"[RAG] Embedding modeli yükleniyor: {model_name}...")
                if os.getenv('PORTAL_WORKSTATION'):
                    self.model = SharedMiniLM()
                else:
                    from sentence_transformers import SentenceTransformer
                    self.model = SentenceTransformer(model_name)
                
                self._initialized = True
                print("[RAG] Servis başarıyla başlatıldı ve Thread-Safe olarak hazır.")
                return True
            except Exception as e:
                print(f"[RAG Init Error] Başlatma hatası: {e}")
                return False
            
    def _get_store_dir(self):
        store_path = getattr(settings, 'VECTOR_STORE_PATH', 'media/vector_stores')
        if not os.path.exists(store_path):
            os.makedirs(store_path, exist_ok=True)
        return store_path

    def _get_store_base_path(self, gem_id):
        return os.path.join(self._get_store_dir(), f"gem_{gem_id}")
        
    def _snapshot(self, base):
        """Her işlem en son atomik olarak yayımlanan indeks ve metin çiftini görür."""
        path = Path(base + '.npz')
        if path.exists():
            stamp = (path.stat().st_mtime_ns, path.stat().st_size)
            cached = self.snapshots.get(base)
            if cached and cached[0] == stamp:
                return cached[1:]
            with np.load(path, allow_pickle=False) as archive:
                index = faiss.deserialize_index(archive['index'])
                chunks = json.loads(archive['texts'].tobytes())
            self.snapshots[base] = (stamp, index, chunks)
            return index, chunks
        if Path(base + '.index').is_file():
            with open(base + '.chunks', 'rb') as stream:
                chunks = LegacyTexts(stream).load()
            return faiss.read_index(base + '.index'), chunks
        return None, []

    def add_documents(self, gem_id, new_chunks, document_id=None):
        if not new_chunks or not self._ensure_initialized():
            return False
        base = self._get_store_base_path(gem_id)
        vectors = self.model.encode(new_chunks, convert_to_numpy=True, normalize_embeddings=True)
        with self._lock, FileLock(base + '.lock'):
            if document_id is not None:
                from .models import Document
                if not Document.objects.filter(pk=document_id, gem_id=gem_id).exists():
                    return False
            existing, texts = self._snapshot(base)
            index = faiss.clone_index(existing) if existing is not None else faiss.IndexFlatIP(vectors.shape[1])
            index.add(np.asarray(vectors, dtype='float32'))
            payload = json.dumps(texts + new_chunks, ensure_ascii=False).encode('utf-8')
            with tempfile.NamedTemporaryFile(dir=self._get_store_dir(), suffix='.npz', delete=False) as tmp:
                name = tmp.name
            try:
                np.savez(name, index=faiss.serialize_index(index), texts=np.frombuffer(payload, dtype='uint8'))
                os.replace(name, base + '.npz')
                self.snapshots.pop(base, None)
            finally:
                Path(name).unlink(missing_ok=True)
        return True

    def prune_gem_index(self, gem_id):
        """Silinen belgelerin içeriğini, eski indeksler dahil, GPU kullanmadan çıkar."""
        from .models import Document
        from .document_service import document_service
        if not RAG_AVAILABLE:
            self.clear_gem_index(gem_id)
            return
        base = self._get_store_base_path(gem_id)
        with FileLock(base + '.lifecycle.lock'), self._lock, FileLock(base + '.lock'):
            index, texts = self._snapshot(base)
            if index is None:
                return
            allowed = set()
            source_texts = []
            for doc in Document.objects.filter(gem_id=gem_id, is_processed=True):
                value = doc.extracted_text or ''
                if (doc.file_type or '').lower() == 'pdf':
                    for page in json.loads(value or '[]'):
                        source_texts.append(page['text'])
                        allowed.update(document_service.split_text(page['text']))
                else:
                    source_texts.append(value)
                    allowed.update(document_service.split_text(value))
            keep = [value in allowed or (bool(value.strip()) and any(value.strip() in source for source in source_texts))
                    for value in texts]
            remove = np.asarray([i for i, retained in enumerate(keep) if not retained], dtype='int64')
            if not len(remove):
                return
            updated = faiss.clone_index(index)
            updated.remove_ids(remove)
            remaining = [value for value, retained in zip(texts, keep) if retained]
            payload = json.dumps(remaining, ensure_ascii=False).encode('utf-8')
            with tempfile.NamedTemporaryFile(dir=self._get_store_dir(), suffix='.npz', delete=False) as tmp:
                name = tmp.name
            try:
                np.savez(name, index=faiss.serialize_index(updated), texts=np.frombuffer(payload, dtype='uint8'))
                os.replace(name, base + '.npz')
                self.snapshots.pop(base, None)
            finally:
                Path(name).unlink(missing_ok=True)

    def search(self, gem_id, query, top_k=3):
        base = self._get_store_base_path(gem_id)
        if not any(Path(base + suffix).is_file() for suffix in ('.npz', '.index')):
            return []
        if not self._ensure_initialized():
            return []
        with self._lock, FileLock(base + '.lock'):
            index, texts = self._snapshot(base)
        if index is None:
            return []
        options = {"priority": "query"} if isinstance(self.model, SharedMiniLM) else {}
        vector = self.model.encode([query], convert_to_numpy=True, normalize_embeddings=True, **options)
        _, indices = index.search(np.asarray(vector, dtype='float32'), top_k)
        return [texts[i] for i in indices[0] if 0 <= i < len(texts)]

    def search_qapairs_for_chat(self, gem_id: int, query: str, top_k: int = 1):
        """
        Sohbet ekranında (Chat View) kullanılmak üzere, kullanıcının sorusuna 
        en çok uyan ve RESMİ OLAN eğitim verilerini (QAPair) veritabanından bulur.
        """
        from .models import QAPair
        
        # --- KATI GÖRSEL FILTRELEME KURALI ---
        # Kullanıcı sorusunda açıkça görsel/resim talep etmiyorsa döküman resmini fırlatma
        query_lower = query.lower()
        image_triggers = ['görsel', 'resim', 'ekran görüntüsü', 'şema', 'fotoğraf', 'burada ne yazıyor', 'sayfa']
        if not any(trigger in query_lower for trigger in image_triggers):
            return []
            
        # Sorgudaki 3 harften büyük kelimeleri filtrele
        words = [w for w in query.split() if len(w) > 3]
        if not words:
            return []
            
        # Sadece resimli olanları ve bu Ajan'a (Gem) ait olanları filtrele
        base_query = QAPair.objects.filter(gem_id=gem_id).exclude(image_path__isnull=True).exclude(image_path__exact='')
        
        q_objects = Q()
        for word in words:
            q_objects |= Q(question__icontains=word) | Q(answer__icontains=word)
            
        # Eşleşen görselli kayıtları döndür
        matched_qas = base_query.filter(q_objects).distinct()[:top_k]
        return list(matched_qas)

    def clear_gem_index(self, gem_id: int):
        """Bir Asistan (Gem) silindiğinde, ona ait vektör veritabanını da temizler."""
        base = self._get_store_base_path(gem_id)
        with self._lock, FileLock(base + '.lock'):
            self.snapshots.pop(base, None)
            for suffix in ('.npz', '.index', '.chunks'):
                Path(base + suffix).unlink(missing_ok=True)


class LegacyTexts(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError("Eski indeks yalnızca metin parçaları içerebilir.")


rag_service = RAGService()
