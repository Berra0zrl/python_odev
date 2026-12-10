"""Akademik Uzmanlık Ağı - komut satırı giriş noktası (1. modül).

Kullanım örnekleri
------------------
::

    python main.py liste                       # 45+ üniversiteyi listele
    python main.py check-sites --limit 5       # ilk 5 siteyi erişim için dene
    python main.py openalex --universite ODTÜ --limit 100
    python main.py universiteler --universite "Hacettepe" --limit 20
    python main.py universiteler --tum-siteler --limit 100
    python main.py universiteler --universite "ODTÜ" --dosya kayit.html  # çevrimdışı test
    python main.py temizle                     # 2+3. modül: temizle ve dışa aktar
    python main.py dogrula                     # 4. modül: oku, doğrula, raporla

Üretilen dosyalar:

* ``data/raw/raw_kayitlar.json``  — kaynaklar birleşik ham veri (1. modül)
* ``data/processed/akademisyenler.json`` / ``.csv`` — nihai veri seti (2-3. modül)
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Optional

import config
from cleaner import temizle
from data_loader import akademisyenleri_yukle
from exporter import disa_aktar
from scrapers.openalex_scraper import OpenAlexScraper
from scrapers.site_configs import (
    UNIVERSITY_SITES,
    UniversitySite,
    aktif_siteler,
    site_bul,
    site_listesi_ozeti,
)
from scrapers.university_scraper import UniversityScraper, check_sites

logger = logging.getLogger("main")


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def _hedef_siteler(args: argparse.Namespace) -> list[UniversitySite]:
    """Komut satırı argümanlarından kazınacak site listesini üretir."""
    universite = getattr(args, "universite", None)
    if universite:
        site = site_bul(universite)
        if site is None:
            logger.error("Üniversite bulunamadı: %r (python main.py liste)", universite)
            return []
        return [site]

    if getattr(args, "tum_siteler", False):
        siteler = aktif_siteler()
        if not siteler:
            logger.error(
                "Aktif site yok. site_configs.py içindeki 'aktif' alanını kontrol edin."
            )
        return siteler

    logger.error("Hedef belirtilmedi: --universite AD veya --tum-siteler kullanın.")
    return []


def _ham_kayitlari_kaydet(kayitlar: list[dict[str, Any]], yol: Path) -> int:
    """Ham kayıtları mevcut dosyayla birleştirip kaydeder.

    Aynı (ad, birim) ikilisine sahip kayıtlar tekrar eklenmez; böylece
    art arda yapılan kazıma turları dosyayı şişirmez.

    Args:
        kayitlar: Yeni kayıtlar.
        yol: Hedef JSON dosyası.

    Returns:
        Birleşik dosyadaki toplam kayıt sayısı.
    """
    mevcut: list[dict[str, Any]] = []
    if yol.exists():
        try:
            with yol.open("r", encoding="utf-8") as dosya:
                veri = json.load(dosya)
            if isinstance(veri, list):
                mevcut = [k for k in veri if isinstance(k, dict)]
            elif isinstance(veri, dict):
                mevcut = [k for k in veri.get("kayitlar", []) if isinstance(k, dict)]
        except (OSError, ValueError):
            logger.warning("Mevcut ham dosya okunamadı, sıfırdan yazılacak: %s", yol)
            mevcut = []

    gorulen: set[tuple[str, str]] = set()
    birlesik: list[dict[str, Any]] = []
    for kayit in mevcut + kayitlar:
        anahtar = (
            str(kayit.get("ad", "")).casefold(),
            str(kayit.get("birim", "")).casefold(),
        )
        if not anahtar[0] or anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        birlesik.append(kayit)

    yol.parent.mkdir(parents=True, exist_ok=True)
    with yol.open("w", encoding="utf-8") as dosya:
        json.dump(birlesik, dosya, ensure_ascii=False, indent=2)
    return len(birlesik)


def _ozet_yazdir(kayitlar: list[dict[str, Any]], baslik: str) -> None:
    """Konsola kısa bir kazıma özeti basar."""
    print(f"\n{baslik}: {len(kayitlar)} kayıt")
    for kayit in kayitlar[:5]:
        alanlar = ", ".join(kayit.get("calisma_alanlari", [])[:3]) or "-"
        print(f"  • {kayit['ad']} | {kayit.get('unvan') or 'unvan yok'} | {kayit['birim']}")
        print(f"    alanlar: {alanlar}")
    if len(kayitlar) > 5:
        print(f"  ... ve {len(kayitlar) - 5} kayıt daha")


# ---------------------------------------------------------------------------
# Komutlar
# ---------------------------------------------------------------------------
def komut_liste(_args: argparse.Namespace) -> int:
    """Yapılandırılmış üniversiteleri ve durumlarını listeler."""
    print(f"Toplam {len(UNIVERSITY_SITES)} üniversite yapılandırılmış.")
    print("(✓ = URL/seçiciler doğrulandı, ? = henüz doğrulanmadı)\n")
    print(site_listesi_ozeti())
    print(
        "\nİpucu: URL'leri doğrulamak için `python main.py check-sites`, "
        "sonrasında siteye özel CSS seçicileri `scrapers/site_configs.py` "
        "içine ekleyin."
    )
    return 0


def komut_check_sites(args: argparse.Namespace) -> int:
    """Siteleri erişim ve aday sayısı açısından dener."""
    siteler = _hedef_siteler(args)
    if not siteler:
        return 1

    kaziyici = None
    if args.dinamik:
        try:
            from scrapers.selenium_scraper import SeleniumUniversityScraper

            kaziyici = SeleniumUniversityScraper(headless=True)
        except Exception as hata:  # selenium kurulu değil
            logger.error("Dinamik mod başlatılamadı: %s", hata)
            return 1

    rapor = check_sites(siteler, limit=args.limit, scraper=kaziyici)

    print("\n=== SİTE DOĞRULAMA RAPORU ===")
    basarili = 0
    for satir in rapor:
        durum = "OK  " if satir["erisim"] else "HATA"
        basarili += 1 if satir["erisim"] else 0
        print(f"[{durum}] aday: {satir['aday']:>3} | {satir['universite']}")
        if not satir["erisim"]:
            print(f"        -> {satir['url']}")
    print(f"\nErişilebilen: {basarili}/{len(rapor)}")
    print(
        "Aday sayısı 0 olan siteler için sayfaya özel CSS seçicileri "
        "tanımlamak gerekir (bkz. scrapers/site_configs.py başlığı)."
    )
    return 0


def komut_openalex(args: argparse.Namespace) -> int:
    """OpenAlex API'sinden akademisyen toplar."""
    siteler = _hedef_siteler(args)
    if not siteler:
        return 1

    kayitlar: list[dict[str, Any]] = []
    with OpenAlexScraper() as kaziyici:
        for site in siteler:
            try:
                kayitlar.extend(
                    kaziyici.scrape_universite(
                        site.universite,
                        openalex_adi=site.openalex_adi,
                        birim=site.birim,
                        limit=args.limit,
                    )
                )
            except Exception:
                logger.exception("%s: OpenAlex kazıması başarısız", site.universite)
        istek_sayisi = kaziyici.istek_sayisi

    _ozet_yazdir(kayitlar, "OpenAlex")
    if not kayitlar:
        return 1
    if args.kaydet:
        toplam = _ham_kayitlari_kaydet(kayitlar, Path(args.cikti))
        print(f"\nHam veri: {args.cikti} (dosyadaki toplam: {toplam})")
    print(f"Atılan istek sayısı: {istek_sayisi}")
    return 0


def komut_universiteler(args: argparse.Namespace) -> int:
    """Üniversite kadro sayfalarını kazır."""
    siteler = _hedef_siteler(args)
    if not siteler:
        return 1

    if args.dosya:  # çevrimdışı ayrıştırma (seçici geliştirmek için)
        html = Path(args.dosya).read_text(encoding="utf-8", errors="replace")
        kayitlar: list[dict[str, Any]] = []
        with UniversityScraper(delay=0) as kaziyici:
            for site in siteler:
                kayitlar.extend(kaziyici.parse_html(html, site))
        _ozet_yazdir(kayitlar, "Çevrimdışı ayrıştırma")
        return 0

    kayitlar = []
    istek_sayisi = 0
    statik = UniversityScraper()
    dinamik = None
    try:
        for site in siteler:
            if site.yontem == "dinamik":
                if dinamik is None:
                    try:
                        from scrapers.selenium_scraper import SeleniumUniversityScraper

                        dinamik = SeleniumUniversityScraper()
                    except Exception as hata:
                        logger.error(
                            "%s: dinamik kazıyıcı kurulamadı (%s), site atlanıyor",
                            site.universite,
                            hata,
                        )
                        continue
                kayitlar.extend(dinamik.scrape(site, limit=args.limit))
            else:
                kayitlar.extend(statik.scrape(site, limit=args.limit))
    finally:
        istek_sayisi = statik.istek_sayisi
        statik.close()
        if dinamik is not None:
            dinamik.close()

    _ozet_yazdir(kayitlar, "Üniversite sayfaları")
    if not kayitlar:
        return 1
    if args.kaydet:
        toplam = _ham_kayitlari_kaydet(kayitlar, Path(args.cikti))
        print(f"\nHam veri: {args.cikti} (dosyadaki toplam: {toplam})")
    print(f"Atılan HTTP isteği: {istek_sayisi}")
    return 0


def komut_temizle(args: argparse.Namespace) -> int:
    """Ham veriyi temizler, normalleştirir ve JSON + CSV olarak yazar (2-3. modül)."""
    girdi = Path(args.girdi)
    if not girdi.exists():
        logger.error(
            "Ham veri bulunamadı: %s (önce `python main.py openalex ...` çalıştırın)",
            girdi,
        )
        return 1

    try:
        veri = json.loads(girdi.read_text(encoding="utf-8"))
    except (OSError, ValueError) as hata:
        logger.error("Ham veri okunamadı: %s", hata)
        return 1

    if isinstance(veri, dict):
        veri = veri.get("kayitlar", [])
    if not isinstance(veri, list):
        logger.error("Ham veri liste biçiminde olmalı: %s", girdi)
        return 1

    kayitlar, rapor = temizle(veri)
    print(rapor.ozet())

    if not kayitlar:
        logger.warning("Temizleme sonrası geçerli kayıt kalmadı, dosya yazılmadı.")
        return 1

    if args.kaydet:
        yollar = disa_aktar(
            kayitlar, json_yolu=Path(args.json), csv_yolu=Path(args.csv)
        )
        print(f"\nJSON : {yollar['json']}")
        print(f"CSV  : {yollar['csv']}")
    return 0


def komut_dogrula(args: argparse.Namespace) -> int:
    """Nihai dosyayı okuyup doğrular; hatalı satırları raporlar (4. modül)."""
    nesneler = akademisyenleri_yukle(args.dosya, hata_limiti=args.hata_limiti)
    if nesneler:
        gosterilecek = nesneler[: max(0, args.limit)]
        print(f"\nİlk {len(gosterilecek)} kayıt (Akademisyen nesnesi):")
        for nesne in gosterilecek:
            print(f"  • {nesne}")
    return 0 if nesneler else 1


# ---------------------------------------------------------------------------
# Argüman ayrıştırıcı
# ---------------------------------------------------------------------------
def _argumanlari_ayristir(argv: Optional[list[str]] = None) -> argparse.Namespace:
    """Komut satırı argümanlarını tanımlar ve ayrıştırır."""
    ayristirici = argparse.ArgumentParser(
        prog="main.py",
        description="Akademik Uzmanlık Ağı - Veri Katmanı",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ayristirici.add_argument("--verbose", action="store_true", help="Ayrıntılı log bas")

    alt = ayristirici.add_subparsers(dest="komut", metavar="KOMUT")

    liste = alt.add_parser("liste", help="Üniversite yapılandırmalarını listele")
    liste.set_defaults(fonksiyon=komut_liste)

    dogrula = alt.add_parser("check-sites", help="Site URL'lerini dene")
    dogrula.add_argument("--universite", help="Tek üniversite adı (kısmi eşleşme)")
    dogrula.add_argument("--tum-siteler", action="store_true", help="Tüm aktif siteler")
    dogrula.add_argument("--limit", type=int, help="İlk N site")
    dogrula.add_argument("--dinamik", action="store_true", help="Selenium ile dene")
    dogrula.set_defaults(fonksiyon=komut_check_sites)

    openalex = alt.add_parser("openalex", help="OpenAlex API'sinden veri çek")
    openalex.add_argument("--universite", help="Tek üniversite adı (kısmi eşleşme)")
    openalex.add_argument("--tum-siteler", action="store_true", help="Tüm aktif siteler")
    openalex.add_argument("--limit", type=int, default=200, help="Üniversite başına kayıt")
    openalex.add_argument(
        "--cikti", default=str(config.RAW_RECORDS_PATH), help="Çıktı JSON yolu"
    )
    openalex.add_argument(
        "--kaydetme", dest="kaydet", action="store_false", help="Dosyaya yazma"
    )
    openalex.set_defaults(fonksiyon=komut_openalex)

    universiteler = alt.add_parser("universiteler", help="Kadro sayfalarını kazı")
    universiteler.add_argument("--universite", help="Tek üniversite adı (kısmi eşleşme)")
    universiteler.add_argument("--tum-siteler", action="store_true", help="Tüm aktif siteler")
    universiteler.add_argument("--limit", type=int, help="Site başına en fazla kayıt")
    universiteler.add_argument(
        "--dosya", help="İnternet yerine yerel HTML dosyası ayrıştır"
    )
    universiteler.add_argument(
        "--cikti", default=str(config.RAW_RECORDS_PATH), help="Çıktı JSON yolu"
    )
    universiteler.add_argument(
        "--kaydetme", dest="kaydet", action="store_false", help="Dosyaya yazma"
    )
    universiteler.set_defaults(fonksiyon=komut_universiteler)

    temizle_komutu = alt.add_parser("temizle", help="Ham veriyi temizle ve dışa aktar")
    temizle_komutu.add_argument(
        "--girdi", default=str(config.RAW_RECORDS_PATH), help="Ham JSON dosyası"
    )
    temizle_komutu.add_argument(
        "--json", default=str(config.FINAL_JSON_PATH), help="Çıktı JSON yolu"
    )
    temizle_komutu.add_argument(
        "--csv", default=str(config.FINAL_CSV_PATH), help="Çıktı CSV yolu"
    )
    temizle_komutu.add_argument(
        "--kaydetme", dest="kaydet", action="store_false", help="Dosyaya yazma"
    )
    temizle_komutu.set_defaults(fonksiyon=komut_temizle)

    dogrula_komutu = alt.add_parser("dogrula", help="Nihai dosyayı oku ve doğrula")
    dogrula_komutu.add_argument(
        "--dosya", default=str(config.FINAL_JSON_PATH), help="Doğrulanacak .json/.csv"
    )
    dogrula_komutu.add_argument("--limit", type=int, default=5, help="Gösterilecek kayıt")
    dogrula_komutu.add_argument(
        "--hata-limiti", type=int, default=100, help="Raporda en fazla hata sayısı"
    )
    dogrula_komutu.set_defaults(fonksiyon=komut_dogrula)

    return ayristirici.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    """Program giriş noktası; kabuk dönüş kodunu döndürür."""
    args = _argumanlari_ayristir(argv)
    config.setup_logging(verbose=getattr(args, "verbose", False))

    if not getattr(args, "komut", None):
        print(__doc__)
        print(f"\nToplam {len(UNIVERSITY_SITES)} üniversite yapılandırılmış.")
        return 0

    return int(args.fonksiyon(args))


if __name__ == "__main__":
    sys.exit(main())
