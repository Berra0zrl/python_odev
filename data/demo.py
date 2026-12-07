"""Graf katmanının hızlı gösterimi: dört graf ve 1-5 numaralı sorgular.

Kullanım:
    python demo.py                                   # örnek veri
    python demo.py data/processed/akademisyenler.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from graf import AgHatasi, AkademikAg
from graf import sorgular as s
from models import Akademisyen

ORNEK = Path(__file__).resolve().parent / "ornek_veri" / "ornek_akademisyenler.json"


def yukle(dosya: Path) -> list[Akademisyen]:
    # Ekipteki veri katmanı varsa onun doğrulayan yükleyicisi kullanılır.
    try:
        from data_loader import akademisyenleri_yukle
    except ImportError:
        kayitlar = json.loads(dosya.read_text(encoding="utf-8"))
        return [Akademisyen.from_dict(k) for k in kayitlar]
    return akademisyenleri_yukle(dosya)


def main() -> None:
    dosya = Path(sys.argv[1]) if len(sys.argv) > 1 else ORNEK
    ag = AkademikAg(yukle(dosya))

    print("== Graflar (düğüm, kenar) ==")
    for ad, (d, k) in ag.ozet().items():
        print(f"  {ad:<22} {d:>5} düğüm  {k:>7} kenar")
    if not ag.akademisyenler:
        print("Veri yok.")
        return
    ilk, son = ag.akademisyenler[0], ag.akademisyenler[-1]
    en_kalabalik = s.en_kalabalik_alanlar(ag, 1)[0][0]

    try:
        print(f"\n1) '{en_kalabalik.ad}' alanındakiler:",
              ", ".join(a.ad for a in s.alandaki_akademisyenler(ag, en_kalabalik.ad)))
        print(f"   {ilk.ad} alanları:",
              ", ".join(a.ad for a in s.akademisyenin_alanlari(ag, ilk.ad, ilk.universite)))
        print(f"\n2) En kısa yol: {s.yol_metni(s.en_kisa_yol(ag, ilk.ad, son.ad, ilk.universite, son.universite))}")
        print("\n3) En çok alanda çalışanlar:",
              ", ".join(f"{a.ad} ({d})" for a, d in s.en_cok_alanli_akademisyenler(ag, 5)))
        print("   En kalabalık alanlar:",
              ", ".join(f"{a.ad} ({d})" for a, d in s.en_kalabalik_alanlar(ag, 5)))
        ozet = s.baglantili_bilesenler(ag)
        print(f"\n4) Bileşen sayısı: {ozet.sayi}, en büyüğü: {ozet.en_buyuk} kişi, "
              f"yalnız: {ozet.yalniz_sayisi}")
        print(f"\n5) {ilk.ad} kişisine en benzer 5 akademisyen:")
        for a, j in s.benzer_akademisyenler(ag, ilk.ad, 5, ilk.universite):
            print(f"   {j:.3f}  {a}")
        print("\nHatalı giriş örneği:")
        s.akademisyenin_alanlari(ag, "Olmayan Kişi")
    except AgHatasi as hata:
        print("  Hata:", hata)


if __name__ == "__main__":
    main()
