"""Temel kazıyıcı ve metin temizleme yardımcılarının testleri.

Bu testler **internet erişimi gerektirmez**: sahte bir oturum nesnesi
kullanılarak yeniden deneme, hata yönetimi ve etik temizlik doğrulanır.
"""

from __future__ import annotations

import json

import pytest
import requests

from scrapers.base_scraper import (
    BaseScraper,
    alan_listesi_temizle,
    build_record,
    temizle_metin,
    unvani_ayir,
)


# ---------------------------------------------------------------------------
# Yardımcılar: sahte HTTP katmanı
# ---------------------------------------------------------------------------
class SahteYanit:
    """requests.Response yerine geçen minimal nesne."""

    def __init__(self, status_code: int = 200, text: str = "", headers: dict | None = None):
        self.status_code = status_code
        self.text = text
        self.headers = headers or {}
        self.url = "https://ornek.test/sayfa"


class SahteOturum:
    """Sırayla önceden tanımlı yanıtları döndüren sahte oturum."""

    def __init__(self, yanitlar: list):
        self.yanitlar = list(yanitlar)
        self.cagri_sayisi = 0
        self.kapandi = False

    def get(self, url, params=None, headers=None, timeout=None):
        self.cagri_sayisi += 1
        yanit = self.yanitlar[min(self.cagri_sayisi - 1, len(self.yanitlar) - 1)]
        if isinstance(yanit, Exception):
            raise yanit
        return yanit

    def close(self):
        self.kapandi = True


def _kaziyici(yanitlar: list, *, max_retries: int = 2) -> tuple[BaseScraper, SahteOturum]:
    """Test için hızlı (beklemesiz) kazıyıcı üretir."""
    kaziyici = BaseScraper(delay=0, max_retries=max_retries, check_robots=False)
    oturum = SahteOturum(yanitlar)
    kaziyici.session = oturum
    return kaziyici, oturum


# ---------------------------------------------------------------------------
# Etik temizlik / veri sözleşmesi
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "girdi, beklenmeyen",
    [
        ("Ayşe Demir ayse.demir@ornek.edu.tr", "@"),
        ("Ayşe Demir Tel: 0312 123 45 67", "0312"),
        ("Ayşe Demir https://ornek.edu.tr/ayse", "http"),
        ("Ayşe Demir E-posta: ayse@ornek.edu.tr", "E-posta"),
    ],
)
def test_kisisel_veriler_temizlenir(girdi: str, beklenmeyen: str) -> None:
    """E-posta, telefon ve URL metinden silinmeli."""
    temiz = temizle_metin(girdi)
    assert beklenmeyen not in temiz


def test_build_record_sadece_izinli_alanlari_dondurur() -> None:
    """Çıktıda tam olarak 4 anahtar olmalı; fazlası asla eklenmemeli."""
    kayit = build_record(
        ad="Prof. Dr. Ayşe Demir (Bölüm Başkanı)",
        unvan="Prof.Dr.",
        birim="Test Üniversitesi - Bilgisayar Mühendisliği",
        calisma_alanlari=["Makine Öğrenmesi", "machine learning", "Makine Öğrenmesi"],
    )
    assert tuple(kayit) == ("ad", "unvan", "birim", "calisma_alanlari")
    assert kayit["unvan"] == "Prof. Dr."
    # Tekilleştirme büyük/küçük harf duyarsız ve sıra korunur
    assert kayit["calisma_alanlari"] == ["Makine Öğrenmesi", "machine learning"]


def test_build_record_eposta_alanlara_sizmaz() -> None:
    """Çalışma alanı olarak verilen e-posta ayıklanmalı."""
    kayit = build_record(
        ad="Ayşe Demir",
        birim="Test Üniversitesi",
        calisma_alanlari=["Yapay Zeka", "ayse@ornek.edu.tr", ""],
    )
    assert kayit["calisma_alanlari"] == ["Yapay Zeka"]


def test_alan_listesi_metinden_ayirir() -> None:
    """';' ve ',' ile ayrılmış metin listeye dönüşmeli."""
    alanlar = alan_listesi_temizle("Makine Öğrenmesi; Veri Madenciliği, Yapay Zeka")
    assert alanlar == ["Makine Öğrenmesi", "Veri Madenciliği", "Yapay Zeka"]


@pytest.mark.parametrize(
    "girdi, unvan, ad",
    [
        ("Prof. Dr. Ayşe Demir", "Prof. Dr.", "Ayşe Demir"),
        ("Doç.Dr. Mehmet Kaya", "Doç. Dr.", "Mehmet Kaya"),
        ("Dr. Öğr. Üyesi Elif Şahin", "Dr. Öğr. Üyesi", "Elif Şahin"),
        ("Arş. Gör. Burak Yıldız", "Arş. Gör.", "Burak Yıldız"),
        ("Ayşe Demir", "", "Ayşe Demir"),
    ],
)
def test_unvani_ayir(girdi: str, unvan: str, ad: str) -> None:
    assert unvani_ayir(girdi) == (unvan, ad)


# ---------------------------------------------------------------------------
# HTTP davranışı
# ---------------------------------------------------------------------------
def test_basarili_istek_govdeyi_dondurur() -> None:
    kaziyici, oturum = _kaziyici([SahteYanit(200, "kadro html")])
    assert kaziyici.fetch("https://ornek.test/kadro") == "kadro html"
    assert oturum.cagri_sayisi == 1
    assert kaziyici.istek_sayisi == 1


def test_5xx_hatasinda_tekrar_dener() -> None:
    """Sunucu hatasında aynı URL yeniden denenmeli."""
    kaziyici, oturum = _kaziyici([SahteYanit(500), SahteYanit(200, "ikinci deneme")])
    assert kaziyici.fetch("https://ornek.test/kadro") == "ikinci deneme"
    assert oturum.cagri_sayisi == 2


def test_404_kalici_hatadir_tekrar_denenmez() -> None:
    """Bulunamayan sayfa için boşuna istek atılmamalı."""
    kaziyici, oturum = _kaziyici([SahteYanit(404), SahteYanit(200, "olmamalı")])
    assert kaziyici.fetch("https://ornek.test/yok") is None
    assert oturum.cagri_sayisi == 1


def test_baglanti_hatasinda_none_doner_cokmez() -> None:
    """Ağ hatası programı çökertmemeli; tüm denemeler tükenince None dönmeli."""
    kaziyici, oturum = _kaziyici(
        [requests.exceptions.ConnectionError("ağ yok"), requests.exceptions.Timeout("geç")]
    )
    assert kaziyici.fetch("https://ornek.test/kadro") is None
    assert oturum.cagri_sayisi == 2


def test_robots_izni_yoksa_istek_atilmaz() -> None:
    """robots.txt izin vermiyorsa hiç istek gönderilmemeli."""
    kaziyici, oturum = _kaziyici([SahteYanit(200, "içerik")])
    kaziyici._robots_izinli = lambda _url: False  # type: ignore[assignment]
    assert kaziyici.fetch("https://ornek.test/kadro") is None
    assert oturum.cagri_sayisi == 0


def test_429_hiz_siniri_bekleyip_dener() -> None:
    kaziyici, oturum = _kaziyici(
        [SahteYanit(429, headers={"Retry-After": "0"}), SahteYanit(200, "tamam")]
    )
    assert kaziyici.fetch("https://ornek.test/kadro") == "tamam"
    assert oturum.cagri_sayisi == 2


def test_fetch_json_bozuk_govdede_none_doner() -> None:
    kaziyici, _ = _kaziyici([SahteYanit(200, "<html>json değil</html>")])
    assert kaziyici.fetch_json("https://ornek.test/api") is None


def test_fetch_json_gecerli_govdeyi_ayristirir() -> None:
    kaziyici, _ = _kaziyici([SahteYanit(200, json.dumps({"results": [1, 2]}))])
    assert kaziyici.fetch_json("https://ornek.test/api") == {"results": [1, 2]}
