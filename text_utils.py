"""Ağdan bağımsız metin yardımcıları (1, 2, 3 ve 4. modüllerin ortak zemini).

Bu modül bilinçli olarak **hiçbir ağ kütüphanesi import etmez**. Kazıma
katmanı (`scrapers/`), temizleme katmanı (`cleaner.py`), dışa aktarım
(`exporter.py`) ve okuma katmanı (`data_loader.py`) aynı temizlik
kurallarını buradan kullanır. Böylece "e-posta/telefon asla kaydedilmez"
kuralı ve "yalnızca 4 alan" sözleşmesi tek bir yerde tanımlıdır.

İçerik:
    * ``temizle_metin``      : kişisel/iletişim verilerini siler
    * ``unvani_ayir``        : "Prof. Dr. Ayşe Demir" -> ("Prof. Dr.", "Ayşe Demir")
    * ``alan_listesi_temizle``: metni tekilleştirilmiş alan listesine çevirir
    * ``build_record``       : tam olarak 4 anahtarlı kayıt üretir
    * ``alanlari_metne_cevir`` / ``alanlari_metinden_ayir`` : CSV dönüşümü
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from config import ALLOWED_FIELDS, BIRIM_AYRACI, VARSAYILAN_BOLUM

# ---------------------------------------------------------------------------
# Etik filtreler: metne sızmış kişisel/iletişim verilerini siler
# ---------------------------------------------------------------------------
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(
    r"(?:(?:\+|00)?\s*90[\s.\-]?)?(?:0\s*)?\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{2}[\s.\-]?\d{2}"
)
URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
#: "E-posta:", "Tel:", "Ofis:" gibi etiketler (değeri zaten silinmiş olur)
ETIKET_RE = re.compile(
    r"\b(?:e[\s-]?posta|e[\s-]?mail|telefon|tel|faks|ofis|oda|adres)\s*[:\-]\s*",
    re.IGNORECASE,
)
#: İletişim bilgisiyle başlayan satırlar (blok hâlinde atılır)
ILETISIM_BASLANGIC_RE = re.compile(
    r"^\s*(?:e[\s-]?posta|e[\s-]?mail|telefon|tel|faks|ofis|oda|adres)\s*[:\-]",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Unvan ve kişi adı tanıma
# ---------------------------------------------------------------------------
#: Sıra ÖNEMLİDİR: en uzun/specifik unvan önce denenir.
_UNVAN_DESENLERI = (
    # İngilizce yazan siteler (ör. ODTÜ): en uzun unvan önce denenir.
    r"Assoc(?:iate)?\.?\s*Prof(?:essor)?\.?\s*Dr\.",
    r"Asst?\.?\s*Prof(?:essor)?\.?\s*Dr\.",
    r"Assistant\s+Professor",
    r"Associate\s+Professor",
    r"Prof\.?\s*Dr\.",
    r"Doç\.?\s*Dr\.",
    r"Dr\.?\s*Öğr\.?\s*Üyesi",
    r"Dr\.?\s*Arş\.?\s*Gör\.",
    r"Öğr\.?\s*Gör\.",
    r"Arş\.?\s*Gör\.",
    r"Doçent",
    r"Profesör",
    r"Dr\.",  # yalnızca "Dr." yazan kadrolar; diğer unvanlardan SONRA denenir
)
_UNVAN_ALTERNATIF = "|".join(f"(?:{desen})" for desen in _UNVAN_DESENLERI)
#: Satır başındaki unvanı yakalar (kişi kaydı başlangıcı).
UNVAN_RE = re.compile(r"^\s*(?P<unvan>" + _UNVAN_ALTERNATIF + r")", re.IGNORECASE)
#: Metnin herhangi bir yerindeki unvanı yakalar (sınır belirlemek için).
UNVAN_ARAMA_RE = re.compile(r"(?P<unvan>" + _UNVAN_ALTERNATIF + r")", re.IGNORECASE)

#: Adın parçası OLAMAYACAK kurum/rol kelimeleri (heuristic yanlış pozitifleri)
AD_DISI_KELIMELER = frozenset(
    {
        "akademik",
        "anabilim",
        "araştırma",
        "başkanı",
        "başkanlığı",
        "bilgisayar",
        "bölüm",
        "bölümü",
        "bölümü)",
        "dalı",
        "dekan",
        "dekanlık",
        "enstitü",
        "enstitüsü",
        "fakülte",
        "fakültesi",
        "iletişim",
        "kadro",
        "kadrosu",
        "mühendisliği",
        "program",
        "programı",
        "rektör",
        "üniversite",
        "üniversitesi",
        "yönetim",
        "öğrenci",
    }
)
ROL_RE = re.compile(
    r"\b(?:bölüm\s+başkan(?:ı|yardımcısı)|anabilim\s+dalı\s+başkanı|"
    r"dekan(?:\s+yardımcısı)?|müdür|rektör)\b",
    re.IGNORECASE,
)
_KELIME_RE = re.compile(
    r"^(?:[A-ZÇĞİÖŞÜ][a-zçğıöşü]+|[A-ZÇĞİÖŞÜ]{2,}|[A-ZÇĞİÖŞÜ]\.)$"
)

#: Türkçe büyük/küçük harf eşlemesi (``I`` -> ``ı``, ``İ`` -> ``i``)
_TR_KUCUK = str.maketrans({"I": "ı", "İ": "i"})


# ---------------------------------------------------------------------------
# Metin yardımcıları
# ---------------------------------------------------------------------------
def temizle_metin(metin: Any) -> str:
    """Metni tek satıra indirger ve kişisel/iletişim verilerini siler.

    Args:
        metin: Temizlenecek ham metin (None olabilir).

    Returns:
        Boşlukları sadeleştirilmiş, e-posta/telefon/URL içermeyen metin.
    """
    if metin is None:
        return ""
    metin = str(metin)
    metin = metin.replace("\xa0", " ").replace("\u200b", " ")
    metin = URL_RE.sub(" ", metin)
    metin = EMAIL_RE.sub(" ", metin)
    metin = PHONE_RE.sub(" ", metin)
    metin = ETIKET_RE.sub(" ", metin)
    metin = re.sub(r"\s+", " ", metin)
    return metin.strip(" \t\n\r-–—|•·;,:.")


def duzenle_unvan(unvan: str) -> str:
    """Unvan yazımını sadeleştirir: ``Prof.Dr.`` -> ``Prof. Dr.``.

    Not: Unvanlar nokta ile bittiği için `temizle_metin`'in sondaki noktayı
    atan temizliği burada kullanılmaz.
    """
    metin = str(unvan or "").replace("\xa0", " ").replace("\u200b", " ")
    metin = re.sub(r"\s+", " ", metin).strip()
    metin = re.sub(r"\.(?=\S)", ". ", metin)  # noktadan sonra boşluk
    return re.sub(r"\s+", " ", metin).strip(" -–—|,;:")


def unvani_ayir(metin: str) -> tuple[str, str]:
    """Metnin başındaki unvanı ayırır.

    Örnek: ``"Prof. Dr. Ayşe Demir"`` -> ``("Prof. Dr.", "Ayşe Demir")``

    Returns:
        (unvan, kalan_ad). Unvan yoksa ``("", metin)`` döner.
    """
    metin = temizle_metin(metin)
    eslesme = UNVAN_RE.match(metin)
    if not eslesme:
        return "", metin
    unvan = duzenle_unvan(eslesme.group("unvan"))
    kalan = metin[eslesme.end() :].strip(" -–—:|,.")
    return unvan, kalan


def ad_gibi_gorunuyor(metin: str) -> bool:
    """Metnin bir kişi adı olma olasılığını kaba kurallarla test eder."""
    metin = temizle_metin(metin)
    if not 3 <= len(metin) <= 70:
        return False
    if any(karakter.isdigit() for karakter in metin):
        return False
    if "@" in metin or UNVAN_RE.match(metin):
        return False

    kelimeler = metin.split()
    if not 2 <= len(kelimeler) <= 5:
        return False
    for kelime in kelimeler:
        if kelime.casefold() in AD_DISI_KELIMELER:
            return False
        if not _KELIME_RE.match(kelime):
            return False
    return True


def alan_listesi_temizle(deger: Any, *, maksimum: int = 15) -> list[str]:
    """Çalışma alanlarını listeye çevirir; boş/tekrar eden/çöp değerleri atar.

    `str` verilirse ``;``, ``,`` ve satır sonlarından bölünür. Karşılaştırma
    büyük/küçük harf duyarsızdır; sıra korunur.
    """
    if deger is None:
        return []
    if isinstance(deger, str):
        parcalar: list[Any] = re.split(r"[;,\n•·|]+", deger)
    elif isinstance(deger, (list, tuple, set, frozenset)):
        parcalar = list(deger)
    else:
        parcalar = [deger]

    sonuc: list[str] = []
    gorulen: set[str] = set()
    for parca in parcalar:
        temiz = temizle_metin(parca).strip(" .")
        if not 2 <= len(temiz) <= 80:
            continue
        if "@" in temiz or temiz.count(" ") > 6:  # cümle/iletişim değil
            continue
        anahtar = temiz.casefold()
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        sonuc.append(temiz)
        if len(sonuc) >= maksimum:
            break
    return sonuc


def birim_olustur(universite: str, bolum: str = VARSAYILAN_BOLUM) -> str:
    """``"Üniversite - Bölüm"`` biçiminde standart birim metni üretir."""
    universite = temizle_metin(universite)
    bolum = temizle_metin(bolum)
    if not universite:
        return bolum
    if not bolum or bolum.casefold() in universite.casefold():
        return universite
    return f"{universite}{BIRIM_AYRACI}{bolum}"


def build_record(
    ad: str,
    unvan: str = "",
    birim: str = "",
    calisma_alanlari: Any = None,
) -> dict[str, Any]:
    """Veri sözleşmesine uygun, tam olarak 4 anahtarlı kayıt üretir.

    Bu fonksiyon, projenin "yalnızca 4 alan" kuralının kod üzerindeki
    garantisidir: dönen sözlüğe başka bir anahtar eklenemez.
    """
    kayit = {
        "ad": temizle_metin(ad),
        "unvan": duzenle_unvan(unvan),
        "birim": temizle_metin(birim),
        "calisma_alanlari": alan_listesi_temizle(calisma_alanlari),
    }
    assert tuple(kayit) == ALLOWED_FIELDS, "Veri sözleşmesi ihlali!"
    return kayit


def iletisim_satirlarini_sil(kok: Any) -> None:
    """BeautifulSoup düğümü içindeki iletişim satırlarını siler.

    Örnek: ``<p>E-posta: ayse@ornek.edu.tr</p>`` düğümü tamamen kaldırılır;
    böylece çalışma alanı çıkarımına karışmaz.
    """
    if kok is None:
        return
    for dugum in kok.find_all(True):
        if dugum.parent is None:  # üst düğümle birlikte silinmiş olabilir
            continue
        metin = dugum.get_text(" ", strip=True)
        if metin and len(metin) < 120 and ILETISIM_BASLANGIC_RE.match(metin):
            dugum.decompose()


# ---------------------------------------------------------------------------
# Yazım / biçim yardımcıları
# ---------------------------------------------------------------------------
def baslik_bicimi(metin: str) -> str:
    """Türkçe kurallarına uygun başlık biçimi üretir.

    ``"yapay zeka"`` -> ``"Yapay Zeka"``; zaten büyük harf içeren
    kısaltmalar (``"IoT"``, ``"C++"``) olduğu gibi korunur.
    """
    metin = temizle_metin(metin)
    if not metin:
        return ""
    if metin.isupper():  # TAMAMI BÜYÜK: Türkçe küçültme ile düzelt
        metin = metin.replace("I", "ı").replace("İ", "i").lower()
    if metin == metin.lower():
        return metin.title()
    return metin


def alanlari_metne_cevir(alanlar: Iterable[Any], ayrac: str = ";") -> str:
    """Alan listesini CSV hücresi için tek metne çevirir.

    Örnek: ``["Makine Öğrenmesi", "Yapay Zeka"]`` -> ``"Makine Öğrenmesi;Yapay Zeka"``
    """
    parcalar = [temizle_metin(alan) for alan in alanlar]
    return ayrac.join(parca for parca in parcalar if parca)


def alanlari_metinden_ayir(metin: str, ayrac: str = ";") -> list[str]:
    """CSV hücresindeki alan metnini listeye çevirir (toleranslı).

    Öncelik ``;`` ve ``|`` ayraçlarındadır; hiçbiri yoksa virgül denenir.
    """
    metin = temizle_metin(metin)
    if not metin:
        return []
    if ayrac in metin or "|" in metin:
        parcalar = re.split(rf"[{re.escape(ayrac)}|]", metin)
    else:
        parcalar = metin.split(",")
    return alan_listesi_temizle(parcalar)


__all__ = [
    "EMAIL_RE",
    "PHONE_RE",
    "URL_RE",
    "ETIKET_RE",
    "ILETISIM_BASLANGIC_RE",
    "UNVAN_RE",
    "UNVAN_ARAMA_RE",
    "AD_DISI_KELIMELER",
    "ROL_RE",
    "temizle_metin",
    "duzenle_unvan",
    "unvani_ayir",
    "ad_gibi_gorunuyor",
    "alan_listesi_temizle",
    "birim_olustur",
    "build_record",
    "iletisim_satirlarini_sil",
    "baslik_bicimi",
    "alanlari_metne_cevir",
    "alanlari_metinden_ayir",
]
