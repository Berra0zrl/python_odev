"""Tüm kazıyıcıların ortak HTTP temeli.

Bu modül yalnızca **ağ davranışını** yönetir:

* istekler arası nazik bekleme,
* üstel geri çekilme (backoff) ve tekrar deneme,
* ``robots.txt`` denetimi,
* anlaşılır loglama,
* 429/5xx/404 ayrımı.

Metin temizliği, unvan tanıma ve 4 alanlı veri sözleşmesi `text_utils`
modülüne taşındı; buradan geriye dönük uyumluluk için yeniden dışa
aktarılır (``from scrapers.base_scraper import build_record`` çalışmaya
devam eder).
"""

from __future__ import annotations

import json
import logging
import random
import time
from typing import Any, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

from config import (
    BACKOFF_FACTOR,
    MAX_BACKOFF,
    MAX_RETRIES,
    REQUEST_DELAY,
    REQUEST_TIMEOUT,
    ROBOTS_CHECK,
    USER_AGENT,
)
from text_utils import (  # noqa: F401  (geriye dönük uyumluluk için dışa aktarım)
    AD_DISI_KELIMELER,
    EMAIL_RE,
    ETIKET_RE,
    ILETISIM_BASLANGIC_RE,
    PHONE_RE,
    ROL_RE,
    UNVAN_ARAMA_RE,
    UNVAN_RE,
    URL_RE,
    ad_gibi_gorunuyor,
    alan_listesi_temizle,
    birim_olustur,
    build_record,
    duzenle_unvan,
    iletisim_satirlarini_sil,
    temizle_metin,
    unvani_ayir,
)

logger = logging.getLogger(__name__)

#: Tekrar denemenin anlamsız olduğu HTTP durum kodları.
_KALICI_HATALAR = frozenset({400, 401, 403, 404, 410, 451})


class BaseScraper:
    """HTTP isteklerini yöneten, alt sınıflarca genişletilen temel sınıf.

    Özellikler:
        * İstekler arasında ``delay`` saniye bekler (siteyi yormamak için).
        * 5xx/bağlantı hatalarında üstel geri çekilmeyle yeniden dener.
        * 404/403 gibi kalıcı hatalarda boşuna tekrar denemez.
        * ``robots.txt`` izin vermiyorsa siteyi atlar.
        * Her istek ve hata ``logging`` ile raporlanır.

    Args:
        delay: İki istek arası bekleme (saniye).
        timeout: Tek istek zaman aşımı (saniye).
        max_retries: Başarısız istek için en fazla deneme sayısı.
        user_agent: HTTP User-Agent başlığı.
        check_robots: ``robots.txt`` denetimi yapılsın mı.

    Örnek::

        with BaseScraper() as kaziyici:
            html = kaziyici.fetch("https://ornek.edu.tr/kadro")
    """

    def __init__(
        self,
        *,
        delay: float = REQUEST_DELAY,
        timeout: float = REQUEST_TIMEOUT,
        max_retries: int = MAX_RETRIES,
        user_agent: str = USER_AGENT,
        check_robots: bool = ROBOTS_CHECK,
    ) -> None:
        self.delay = max(0.0, float(delay))
        self.timeout = float(timeout)
        self.max_retries = max(1, int(max_retries))
        self.user_agent = user_agent
        self.check_robots = check_robots

        self.session = self._oturum_olustur()
        self._robots_onbellek: dict[str, Optional[RobotFileParser]] = {}
        self.istek_sayisi = 0  # istatistik: atılan toplam istek

    # ------------------------------------------------------------------ #
    # Oturum yönetimi
    # ------------------------------------------------------------------ #
    def _oturum_olustur(self) -> requests.Session:
        """Ortak başlıklara sahip bir `requests.Session` oluşturur."""
        oturum = requests.Session()
        oturum.headers.update(
            {
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
                "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
                "Connection": "keep-alive",
            }
        )
        return oturum

    def close(self) -> None:
        """HTTP oturumunu kapatır."""
        try:
            self.session.close()
        except Exception:  # oturum zaten kapalı olabilir
            logger.debug("Oturum kapatılırken önemsiz hata", exc_info=True)

    def __enter__(self) -> "BaseScraper":
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()

    # ------------------------------------------------------------------ #
    # robots.txt
    # ------------------------------------------------------------------ #
    def _robots_oku(self, kok_url: str) -> Optional[RobotFileParser]:
        """Kök URL için robots.txt kurallarını okur; hata olursa izin verir."""
        try:
            ayristirici = RobotFileParser()
            ayristirici.set_url(f"{kok_url}/robots.txt")
            ayristirici.read()
            return ayristirici
        except Exception as hata:  # ağ hatası, 5xx, zaman aşımı ...
            logger.debug("robots.txt okunamadı (%s): %s", kok_url, hata)
            return None

    def _robots_izinli(self, url: str) -> bool:
        """URL'nin robots.txt tarafından izinli olup olmadığını döndürür."""
        if not self.check_robots:
            return True
        try:
            parcali = urlparse(url)
            if parcali.scheme not in ("http", "https") or not parcali.netloc:
                return True
            kok = f"{parcali.scheme}://{parcali.netloc}"
            if kok not in self._robots_onbellek:
                self._robots_onbellek[kok] = self._robots_oku(kok)
            ayristirici = self._robots_onbellek[kok]
            if ayristirici is None:
                return True  # okunamıyorsa temkinli değil, izinli say
            return ayristirici.can_fetch(self.user_agent, url)
        except Exception:  # ayrıştırma hatası kazımayı durdurmasın
            logger.debug("robots.txt denetimi başarısız: %s", url, exc_info=True)
            return True

    # ------------------------------------------------------------------ #
    # Bekleme / geri çekilme
    # ------------------------------------------------------------------ #
    def _bekle(self) -> None:
        """İstek öncesi nazik bekleme (küçük rastgele sapma ile)."""
        if self.delay > 0:
            time.sleep(self.delay * random.uniform(0.85, 1.25))

    def _geri_cek(self, deneme: int) -> None:
        """Başarısız denemeden sonra üstel olarak artan süre bekler."""
        bekleme = min(MAX_BACKOFF, self.delay * (BACKOFF_FACTOR**deneme))
        if bekleme > 0:
            logger.debug("%.1f saniye geri çekilme uygulanıyor", bekleme)
            time.sleep(bekleme)

    @staticmethod
    def _retry_after(yanit: Any) -> float:
        """``Retry-After`` başlığını okur; yoksa makul bir varsayılan döner."""
        try:
            deger = float(yanit.headers.get("Retry-After", 5))
            return max(1.0, min(60.0, deger))
        except (TypeError, ValueError, AttributeError):
            return 5.0

    # ------------------------------------------------------------------ #
    # İstekler
    # ------------------------------------------------------------------ #
    def fetch(
        self,
        url: str,
        params: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
    ) -> Optional[str]:
        """URL'yi indirir; başarısızlıkta ``None`` döner (asla exception atmaz).

        Args:
            url: İstenecek adres.
            params: Sorgu parametreleri.
            headers: İstek bazlı ek başlıklar.

        Returns:
            HTTP 200 ise yanıt gövdesi, aksi hâlde ``None``.
        """
        if not url:
            logger.warning("Boş URL atlandı")
            return None

        if not self._robots_izinli(url):
            logger.warning("robots.txt izin vermiyor, site atlandı: %s", url)
            return None

        for deneme in range(1, self.max_retries + 1):
            self._bekle()
            try:
                yanit = self.session.get(
                    url, params=params, headers=headers, timeout=self.timeout
                )
            except requests.RequestException as hata:
                logger.warning(
                    "İstek hatası (%d/%d) %s -> %s", deneme, self.max_retries, url, hata
                )
                self._geri_cek(deneme)
                continue

            self.istek_sayisi += 1
            durum = yanit.status_code

            if durum == 200:
                logger.debug("HTTP 200 | %s", url)
                return yanit.text

            if durum in _KALICI_HATALAR:
                logger.warning("HTTP %s, kalıcı hata, tekrar denenmedi: %s", durum, url)
                return None

            if durum == 429:
                bekleme = self._retry_after(yanit)
                logger.warning("HTTP 429 (hız sınırı), %.1f sn bekleniyor: %s", bekleme, url)
                time.sleep(bekleme)
                continue

            logger.warning("HTTP %s (%d/%d): %s", durum, deneme, self.max_retries, url)
            self._geri_cek(deneme)

        logger.error("İstek başarısız, vazgeçildi: %s", url)
        return None

    def fetch_json(
        self,
        url: str,
        params: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        """JSON döndüren bir API'den veri çeker; bozuk JSON'da ``None`` döner."""
        govde = self.fetch(url, params=params)
        if govde is None:
            return None
        try:
            veri = json.loads(govde)
        except (ValueError, TypeError) as hata:
            logger.error("JSON ayrıştırılamadı (%s): %s", url, hata)
            return None
        if not isinstance(veri, dict):
            logger.error("Beklenen JSON nesnesi değil: %s", url)
            return None
        return veri


__all__ = [
    "BaseScraper",
    "build_record",
    "temizle_metin",
    "duzenle_unvan",
    "unvani_ayir",
    "alan_listesi_temizle",
    "birim_olustur",
    "ad_gibi_gorunuyor",
    "iletisim_satirlarini_sil",
    "UNVAN_RE",
    "UNVAN_ARAMA_RE",
    "AD_DISI_KELIMELER",
    "ROL_RE",
    "EMAIL_RE",
    "PHONE_RE",
    "URL_RE",
    "ETIKET_RE",
    "ILETISIM_BASLANGIC_RE",
]
