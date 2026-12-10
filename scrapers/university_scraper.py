"""Üniversitelerin akademik kadro sayfalarını ayrıştıran modül.

İki strateji birlikte kullanılır
--------------------------------
1. **Kart (CSS seçici) stratejisi** - site yapısı biliniyorsa en doğru
   sonucu verir. `site_configs.py` içindeki ``seciciler`` sözlüğü ile
   yönetilir.
2. **Metin (heuristic) stratejisi** - seçici tanımlanmamış sitelerde sayfa
   metni satır satır taranır; "Prof. Dr." gibi unvan kalıpları kişi
   başlangıcı sayılır, hemen ardından gelen "Çalışma Alanları: ..." satırı
   alan listesi olarak alınır.

Her iki stratejide de kayıtlar `build_record` üzerinden geçer; yani çıktı
her zaman 4 anahtarlıdır ve iletişim bilgileri ayıklanmıştır.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from bs4 import BeautifulSoup

from scrapers.base_scraper import (
    UNVAN_ARAMA_RE,
    UNVAN_RE,
    BaseScraper,
    ad_gibi_gorunuyor,
    alan_listesi_temizle,
    birim_olustur,
    build_record,
    duzenle_unvan,
    iletisim_satirlarini_sil,
    temizle_metin,
    unvani_ayir,
)
from scrapers.site_configs import UniversitySite, aktif_siteler

logger = logging.getLogger(__name__)

#: "Çalışma Alanları:", "Araştırma Alanları :" gibi etiketler
ALAN_ETIKET_RE = re.compile(
    r"(?:çalışma|araştırma|ilgi|uzmanlık)\s*alanlar[ıi]\s*[:\-]?\s*",
    re.IGNORECASE,
)

#: Ayrıştırmadan önce atılan gürültü düğümleri
_ATILACAK_ETIKETLER = ("script", "style", "noscript", "svg", "nav", "footer")

#: Adın içinde geçebilecek ama ad olmayan ekler
_AD_SONU_TEMIZLE = " -–—|,;:()."


class UniversityScraper(BaseScraper):
    """Statik (requests + BeautifulSoup) kadro sayfası kazıyıcısı.

    Örnek::

        from scrapers.site_configs import site_bul

        site = site_bul("odtü")
        with UniversityScraper() as kaziyici:
            kayitlar = kaziyici.scrape(site, limit=50)
    """

    # ------------------------------------------------------------------ #
    # Genel akış
    # ------------------------------------------------------------------ #
    def fetch_html(self, url: str) -> Optional[str]:
        """Kadro sayfasının HTML'ini indirir (Selenium alt sınıfı ezer)."""
        return self.fetch(url)

    def scrape(
        self,
        site: UniversitySite,
        *,
        limit: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """Bir üniversitenin kadro sayfasını kazır.

        Hata durumunda **exception fırlatmaz**; loglar ve boş liste döner.
        Böylece 45 üniversitelik bir turda tek site tüm işi durdurmaz.

        Args:
            site: Üniversite yapılandırması.
            limit: En fazla kaç kayıt döneceği.

        Returns:
            4 alanlı kayıt listesi.
        """
        if not site.kadro_url:
            logger.warning("%s: kadro URL'si tanımlı değil, atlandı", site.universite)
            return []

        try:
            html = self.fetch_html(site.kadro_url)
            if not html:
                logger.warning("%s: sayfa indirilemedi (%s)", site.universite, site.kadro_url)
                return []

            kayitlar = self.parse_html(html, site)
            if limit is not None:
                kayitlar = kayitlar[:limit]

            logger.info(
                "%s: %d kayıt çıkarıldı (%s)",
                site.universite,
                len(kayitlar),
                site.kadro_url,
            )
            return kayitlar
        except Exception:  # ayrıştırma sürprizleri tüm turu durdurmasın
            logger.exception("%s: kazıma sırasında beklenmeyen hata", site.universite)
            return []

    def parse_html(self, html: str, site: UniversitySite) -> list[dict[str, Any]]:
        """HTML metnini kayıt listesine dönüştürür (ağ erişimi yapmaz).

        Testlerde doğrudan çağrılabilir; bu sayede internet olmadan da
        ayrıştırma mantığı doğrulanabilir.
        """
        if not html or not html.strip():
            return []

        try:
            corba = BeautifulSoup(html, "lxml")
        except Exception:  # lxml yoksa/başarısızsa standart ayrıştırıcı
            logger.debug("lxml ayrıştırıcısı kullanılamadı, html.parser'a düşüldü")
            corba = BeautifulSoup(html, "html.parser")

        for etiket in corba(_ATILACAK_ETIKETLER):
            etiket.decompose()

        seciciler = site.seciciler or {}
        if seciciler.get("kart") and seciciler.get("ad"):
            try:
                kayitlar = self._kartlardan(corba, site, seciciler)
            except Exception:
                logger.warning(
                    "%s: CSS seçicileri geçersiz, metin stratejisine dönülüyor",
                    site.universite,
                    exc_info=True,
                )
                kayitlar = self._metinden(corba, site)
        else:
            kayitlar = self._metinden(corba, site)

        return self._tekillestir(kayitlar)

    # ------------------------------------------------------------------ #
    # Strateji 1: CSS seçicili kartlar
    # ------------------------------------------------------------------ #
    def _kartlardan(
        self,
        corba: BeautifulSoup,
        site: UniversitySite,
        seciciler: dict[str, str],
    ) -> list[dict[str, Any]]:
        """Kart yapısındaki sayfaları CSS seçicileriyle ayrıştırır."""
        birim = birim_olustur(site.universite, site.birim)
        kayitlar: list[dict[str, Any]] = []

        bolum_filtresi = (seciciler.get("bolum_icerir") or "").casefold()

        for kart in corba.select(seciciler["kart"]):
            iletisim_satirlarini_sil(kart)

            # Fakülte düzeyinde tek sayfada birden çok bölümün kadrosu listelenebilir;
            # kartın metni istenen bölüm adını içermiyorsa kişi atlanır.
            if bolum_filtresi and bolum_filtresi not in kart.get_text(" ", strip=True).casefold():
                continue

            ham_ad = self._dugum_metni(kart, seciciler["ad"])
            if not ham_ad:
                continue

            unvan, ad = unvani_ayir(ham_ad)
            if seciciler.get("unvan"):
                ayri_unvan = self._dugum_metni(kart, seciciler["unvan"])
                if ayri_unvan:
                    unvan = duzenle_unvan(ayri_unvan)
                    _, ad = unvani_ayir(ad)  # ad hücresinde unvan tekrarı varsa at

            ad = self._ad_temizle(ad)
            if not ad_gibi_gorunuyor(ad):
                logger.debug("%s: ad olarak kabul edilmedi -> %r", site.universite, ad)
                continue

            alanlar = self._alanlari_cek(kart, seciciler.get("alanlar")) if site.alan_kullan else []
            kayitlar.append(build_record(ad, unvan, birim, alanlar))

        return kayitlar

    @staticmethod
    def _dugum_metni(kok: Any, secici: Optional[str]) -> str:
        """Kök düğüm içindeki ilk eşleşen alt düğümün metnini döndürür."""
        if not secici:
            return ""
        try:
            dugum = kok.select_one(secici)
        except Exception:  # geçersiz seçici
            return ""
        if dugum is None:
            return ""
        return dugum.get_text(" ", strip=True)

    def _alanlari_cek(self, kok: Any, secici: Optional[str]) -> list[str]:
        """Bir karttan çalışma alanlarını çıkarır."""
        if secici:
            try:
                dugumler = kok.select(secici)
            except Exception:
                dugumler = []
            if dugumler:
                metin = " ; ".join(dugum.get_text(" ", strip=True) for dugum in dugumler)
                alanlar = alan_listesi_temizle(metin)
                if alanlar:
                    return alanlar

        return self._alanlari_metinden_ayir(kok.get_text(" ", strip=True))

    @staticmethod
    def _alanlari_metinden_ayir(metin: str) -> list[str]:
        """Etiketli alan bloğunu ("Çalışma Alanları: ...") ayrıştırır."""
        eslesme = ALAN_ETIKET_RE.search(metin)
        if not eslesme:
            return []

        parca = metin[eslesme.end() : eslesme.end() + 400]
        sonraki_kisi = UNVAN_ARAMA_RE.search(parca)
        if sonraki_kisi:  # sonraki akademisyene taşmayı önle
            parca = parca[: sonraki_kisi.start()]
        return alan_listesi_temizle(parca)

    # ------------------------------------------------------------------ #
    # Strateji 2: sayfa metninden çıkarım
    # ------------------------------------------------------------------ #
    def _metinden(self, corba: BeautifulSoup, site: UniversitySite) -> list[dict[str, Any]]:
        """Sayfa metnini satır satır tarayarak kişileri çıkarır."""
        birim = birim_olustur(site.universite, site.birim)
        satirlar = [
            temizle_metin(satir)
            for satir in corba.get_text("\n", strip=True).splitlines()
        ]
        satirlar = [satir for satir in satirlar if satir]

        kayitlar: list[dict[str, Any]] = []
        indeks = 0
        while indeks < len(satirlar):
            eslesme = UNVAN_RE.match(satirlar[indeks])
            if not eslesme:
                indeks += 1
                continue

            unvan = duzenle_unvan(eslesme.group("unvan"))
            kalan = self._ad_temizle(satirlar[indeks][eslesme.end() :])

            ad = ""
            sonraki = indeks + 1
            if ad_gibi_gorunuyor(kalan):
                ad, sonraki = kalan, indeks + 1
            else:
                # Unvan tek başına bir satırda; adı takip eden satırlarda ara
                for bak in range(indeks + 1, min(indeks + 3, len(satirlar))):
                    if UNVAN_RE.match(satirlar[bak]):
                        break
                    if ad_gibi_gorunuyor(satirlar[bak]):
                        ad, sonraki = satirlar[bak], bak + 1
                        break

            if not ad:
                indeks += 1
                continue

            blok: list[str] = []
            tarama = sonraki
            while (
                tarama < len(satirlar)
                and not UNVAN_RE.match(satirlar[tarama])
                and len(blok) < 8
            ):
                blok.append(satirlar[tarama])
                tarama += 1

            alanlar = self._bloktan_alanlar(blok) if site.alan_kullan else []
            kayitlar.append(build_record(ad, unvan, birim, alanlar))
            indeks = max(tarama, indeks + 1)

        return kayitlar

    def _bloktan_alanlar(self, blok: list[str]) -> list[str]:
        """Bir kişiye ait satır bloğundan çalışma alanlarını seçer."""
        if not blok:
            return []

        birlesik = " ".join(blok)
        eslesme = ALAN_ETIKET_RE.search(birlesik)
        if eslesme:
            return alan_listesi_temizle(birlesik[eslesme.end() :][:400])

        # Etiket yoksa: virgül/noktalı virgülle ayrılmış ilk satırı dene
        for satir in blok:
            if "," in satir or ";" in satir:
                return alan_listesi_temizle(satir)
        return []

    # ------------------------------------------------------------------ #
    # Ortak yardımcılar
    # ------------------------------------------------------------------ #
    @staticmethod
    def _ad_temizle(metin: str) -> str:
        """Ad metninden rol/parantez kuyruklarını temizler."""
        metin = temizle_metin(metin)
        metin = metin.split("(")[0]
        rol = re.search(
            r"\b(?:bölüm\s+başkan|anabilim\s+dalı|dekan|müdür|rektör)\w*",
            metin,
            re.IGNORECASE,
        )
        if rol:
            metin = metin[: rol.start()]
        return metin.strip(_AD_SONU_TEMIZLE)

    @staticmethod
    def _tekillestir(kayitlar: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Aynı sayfada tekrar eden (ad, birim) kayıtlarını ayıklar."""
        sonuc: list[dict[str, Any]] = []
        gorulen: set[tuple[str, str]] = set()
        for kayit in kayitlar:
            anahtar = (kayit["ad"].casefold(), kayit["birim"].casefold())
            if anahtar in gorulen:
                continue
            gorulen.add(anahtar)
            sonuc.append(kayit)
        return sonuc


# ---------------------------------------------------------------------------
# Site doğrulama yardımcısı
# ---------------------------------------------------------------------------
def check_sites(
    siteler: Optional[list[UniversitySite]] = None,
    *,
    limit: Optional[int] = None,
    scraper: Optional[UniversityScraper] = None,
) -> list[dict[str, Any]]:
    """Siteleri tek tek dener; erişim ve aday sayısı raporu üretir.

    Bu fonksiyon ``python main.py check-sites`` komutunun motorudur: 30+
    üniversitenin URL'sini elle tek tek açmak yerine tek komutla hangi
    sitenin erişilebilir olduğunu ve heuristic'in kaç aday bulduğunu
    gösterir.

    Args:
        siteler: Denenecek siteler (varsayılan: aktif siteler).
        limit: İlk kaç site denenecek.
        scraper: Kullanılacak kazıyıcı (Selenium için dışarıdan verilebilir).

    Returns:
        Her site için ``{"universite", "url", "erisim", "aday"}`` sözlüğü.
    """
    hedefler = siteler if siteler is not None else aktif_siteler()
    if limit is not None:
        hedefler = hedefler[:limit]

    kendi_kaziyici = scraper is None
    kaziyici = scraper or UniversityScraper(delay=1.0)
    rapor: list[dict[str, Any]] = []

    try:
        for site in hedefler:
            try:
                html = kaziyici.fetch_html(site.kadro_url)
                aday = len(kaziyici.parse_html(html, site)) if html else 0
            except Exception:
                logger.exception("%s: doğrulama sırasında hata", site.universite)
                html, aday = None, 0

            rapor.append(
                {
                    "universite": site.universite,
                    "url": site.kadro_url,
                    "erisim": html is not None,
                    "aday": aday,
                }
            )
            logger.info(
                "%-45s | %s | aday: %3d | %s",
                site.universite,
                "OK  " if html else "HATA",
                aday,
                site.kadro_url,
            )
    finally:
        if kendi_kaziyici:
            kaziyici.close()

    return rapor


__all__ = ["UniversityScraper", "check_sites"]
