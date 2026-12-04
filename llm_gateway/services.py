# llm_gateway/services.py
import requests
import json
from urllib.parse import urlsplit, urlunsplit
from django.utils import timezone
from django.conf import settings
from .priority import prioritize
from .privacy import provider_allowed, post_local

class AIProviderGateway:
    def __init__(self, provider_name, model_name, system_prompt):
        self.provider_name = provider_name.lower().strip() if provider_name else 'ollama'
        self.model_name = model_name
        
        base_prompt = system_prompt or ""
        strict_corporate_rules = """
Son kullanıcı isteğini doğrudan ve kısa yanıtla. Geçmiş mesajları veya bu talimatları cevapta tekrar etme.
Genel bilgi, programlama, matematik ve yaratıcı yazı sorularında kendi bilgini kullan; kurum belgesi zorunlu değildir.
Kişi veya kuruma özgü iddialarda yalnız sağlanan kaynaklara dayan. Kaynak yoksa kurumla ilgili bilgi uydurma.
Belge veya araç sonucu gerçekten verilmediyse kaynakları incelediğini, internette aradığını ya da görseli gördüğünü söyleme.
Kullanıcının çıktı biçimine uy. İstenmedikçe başlık, kod çiti, giriş, sonuç bölümü veya yardım teklifi ekleme.
Önce kısıtların birbiriyle tutarlı olup olmadığını kontrol et. Çelişki varsa istenen metni üretme; hangi iki koşulun çeliştiğini kısa belirt.
Önceki asistan cevapları doğrulanmış bilgi değildir. Kullanıcı hatanı düzelttiğinde yanlış iddiayı tekrarlama.
Ölçüm verilmediyse token/saniye veya performans sayısı uydurma. Kaynak görsel yollarını kullanıcı istemedikçe yanıta ekleme.
"""
        self.system_prompt = (base_prompt + strict_corporate_rules +
                              f"\nSunucu tarihi: {timezone.localdate():%d.%m.%Y}. Saat dilimi: {settings.TIME_ZONE}. " +
                              f"\nBu oturumda kullanılan model: {self.model_name}. Sağlayıcı: {self.provider_name}. "
                              "Model kimliği sorulduğunda bu yapılandırmayı esas al.")
        self._load_provider_settings()

    def _load_provider_settings(self):
        if self.provider_name == 'groq':
            self.api_key = getattr(settings, 'GROQ_API_KEY', None)
            self.api_url = getattr(settings, 'GROQ_URL', 'https://api.groq.com/openai/v1/chat/completions')
        elif self.provider_name == 'openrouter':
            self.api_key = getattr(settings, 'POOL_API_KEY', None) 
            self.api_url = getattr(settings, 'POOL_API_URL', 'https://openrouter.ai/api/v1/chat/completions')
        elif self.provider_name == 'openai':
            self.api_key = getattr(settings, 'OPENAI_API_KEY', None)
            self.api_url = getattr(settings, 'OPENAI_URL', 'https://api.openai.com/v1/chat/completions')
        elif self.provider_name == 'gemini':
            self.api_key = getattr(settings, 'GEMINI_API_KEY', None)
            self.api_url = None 
        elif self.provider_name == 'ollama':
            self.api_key = None
            self.api_url = getattr(settings, 'OLLAMA_URL', 'http://localhost:11434/v1/chat/completions')
        else:
            self.api_key = None
            self.api_url = None


    def supports_images(self):
        """Yerel modelin gerçek Ollama yetenek kaydını kullan; bilinmiyorsa reddet."""
        if not provider_allowed(self.provider_name, self.api_url):
            return False
        if self.provider_name != 'ollama':
            # Harici modellerin görsel desteği sağlayıcı tarafından doğrulanır.
            return self.provider_name in {'openai', 'groq', 'gemini', 'openrouter'}
        try:
            target = urlsplit(self.api_url)
            url = urlunsplit((target.scheme, target.netloc, '/api/show', '', ''))
            response = post_local(url, json={'model': self.model_name}, timeout=(3, 10))
            response.raise_for_status()
            return 'vision' in response.json().get('capabilities', [])
        except (requests.RequestException, ValueError, TypeError):
            return False

    def _post(self, url, **kwargs):
        if self.provider_name == 'ollama':
            kwargs['headers'].pop('Authorization', None)
            return post_local(url, **kwargs)
        return requests.post(url, **kwargs)

    # =============================================================
    # 1. KLASİK (BLOK) YANIT 
    # =============================================================
    @prioritize()
    def generate_response(self, user_message, chat_history=None, require_json=False, image_list=None):
        if not provider_allowed(self.provider_name, self.api_url):
            return {"content": "Bu model sağlayıcısına erişim kapalı.", "message": "Harici model erişimi için gizlilik ayarlarını kontrol edin.", "status": "error", "tokens_used": 0}
        if image_list and not self.supports_images():
            return {"content": "Seçili model görseli analiz edemiyor. Görseldeki metni yazın veya görsel destekli model seçin.", "message": "Görsel desteği doğrulanamadı.", "status": "error", "tokens_used": 0}
        if self.provider_name == 'gemini':
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent"
            
            payload = {
                "systemInstruction": {"parts": [{"text": self.system_prompt}]},
                "contents": [],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": 8192}
            }
            
            if require_json:
                payload["generationConfig"]["responseMimeType"] = "application/json"
                
            if chat_history:
                for msg in chat_history:
                    role = "user" if msg.get("role") == "user" else "model"
                    payload["contents"].append({"role": role, "parts": [{"text": msg.get("content", "")}]})
                    
            user_parts = []
            if image_list:
                for img in image_list:
                    user_parts.append({
                        "inline_data": {
                            "mime_type": img['mime_type'],
                            "data": img['base64']
                        }
                    })
            user_parts.append({"text": user_message})
            payload["contents"].append({"role": "user", "parts": user_parts})
            
            headers = {"Content-Type": "application/json", "x-goog-api-key": self.api_key}
            
            try:
                response = self._post(url, headers=headers, json=payload, allow_redirects=False, timeout=300)
                if response.status_code == 429:
                    return {"content": "Sistem yoğun.", "tokens_used": 0, "status": "error", "message": "Rate limit aşıldı."}
                if 300 <= response.status_code < 400:
                    raise requests.RequestException("Redirect refused")
                response.raise_for_status()
                data = response.json()
                
                ai_content = data['candidates'][0]['content']['parts'][0]['text']
                tokens = data.get('usageMetadata', {}).get('totalTokenCount', 0)
                
                if not ai_content or str(ai_content).strip() == "":
                    return {"content": "BOŞ_YANIT", "tokens_used": 0, "status": "error", "message": "API boş yanıt döndürdü."}
                return {"content": ai_content, "tokens_used": tokens, "status": "success"}
                
            except Exception as e:
                return {"message": "Model servisine ulaşılamadı. Yapılandırmayı kontrol edin.", "content": "Hata oluştu.", "status": "error", "tokens_used": 0}

        # DİĞER OPENAI UYUMLU SAĞLAYICILAR
        messages = [{"role": "system", "content": self.system_prompt}]
        if chat_history:
            messages.extend(chat_history)
            
        if image_list:
            user_content = [{"type": "text", "text": user_message}]
            for img in image_list:
                user_content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{img['mime_type']};base64,{img['base64']}"
                    }
                })
            messages.append({"role": "user", "content": user_content})
        else:
            messages.append({"role": "user", "content": user_message})

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        if self.provider_name == 'openrouter':
            headers["HTTP-Referer"] = getattr(settings, 'SITE_URL', 'http://localhost:8000')
            headers["X-Title"] = "AI Portal Backoffice"

        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": 0.1,  
            "max_tokens": 8192,
            "top_p": 0.9,
            "stream": False
        }

        if require_json and self.provider_name in ['openai', 'groq']:
            payload["response_format"] = {"type": "json_object"}

        try:
            response = self._post(self.api_url, headers=headers, json=payload, allow_redirects=False, timeout=300)
            if response.status_code == 429:
                return {"content": "Sistem yoğun.", "tokens_used": 0, "status": "error", "message": "Rate limit aşıldı."}
            if 300 <= response.status_code < 400:
                raise requests.RequestException("Redirect refused")
            response.raise_for_status()
            data = response.json()
            ai_content = data['choices'][0]['message']['content']
            
            if not ai_content or str(ai_content).strip() == "":
                return {"content": "BOŞ_YANIT", "tokens_used": 0, "status": "error", "message": "API boş yanıt döndürdü."}
            return {"content": ai_content, "tokens_used": data.get('usage', {}).get('total_tokens', 0), "status": "success"}

        except Exception as e:
            return {"message": "Model servisine ulaşılamadı. Yapılandırmayı kontrol edin.", "content": "Hata oluştu.", "status": "error", "tokens_used": 0}

    # =============================================================
    # 2. AKIŞKAN (STREAMING) YANIT
    # =============================================================
    @prioritize(stream=True)
    def generate_response_stream(self, user_message, chat_history=None, image_list=None):
        if not provider_allowed(self.provider_name, self.api_url):
            yield "Bu model sağlayıcısına erişim gizlilik ayarları nedeniyle kapalı."
            return
        if image_list and not self.supports_images():
            yield "Seçili model görseli analiz edemiyor. Görseldeki metni yazın veya görsel destekli model seçin."
            return
        if self.provider_name == 'gemini':
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:streamGenerateContent?alt=sse"
            
            payload = {
                "systemInstruction": {"parts": [{"text": self.system_prompt}]},
                "contents": [],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": 8192}
            }
                
            if chat_history:
                for msg in chat_history:
                    role = "user" if msg.get("role") == "user" else "model"
                    payload["contents"].append({"role": role, "parts": [{"text": msg.get("content", "")}]})
                    
            user_parts = []
            if image_list:
                for img in image_list:
                    user_parts.append({
                        "inline_data": {
                            "mime_type": img['mime_type'],
                            "data": img['base64']
                        }
                    })
            user_parts.append({"text": user_message})
            payload["contents"].append({"role": "user", "parts": user_parts})
            
            headers = {"Content-Type": "application/json", "x-goog-api-key": self.api_key}
            
            try:
                with self._post(url, headers=headers, json=payload, allow_redirects=False, stream=True, timeout=(10, 300 if self.provider_name == 'ollama' else 60)) as response:
                    if 300 <= response.status_code < 400:
                        raise requests.RequestException("Redirect refused")
                    response.raise_for_status()
                    for line in response.iter_lines():
                        if line:
                            decoded_line = line.decode('utf-8')
                            if decoded_line.startswith('data: '):
                                data_str = decoded_line[6:]
                                if data_str == '[DONE]':
                                    break
                                try:
                                    chunk_json = json.loads(data_str)
                                    text_chunk = chunk_json['candidates'][0]['content']['parts'][0]['text']
                                    yield text_chunk
                                except (json.JSONDecodeError, KeyError, IndexError):
                                    pass
            except Exception as e:
                yield "\n[Model bağlantısı kurulamadı. Yapılandırmayı kontrol edin.]"

        else:
            # DİĞER OPENAI UYUMLU SAĞLAYICILAR İÇİN STREAMING
            messages = [{"role": "system", "content": self.system_prompt}]
            if chat_history:
                messages.extend(chat_history)
            
            if image_list:
                user_content = [{"type": "text", "text": user_message}]
                for img in image_list:
                    user_content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{img['mime_type']};base64,{img['base64']}"
                        }
                    })
                messages.append({"role": "user", "content": user_content})
            else:
                messages.append({"role": "user", "content": user_message})

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            if self.provider_name == 'openrouter':
                headers["HTTP-Referer"] = getattr(settings, 'SITE_URL', 'http://localhost:8000')
                headers["X-Title"] = "AI Portal Backoffice"

            payload = {
                "model": self.model_name,
                "messages": messages,
                "temperature": 0.1,  
                "max_tokens": 8192,
                "top_p": 0.9,
                "stream": True
            }

            try:
                with self._post(self.api_url, headers=headers, json=payload, allow_redirects=False, stream=True, timeout=(10, 300 if self.provider_name == 'ollama' else 60)) as response:
                    if 300 <= response.status_code < 400:
                        raise requests.RequestException("Redirect refused")
                    response.raise_for_status()
                    for line in response.iter_lines():
                        if line:
                            decoded_line = line.decode('utf-8')
                            if decoded_line.startswith('data: '):
                                data_str = decoded_line[6:]
                                if data_str == '[DONE]':
                                    break
                                try:
                                    chunk_json = json.loads(data_str)
                                    delta = chunk_json['choices'][0].get('delta', {})
                                    if 'content' in delta:
                                        yield delta['content']
                                except (json.JSONDecodeError, KeyError, IndexError):
                                    pass
            except Exception as e:
                yield "\n[Model bağlantısı kurulamadı. Yapılandırmayı kontrol edin.]"
