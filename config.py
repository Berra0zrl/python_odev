"""Akademik Uzmanlık Ağı - proje geneli yapılandırma sabitleri.

Bu modül yalnızca sabitleri ve küçük yardımcı fonksiyonları barındırır.
Bilinçli olarak başka bir proje modülünü import etmez; böylece tüm
katmanlar (scrapers, cleaner, exporter, data_loader) buradan beslenir ve
döngüsel bağımlılık oluşmaz.

Kullanım::

    from config import ALLOWED_FIELDS, FINAL_JSON_PATH, setup_logging

    setup_logging()
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# 1) Dosya sistemi
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
LOG_DIR = BASE_DIR / "logs"

#: 1. modülün ürettiği ham kayıtlar (kaynak ayırmadan birleşik liste)
RAW_RECORDS_PATH = RAW_DATA_DIR / "raw_kayitlar.json"

#: 2-3. modülün ürettiği nihai, diğer ekip arkadaşlarına verilecek dosyalar
FINAL_JSON_PATH = PROCESSED_DATA_DIR / "akademisyenler.json"
FINAL_CSV_PATH = PROCESSED_DATA_DIR / "akademisyenler.csv"

# ---------------------------------------------------------------------------
# 2) Veri sözleşmesi (projenin en kritik kuralı)
# ---------------------------------------------------------------------------
#: Dışa aktarılan ve uygulamaya giren TEK izinli alanlar. Bunun dışında
#: hiçbir anahtar (e-posta, telefon, ofis, fotoğraf, OpenAlex ID ...) yok.
ALLOWED_FIELDS = ("ad", "unvan", "birim", "calisma_alanlari")

#: `data_loader` bu alanlardan biri boşsa kaydı geçersiz sayar.
#: `unvan` bilinçli olarak listede yok: OpenAlex akademik unvan vermez,
#: unvan bilgisi üniversite sayfalarından gelir ve birleştirme adımında
#: boş kalabilir.
REQUIRED_FIELDS = ("ad", "birim", "calisma_alanlari")
OPTIONAL_FIELDS = ("unvan",)

#: `birim` alanında üniversite ve bölümü ayıran standart ayraç.
#: Graf katmanı isterse bu ayraçtan üniversite/bölüm ayrımını yapabilir.
BIRIM_AYRACI = " - "
VARSAYILAN_BOLUM = "Bilgisayar Mühendisliği"

# ---------------------------------------------------------------------------
# 3) HTTP / kazıma davranışı (nazik istemci ayarları)
# ---------------------------------------------------------------------------
REQUEST_TIMEOUT = 20  # saniye
REQUEST_DELAY = 1.5  # iki istek arası minimum bekleme (saniye)
MAX_RETRIES = 3
BACKOFF_FACTOR = 2.0  # başarısız denemede bekleme katlanarak artar
MAX_BACKOFF = 30  # saniye, üst sınır
USER_AGENT = (
    "AkademikUzmanlikAgi/1.0 (lisans donem projesi; "
    "yalnizca kamuya acik akademik kadro bilgisi; iletisim: proje ekibi)"
)
ROBOTS_CHECK = True  # robots.txt'e uy; izin yoksa siteyi atla

# ---------------------------------------------------------------------------
# 4) OpenAlex API
# ---------------------------------------------------------------------------
OPENALEX_BASE_URL = "https://api.openalex.org"
OPENALEX_PER_PAGE = 200  # API'nin izin verdiği üst sınır
OPENALEX_MAX_PAGES = 5  # üniversite başına en fazla 1000 yazar
OPENALEX_REQUEST_DELAY = 0.35  # OpenAlex 10 istek/sn'ye izin verir
OPENALEX_TOPIC_LIMIT = 5  # akademisyen başına en fazla çalışma alanı
OPENALEX_TOPIC_FIELD = "Computer Science"  # topics[].field.display_name
OPENALEX_CS_FIELD_ID = "17"  # OpenAlex "Computer Science" alan kimliği
OPENALEX_CONCEPT_NAME = "Computer science"  # x_concepts yedeği
OPENALEX_MIN_CONCEPT_SCORE = 0.4

#: OpenAlex "polite pool" için projenin kendi iletişim adresi kullanılabilir.
#: ÖNEMLİ: Buraya asla bir akademisyenin e-postası yazılmamalıdır; bu
#: yalnızca API'ye nazik istemci olduğumuzu bildiren proje adresidir.
OPENALEX_MAILTO = os.getenv("OPENALEX_MAILTO", "").strip()
OPENALEX_API_KEY = os.getenv("OPENALEX_API_KEY", "").strip()  # opsiyonel


def ensure_directories() -> None:
    """Veri ve log klasörlerini (yoksa) oluşturur.

    Import sırasında yan etki yaratmamak için açıkça çağrılır.
    """
    for dizin in (RAW_DATA_DIR, PROCESSED_DATA_DIR, LOG_DIR):
        dizin.mkdir(parents=True, exist_ok=True)


def setup_logging(verbose: bool = False) -> None:
    """Konsol + dosya olarak ortak log formatını kurar.

    Args:
        verbose: True ise DEBUG seviyesinde log basar.
    """
    ensure_directories()
    seviye = logging.DEBUG if verbose else logging.INFO
    format_ = "%(asctime)s | %(levelname)-8s | %(name)-28s | %(message)s"

    kok = logging.getLogger()
    kok.setLevel(seviye)
    for eski in list(kok.handlers):  # tekrar çağrılırsa çift log olmasın
        kok.removeHandler(eski)

    konsol = logging.StreamHandler()
    konsol.setLevel(seviye)
    konsol.setFormatter(logging.Formatter(format_))

    dosya = logging.FileHandler(LOG_DIR / "calisma.log", encoding="utf-8")
    dosya.setLevel(logging.DEBUG)
    dosya.setFormatter(logging.Formatter(format_))

    kok.addHandler(konsol)
    kok.addHandler(dosya)

    # Üçüncü parti kütüphanelerin gürültüsünü azalt
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("charset_normalizer").setLevel(logging.WARNING)
