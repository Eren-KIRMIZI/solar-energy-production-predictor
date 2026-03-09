# SolarIQ

Güneş enerjisi yatırım analizleri için geliştirilmiş web tabanlı bir platformdur. Kullanıcılar herhangi bir Türkiye şehrini girerek o konumun güneş paneli üretim potansiyelini hesaplayabilir, geçmiş analizleri inceleyebilir ve yatırım için en uygun bölgeleri karşılaştırabilir.

---



https://github.com/user-attachments/assets/c8ba2960-ccf0-44ae-bf6b-fff176b3fd38



## Nedir

Güneş enerjisi yatırımı yapmadan önce bir konumun ne kadar verimli olduğunu bilmek kritik önem taşır. SolarIQ bu soruyu yanıtlamak için NASA'nın açık güneş radyasyonu veritabanından gerçek veriler çekerek panel alanı, verimlilik oranı ve sistem kayıpları gibi parametrelere göre tahmini üretim değerleri hesaplar. Hesaplanan tüm sonuçlar MongoDB'ye kaydedildiğinden geçmiş analizler tekrar erişilebilir kalır, sık kullanılan şehirler favorilere eklenebilir ve JSON formatında raporlar dışa aktarılabilir.

---

## Ne Yapar

Kullanıcı bir şehir adı girdiğinde sistem önce NASA POWER API üzerinden o koordinatın aylık güneş radyasyon ortalamasını çeker. Aynı şehir daha önce sorgulandıysa bu veri 24 saatlik TTL süresiyle MongoDB cache koleksiyonundan döner ve tekrar dış API çağrısı yapılmaz. Güneş verisi elde edildikten sonra girilen panel parametreleriyle birleştirilerek günlük, aylık ve yıllık tahmini enerji üretimi ile yaklaşık ekonomik tasarruf değeri hesaplanır.

Lokasyon analizi ekranında ise Türkiye genelinde 20 ilin güneş potansiyeli görselleştirilmiş bir harita üzerinden incelenebilir. İller radyasyon skoruna göre renklendirilerek sıralanır, detay panelinde güneşlenme süresi, bulut oranı ve ortalama sıcaklık gibi iklim verileri gösterilir.

---

## Hesaplama Yöntemi

Temel üretim formülü şu şekilde işler:

```
günlük_üretim = güneş_radyasyonu x panel_alanı x verimlilik x (1 - sistem_kaybı)
```

Aylık ve yıllık değerler bu günlük üretimden türetilir. Ekonomik tasarruf tahmini için kWh başına ortalama elektrik birim fiyatı baz alınır.

---

## Kullanılan Teknolojiler

**Backend**

- Python 3.11
- FastAPI — asenkron REST API çerçevesi
- Motor — MongoDB için asenkron Python sürücüsü
- PyMongo — indeks yönetimi ve düşük seviye operasyonlar
- Pydantic — veri doğrulama ve şema tanımları
- httpx — NASA POWER API ve Nominatim geocoding istekleri
- Uvicorn — ASGI sunucusu

**Veritabanı**

- MongoDB — analiz sonuçları, NASA cache, favori şehirler ve referans verileri ayrı koleksiyonlarda tutulur
- TTL indeks — NASA API yanıtları 24 saat sonra otomatik olarak silinir
- Bileşik ve tekil indeksler sorgu performansı için tanımlanmıştır

**Frontend**

- Vanilla HTML, CSS ve JavaScript — herhangi bir framework kullanılmamıştır
- Chart.js — aylık üretim grafikleri ve mevsimsel dağılım
- SVG tabanlı Türkiye haritası — tıklanabilir il noktaları ile
- NASA POWER API ve OpenStreetMap Nominatim doğrudan tarayıcıdan çağrılır, backend çevrimdışıysa yerel referans verileriyle çalışmaya devam eder

---

## API

Tüm endpoint dokümantasyonuna uygulama ayaktayken `http://localhost:8000/docs` adresinden erişilebilir.

| Yöntem | Endpoint | Açıklama |
|--------|----------|----------|
| POST | `/api/solar/analyze` | Şehir analizi yapar ve MongoDB'ye kaydeder |
| GET | `/api/solar/history` | Tüm analiz geçmişini listeler |
| GET | `/api/solar/history/{id}` | Tek analiz detayı |
| DELETE | `/api/solar/history/{id}` | Analiz kaydını siler |
| GET | `/api/solar/export/{id}` | ROI dahil JSON rapor çıktısı |
| GET | `/api/solar/cache/{city}` | NASA cache durumunu kontrol eder |
| POST | `/api/favorites` | Favori şehir ekler |
| GET | `/api/favorites` | Favori listesini getirir |
| DELETE | `/api/favorites/{city}` | Favoriden çıkarır |
| GET | `/api/cities/ranking` | Şehirleri güneş potansiyeline göre sıralar |
| GET | `/api/stats` | Platform geneli istatistikler |
| GET | `/api/health` | Sistem ve MongoDB bağlantı durumu |

---

## Kurulum

MongoDB'nin yerel olarak çalışıyor olması gerekir. Docker kullanılıyorsa:

```bash
docker run -d -p 27017:27017 --name solariq-mongo mongo:7
```

Bağımlılıkları kurun ve sunucuyu başlatın:

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --port 8000
```

Frontend için `frontend/index.html` dosyasını bir tarayıcıda açın ya da basit bir statik sunucu kullanın:

```bash
cd frontend
python -m http.server 3000
```

Uygulama `http://localhost:3000` adresinde çalışır. Backend ayaktayken tüm veriler MongoDB üzerinden işlenir; backend erişilemez durumdaysa frontend kendi yerel veri setiyle çalışmayı sürdürür.

---

## Veri Kaynakları

- **NASA POWER API** — `power.larc.nasa.gov` adresinden aylık güneş radyasyonu verileri
- **OpenStreetMap Nominatim** — serbest metin şehir adlarından koordinat çözümleme
- **Yerel referans seti** — NASA API'ye ulaşılamadığında devreye giren Türkiye il bazlı güneş verileri
