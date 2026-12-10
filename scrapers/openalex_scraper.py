"""OpenAlex API üzerinden akademisyen toplama modülü.

Neden OpenAlex?
---------------
Üniversitelerin kadro sayfaları çalışma alanı bilgisini çoğu zaman
vermez; OpenAlex ise yazarın yayınlarından ürettiği konu (topic) etiketlerini
verir. Bu modül, üniversite sayfalarından gelen ad/unvan bilgisini
zenginleştirmek için çalışma alanı kaynağı olarak kullanılır.

Akış
----
1. ``kurum_bul``      : Üniversite adını OpenAlex kurum kimliğine çevirir.
2. ``yazarlari_getir``: O kurumdaki, konuları Bilgisayar Bilimleri alanında
                        olan yazarları imleç (cursor) ile sayfalar.
3. ``_yazar_kaydi``   : Konu etiketlerini çalışma alanına dönüştürür ve
                        istemci tarafında CS filtresini yineler.

Notlar
------
* OpenAlex akademik **unvan** vermez (Prof./Doç. bilgisi yoktur); bu alan
  boş bırakılır ve üniversite sayfası verisiyle birleştirmede doldurulur.
* Hiçbir kişisel veri (e-posta, ORCID, kurum içi ID) kaydedilmez; tüm
  kayıtlar `build_record` ile 4 alana indirgenir.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable, Optional

from config import (
    OPENALEX_API_KEY,
    OPENALEX_BASE_URL,
    OPENALEX_CONCEPT_NAME,
    OPENALEX_CS_FIELD_ID,
    OPENALEX_MAILTO,
    OPENALEX_MAX_PAGES,
    OPENALEX_MIN_CONCEPT_SCORE,
    OPENALEX_PER_PAGE,
    OPENALEX_REQUEST_DELAY,
    OPENALEX_TOPIC_FIELD,
    OPENALEX_TOPIC_LIMIT,
    VARSAYILAN_BOLUM,
)
from scrapers.base_scraper import BaseScraper, alan_listesi_temizle, birim_olustur, build_record

logger = logging.getLogger(__name__)

#: API'den istenen alanlar (payload'ı küçültür, kota dostudur).
_YAZAR_ALANLARI = "id,display_name,topics,x_concepts,last_known_institutions"


def _sadelestir(metin: str) -> str:
    """Karşılaştırma için adı sadeleştirir (noktalama ve genel sözcükler)."""
    metin = (metin or "").casefold()
    for gereksiz in ("university", "üniversitesi", "üniversite", "the", "of", "and"):
        metin = metin.replace(gereksiz, " ")
    return " ".join("".join(k for k in metin if k.isalnum() or k.isspace()).split())


class OpenAlexScraper(BaseScraper):
    """OpenAlex ``/authors`` uç noktasından CS/CENG akademisyenleri çeker.

    Args:
        mailto: Polite-pool için proje iletişim adresi (opsiyonel).
        api_key: OpenAlex API anahtarı (opsiyonel, env: ``OPENALEX_API_KEY``).
        per_page: Sayfa başına kayıt (en fazla 200).
        max_pages: Üniversite başına en fazla sayfa sayısı.
        limit: Üniversite başına en fazla kayıt.

    Örnek::

        with OpenAlexScraper() as kaziyici:
            kayitlar = kaziyici.scrape_universite(
                "Orta Doğu Teknik Üniversitesi",
                openalex_adi="Middle East Technical University",
                limit=300,
            )
    """

    def __init__(
        self,
        *,
        mailto: Optional[str] = None,
        api_key: Optional[str] = None,
        per_page: int = OPENALEX_PER_PAGE,
        max_pages: int = OPENALEX_MAX_PAGES,
        limit: Optional[int] = None,
        **kwargs: Any,
    ) -> None:
        # API için robots.txt denetimi gereksizdir; yine de nazik bekleme var.
        kwargs.setdefault("delay", OPENALEX_REQUEST_DELAY)
        kwargs.setdefault("check_robots", False)
        super().__init__(**kwargs)

        self.mailto = (mailto if mailto is not None else OPENALEX_MAILTO).strip()
        self.api_key = (api_key if api_key is not None else OPENALEX_API_KEY).strip()
        self.per_page = max(1, min(200, int(per_page)))
        self.max_pages = max(1, int(max_pages))
        self.limit = limit

    # ------------------------------------------------------------------ #
    # Parametreler
    # ------------------------------------------------------------------ #
    def _params(self, **ekstra: Any) -> dict[str, Any]:
        """OpenAlex sorgu parametrelerini üretir (None olanları atar)."""
        parametreler: dict[str, Any] = {"per-page": self.per_page}
        if self.mailto:
            parametreler["mailto"] = self.mailto
        if self.api_key:
            parametreler["api_key"] = self.api_key
        parametreler.update({k: v for k, v in ekstra.items() if v is not None})
        return parametreler

    # ------------------------------------------------------------------ #
    # 1) Kurum bulma
    # ------------------------------------------------------------------ #
    def kurum_bul(self, ad: str | Iterable[str]) -> Optional[dict[str, str]]:
        """Üniversite adını OpenAlex kurum kaydına çevirir.

        Args:
            ad: Tek bir ad veya denenecek adların listesi (Türkçe/İngilizce).

        Returns:
            ``{"id": "I123", "display_name": "..."}`` ya da bulunamazsa ``None``.
            ``id`` alanı filtrelere uygun kısa biçimdedir (URL değil).
        """
        adaylar = [ad] if isinstance(ad, str) else list(ad)

        for aday in adaylar:
            if not aday:
                continue
            veri = self.fetch_json(
                f"{OPENALEX_BASE_URL}/institutions",
                params={
                    "search": aday,
                    "filter": "country_code:TR",
                    "per-page": 5,
                    "select": "id,display_name,country_code",
                },
            )
            if not veri:
                continue

            sonuclar = veri.get("results") or []
            if not sonuclar:
                logger.info("OpenAlex'te kurum bulunamadı: %s", aday)
                continue

            # Tam ad eşleşmesini tercih et, yoksa ilk sonucu al.
            secilen = sonuclar[0]
            hedef = _sadelestir(aday)
            for sonuc in sonuclar:
                if _sadelestir(sonuc.get("display_name", "")) == hedef:
                    secilen = sonuc
                    break

            kurum_id = str(secilen.get("id", "")).rstrip("/").rsplit("/", 1)[-1]
            if not kurum_id:
                continue
            logger.info(
                "Kurum eşleşti: %s -> %s (%s)",
                aday,
                secilen.get("display_name"),
                kurum_id,
            )
            return {"id": kurum_id, "display_name": secilen.get("display_name", "")}

        logger.warning("Hiçbir adla kurum bulunamadı: %s", adaylar)
        return None

    # ------------------------------------------------------------------ #
    # 2) Yazarları sayfalama
    # ------------------------------------------------------------------ #
    def yazarlari_getir(
        self,
        kurum_id: str,
        *,
        limit: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """Bir kurumdaki yazarları imleç tabanlı sayfalama ile çeker.

        Args:
            kurum_id: ``kurum_bul`` döndürdüğü kısa kimlik (örn. ``"I123"``).
            limit: En fazla kaç yazar döneceği.

        Returns:
            OpenAlex yazar sözlüklerinin listesi (ham).
        """
        hedef = limit if limit is not None else self.limit
        yazarlar: list[dict[str, Any]] = []
        imlec: Optional[str] = "*"
        sayfa = 0

        # Sorgu düzeyinde CS filtresi: üniversitenin tüm bölümleri yerine
        # yalnızca Bilgisayar Bilimleri alanında konusu olan yazarlar gelir.
        # (İstemci tarafındaki ikinci filtre yine de korunur.)
        filtre = (
            f"last_known_institutions.id:{kurum_id},"
            f"topics.field.id:{OPENALEX_CS_FIELD_ID}"
        )

        while imlec and sayfa < self.max_pages:
            if hedef is not None and len(yazarlar) >= hedef:
                break

            istek_adet = self.per_page
            if hedef is not None:
                istek_adet = max(1, min(self.per_page, hedef - len(yazarlar)))

            veri = self.fetch_json(
                f"{OPENALEX_BASE_URL}/authors",
                params=self._params(
                    filter=filtre,
                    cursor=imlec,
                    **{"per-page": istek_adet, "select": _YAZAR_ALANLARI},
                ),
            )
            if not veri:
                break

            sonuclar = veri.get("results") or []
            if not sonuclar:
                break

            yazarlar.extend(sonuclar)
            imlec = (veri.get("meta") or {}).get("next_cursor")
            sayfa += 1
            logger.debug(
                "OpenAlex sayfa %d: +%d yazar (toplam %d)",
                sayfa,
                len(sonuclar),
                len(yazarlar),
            )

        if hedef is not None:
            yazarlar = yazarlar[:hedef]
        return yazarlar

    # ------------------------------------------------------------------ #
    # 3) Kayıt üretimi
    # ------------------------------------------------------------------ #
    def _alanlari_bul(self, yazar: dict[str, Any]) -> list[str]:
        """Yazarın CS konu etiketlerini çalışma alanı listesine çevirir.

        Birincil kaynak ``topics`` alanıdır (yeni OpenAlex modeli). Eski
        kayıtlarda ``topics`` boşsa ``x_concepts`` yedeği kullanılır.
        """
        konular = [
            konu
            for konu in (yazar.get("topics") or [])
            if ((konu.get("field") or {}).get("display_name") or "").casefold()
            == OPENALEX_TOPIC_FIELD.casefold()
        ]
        konular.sort(key=lambda konu: konu.get("count") or 0, reverse=True)
        alanlar = [konu.get("display_name") for konu in konular if konu.get("display_name")]

        if alanlar:
            return alan_listesi_temizle(alanlar[:OPENALEX_TOPIC_LIMIT])

        # --- Yedek: eski kavram (concept) modeli --------------------------
        kavramlar = yazar.get("x_concepts") or []
        cs_var = any(
            (kavram.get("display_name") or "").casefold() == OPENALEX_CONCEPT_NAME.casefold()
            and (kavram.get("score") or 0) >= OPENALEX_MIN_CONCEPT_SCORE
            for kavram in kavramlar
        )
        if not cs_var:
            return []

        alanlar = [
            kavram.get("display_name")
            for kavram in kavramlar
            if (kavram.get("score") or 0) >= OPENALEX_MIN_CONCEPT_SCORE
            and (kavram.get("display_name") or "").casefold() != OPENALEX_CONCEPT_NAME.casefold()
        ]
        return alan_listesi_temizle(alanlar[:OPENALEX_TOPIC_LIMIT])

    def _yazar_kaydi(
        self,
        yazar: dict[str, Any],
        universite: str,
        birim: str,
    ) -> Optional[dict[str, Any]]:
        """Ham OpenAlex yazarını 4 alanlı veri kaydına dönüştürür.

        Bilgisayar bilimleri dışındaki veya çalışma alanı çıkarılamayan
        yazarlar elenir (``None``).
        """
        ad = (yazar.get("display_name") or "").strip()
        alanlar = self._alanlari_bul(yazar)
        if not ad or not alanlar:
            return None
        return build_record(
            ad=ad,
            unvan="",  # OpenAlex unvan bilgisi vermez
            birim=birim_olustur(universite, birim),
            calisma_alanlari=alanlar,
        )

    # ------------------------------------------------------------------ #
    # 4) Üniversite / çoklu üniversite
    # ------------------------------------------------------------------ #
    def scrape_universite(
        self,
        universite: str,
        *,
        openalex_adi: Optional[str] = None,
        birim: str = VARSAYILAN_BOLUM,
        limit: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """Tek bir üniversitenin CS/CENG akademisyenlerini toplar.

        Args:
            universite: Veri setinde görünecek Türkçe üniversite adı.
            openalex_adi: OpenAlex aramasında kullanılacak İngilizce ad.
            birim: Bölüm adı.
            limit: En fazla kayıt sayısı.

        Returns:
            4 alanlı kayıt listesi (kurum bulunamazsa boş liste).
        """
        kurum = self.kurum_bul([openalex_adi, universite] if openalex_adi else universite)
        if not kurum:
            return []

        yazarlar = self.yazarlari_getir(kurum["id"], limit=limit)
        kayitlar: list[dict[str, Any]] = []
        for yazar in yazarlar:
            kayit = self._yazar_kaydi(yazar, universite, birim)
            if kayit is not None:
                kayitlar.append(kayit)

        logger.info(
            "%s: %d yazar tarandı, %d CS kaydı üretildi",
            universite,
            len(yazarlar),
            len(kayitlar),
        )
        return kayitlar
