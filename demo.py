"""Graf katmanının hızlı gösterimi: dört graf ve 1-5 numaralı sorgular.

Kullanım:
    python demo.py                                   # örnek veri
    python demo.py data/processed/akademisyenler.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Iterable

from graf import AgHatasi, AkademikAg
from graf import sorgular as s
from models import Akademisyen

ORNEK = Path(__file__).resolve().parent / "ornek_veri" / "ornek_akademisyenler.json"

#: Uzun listelerde ekrana basılacak en fazla öğe (gerçek veride bir alanda
#: 600'den fazla akademisyen olabiliyor).
LISTE_SINIRI = 10

#: Bileşen sorgusunda gösterilecek Jaccard eşikleri (0 = tüm kenarlar).
ESIKLER = (0.0, 0.5, 0.67, 1.0)


def yukle(dosya: Path) -> list[Akademisyen]:
    # Ekipteki veri katmanı varsa onun doğrulayan yükleyicisi kullanılır.
    try:
        from data_loader import akademisyenleri_yukle
    except ImportError:
        kayitlar = json.loads(dosya.read_text(encoding="utf-8"))
        return [Akademisyen.from_dict(k) for k in kayitlar]
    return akademisyenleri_yukle(dosya)


def kisaltilmis(ogeler: Iterable[str], sinir: int = LISTE_SINIRI) -> str:
    """İlk `sinir` öğeyi virgülle birleştirir, kalanı "… ve N kişi daha" diye özetler."""
    ogeler = list(ogeler)
    metin = ", ".join(ogeler[:sinir])
    if len(ogeler) > sinir:
        metin += f" … ve {len(ogeler) - sinir} kişi daha"
    return metin


def kisi_metni(a: Akademisyen) -> str:
    """Aynı adlı kişiler karışmasın diye ad ile üniversiteyi birlikte yazar."""
    return f"{a.ad} ({a.universite})" if a.universite else a.ad


def ornek_kisiler(ag: AkademikAg) -> tuple[Akademisyen, Akademisyen]:
    """Gösterim için iki kişi seçer.

    Birincisi en çok alanda çalışan kişidir: tek alanlı biri seçilirse
    benzerlik sorgusunda herkes 1.000 alır ve sıralama anlamsızlaşır.
    İkincisi, en kısa yol ilginç olsun diye başka üniversitede çalışan ve
    birinciyle hiç ortak alanı olmayan, yine en çok alanlı kişidir.
    """
    sirali = [a for a, _ in s.en_cok_alanli_akademisyenler(ag, len(ag.akademisyenler))]
    ilk = sirali[0]
    ilk_alanlar = set(ag.alanlari(ilk))
    for aday in sirali[1:]:
        if aday.universite != ilk.universite and not ilk_alanlar & set(ag.alanlari(aday)):
            return ilk, aday
    return ilk, sirali[-1]


def main() -> None:
    dosya = Path(sys.argv[1]) if len(sys.argv) > 1 else ORNEK
    ag = AkademikAg(yukle(dosya))

    print("== Graflar (düğüm, kenar) ==")
    for ad, (d, k) in ag.ozet().items():
        print(f"  {ad:<22} {d:>5} düğüm  {k:>7} kenar")
    if len(ag.akademisyenler) < 2:
        print("Gösterim için en az iki akademisyen gerekli.")
        return
    ilk, son = ornek_kisiler(ag)
    en_kalabalik = s.en_kalabalik_alanlar(ag, 1)[0][0]

    try:
        alandakiler = s.alandaki_akademisyenler(ag, en_kalabalik.ad)
        print(f"\n1) '{en_kalabalik.ad}' alanındakiler ({len(alandakiler)} kişi):",
              kisaltilmis(kisi_metni(a) for a in alandakiler))
        print(f"   {kisi_metni(ilk)} alanları:",
              ", ".join(a.ad for a in s.akademisyenin_alanlari(ag, ilk.ad, ilk.universite)))
        print(f"\n2) En kısa yol: {s.yol_metni(s.en_kisa_yol(ag, ilk.ad, son.ad, ilk.universite, son.universite))}")
        print("\n3) En çok alanda çalışanlar:",
              ", ".join(f"{a.ad} ({d})" for a, d in s.en_cok_alanli_akademisyenler(ag, 5)))
        print("   En kalabalık alanlar:",
              ", ".join(f"{a.ad} ({d})" for a, d in s.en_kalabalik_alanlar(ag, 5)))
        print("\n4) Benzerlik grafının bağlantılı bileşenleri:")
        print("   Jaccard eşiği  bileşen  en büyüğü  yalnız")
        for esik in ESIKLER:
            ozet = s.baglantili_bilesenler(ag, esik)
            etiket = "yok (tüm kenarlar)" if esik == 0 else f"≥ {esik:.2f}"
            print(f"   {etiket:<18} {ozet.sayi:>5} {ozet.en_buyuk:>10} {ozet.yalniz_sayisi:>7}")
        print(f"\n5) {kisi_metni(ilk)} kişisine en benzer 5 akademisyen:")
        for a, j in s.benzer_akademisyenler(ag, ilk.ad, 5, ilk.universite):
            print(f"   {j:.3f}  {a}")
        print("\nHatalı giriş örneği:")
        s.akademisyenin_alanlari(ag, "Olmayan Kişi")
    except AgHatasi as hata:
        print("  Hata:", hata)


if __name__ == "__main__":
    main()
