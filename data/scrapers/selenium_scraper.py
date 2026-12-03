"""Dinamik (JavaScript ile basılan) kadro sayfaları için Selenium şablonu.

Bazı üniversiteler kadro listesini sunucu tarafında değil, tarayıcıda
JavaScript ile oluşturur. `requests` bu sayfalarda boş bir iskelet görür.
Bu modül aynı ayrıştırma mantığını (``UniversityScraper.parse_html``) yeniden
kullanır; yalnızca HTML'i nasıl elde ettiği farklıdır.

Selenium **opsiyonel** bir bağımlılıktır::

    pip install selenium

Kurulu değilse bu sınıf kullanılmadığı sürece proje sorunsuz çalışır;
kullanıldığında anlaşılır bir hata mesajı verir.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from scrapers.site_configs import UniversitySite
from scrapers.university_scraper import UniversityScraper

logger = logging.getLogger(__name__)


class SeleniumUniversityScraper(UniversityScraper):
    """Kadro sayfasını gerçek bir tarayıcıda açıp HTML'ini döndürür.

    Args:
        headless: Tarayıcı görünmeden çalışsın mı (sunum/CI için True).
        sayfa_bekleme: Sayfanın yüklenmesi için en fazla bekleme (saniye).
        kaydirma: Sayfa sonuna kadar kaydırılsın mı (lazy-load listeler için).

    Örnek::

        site = site_bul("örnek üniversite")
        with SeleniumUniversityScraper() as kaziyici:
            kayitlar = kaziyici.scrape(site)
    """

    def __init__(
        self,
        *,
        headless: bool = True,
        sayfa_bekleme: float = 15.0,
        kaydirma: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.headless = headless
        self.sayfa_bekleme = float(sayfa_bekleme)
        self.kaydirma = kaydirma
        self._surucu: Optional[Any] = None

    # ------------------------------------------------------------------ #
    # Sürücü yönetimi
    # ------------------------------------------------------------------ #
    def _surucu_getir(self) -> Any:
        """Chrome sürücüsünü tembel olarak oluşturur (tek kez)."""
        if self._surucu is not None:
            return self._surucu

        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
        except ImportError as hata:  # pragma: no cover - ortama bağlı
            raise RuntimeError(
                "Selenium kurulu değil. Dinamik sayfalar için: pip install selenium"
            ) from hata

        secenekler = Options()
        if self.headless:
            secenekler.add_argument("--headless=new")
        secenekler.add_argument("--disable-gpu")
        secenekler.add_argument("--no-sandbox")
        secenekler.add_argument("--window-size=1400,2400")
        secenekler.add_argument(f"--user-agent={self.user_agent}")

        logger.debug("Chrome WebDriver başlatılıyor (headless=%s)", self.headless)
        self._surucu = webdriver.Chrome(options=secenekler)
        self._surucu.set_page_load_timeout(self.timeout)
        return self._surucu

    def _sayfayi_kaydir(self, surucu: Any) -> None:
        """Lazy-load listelerin tamamının yüklenmesi için sayfayı kaydırır."""
        try:
            for _ in range(5):
                surucu.execute_script("window.scrollBy(0, document.body.scrollHeight);")
                time.sleep(0.6)
        except Exception:  # kaydırma başarısızsa ayrıştırma yine denenir
            logger.debug("Sayfa kaydırma başarısız", exc_info=True)

    # ------------------------------------------------------------------ #
    # HTML elde etme
    # ------------------------------------------------------------------ #
    def fetch_html(self, url: str) -> Optional[str]:
        """Sayfayı tarayıcıda açar ve oluşmuş HTML'i döndürür.

        `requests` tabanlı sürümdeki ``fetch`` yerine geçer; robots.txt
        denetimi burada da korunur.
        """
        if not self._robots_izinli(url):
            logger.warning("robots.txt izin vermiyor, site atlandı: %s", url)
            return None

        try:
            from selenium.webdriver.support.ui import WebDriverWait
        except ImportError:  # pragma: no cover - ortama bağlı
            logger.error("Selenium kurulu değil, dinamik sayfa açılamadı: %s", url)
            return None

        try:
            surucu = self._surucu_getir()
            surucu.get(url)
            WebDriverWait(surucu, self.sayfa_bekleme).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            if self.kaydirma:
                self._sayfayi_kaydir(surucu)
            time.sleep(1.0)  # son JavaScript yerleşimleri için kısa tolerans
            return surucu.page_source
        except Exception:
            logger.exception("Dinamik sayfa açılamadı: %s", url)
            return None

    # ------------------------------------------------------------------ #
    # Temizlik
    # ------------------------------------------------------------------ #
    def close(self) -> None:
        """Tarayıcıyı kapatır, ardından HTTP oturumunu serbest bırakır."""
        if self._surucu is not None:
            try:
                self._surucu.quit()
            except Exception:
                logger.debug("Tarayıcı kapatılırken hata", exc_info=True)
            finally:
                self._surucu = None
        super().close()


def dinamik_scraper_ile_kaz(
    site: UniversitySite,
    *,
    limit: Optional[int] = None,
    **kwargs: Any,
) -> list[dict[str, Any]]:
    """Tek bir siteyi Selenium ile kazmak için kısa yol.

    Bu yardımcı, ``main.py`` içinde ``yontem="dinamik"`` olan siteler için
    kullanılır.
    """
    with SeleniumUniversityScraper(**kwargs) as kaziyici:
        return kaziyici.scrape(site, limit=limit)
