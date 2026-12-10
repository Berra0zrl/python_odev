"""Üniversite kadro sayfası ayrıştırıcısının testleri (çevrimdışı).

Testler `tests/fixtures/` altındaki gerçekçi HTML dosyalarını kullanır.
İçlerinde bilinçli olarak e-posta/telefon ve adı boş bir kart bulunur;
ayrıştırıcı bunları kayda geçirmemelidir.
"""

from __future__ import annotations

import json
from pathlib import Path

from scrapers.site_configs import UNIVERSITY_SITES, UniversitySite, site_bul
from scrapers.university_scraper import UniversityScraper

FIXTURES = Path(__file__).parent / "fixtures"


def _kaziyici() -> UniversityScraper:
    return UniversityScraper(delay=0, check_robots=False)


def _kart_sitesi() -> UniversitySite:
    """Fixture'daki kart yapısına uygun CSS seçicileri."""
    return UniversitySite(
        universite="Test Üniversitesi",
        openalex_adi="Test University",
        kadro_url="https://ornek.test/kadro",
        seciciler={
            "kart": "article.akademisyen-karti",
            "ad": "h3.ad",
            "alanlar": "p.alanlar",
        },
    )


def _metin_sitesi() -> UniversitySite:
    """Seçici tanımlanmamış site: heuristic metin stratejisi kullanılır."""
    return UniversitySite(
        universite="Test Üniversitesi",
        openalex_adi="Test University",
        kadro_url="https://ornek.test/kadro",
    )


# ---------------------------------------------------------------------------
# Strateji 1: kartlar
# ---------------------------------------------------------------------------
def test_kart_stratejisi_kayitlari_cikarir() -> None:
    html = (FIXTURES / "kadro_kart.html").read_text(encoding="utf-8")
    kayitlar = _kaziyici().parse_html(html, _kart_sitesi())

    # 5 karttan biri adsız (kasıtlı hata) -> 4 geçerli kayıt
    assert len(kayitlar) == 4
    assert [k["ad"] for k in kayitlar] == [
        "Ayşe Demir",
        "Mehmet Kaya",
        "Elif Şahin",
        "Burak Yıldız",
    ]
    assert kayitlar[0]["unvan"] == "Prof. Dr."
    assert kayitlar[1]["unvan"] == "Doç. Dr."
    assert kayitlar[2]["unvan"] == "Dr. Öğr. Üyesi"
    assert kayitlar[3]["unvan"] == "Arş. Gör."


def test_kart_stratejisi_alanlari_ayirir() -> None:
    html = (FIXTURES / "kadro_kart.html").read_text(encoding="utf-8")
    kayitlar = _kaziyici().parse_html(html, _kart_sitesi())

    assert kayitlar[0]["calisma_alanlari"] == [
        "Makine Öğrenmesi",
        "Doğal Dil İşleme",
        "Yapay Zeka",
    ]
    # Alanı olmayan akademisyen ham aşamada korunur (birleştirmede doldurulur)
    assert kayitlar[2]["calisma_alanlari"] == []


def test_kart_stratejisi_birimi_standart_yazar() -> None:
    html = (FIXTURES / "kadro_kart.html").read_text(encoding="utf-8")
    kayitlar = _kaziyici().parse_html(html, _kart_sitesi())
    assert kayitlar[0]["birim"] == "Test Üniversitesi - Bilgisayar Mühendisliği"


# ---------------------------------------------------------------------------
# Strateji 2: metin (heuristic)
# ---------------------------------------------------------------------------
def test_metin_stratejisi_kayitlari_cikarir() -> None:
    html = (FIXTURES / "kadro_metin.html").read_text(encoding="utf-8")
    kayitlar = _kaziyici().parse_html(html, _metin_sitesi())

    assert [k["ad"] for k in kayitlar] == ["Zeynep Arslan", "Ali Vural", "Nermin Çetin"]
    assert [k["unvan"] for k in kayitlar] == ["Prof. Dr.", "Doç. Dr.", "Dr. Öğr. Üyesi"]
    assert len(kayitlar[0]["calisma_alanlari"]) == 3
    assert kayitlar[1]["calisma_alanlari"] == ["Bulut Bilişim", "Dağıtık Sistemler"]
    assert kayitlar[2]["calisma_alanlari"] == ["Bilgisayar Görüsü"]


# ---------------------------------------------------------------------------
# Etik ve dayanıklılık
# ---------------------------------------------------------------------------
def test_kayitlarda_kisisel_veri_yok() -> None:
    """Üretilen kayıtların hiçbirinde e-posta/telefon bulunmamalı."""
    html = (FIXTURES / "kadro_kart.html").read_text(encoding="utf-8")
    kayitlar = _kaziyici().parse_html(html, _kart_sitesi())
    metin = json.dumps(kayitlar, ensure_ascii=False)

    assert "@" not in metin
    assert "0312" not in metin
    assert "0212" not in metin
    assert all(set(k) == {"ad", "unvan", "birim", "calisma_alanlari"} for k in kayitlar)


def test_bos_html_bos_liste_dondurur() -> None:
    assert _kaziyici().parse_html("", _kart_sitesi()) == []
    assert _kaziyici().parse_html("   ", _metin_sitesi()) == []


def test_gecersiz_secici_cokme_yerine_metin_stratejisine_duser() -> None:
    """Bozuk CSS seçicisi tüm kazımayı durdurmamalı."""
    site = UniversitySite(
        universite="Test Üniversitesi",
        openalex_adi="Test University",
        kadro_url="https://ornek.test/kadro",
        seciciler={"kart": "article[[[", "ad": "h3.ad"},
    )
    html = (FIXTURES / "kadro_metin.html").read_text(encoding="utf-8")
    kayitlar = _kaziyici().parse_html(html, site)
    assert isinstance(kayitlar, list)
    assert len(kayitlar) >= 1


def test_ayni_kisi_iki_kez_eklenmez() -> None:
    """Aynı sayfada tekrar eden kayıt tekilleştirilmeli."""
    html = """
    <html><body><div class="icerik">
      <p>Prof. Dr. Ayşe Demir</p>
      <p>Çalışma Alanları: Yapay Zeka</p>
      <p>Prof. Dr. Ayşe Demir</p>
      <p>Çalışma Alanları: Makine Öğrenmesi</p>
    </div></body></html>
    """
    kayitlar = _kaziyici().parse_html(html, _metin_sitesi())
    assert len(kayitlar) == 1
    assert kayitlar[0]["ad"] == "Ayşe Demir"


# ---------------------------------------------------------------------------
# Site yapılandırması
# ---------------------------------------------------------------------------
def test_en_az_30_universite_yapilandirilmis() -> None:
    """Proje gereksinimi: en az 30 farklı üniversite."""
    assert len(UNIVERSITY_SITES) >= 30
    assert len({site.universite for site in UNIVERSITY_SITES}) == len(UNIVERSITY_SITES)


def test_site_bul_kisaltma_ve_turkce_karakter_toleransi() -> None:
    assert site_bul("ODTÜ") is not None
    assert site_bul("ODTÜ").universite == "Orta Doğu Teknik Üniversitesi"
    assert site_bul("odtu").universite == "Orta Doğu Teknik Üniversitesi"
    assert site_bul("bilkent").universite == "Bilkent Üniversitesi"
    assert site_bul("olmayan universite") is None
