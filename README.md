# Kurumsal AI-Portal

**Kurumunuzun belgeleri, ekipleri ve yapay zekâ asistanları tek çalışma alanında.**

Kurumsal AI-Portal; çalışanların yetkili oldukları bilgi kaynaklarıyla sohbet etmesini, belgelerini kullanmasını ve konuşmalarını düzenlemesini sağlayan Django tabanlı bir uygulamadır. Yönetim paneli; asistanları, kullanıcıları, departmanları ve bilgi bankasını aynı yerden yönetir. Yerel modeller Ollama ile çalıştırılabilir; harici model sağlayıcıları da kullanılabilir.

![Kurumsal bilgi kaynaklarıyla sohbet](docs/kaynakli-sohbet.png)

[Özellikler](#özellikler) · [Docker ile kurulum](#docker-ile-kurulum) · [Docker olmadan kurulum](#docker-olmadan-kurulum) · [İlk kullanım](#ilk-kullanım) · [Yapılandırma](#yapılandırma) · [Sorun giderme](#sorun-giderme)

## Özellikler

| Alan | Neler yapabilirsiniz? |
|---|---|
| Sohbet | Akış halinde yanıt alın; konuşmaları adlandırın, sabitleyin ve Markdown olarak indirin. |
| Bilgi bankası | Kurumsal belgeleri indeksleyin, ilgili metin parçalarıyla yanıt üretin ve soru-cevap kayıtları yönetin. |
| Asistanlar | Her asistana model, sistem talimatı ve erişim izinleri atayın; ortak ve bağlı bilgi kaynakları tanımlayın. |
| Dosya kitaplığı | Dosyaları saklayın, sohbete ekleyin ve konuşma eklerini görüntüleyin. |
| Bilgi paylaşımı | Yanıtları yıldızlayın; yararlı soru-cevapları yönetici onayıyla kurumsal hafızaya ekleyin. |
| Yönetim | Kullanıcı, departman, geliştirici izinleri, onay talepleri, bildirim ve destek kayıtlarını yönetin. |
| Görünüm | Kurum adı, logo, tema ve yazı tiplerini özelleştirin; masaüstü ve mobil ekranlarda çalışın. |

### Nasıl çalışır?

Belge yüklenince metin çıkarılır ve küçük parçalara ayrılır. Çok dilli MiniLM bu parçaları vektörlere dönüştürür; FAISS indeksi soru ile ilgili parçaları bulur. Seçilen dil modeli, soruyu ve getirilen bağlamı kullanarak yanıt üretir. Bu yaklaşım **RAG — Retrieval-Augmented Generation** olarak adlandırılır.

MiniLM, belge araması için kullanılan embedding modelidir. Qwen gibi dil modelleri ise yanıtı üretir. Yeni belge yüklemek dil modelini yeniden eğitmez. Otomatik soru-cevap üretimi de ayrı bir bilgi bankası işlemidir.

| Bileşen | Görevi |
|---|---|
| Django + Daphne | Uygulama, kimlik doğrulama, HTTP ve WebSocket hizmetleri |
| PostgreSQL | Kullanıcılar, sohbetler, belgeler ve yönetim kayıtları |
| Redis + Celery | Görev kuyruğu, arka plan işlemleri ve bildirim altyapısı |
| Ollama | Yerel dil modelini çalıştırma |
| MiniLM + FAISS | Belge vektörleri ve anlamsal arama |

## Gizlilik ve veri sınırları

Varsayılan kurulum yalnız yerel Ollama modeline bağlanır. Sohbet, belge ve indeks verileri kendi Docker volume'ünüzde saklanır; teslim paketinde kullanıcı veritabanı, yüklenen dosya, API anahtarı veya hazır parola bulunmaz. Yönetici parolası ve Django anahtarı ilk açılışta rastgele üretilir.

- Harici model servisleri ve uzak Ollama adresleri `PORTAL_ALLOW_EXTERNAL_AI=0` ile kapalıdır. Açmak için açıkça `1` verilmeli; soru ve belge bağlamının seçilen sağlayıcıya gönderileceği kabul edilmelidir.
- Web araması ve bağlantıdan metin okuma `PORTAL_ALLOW_WEB_ACCESS=0` ile kapalıdır. Açıldığında sorgular ve bağlantılar dış servislere gider.
- Tarayıcının ses tanıması ses verisini üçüncü tarafa gönderebildiğinden `PORTAL_ALLOW_SPEECH=0` ile kapalıdır; mikrofon düğmeleri gösterilmez.
- Model yanıtlarındaki dış görseller otomatik yüklenmez. Dosya indirmelerinde sahiplik, yönetim izni veya asistan erişimi kontrol edilir. Kurum logosu giriş ekranında herkese açıktır.
- Hugging Face telemetrisi kapalıdır. İlk kurulumdaki paket/model indirmeleri internet gerektirir; bunlar sohbet içeriği gönderimi değildir. Kullanıcının tıkladığı dış bağlantılar ayrı siteler açabilir.

Bu ayarlar işletim sistemi düzeyinde ağ izolasyonu yerine geçmez. İnternet çıkışının kesin engellenmesi gereken ortamlarda modeller indirildikten sonra kurum güvenlik duvarı politikasını uygulayın. Yedekler, Docker volume'leri ve yerel loglar kurum verisi içerir; bunları GitHub'a veya kaynak ZIP'ine eklemeyin.

## Kurulum seçenekleri

| Seçenek | Kullanım | Adres |
|---|---|---|
| Tek Docker konteyneri | Portal, veritabanı, kuyruk ve yerel modeller birlikte | `http://127.0.0.1:2030` |
| Docker olmadan tam kurulum | Servisleri ayrı yönetmek ve geliştirme yapmak | `http://127.0.0.1:2026` |
| Hafif demo | Model indirmeden arayüz ve örnek kaynak akışını incelemek | `http://127.0.0.1:2026` |

Komutları ZIP dosyasını çıkardıktan sonra, `manage.py` ve `Dockerfile` bulunan proje klasöründe çalıştırın. ZIP önizlemesi içinden çalıştırmayın.

## Docker ile kurulum

### Gereksinimler

- Linux konteynerlerini çalıştırabilen Docker. Windows'ta Docker Desktop'ın WSL 2 altyapısı veya WSL içindeki Docker Engine kullanılabilir.
- İlk kurulumda Python bağımlılıkları ve modelleri indirmek için internet bağlantısı ve yeterli disk alanı.
- GPU kullanımı için NVIDIA ekran kartı, uyumlu sürücü ve Docker ortamında NVIDIA GPU desteği. CPU ile de çalıştırılabilir; yanıt ve belge işleme süreleri donanıma bağlıdır.

### 1. İmajı oluşturun

```sh
docker build --target workstation -t kurumsal_ai-portal:workstation .
```

### 2. Portalı başlatın

**NVIDIA GPU ile:**

```sh
docker run -d --name kurumsal_ai-portal --gpus all -e NVIDIA_DRIVER_CAPABILITIES=compute,utility -p 127.0.0.1:2030:2026 -v kurumsal_ai-portal-data:/data kurumsal_ai-portal:workstation
```

**CPU ile:**

```sh
docker run -d --name kurumsal_ai-portal -e EMBEDDING_DEVICE=cpu -p 127.0.0.1:2030:2026 -v kurumsal_ai-portal-data:/data kurumsal_ai-portal:workstation
```

Bu iki komut alternatif kurulumlardır; aynı isim ve volume ile iki konteyneri birlikte çalıştırmayın.

İlk açılış PostgreSQL, Redis ve Ollama'yı başlatır; `qwen2.5:7b` ve `paraphrase-multilingual-MiniLM-L12-v2` modellerini indirir. Veritabanı şeması, yönetici hesabı ve yerel asistan oluşturulur; ardından MiniLM hizmeti, Celery ve web sunucusu açılır. İlk açılış indirme hızına bağlı olarak uzun sürebilir.

```sh
docker logs -f kurumsal_ai-portal
```

Sunucu hazır olduğunda [portalı açın](http://127.0.0.1:2030/). Kullanıcı adı **`portal-admin`**. İlk parolayı okuyun ve giriş yaptıktan sonra **Hesap Ayarları** üzerinden değiştirin:

```sh
docker exec kurumsal_ai-portal cat /data/config/admin-password.txt
```

### Durdurma, yeniden açma ve güncelleme

```sh
docker stop kurumsal_ai-portal
docker start kurumsal_ai-portal
```

Model dosyaları, veritabanı, yüklenen belgeler ve indeksler `kurumsal_ai-portal-data` adlı volume içinde kalır. Konteyneri güncellemek için yeni kaynaklarla imajı oluşturun, mevcut konteyneri durdurup kaldırın ve yukarıdaki `docker run` komutunu **aynı volume adıyla** yeniden çalıştırın:

```sh
docker build --target workstation -t kurumsal_ai-portal:workstation .
docker stop kurumsal_ai-portal
docker rm kurumsal_ai-portal
```

`docker rm` konteyneri kaldırır; adlandırılmış volume'ü silmez. Güncelleme öncesi yedek alın. Verileri korumak için `docker volume rm` veya `docker compose down -v` kullanmayın.

Önceki sürüm farklı bir volume adıyla kurulduysa yeni isimle başlatmak verileri taşımaz; boş kurulum açar. Mevcut verilerinizi kullanmak için `-v` seçeneğinde eski volume adını koruyun. Aynı volume'ü kullanan iki portalı eşzamanlı başlatmayın. Temiz denemede yeni `kurumsal_ai-portal-data` volume'ünü kullanabilirsiniz; eski portal aynı portu kullanıyorsa önce onu durdurun veya yeni kurulum için `2031:2026` eşlemesini seçin.

### Model ve GPU seçenekleri

Aşağıdaki seçenekler konteyner oluşturulurken `docker run` komutuna eklenir:

| Seçenek | Açıklama |
|---|---|
| `-e PORTAL_MODEL=qwen2.5:7b` | İndirilecek ve ilk asistana atanacak Ollama modeli |
| `-e EMBEDDING_DEVICE=auto` | MiniLM için GPU varsa CUDA, yoksa CPU; varsayılan |
| `-e EMBEDDING_DEVICE=cpu` | Dil modeli GPU kullanırken MiniLM'i CPU'da tutma |
| `-e EMBEDDING_DEVICE=cuda` | MiniLM için CUDA zorunluluğu |
| `-e EMBEDDING_BATCH_SIZE=8` | MiniLM belge grubu boyutu |
| `-e EMBEDDING_DTYPE=float16` | GPU için varsayılan hassasiyet; CPU'da FP32 kullanılır |

Tek konteynerde web ve worker aynı MiniLM hizmetini paylaşır. Sohbet sırasında belge grupları küçültülür ve sorgulara öncelik verilir. FAISS indeksi CPU üzerinde çalışır.

Kendi GGUF modeliniz için ek seçenekler:

```sh
--mount type=bind,src=/mutlak/yol/model.gguf,dst=/models/local.gguf,readonly -e PORTAL_GGUF=/models/local.gguf -e PORTAL_MODEL=kurum-yerel
```

Model dosyasını değiştirdiğinizde yeni bir etiket kullanın. Mevcut sohbetlerin modelini değiştirmek için yönetim panelindeki ilgili asistanı düzenleyin.

## Docker olmadan kurulum

Tam kurulumda **Python 3.13**, **PostgreSQL**, **Redis** ve yerel model kullanılacaksa **Ollama** gerekir. Docker imajı da Python 3.13 kullanır. Windows'ta tam servis kurulumu için aşağıdaki Linux adımlarını WSL/Ubuntu terminalinde uygulayabilirsiniz; Docker gerekmez. Yalnız arayüzü incelemek isteyen Windows kullanıcıları [hafif demo](#hafif-demo) yolunu kullanabilir.

### 1. Python ortamını hazırlayın

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-vector.txt
python setup_full.py
```

`setup_full.py`, rastgele Django anahtarı ve veritabanı parolası içeren `.env` dosyasını oluşturur. Mevcut `.env` dosyasını değiştirmez. GPU kullanacak yerel PyTorch kurulumunu sürücünüze uygun paketle hazırlayın; `requirements-vector.txt` tek başına CUDA kullanılacağını garanti etmez.

### 2. PostgreSQL ve Redis'i hazırlayın

Ubuntu üzerinde servisler kurulu değilse:

```sh
sudo apt update
sudo apt install postgresql redis-server
sudo service postgresql start
sudo service redis-server start
sudo -u postgres createuser --pwprompt portal
sudo -u postgres createdb --owner=portal portal
```

`createuser` parola istediğinde `.env` içindeki `DB_PASSWORD` ile aynı parolayı girin. Rol veya veritabanı zaten varsa yeniden oluşturmayın; `.env` değerlerini mevcut kurulumla eşleştirin.

```dotenv
DB_NAME=portal
DB_USER=portal
DB_PASSWORD=veritabanina_atadiginiz_parola
DB_HOST=127.0.0.1
DB_PORT=5432
REDIS_URL=redis://127.0.0.1:6379/0
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_DEBUG=0
OLLAMA_URL=http://127.0.0.1:11434/v1/chat/completions
```

`.env` içindeki oluşturulmuş `DJANGO_SECRET_KEY` değerini koruyun. Dosyayı kaynak kontrolüne eklemeyin. Tam kurulumda `PORTAL_DEMO` veya `PORTAL_WORKSTATION` tanımlamayın; bunlar farklı çalışma düzenleri içindir.

### 3. Yerel modeli hazırlayın

Ollama'yı işletim sisteminize kurun. Servis olarak zaten çalışmıyorsa ayrı terminalde başlatın:

```sh
OLLAMA_NO_CLOUD=1 OLLAMA_REMOTES=, ollama serve
```

Servis olarak çalışıyorsa bu ortam değişkenlerini Ollama servisine uygulayıp servisi yeniden başlatın. Yerel Ollama adresi tek başına modelin yerel olduğunu garanti etmez: bulut modelleri ayrıca kapatılmalıdır. Tek konteynerli kurulum bunu kendi başlatma betiğinde uygular. [Ollama bulut ayarları](https://docs.ollama.com/faq) · [Paketlenen 0.12.6 sürümünün uzak sunucu izinleri](https://github.com/ollama/ollama/blob/v0.12.6/envconfig/config.go).

Başka terminalde modeli indirin:

```sh
ollama pull qwen2.5:7b
```

Harici API sağlayıcısı kullanacaksanız Ollama adımını atlayabilirsiniz. Belge aramasında MiniLM yine gereklidir ve ilk indeksleme sırasında indirilir. Docker'sız kurulumda web ve worker gerektiğinde kendi embedding modelini yükler; tek konteynerin ortak MiniLM hizmeti bu kurulumda otomatik başlamaz.

### 4. Veritabanını ve hesabı oluşturun

Sanal ortamın etkin olduğu proje terminalinde:

```sh
python manage.py migrate
python manage.py createsuperuser
python manage.py check
```

### 5. Worker ve web sunucusunu başlatın

İki ayrı terminalde proje klasörüne girin ve sanal ortamı etkinleştirin.

**Terminal 1 — arka plan görevleri:**

```sh
celery -A ai_portal worker --loglevel=INFO --concurrency=1 --pool=solo
```

**Terminal 2 — portal:**

```sh
daphne -b 127.0.0.1 -p 2026 ai_portal.asgi:application
```

[Portalı açın](http://127.0.0.1:2026/), oluşturduğunuz hesapla giriş yapın ve ilk asistanı yönetim panelinden ekleyin. Bu kurulum örnek asistanı otomatik oluşturmaz. Veritabanı PostgreSQL'de; dosyalar `media/`, indeksler `media/vector_stores/`, görev ilerlemesi `rag_progress/` altında saklanır.

## Hafif demo

Model indirmeden portalı incelemek için SQLite ve yerel örnek asistan kullanılabilir. Demo asistanı örnek kaynaklarda sözcük eşleştirmesi yapar; bir üretken dil modeli değildir.

**Windows PowerShell:**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python start_demo.py
```

**Linux / macOS:**

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python start_demo.py
```

Adres: `http://127.0.0.1:2026/` · Kullanıcı: **`demo`** · İlk parola: `.portal-data/demo-password.txt`.

PowerShell'de parolayı `Get-Content .portal-data/demo-password.txt`, Linux/macOS'ta `cat .portal-data/demo-password.txt` ile okuyun. Port doluysa `python start_demo.py --bind 127.0.0.1:2028` kullanın.

**Docker ile hafif demo:**

```sh
docker compose up --build -d
docker compose exec portal cat /data/demo-password.txt
```

Docker demosu aynı `2026` portunu, ayrı `portal-data` volume'ünü kullanır. Tek konteynerli model kurulumunun verileriyle karışmaz.

## İlk kullanım

1. **Asistanı hazırlayın.** Yönetim → Asistanlar bölümünde ad, sağlayıcı, model ve sistem talimatını belirleyin. Ollama için sağlayıcı `ollama`, model adı `qwen2.5:7b` olabilir.
2. **Erişimleri düzenleyin.** Departmanları ve kullanıcıları oluşturun; asistanın izin verilen ve engellenen kullanıcılarını seçin. Geliştiricilere ihtiyaç duydukları modül izinlerini verin.
3. **Bilgi kaynağı ekleyin.** Asistan formundan metin içeren TXT, Markdown, PDF, DOCX, XLSX, PPTX, CSV veya JSON dosyası yükleyin. Bilgi Bankası'ndan işlenme durumunu kontrol edin. Taranmış PDF için otomatik OCR desteği yoktur.
4. **Sohbet edin.** Portalda asistanı seçin ve belgenizden bir soru sorun. Konuşmaya özel dosyayı doğrudan ekleyebilir veya kitaplıktan seçebilirsiniz.
5. **Bilgiyi düzenleyin.** Yanıtı yıldızlayın, konuşmayı indirin veya uygun soru-cevabı kurumsal hafızaya gönderin. Onaya bağlı talepleri yönetim panelinden inceleyin.

![Asistan yönetimi](docs/asistan-yonetimi.png)

Yerel modelin görsel desteği Ollama üzerinden kontrol edilir. Görsel desteği doğrulanamayan modele resim yüklenmez; görseldeki metni yazabilir veya görsel destekli model seçebilirsiniz. Önceden yüklenen son görsel yalnız görsele açıkça atıf yapan sorularda tekrar eklenir. «Öncekileri unut» eski mesaj ve sohbet eklerini yeni bağlamdan çıkarır; kayıtları silmez. Güncel tarih sunucu saatinden alınır.

Görsel dosya göndermek, seçilen modelin görsel anlayabildiği anlamına gelmez. Görsel yorumlama için sağlayıcıda bu özelliği destekleyen bir model seçilmelidir. Model yanıtlarını önemli kararlar öncesinde kaynak belgeyle karşılaştırın.

## Yapılandırma

Sağlayıcı anahtarları sunucunun `.env` dosyasında veya konteynere verilen ortam değişkenlerinde tutulur. Asistanın sağlayıcı/model seçimi yönetim panelinden yapılır.

| Sağlayıcı | Ortam değişkenleri |
|---|---|
| Ollama | `OLLAMA_URL` |
| OpenAI | `OPENAI_API_KEY`, isteğe bağlı `OPENAI_URL` |
| Groq | `GROQ_API_KEY`, isteğe bağlı `GROQ_URL` |
| Gemini | `GEMINI_API_KEY` |
| OpenRouter | `POOL_API_KEY`, isteğe bağlı `POOL_API_URL` |

Docker'da anahtarları ayrı bir dosyadan geçirmek için `docker run` komutuna `--env-file .env.providers` ekleyin. Ayarı değiştirdikten sonra konteyneri aynı veri volume'üyle yeniden oluşturun. Docker'sız kurulumda web ve worker süreçlerini yeniden başlatın. API kotaları ve kullanılabilir modeller sağlayıcınıza bağlıdır. Harici sağlayıcı kullanımı ayrıca `PORTAL_ALLOW_EXTERNAL_AI=1` gerektirir; etkinleştirildiğinde soru ve kullanılan belge bağlamı o sağlayıcıya gönderilir.

### Servisleri ayrı konteynerlerde çalıştırma

Geliştirme için PostgreSQL, Redis, web ve worker'ı ayrı yönetmek isterseniz:

```sh
python setup_full.py
# Vektör araması için .env dosyasına INSTALL_VECTOR=1 ekleyin.
docker compose -f compose.full.yaml up --build -d
docker compose -f compose.full.yaml exec portal python manage.py createsuperuser
```

Bu seçenek `http://127.0.0.1:2027/` adresinde açılır. Ollama'yı otomatik başlatmaz; harici API veya konteynerlerden erişilebilir bir `OLLAMA_URL` tanımlayın. Konteyner içindeki `localhost`, bilgisayarınızdaki Ollama'yı göstermez. Loopback dışındaki model adresleri için `PORTAL_ALLOW_EXTERNAL_AI=1` gerekir; yalnız kurumun onayladığı hedefleri kullanın.

## Sorun giderme

| Belirti | Kontrol |
|---|---|
| İlk açılışta sayfa gelmiyor | `docker logs --tail 80 kurumsal_ai-portal` ile model indirmesi ve servis açılışını izleyin. |
| Konteyner adı kullanımda | Mevcut kurulumu `docker start kurumsal_ai-portal` ile açın; güncellemede önce eski konteyneri durdurup kaldırın. |
| Port kullanımda | Docker'da eşlemenin sol tarafını değiştirin: `-p 127.0.0.1:2031:2026`. |
| GPU algılanmıyor | Docker GPU desteğini ve sürücüyü kontrol edin; önce CPU komutuyla uygulamayı çalıştırabilirsiniz. |
| Model yanıt vermiyor | Asistan sağlayıcısını, model adını, Ollama adresini veya API anahtarını kontrol edin. |
| Belge işlenmiyor | Dosyanın metin içerdiğini ve desteklenen biçimde olduğunu doğrulayın; Bilgi Bankası ve Sistem Hataları ekranlarına bakın. |
| Soru-cevap görevi başlamıyor | Redis ve Celery'nin açık olduğunu doğrulayın: `celery -A ai_portal inspect ping`. |
| Asistan görünmüyor | Asistanın etkinliğini, kullanıcı/departman izinlerini ve engellenen kullanıcı listesini kontrol edin. |
| Mikrofon düğmesi yok | Gizlilik için varsayılan kapalıdır. Dış ses işleme kabul ediliyorsa `PORTAL_ALLOW_SPEECH=1` ile açılabilir. |

### Geliştirici kontrolleri

Sanal ortamda, uygun `.env` ile (Linux / WSL). Test komutu geçici SQLite veritabanı kullanır:

```sh
python manage.py check
PORTAL_DEMO=1 python manage.py test
python -m unittest test_embedding_priority
```

`python check_ui.py --audit`, geçici veritabanında ekranları ve düğme bağlantılarını denetler. `python -m pip install -r requirements-dev.txt` ile Playwright kurulur; Windows'ta Edge kullanır, diğer ortamlarda `python -m playwright install chromium` çalıştırın. `check_models.py`, çalışan tek konteyner kurulumunda kısa bir belge/yanıt işlev kontrolü içindir.

## Proje yapısı

```text
accounts/         Kullanıcı, profil ve cihaz oturumları
chats/            Sohbet, mesaj işlemleri ve kaynak yönlendirme
bookcase/         Kullanıcı dosya kitaplığı
gems/             Asistan tanımları ve erişim ilişkileri
rag/              Belge ayrıştırma, vektör araması ve soru-cevap görevleri
llm_gateway/      Model sağlayıcıları ve dosya okuma
backoffice/       Yönetim, onay ve içe aktarma işlemleri
config_manager/   Kurum görünümü, tema ve fontlar
support/          Destek talepleri
templates/        Kullanıcı ve yönetim ekranları
static/           Yerel CSS, JavaScript, tema ve font varlıkları
```

Yerel kurulum adresleri yalnız bu bilgisayara bağlanır. Kurum ağına açarken HTTPS, erişim politikaları, medya dosyalarının sunumu ve yedekleme düzenini hedef ortama göre yapılandırın. Veritabanıyla birlikte dosyaları ve vektör indekslerini de yedekleyin.

## Geliştirici

Yakup "ykptrkan" TÜRKAN
