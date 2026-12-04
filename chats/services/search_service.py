# chats/services/search_service.py
import re
import random
import urllib.parse
import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from django.core.cache import cache
from django.conf import settings

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
]

def extract_text_from_url(url):
    if not settings.PORTAL_ALLOW_WEB_ACCESS:
        return "[Web erişimi gizlilik ayarları nedeniyle kapalı.]"
    try:
        headers = {"User-Agent": random.choice(USER_AGENTS)}
        res = requests.get(url, headers=headers, stream=True, timeout=8)
        content_type = res.headers.get('Content-Type', '').lower()
        
        if 'text/html' not in content_type and 'text/plain' not in content_type:
            return f"[Sistem Notu: Bu link metin tabanlı bir web sayfası değil ({content_type}).]"
            
        if res.status_code == 200:
            soup = BeautifulSoup(res.content, 'html.parser')
            for script in soup(["script", "style", "nav", "footer", "header", "aside"]):
                script.extract()
            text = soup.get_text(separator=' ', strip=True)
            return re.sub(r'\s+', ' ', text)[:15000]
        return f"[Sayfa okunamadı. HTTP Kodu: {res.status_code}]"
    except requests.exceptions.Timeout:
        return "[Hata: Web sitesi yanıt vermedi (Zaman aşımı).]"
    except Exception as e:
        return "[Web sayfası okunamadı.]"

def requires_web_search(text):
    text_lower = text.lower()
    
    # Soru işareti veya "kurum" içindeki "kur" tek başına dış arama başlatmaz.
    live_terms = r"\b(dolar|euro|altın|borsa|kripto|bitcoin|haberler|güncel kur|döviz kuru|hava durumu|son dakika)\b"
    explicit_search = r"\b(internette|webde|web üzerinde|internetten)\b"
    return bool(re.search(live_terms, text_lower) or re.search(explicit_search, text_lower))


def perform_web_search(query):
    if not settings.PORTAL_ALLOW_WEB_ACCESS:
        return ""
    results_formatted = []
    query_lower = query.lower()
    headers = {"User-Agent": random.choice(USER_AGENTS), "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8"}

    # TCMB Kurları
    if any(w in query_lower for w in ['dolar', 'euro', 'kur', 'usd', 'eur', 'sterlin', 'gbp']):
        cached_tcmb = cache.get('tcmb_rates')
        if cached_tcmb:
            results_formatted.append(cached_tcmb)
        else:
            try:
                res = requests.get("https://www.tcmb.gov.tr/kurlar/today.xml", timeout=5)
                if res.status_code == 200:
                    root = ET.fromstring(res.content)
                    kur_ozet = []
                    for currency in root.findall('Currency'):
                        code = currency.get('CurrencyCode')
                        if code in ['USD', 'EUR', 'GBP']:
                            forex_buying = currency.find('ForexBuying').text
                            forex_selling = currency.find('ForexSelling').text
                            kur_ozet.append(f"{code} (Alış: {forex_buying} TL, Satış: {forex_selling} TL)")
                    if kur_ozet:
                        tcmb_str = "- [TCMB RESMİ KUR BİLGİSİ] \n  " + " | ".join(kur_ozet)
                        results_formatted.append(tcmb_str)
                        cache.set('tcmb_rates', tcmb_str, 900) 
            except Exception as e: print(f"[TCMB HATASI]: {e}")

    # Altın & Kripto
    if any(w in query_lower for w in ['altın', 'çeyrek', 'gram', 'ons', 'kripto', 'bitcoin', 'btc', 'eth']):
        is_gold = any(w in query_lower for w in ['altın', 'çeyrek', 'gram', 'ons'])
        cache_key = 'genelpara_altin' if is_gold else 'genelpara_kripto'
        cached_piyasa = cache.get(cache_key)
        if cached_piyasa:
            results_formatted.append(cached_piyasa)
        else:
            try:
                fin_url = "https://api.genelpara.com/embed/altin.json" if is_gold else "https://api.genelpara.com/embed/kripto.json"
                res = requests.get(fin_url, headers=headers, timeout=5)
                if res.status_code == 200:
                    data = res.json()
                    ozet = [f"{key} (Alış: {val.get('alis', '')} TL, Satış: {val.get('satis', '')} TL)" for key, val in list(data.items())[:5] if val.get('alis') and val.get('satis')]
                    if ozet:
                        piyasa_str = "- [CANLI PİYASA VERİSİ] \n  " + " | ".join(ozet)
                        results_formatted.append(piyasa_str)
                        cache.set(cache_key, piyasa_str, 300) 
            except Exception as e: print(f"[FİNANS API HATASI]: {e}")

    # Hava Durumu
    if any(w in query_lower for w in ['hava', 'derece', 'sıcaklık']):
        clean_q = query_lower.replace('?', '').replace('durumu', '').replace('nasıl', '').replace('hava', '').replace('bugün', '').strip()
        city = clean_q.split()[0] if clean_q else "Bursa"
        cache_key = f"weather_{city}"
        cached_weather = cache.get(cache_key)
        if cached_weather:
            results_formatted.append(cached_weather)
        else:
            try:
                weather_url = f"https://tr.wttr.in/{urllib.parse.quote(city)}?format=%l:+%C+%t+(Hissedilen:+%f)+|+Rüzgar:+%w,+Nem:+%h"
                res = requests.get(weather_url, headers=headers, timeout=5)
                if res.status_code == 200 and "<html" not in res.text and "Unknown" not in res.text:
                    weather_str = f"- [CANLI METEOROLOJİ VERİSİ] \n  {res.text.strip()}"
                    results_formatted.append(weather_str)
                    cache.set(cache_key, weather_str, 900) 
            except: pass

    if not results_formatted:
        cache_key = f"web_search_{urllib.parse.quote(query_lower)}"
        cached_search = cache.get(cache_key)
        if cached_search: return cached_search
            
        dynamic_results = []
        # Haber Arama
        if any(w in query_lower for w in ['haber', 'son dakika', 'maç', 'kazandı', 'yeni']):
            try:
                url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=tr&gl=TR&ceid=TR:tr"
                res = requests.get(url, headers=headers, timeout=5)
                if res.status_code == 200:
                    root = ET.fromstring(res.text)
                    for item in root.findall('.//item')[:3]:
                        dynamic_results.append(f"- [Açık Haber Kaynağı] Başlık: {item.find('title').text} (Tarih: {item.find('pubDate').text})")
            except: pass

        # Wiki Arama
        if any(w in query_lower for w in ['nedir', 'kimdir', 'nerede', 'tarihi', 'hakkında', 'konusu', 'anlatıyor']):
            try:
                url = f"https://tr.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&utf8=&format=json"
                res = requests.get(url, headers=headers, timeout=5)
                if res.status_code == 200:
                    for r in res.json().get('query', {}).get('search', [])[:2]:
                        snippet = BeautifulSoup(r.get('snippet', ''), 'html.parser').text
                        dynamic_results.append(f"- [Wikipedia] {r.get('title', '')}: {snippet}")
            except: pass

        # DuckDuckGo Arama
        try:
            res = requests.post("https://lite.duckduckgo.com/lite/", headers=headers, data={"q": query, "kl": "tr-tr"}, timeout=5)
            if res.status_code == 200:
                soup = BeautifulSoup(res.text, 'html.parser')
                count = 0
                for tr in soup.find_all('tr'):
                    td = tr.find('td', class_='result-snippet')
                    if td and len(td.text.strip()) > 20:
                        dynamic_results.append(f"- [Web Sonucu] Özet: {td.text.strip()}")
                        count += 1
                    if count >= 3: break
        except: pass

        if dynamic_results:
            final_str = "\n\n".join(dynamic_results)
            cache.set(cache_key, final_str, 900) 
            return final_str

    if results_formatted:
        return "\n\n".join(results_formatted)

    return ""