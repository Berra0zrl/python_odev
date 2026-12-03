"""Kazıma katmanı (1. modül).

Modülün dışa açılan yüzü::

    from scrapers import OpenAlexScraper, UniversityScraper, site_bul

Tasarım notu: bu paket **ham sözlük** üretir, `Akademisyen` nesnesi üretmez.
Nesneye dönüşüm yalnızca `data_loader` katmanında yapılır. Böylece kazıma
katmanı, graf katmanının sınıflarına bağımlı olmadan test edilebilir.
"""

from scrapers.base_scraper import BaseScraper, build_record
from scrapers.openalex_scraper import OpenAlexScraper
from scrapers.site_configs import (
    UNIVERSITY_SITES,
    UniversitySite,
    aktif_siteler,
    site_bul,
)
from scrapers.university_scraper import UniversityScraper, check_sites

__all__ = [
    "BaseScraper",
    "build_record",
    "OpenAlexScraper",
    "UniversityScraper",
    "check_sites",
    "UNIVERSITY_SITES",
    "UniversitySite",
    "aktif_siteler",
    "site_bul",
]
