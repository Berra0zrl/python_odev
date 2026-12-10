"""Üniversite kadro sayfaları için yapılandırma listesi (tek doğruluk kaynağı).

Neden ayrı dosya?
-----------------
30+ üniversitenin sayfa yapısı birbirinden farklı. Her site için ayrı kod
yazmak yerine **veri odaklı** bir yaklaşım izliyoruz: her üniversite bir
`UniversitySite` kaydıdır. Yeni üniversite eklemek = listeye bir satır
eklemek. Bu, projenin "modülerlik" beklentisinin somut karşılığıdır.

ÖNEMLİ - URL'ler şablon niteliğindedir
--------------------------------------
Aşağıdaki adresler bölüm ana sayfalarıdır ve tarayıcıda doğrulanmalıdır::

    python main.py check-sites

komutu her siteyi tek tek deneyip HTTP durumunu ve sayfadan kaç aday
akademisyen çıkarılabildiğini raporlar. Doğrulanan siteler için:

1. `kadro_url` alanını doğrudan akademik kadro sayfasıyla değiştirin,
2. `dogrulandi=True` yapın,
3. Sayfa JavaScript ile basılıyorsa `yontem="dinamik"` seçin,
4. Sayfaya özel CSS seçicileri `seciciler` sözlüğüne yazın (aşağıdaki örnek).

`seciciler` örneği::

    seciciler={
        "kart": "div.akademik-kart",   # her akademisyenin kartı
        "ad": "h3.kart-baslik",        # ad soyad (unvanla birlikte olabilir)
        "unvan": "span.unvan",         # opsiyonel: ayrı unvan alanı
        "alanlar": "p.calisma-alanlari",  # opsiyonel: alan listesi düğümü
    }

`seciciler` boş bırakılırsa kazıyıcı, sayfa metnini satır satır tarayan
heuristic moda düşer (unvan kalıplarından kişi ve alan çıkarır).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from config import VARSAYILAN_BOLUM


@dataclass(frozen=True)
class UniversitySite:
    """Bir üniversitenin kadro sayfası tanımı.

    Attributes:
        universite: Resmî Türkçe üniversite adı (veri setindeki `birim` için).
        openalex_adi: OpenAlex aramasında kullanılacak İngilizce ad.
        kadro_url: Akademik kadro sayfasının adresi.
        birim: Bölüm adı (varsayılan: Bilgisayar Mühendisliği).
        yontem: ``"statik"`` (requests) veya ``"dinamik"`` (Selenium).
        aktif: Kazıma listesine dâhil edilsin mi.
        dogrulandi: URL ve seçiciler elle kontrol edildi mi.
        seciciler: Sayfaya özel CSS seçicileri (bkz. modül docstring'i).
        notlar: Siteye dair kısa not / uyarı.
    """

    universite: str
    openalex_adi: str
    kadro_url: str
    birim: str = VARSAYILAN_BOLUM
    yontem: str = "statik"
    aktif: bool = True
    dogrulandi: bool = False
    seciciler: dict[str, str] = field(default_factory=dict)
    alan_kullan: bool = True  # False: sayfadaki alan metni güvenilmez, yalnızca unvan alınır
    notlar: str = ""


# ---------------------------------------------------------------------------
# 45 üniversite (30 zorunlu + 15 ekstra puan hedefi)
# ---------------------------------------------------------------------------
UNIVERSITY_SITES: list[UniversitySite] = [
    # --- Köklü devlet üniversiteleri -------------------------------------
    UniversitySite(
        "Orta Doğu Teknik Üniversitesi",
        "Middle East Technical University",
        "https://ceng.metu.edu.tr/en/faculty-members",
        dogrulandi=True,
        alan_kullan=False,
        notlar="Kadro sayfası doğrulandı; unvanlar İngilizce (Prof. Dr., Assoc. Prof. Dr.).",
    ),
    UniversitySite(
        "İstanbul Teknik Üniversitesi",
        "Istanbul Technical University",
        "https://bm.itu.edu.tr",
        notlar="Bilgisayar Mühendisliği; kadro listesi tek sayfada.",
    ),
    UniversitySite(
        "Boğaziçi Üniversitesi",
        "Bogazici University",
        "https://cmpe.boun.edu.tr",
        notlar="CMPE; 'People' sayfası ayrı olabilir.",
    ),
    UniversitySite(
        "Hacettepe Üniversitesi",
        "Hacettepe University",
        "https://cs.hacettepe.edu.tr",
        notlar="Bilgisayar Mühendisliği Bölümü.",
    ),
    UniversitySite(
        "Ankara Üniversitesi",
        "Ankara University",
        "https://comp.eng.ankara.edu.tr",
        notlar="Bilgisayar Mühendisliği; Türkçe kadro sayfası.",
    ),
    UniversitySite(
        "Ege Üniversitesi",
        "Ege University",
        "https://bm.ege.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Dokuz Eylül Üniversitesi",
        "Dokuz Eylul University",
        "https://ceng.deu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Gazi Üniversitesi",
        "Gazi University",
        "https://bilgisayar.gazi.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Yıldız Teknik Üniversitesi",
        "Yildiz Technical University",
        "https://bm.yildiz.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Marmara Üniversitesi",
        "Marmara University",
        "https://bilgisayar.marmara.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "İstanbul Üniversitesi-Cerrahpaşa",
        "Istanbul University-Cerrahpasa",
        "https://ceng.iuc.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Gebze Teknik Üniversitesi",
        "Gebze Technical University",
        "https://bm.gtu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "İzmir Yüksek Teknoloji Enstitüsü",
        "Izmir Institute of Technology",
        "https://ceng.iyte.edu.tr/people/",
        dogrulandi=True,
        alan_kullan=False,
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Karadeniz Teknik Üniversitesi",
        "Karadeniz Technical University",
        "https://bm.ktu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Çukurova Üniversitesi",
        "Cukurova University",
        "https://ceng.cu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Selçuk Üniversitesi",
        "Selcuk University",
        "https://bilgisayar.selcuk.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Erciyes Üniversitesi",
        "Erciyes University",
        "https://ceng.erciyes.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Anadolu Üniversitesi",
        "Anadolu University",
        "https://bm.anadolu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Süleyman Demirel Üniversitesi",
        "Suleyman Demirel University",
        "https://bm.sdu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Akdeniz Üniversitesi",
        "Akdeniz University",
        "https://ceng.akdeniz.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Eskişehir Teknik Üniversitesi",
        "Eskisehir Technical University",
        "https://ceng.eskisehir.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Sakarya Üniversitesi",
        "Sakarya University",
        "https://bm.sakarya.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Kocaeli Üniversitesi",
        "Kocaeli University",
        "https://bm.kocaeli.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Bursa Uludağ Üniversitesi",
        "Bursa Uludag University",
        "https://bm.uludag.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Konya Teknik Üniversitesi",
        "Konya Technical University",
        "https://ceng.ktun.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Eskişehir Osmangazi Üniversitesi",
        "Eskisehir Osmangazi University",
        "https://ceng.ogu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Ondokuz Mayıs Üniversitesi",
        "Ondokuz Mayis University",
        "https://bilgisayar.omu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Karabük Üniversitesi",
        "Karabuk University",
        "https://ceng.karabuk.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Muğla Sıtkı Koçman Üniversitesi",
        "Mugla Sitki Kocman University",
        "https://ceng.mu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Gaziantep Üniversitesi",
        "Gaziantep University",
        "https://ceng.gantep.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "İnönü Üniversitesi",
        "Inonu University",
        "https://ceng.inonu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Düzce Üniversitesi",
        "Duzce University",
        "https://ceng.duzce.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Fırat Üniversitesi",
        "Firat University",
        "https://ceng.firat.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Van Yüzüncü Yıl Üniversitesi",
        "Van Yuzuncu Yil University",
        "https://ceng.yyu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    # --- Vakıf üniversiteleri --------------------------------------------
    UniversitySite(
        "Bilkent Üniversitesi",
        "Bilkent University",
        "https://cs.bilkent.edu.tr",
        notlar="Kadro sayfası 'People' başlığı altında.",
    ),
    UniversitySite(
        "Koç Üniversitesi",
        "Koc University",
        "https://cs.ku.edu.tr",
        notlar="Kadro sayfası 'Faculty' başlığı altında.",
    ),
    UniversitySite(
        "Sabancı Üniversitesi",
        "Sabanci University",
        "https://cs.sabanciuniv.edu",
        notlar="Kadro sayfası 'Faculty' başlığı altında.",
    ),
    UniversitySite(
        "TOBB Ekonomi ve Teknoloji Üniversitesi",
        "TOBB University of Economics and Technology",
        "https://cs.tobbetu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Atılım Üniversitesi",
        "Atilim University",
        "https://ceng.atilim.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Çankaya Üniversitesi",
        "Cankaya University",
        "https://ceng.cankaya.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "İstanbul Bilgi Üniversitesi",
        "Istanbul Bilgi University",
        "https://cs.bilgi.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Özyeğin Üniversitesi",
        "Ozyegin University",
        "https://cs.ozyegin.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "TED Üniversitesi",
        "TED University",
        "https://ceng.tedu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Ankara Yıldırım Beyazıt Üniversitesi",
        "Ankara Yildirim Beyazit University",
        "https://ceng.aybu.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "İstanbul Medeniyet Üniversitesi",
        "Istanbul Medeniyet University",
        "https://bilgisayar.medeniyet.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Antalya Bilim Üniversitesi",
        "Antalya Bilim University",
        "https://ceng.antalya.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
    UniversitySite(
        "Bahçeşehir Üniversitesi",
        "Bahcesehir University",
        "https://ceng.bahcesehir.edu.tr",
        notlar="Bilgisayar Mühendisliği.",
    ),
]


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
#: Kullanıcıların komut satırında yazacağı yaygın kısaltmalar.
#: (Türkçe karakterler sadeleştirilmiş biçimde de aranabilir.)
KISALTMALAR: dict[str, str] = {
    "odtu": "Orta Doğu Teknik Üniversitesi",
    "itu": "İstanbul Teknik Üniversitesi",
    "boun": "Boğaziçi Üniversitesi",
    "hacettepe": "Hacettepe Üniversitesi",
    "deu": "Dokuz Eylül Üniversitesi",
    "gtu": "Gebze Teknik Üniversitesi",
    "iyte": "İzmir Yüksek Teknoloji Enstitüsü",
    "ktu": "Karadeniz Teknik Üniversitesi",
    "sdu": "Süleyman Demirel Üniversitesi",
    "ytu": "Yıldız Teknik Üniversitesi",
    "iuc": "İstanbul Üniversitesi-Cerrahpaşa",
    "tobb": "TOBB Ekonomi ve Teknoloji Üniversitesi",
    "tobb etu": "TOBB Ekonomi ve Teknoloji Üniversitesi",
    "metu": "Orta Doğu Teknik Üniversitesi",
}

#: Türkçe karakterleri ASCII karşılığına indirger (arama toleransı için).
_TR_HARF = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _sadelestir(metin: str) -> str:
    """Aramada kullanılmak üzere metni küçük harfe ve ASCII'ye indirger."""
    return " ".join((metin or "").translate(_TR_HARF).casefold().split())


def aktif_siteler() -> list[UniversitySite]:
    """Kazıma listesine dâhil edilmiş siteleri döndürür."""
    return [site for site in UNIVERSITY_SITES if site.aktif and site.kadro_url]


def site_bul(universite: str) -> UniversitySite | None:
    """Üniversite adına göre (kısmi eşleşmeyle) site kaydı bulur.

    Kısaltmalar ve Türkçe karakter farkları tolere edilir::

        site_bul("ODTÜ")  -> Orta Doğu Teknik Üniversitesi
        site_bul("odtu")  -> aynı kayıt
        site_bul("bilkent") -> Bilkent Üniversitesi
    """
    aranan = _sadelestir(universite)
    if not aranan:
        return None
    if aranan in KISALTMALAR:
        aranan = _sadelestir(KISALTMALAR[aranan])

    for site in UNIVERSITY_SITES:
        if aranan in _sadelestir(site.universite):
            return site
    for site in UNIVERSITY_SITES:  # OpenAlex adıyla da arama yapılabilsin
        if aranan in _sadelestir(site.openalex_adi):
            return site
    return None


def site_listesi_ozeti() -> str:
    """Konsola basılmak üzere kısa bir site listesi özeti üretir."""
    satirlar = []
    for sira, site in enumerate(UNIVERSITY_SITES, start=1):
        durum = "aktif" if site.aktif else "pasif"
        dogrulama = "✓" if site.dogrulandi else "?"
        satirlar.append(
            f"{sira:>2}. [{dogrulama}] {site.universite} "
            f"({site.yontem}, {durum}) -> {site.kadro_url or 'URL yok'}"
        )
    return "\n".join(satirlar)
