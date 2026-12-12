# Akademik Uzmanlık Ağı

BTÜ Bilgisayar Mühendisliği 2026–2027 Python Programlama dönem projesi.
Türkiye'deki Bilgisayar Mühendisliği bölümlerindeki akademisyenlerin çalışma
alanları OpenAlex'ten ve bölüm web sayfalarından toplanır, temizlenir ve kendi
yazdığımız `Graf` sınıfıyla dört graf olarak modellenir. Komut satırı menüsü
10 sorgunun tamamına, performans ölçümüne ve çizimlere erişim sağlar.

## Hızlı başlangıç

```bash
pip install -r requirements.txt
python uygulama.py          # menü: 10 sorgu, performans, çizimler
python demo.py data/processed/akademisyenler.json   # dört graf + sorgu 1-5 özeti
python performans.py        # (a) tüm çiftler / (b) ters indeks / (c) AkademikAg süreleri
python -m pytest -q         # bütün testler
```

Hazır veri `data/processed/akademisyenler.json` ve `.csv` dosyalarındadır;
veriyi baştan üretmek için bkz. [3. Kullanım](#3-kullanım).

## Klasörler ve görev dağılımı

| Bölüm | Dosyalar | Sorumlu |
|---|---|---|
| Veri toplama, temizleme, dışa aktarma, okuma | `scrapers/`, `cleaner.py`, `exporter.py`, `data_loader.py`, `main.py`, `config.py` | Berra Özerol |
| OOP sınıfları, `Graf` veri yapısı, dört graf, sorgu 1–5 | `models/`, `graf/graf.py`, `graf/akademik_ag.py`, `graf/sorgular.py`, `demo.py` | Ömer Güneş |
| Sorgu 6–10, performans, görselleştirme, menü | `graf/ileri_sorgular.py`, `performans.py`, `gorsellestirme.py`, `uygulama.py` | Semih Erdoğan |
| Testler | `tests/` | herkes kendi bölümü için |
| Çıktılar ve rapor malzemesi | `ciktilar/`, `rapor/` | — |

> **Etik kural:** yalnızca `ad`, `unvan`, `birim`, `calisma_alanlari`
> toplanır. E-posta, telefon, ofis numarası ve fotoğraf URL'si **hiçbir
> aşamada** toplanmaz, kaydedilmez, loglanmaz.

Aşağıdaki 1–7. bölümler veri katmanını, 8. bölüm ileri sorguları, performansı,
görselleştirmeyi ve menüyü anlatır.

---

## 1. Mimari

```
python_odev/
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

Üç katmanlı eşleşme: önce tam sözlük (`_ALAN_VARYANTLARI` ve gerçek veride
görülen OpenAlex konuları için `_OPENALEX_KONU_ESLEME`), sonra anahtar
kelime kuralları (`_KELIME_KURALLARI`; kalıp kök olarak yazılır ve
"-s, -y, -ing, -ic" gibi ekleri kabul eder: "cryptograph" → "Cryptography",
"topic model" → "Topic Modeling"). Hiçbiri uymazsa alan **silinmez**,
temizlenmiş haliyle korunur. Hiçbir alanı ayırt etmeyen genel OpenAlex
konuları ("Computer Science and Engineering" gibi, `_GENEL_KONULAR`) alan
sayılmaz. Gerçek veride sonuç: 4.496 akademisyen, 45 alan.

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
  ("Advanced Vision and Imaging" gibi). `cleaner.py` bu etiketleri sözlük ve
  anahtar kelime kurallarıyla "Computer Vision" gibi standart alanlara
  indirger; eşleşmeyenler olduğu gibi korunur (veri kaybı olmaz).
* **Kapsam:** OpenAlex, kurumda bilgisayar bilimi konulu yayını olan bütün
  yazarları döndürür; bunlar yalnızca Bilgisayar Mühendisliği kadrosu
  değildir (başka bölümlerden hocalar ve öğrenciler de olabilir). Her
  üniversiteden en fazla 100 yazar alınmıştır (`--limit 100`).
* **Ad düzeltme:** OpenAlex'ten bozuk gelen adlar temizlenir: Kiril/Yunan
  harfleri ("Emіn" → "Emin"), birleşik işaretler ("Sülog̃lu" → "Süloğlu"),
  yalnızca soyadı büyük yazılmış adlar ("Abdullah AKGÜN" → "Abdullah Akgün"),
  büyük harften yanlış küçültülmüş ı'lar (ünlü uyumuna göre: "Değırmencı" →
  "Değirmenci") ve veri setinde ı/i farkıyla birden çok yazılmış kelimeler
  (çoğunluk yazımı seçilir). Tek kelimelik adlar (ör. HTML kalıntısı "Ouml")
  elenir.
* **CSV ve Excel:** CSV `,` ayraçlı ve `utf-8-sig` kodlamalı yazılır; Excel'de
  doğrudan açılır, Türkçe karakterler bozulmaz. Alanlar `;` ile ayrıldığı
  için `pandas.read_csv` ile okurken varsayılan ayarlar yeterlidir.
* **Tekilleştirme:** önce `(ad, birim)` tam eşleşmesi, sonra aynı üniversite
  ve soyadı içinde baş harf toleranslı bulanık eşleşme (ör.
  "A. Aydın Alatan" ≡ "Aydın Alatan"). Farklı üniversitelerdeki kayıtlar
  yalnızca ad **ve** alan kümesi birebir aynıysa birleşir: OpenAlex aynı
  yazar profilini bağlı olduğu her kurumda listeler. Bu durumda alfabetik
  ilk üniversite tutulur. Alanları farklı olan aynı adlı kişiler ayrı kalır.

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

---

## 8. Analiz, görselleştirme ve menü (3. kişi)

Bu bölüm veri ve graf katmanlarının üzerine kurulan kısmı anlatır: ileri
sorgular (6–10), performans karşılaştırması, NetworkX + Matplotlib çizimleri
ve bütün sorgulara erişilen komut satırı menüsü. Bu modüller veri ve graf
katmanındaki dosyaları değiştirmez; yalnızca onların fonksiyonlarını çağırır.

### 8.1 Dosyalar

```
├── uygulama.py              # komut satırı menüsü (ödev 4.6) — programın giriş noktası
├── graf/ileri_sorgular.py   # sorgu 6–10 (ödev 4.2)
├── performans.py            # tüm çiftler vs ters indeks süre ölçümü (ödev 4.4)
├── gorsellestirme.py        # genel ağ + yakın çevre çizimleri (ödev 4.5)
├── ciktilar/                # üretilen tablo, CSV ve PNG'ler (rapora girer)
└── tests/
    ├── test_ileri_sorgular.py        # sorgu 6–10 birim testleri
    ├── test_ileri_sorgular_capraz.py # sorgu 6–10, rastgele veride kaba kuvvetle karşılaştırma
    ├── test_performans.py            # iki yöntemin aynı sonucu vermesi, ölçüm, çıktılar
    ├── test_gorsellestirme.py        # alt graf seçimi, yerleşim, PNG çıktısı
    ├── test_uygulama.py              # menü: her seçenek, hatalı girdi, rastgele girdi
    └── test_gercek_veri.py           # gerçek veride ödev şartları (veri yoksa atlanır)
```

Ek bağımlılıklar (`requirements.txt` içinde): `matplotlib`, `networkx` ve
NetworkX'in büyük graflarda yerleşim için kullandığı `scipy`.

### 8.2 Menü (`uygulama.py`)

```bash
python uygulama.py                     # data/processed/akademisyenler.json varsa onu, yoksa örnek veriyi yükler
python uygulama.py --dosya veri.csv    # başka bir JSON/CSV dosyası
python uygulama.py --acma              # çizimleri kaydet ama otomatik açma
```

Menü kodları ödevdeki sorgu numaralarıyla aynıdır:

| Kod | İşlem | Kullanılan fonksiyon |
|---|---|---|
| `1a` `1b` `1c` | Alandaki akademisyenler / akademisyenin alanları / üniversitedeki akademisyenler | `graf/sorgular.py` |
| `2` | İki akademisyen arasındaki en kısa yol (BFS) | `en_kisa_yol` |
| `3` | En çok alanlı akademisyenler, en kalabalık alanlar (derece) | `en_cok_alanli_akademisyenler`, `en_kalabalik_alanlar` |
| `4` | Benzerlik grafındaki bağlantılı bileşenler | `baglantili_bilesenler` |
| `5` | Bir akademisyene en benzer akademisyenler (Jaccard) | `benzer_akademisyenler` |
| `6` | Üniversitelerin en güçlü 5 alanı | `universitenin_guclu_alanlari` |
| `7` | Alan profili birbirine benzeyen üniversite çiftleri | `benzer_universiteler` |
| `8` | Farklı üniversitelerden en benzer akademisyen çiftleri | `isbirligi_onerileri` |
| `9` | Yalnızca 1–2 üniversitede çalışılan alanlar (eşik sorulur, varsayılan 2; hiç yoksa en nadir 5 alan gösterilir) | `nadir_alanlar` |
| `10` | Danışman önerisi (isteğe bağlı üniversite filtresi) | `danisman_onerisi` |
| `p` | Performans karşılaştırması (yüklü veri ya da sentetik veri) | `performans.olcum_yap` |
| `g` | Dört graftan birinin genel çizimi | `gorsellestirme.genel_ag` |
| `c` | Akademisyen / alan / üniversite çevresi çizimi | `akademisyen_cevresi`, `alan_cevresi`, `universite_cevresi` |
| `o` | Veri ve dört grafın düğüm/kenar özeti | `AkademikAg.ozet` |
| `0` | Çıkış | |

Hatalı girdide program çökmez:

* **Bulunamayan ad:** en yakın adlar önerilir ("Bunu mu demek istediniz:
  Selin Çelik? (E/H)"). Türkçe harf farkı (`selin celik`), kısmi ad (`ankara`)
  ve bilinen kısaltmalar (`ODTÜ`, `metu`, `boun`, `itu`) tanınır.
* **Aynı adda birden çok akademisyen:** üniversitesiyle listelenir, numarayla seçilir.
* **Alan adları:** kısaltma ve Türkçe ad kabul edilir (`ML`, `robotik`,
  `derin öğrenme`); 1. kişinin normalizasyon sözlüğü kullanılır.
* **Sayılar:** sayı yerine yazı ya da sınır dışı değer girilirse soru tekrarlanır.
* **Ctrl+C** o anki işlemi iptal edip menüye döner; **Ctrl+Z / Ctrl+D**
  (girdi sonu) programı düzgünce kapatır. Beklenmeyen bir hata olsa bile
  mesaj gösterilir ve menü açık kalır.

### 8.3 İleri sorgular (`graf/ileri_sorgular.py`)

| Sorgu | Yöntem | Karmaşıklık |
|---|---|---|
| 6 — Güçlü alanlar | Üniversite–Alan grafında üniversitenin komşuları, kenar ağırlığına (akademisyen sayısı) göre ilk k | O(d log k) |
| 7 — Benzer üniversiteler | Her üniversitenin alan profili (alan → akademisyen sayısı) vektörü; çiftler arasında kosinüs benzerliği | O(U² · m) |
| 8 — İşbirliği önerisi | Benzerlik grafının kenarları gezilir, aynı üniversitedeki ve aynı adlı çiftler atlanır, en iyi k çift min-heap'te tutulur | O(E log k) |
| 9 — Nadir alanlar | Üniversite–Alan grafında alanın derecesi = çalışıldığı üniversite sayısı | O(m log m) |
| 10 — Danışman önerisi | İlgi alanları alanlara çevrilir; ters indeksle (alanın komşuları) adaylar bulunur, Jaccard skoruyla sıralanır | O(Σ d + c log k) |

Sorgu 8, adı aynı olan iki kişiyi eşleştirmez: OpenAlex aynı akademisyeni
birden çok kurumda listeleyebildiği için bu çift büyük olasılıkla aynı
kişidir. (Ad ve alanları birebir aynı olanlar temizlemede birleştirilir;
gerçek veride alanları farklı 18 ad hâlâ tekrar ediyor.)

### 8.4 Performans (`performans.py`)

```bash
python performans.py                          # gerçek veri varsa onu, yoksa sentetik veriyi kullanır
python performans.py --sentetik --sentetik-n 3000
python performans.py --boyutlar 100 500 1000 --tekrar 5
```

Benzerlik iki yöntemle hesaplanır: (a) bütün çiftler karşılaştırılır,
(b) `alan → akademisyenler` ters indeksiyle yalnızca en az bir ortak alanı
olan çiftlere bakılır. Süreler `time.perf_counter` ile ölçülür. Her ölçüm 3
kez yapılıp en kısası alınır; ölçüm sırasında çöp toplayıcı kapatılır. İki
yöntemin sonucu her boyutta karşılaştırılır; farklıysa program hata verir.
Ayrıca (c) projenin asıl kullandığı `AkademikAg._benzerlik_grafi` aynı
örneklemde ölçülür ve kurduğu kenar sayısı (a)/(b) ile karşılaştırılır.
Çıktılar: `ciktilar/performans.md` (rapor tablosu), `performans.csv`,
`performans.png`.

Gerçek veride (4.496 akademisyen, 47 üniversite) ters indeks **yaklaşık 3,7 kat**
hızlıdır: çiftlerin %88'inin hiç ortak alanı yoktur ve (b) bunlara hiç bakmaz.

### 8.5 Görselleştirme (`gorsellestirme.py`)

Her çizim iki adımdır: önce neyin çizileceği bir NetworkX grafı olarak seçilir,
sonra Matplotlib ile PNG'ye kaydedilir (`ciktilar/`).

```python
import gorsellestirme as gz
gz.ciz(gz.genel_ag(ag, "benzerlik"))                 # genel görünüm, düğüm boyutu = derece
gz.ciz(gz.akademisyen_cevresi(ag, "Sinan Kalkan"))    # alanları + en benzer 12 kişi
gz.ciz(gz.alan_cevresi(ag, "Deep Learning"))          # alandaki kişiler + ilişkili alanlar
gz.ciz(gz.universite_cevresi(ag, "Bilkent Üniversitesi"))  # güçlü alanlar + benzer üniversiteler
```

* **Genel görünüm:** 500'den fazla düğümde, önce alanlar yerleştirilir,
  akademisyenler alanlarının ortalama konumuna konur (O(n); `spring_layout`
  binlerce düğümde dakikalar sürer). Ağırlıklı graflarda en güçlü 6.000 kenar
  çizilir. Bağlantısız küçük parçalar ana kümenin altına dizilir.
* **Yakın çevre:** merkez ortada, birinci halkada alanları, ikinci halkada
  benzer kişiler ya da üniversiteler bulunur. Yüzlerce düğümlü bir grafiği
  tek resimde okumak zor olduğu için asıl inceleme bu çizimlerle yapılır.

### 8.6 Testler

```bash
python -m pytest -q
```

Bu bölümün dosyaları için 276 test vardır (projenin tamamında 457):

* Sorgu 6–10, rastgele üretilmiş 5 veri setinde **kaba kuvvetle**
  (bütün çiftler, döngüyle) hesaplanan sonuçlarla karşılaştırılır.
* İki benzerlik yöntemi, Python `set` işlemleriyle hesaplanan referansla ve
  2. kişinin benzerlik grafındaki ağırlıklarla birebir aynı çıkmalıdır.
* Menü, her seçenek için doğru ve hatalı girdilerle uçtan uca çalıştırılır;
  ayrıca 40 farklı rastgele girdi dizisinin hiçbiri programı çökertmemelidir.
* `test_gercek_veri.py`, toplanan veride en az 30 üniversite olduğunu, kişisel
  veri bulunmadığını ve menünün gerçek veride çalıştığını doğrular.
