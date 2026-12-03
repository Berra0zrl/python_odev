# Akademik Uzmanlık Ağı — Veri Mühendisliği ve Veri Katmanı

Bilgisayar Mühendisliği dönem projesinin **veri katmanı**. Bu depo, 30+
üniversitenin Bilgisayar Mühendisliği bölümlerindeki akademisyenlerin
yalnızca dört kamuya açık alanını toplar, temizler, normalleştirir ve hem
JSON hem CSV olarak dışa aktarır; ardından uygulama için doğrulanmış
`Akademisyen` nesneleri üretir.

> **Etik kural (pazarlık konusu değil):** yalnızca `ad`, `unvan`, `birim`,
> `calisma_alanlari` toplanır. E-posta, telefon, ofis numarası ve fotoğraf
> URL'si **hiçbir aşamada** toplanmaz, kaydedilmez, loglanmaz.

---

## 1. Mimari

```
akademik_uzmanlik_agi/
├── main.py                  # CLI: kazıma, temizleme ve doğrulama komutları
├── config.py                # tüm sabitler + veri sözleşmesi + log kurulumu
├── text_utils.py            # ağdan bağımsız ortak metin/alan yardımcıları
├── requirements.txt
├── conftest.py              # pytest: proje kökünü sys.path'e ekler
│
├── models/
│   ├── __init__.py
│   └── akademisyen.py       # Akademisyen(ad, unvan, birim, calisma_alanlari)
│                            # (ekip sözleşmesi — geçici uygulama)
├── scrapers/                # ── 1. MODÜL: VERİ TOPLAMA ──────────────────
│   ├── __init__.py
│   ├── base_scraper.py      # ortak HTTP, retry, robots.txt
│   ├── openalex_scraper.py  # OpenAlex API (kurum → CS yazarları → konular)
│   ├── university_scraper.py# kadro sayfası ayrıştırıcı (kart + heuristic)
│   ├── selenium_scraper.py  # dinamik sayfalar için opsiyonel Selenium
│   └── site_configs.py      # 47 üniversite + CSS seçicileri
│
├── cleaner.py               # ── 2. MODÜL: TEMİZLEME / NORMALİZASYON ─────
├── exporter.py              # ── 3. MODÜL: JSON + CSV DIŞA AKTARIM ──────
├── data_loader.py           # ── 4. MODÜL: OKUMA + DOĞRULAMA + RAPOR ────
│
├── data/
│   ├── raw/                 # 1. modülün çıktısı (birleşik ham kayıtlar)
│   └── processed/           # 2-3. modülün çıktısı (ekibe teslim edilen)
│
├── tests/
│   ├── fixtures/            # gerçekçi HTML örnekleri (kasıtlı hatalarla)
│   ├── test_base_scraper.py
│   ├── test_university_scraper.py
│   ├── test_openalex_scraper.py
│   ├── test_cleaner.py      # normalizasyon + birleştirme
│   ├── test_exporter.py     # JSON/CSV sözleşmesi
│   ├── test_data_loader.py  # hatalı veri senaryoları
│   └── test_pipeline.py     # uçtan uca akış
└── logs/
```

Dört modül de çalışır durumda; `python main.py temizle` ve
`python main.py dogrula` komutları hattın tamamını çalıştırır.

### Veri akışı

```
   OpenAlex API ──┐
                  ├──► scrapers/ (1)  ──► data/raw/raw_kayitlar.json
   Üniversite     │       4 alanlı, iletişim verisi ayıklanmış kayıtlar
   kadro sayfaları┘                │
                                   ▼
                        cleaner.py (2)   normalizasyon sözlüğü,
                                   │     tekilleştirme, kaynak birleştirme
                                   ▼
                        exporter.py (3)  ──► data/processed/
                                   │          akademisyenler.json
                                   │          akademisyenler.csv
                                   ▼
                        data_loader.py (4)  doğrulama + hata raporu
                                   │
                                   ▼
                        Akademisyen[]  ──► graf katmanı (ekip arkadaşı)
```

### Katman sözleşmeleri

| Katman | Girdi | Çıktı | Hata davranışı |
|---|---|---|---|
| `scrapers/` | URL / API | `list[dict]` (4 alan) | site başına loglar, boş liste döner, tur devam eder |
| `cleaner.py` | ham `list[dict]` | normalize `list[dict]` | geçersiz kayıt atlanır, sayısı raporlanır |
| `exporter.py` | temiz `list[dict]` | `.json` + `.csv` | yazma hatası anlaşılır mesajla bildirilir |
| `data_loader.py` | `.json` / `.csv` | `list[Akademisyen]` | **asla çökmez**; satır bazlı hata raporu basar |

**Neden kazıyıcılar `Akademisyen` nesnesi üretmiyor?** Kazıma katmanı
sözlük üretir, nesneye dönüşüm yalnızca `data_loader` içinde yapılır.
Böylece bu katman, graf ekibinin sınıfından bağımsız test edilebilir;
arkadaşının sınıfı değiştiğinde tek bir import satırı yeterli olur.

---

## 2. Kurulum

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt
```

Dinamik (JavaScript ile basılan) kadro sayfaları için ek olarak:

```bash
pip install selenium
```

---

## 3. Kullanım

```bash
# 1. modül — veri toplama
python main.py liste                        # 47 üniversite + doğrulama durumu
python main.py check-sites --limit 5        # URL'leri tek tek dene
python main.py check-sites --universite ODTÜ

python main.py openalex --universite ODTÜ --limit 100
python main.py openalex --tum-siteler --limit 150

python main.py universiteler --universite Hacettepe --limit 50
python main.py universiteler --tum-siteler --limit 100

# 2 + 3. modül — temizle, normalleştir, JSON + CSV yaz
python main.py temizle

# 4. modül — dosyayı oku, doğrula, raporla
python main.py dogrula
python main.py dogrula --dosya data/processed/akademisyenler.csv
```

Tipik akış: `openalex` / `universiteler` → `temizle` → `dogrula`.

Çıktılar:

* `data/raw/raw_kayitlar.json` — kaynaklar birleşik ham veri
* `data/processed/akademisyenler.json` / `akademisyenler.csv` — nihai veri seti

### Yeni üniversite eklemek

1. `scrapers/site_configs.py` içindeki listeye bir `UniversitySite` satırı ekle.
2. `python main.py check-sites --universite "Yeni Üniversite"` ile URL'yi doğrula.
3. Sayfayı tarayıcıda açıp kartların CSS seçicilerini yaz:

```python
UniversitySite(
    "Yeni Üniversite", "New University",
    "https://ceng.yeni.edu.tr/akademik-kadro",
    dogrulandi=True,
    seciciler={"kart": "div.kart", "ad": "h3", "alanlar": "p.alanlar"},
)
```

4. `python main.py universiteler --universite "Yeni Üniversite" --kaydetme` ile dene.

Seçici tanımlanmazsa kazıyıcı, sayfa metnini satır satır tarayan heuristic
moda düşer: "Prof. Dr." gibi unvan kalıpları kişi başlangıcı sayılır,
ardından gelen "Çalışma Alanları: ..." satırı alan listesi olur.

### Sayfayı bir kez indirip çevrimdışı çalışmak

```bash
python main.py universiteler --universite ODTÜ --dosya kayit.html
```

Seçici geliştirirken her denemede siteyi yormamak için idealdir.

---

## 4. Testler

```bash
python -m pytest -q
```

114 test, internet gerektirmez:

* `test_base_scraper.py` — e-posta/telefon/URL temizliği, 4 anahtar
  sözleşmesi, yeniden deneme (5xx/429), kalıcı hatada (404) tekrar
  denememe, robots.txt engeli, bozuk JSON.
* `test_university_scraper.py` — kart ve metin stratejileri, e-posta/telefonun
  kayda girmemesi, adsız kartın atlanması, aynı kişinin tekilleştirilmesi,
  bozuk CSS seçicisinde çökmeme, 30+ üniversite kuralı.
* `test_openalex_scraper.py` — kurum ID kısaltma, CS/CS-dışı ayrımı, konu
  sıralaması, `x_concepts` yedeği, imleç sayfalamasının durması.
* `test_cleaner.py` — ML/AI/NLP eşlemeleri, OpenAlex konularının anahtar
  kelimeyle eşlenmesi, unvan standartlaştırma, tam ve bulanık tekilleştirme,
  farklı üniversitelerin birleşmemesi.
* `test_exporter.py` — JSON/CSV sözleşmesi, `;` ile alan birleştirme,
  BOM'lu UTF-8, eksik alanda `ValueError`.
* `test_data_loader.py` — geçerli JSON/CSV, dosya yok, bozuk JSON, eksik
  sütun, kısa satır, tip hataları, `;` ayraçlı Excel CSV'si.
* `test_pipeline.py` — ham kayıt → temizle → JSON+CSV → oku → `Akademisyen[]`
  uçtan uca akış.

`tests/fixtures/` içindeki HTML'lerde **kasıtlı hatalı kayıt** vardır
(adsız kart, e-posta/telefon satırları, alanı boş akademisyen). Veri
katmanının "hatalıyı atla, çökme" davranışı bu dosyalarla doğrulanır.

---

## 5. Üretilen kayıt biçimi

`data/processed/akademisyenler.json`:

```json
[
  {
    "ad": "Ayşe Demir",
    "unvan": "Prof. Dr.",
    "birim": "Orta Doğu Teknik Üniversitesi - Bilgisayar Mühendisliği",
    "calisma_alanlari": ["Machine Learning", "Natural Language Processing"]
  }
]
```

Aynı kaydın CSV karşılığı (`calisma_alanlari` tek hücrede, `;` ile ayrılmış):

```csv
ad,unvan,birim,calisma_alanlari
Ayşe Demir,Prof. Dr.,Orta Doğu Teknik Üniversitesi - Bilgisayar Mühendisliği,Machine Learning;Natural Language Processing
```

* `birim` iki bilgiyi `" - "` ayracıyla taşır; graf katmanı isterse ayırır.
* `unvan` boş olabilir: OpenAlex unvan vermez, unvan üniversite sayfasından
  gelir ve birleştirme adımında doldurulur. `data_loader` için zorunlu
  alanlar `ad`, `birim`, `calisma_alanlari`'dır.
* `calisma_alanlari` her zaman `list[str]`, tekilleştirilmiş (harf büyüklüğü
  duyarsız), sırası korunmuş ve **kanonik** (İngilizce) biçimdedir.

### 5.1 Normalizasyon sözlüğü

`cleaner.py` içinde 40+ kanonik alan ve ~250 yazım varyantı var:

| Girdi | Çıktı |
|---|---|
| `ML`, `machine learning`, `Makine Öğrenmesi` | `Machine Learning` |
| `AI`, `Yapay Zeka` | `Artificial Intelligence` |
| `NLP`, `Doğal Dil İşleme` | `Natural Language Processing` |
| `Bilgisayar Ağları`, `computer networking` | `Computer Networks` |
| `Siber Güvenlik`, `security` | `Cybersecurity` |
| `Advanced Vision and Imaging` (OpenAlex konusu) | `Computer Vision` |

İki katmanlı eşleşme: önce tam sözlük (`_ALAN_VARYANTLARI`), sonra anahtar
kelime kuralları (`_KELIME_KURALLARI`, çoğul eklerine toleranslı). Hiçbiri
uymazsa alan **silinmez**, temizlenmiş haliyle korunur.

### 5.2 Okuma raporu örneği

Hatalı satırlar atlanır, nedeni ve satır numarası basılır:

```
=== VERİ YÜKLEME RAPORU ===
Dosya   : ...\akademisyenler.csv
Biçim   : CSV
Okunan  : 120 kayıt
Geçerli : 117
Atlanan : 3
Hatalar (3):
  - satır 7: 'ad' alanı boş | {'ad': '', 'birim': '...'}
  - satır 22: 'calisma_alanlari' alanı boş | {'ad': 'Mehmet Kaya', ...}
  - satır 45: 'birim' (üniversite/bölüm) alanı boş | {'ad': 'Elif Şahin', ...}
```

---

## 6. Teknik notlar ve sınırlamalar

* **Nazik kazıma:** istekler arası 1.5 sn bekleme, 5xx/429'da üstel geri
  çekilme, `robots.txt` denetimi, `Retry-After` desteği.
* **Dayanıklılık:** her site ayrı `try/except` ile korunur; tek site hatası
  47 sitelik turu durdurmaz.
* **URL'ler şablon:** `site_configs.py` içindeki adresler bölüm ana
  sayfalarıdır ve `dogrulandi=False` olarak işaretlidir. `check-sites`
  komutuyla doğrulanmalı, ardından gerçek kadro sayfası yazılmalıdır.
* **OpenAlex kotası:** anahtarsız kullanımda günlük ortak kota vardır.
  İstersen `OPENALEX_MAILTO` / `OPENALEX_API_KEY` ortam değişkenleri
  tanımlanabilir. Buraya **akademisyenlerin e-postaları yazılmamalıdır**;
  alan yalnızca projenin kendi iletişim adresi içindir.
* **CS filtresi:** yazar sorgusuna `topics.field.id:17` (Computer Science)
  koşulu eklenir; böylece üniversitenin tüm bölümleri değil, yalnızca
  bilgisayar bilimleri alanında konusu olan yazarlar gelir. Bu, "en çok
  yayın yapan 200 akademisyen" tuzağını önler.
* **Konu adları:** OpenAlex'in konu taksonomisi çok spesifiktir
  ("Advanced Vision and Imaging" gibi). `cleaner.py` bu etiketleri anahtar
  kelime kurallarıyla "Computer Vision" gibi standart alanlara indirger;
  eşleşmeyenler olduğu gibi korunur (veri kaybı olmaz).
* **CSV ve Excel:** CSV `,` ayraçlı ve `utf-8-sig` kodlamalı yazılır; Excel'de
  doğrudan açılır, Türkçe karakterler bozulmaz. Alanlar `;` ile ayrıldığı
  için `pandas.read_csv` ile okurken varsayılan ayarlar yeterlidir.
* **Tekilleştirme:** önce `(ad, birim)` tam eşleşmesi, sonra aynı üniversite
  ve soyadı içinde baş harf toleranslı bulanık eşleşme (ör.
  "A. Aydın Alatan" ≡ "Aydın Alatan"). Farklı üniversiteler asla birleşmez.

---

## 7. Yol haritası

- [x] 1. modül — OpenAlex + üniversite kazıyıcıları, 47 site, testler
- [x] 2. modül — `cleaner.py`: normalizasyon sözlüğü, dedupe, birleştirme,
      unvan standartlaştırma
- [x] 3. modül — `exporter.py`: `akademisyenler.json` + `akademisyenler.csv`
      (`calisma_alanlari` CSV'de `;` ile ayrılmış tek metin)
- [x] 4. modül — `data_loader.py`: uzantıya göre otomatik okuma, satır bazlı
      hata raporu, `Akademisyen` nesnesi üretimi
- [ ] Ekstra — 47 sitenin URL/seçicilerinin doğrulanması, 40+ üniversiteden
      gerçek veri toplanması
- [ ] Ekstra — `Akademisyen` sınıfının ekip arkadaşının sürümüyle değiştirilmesi
