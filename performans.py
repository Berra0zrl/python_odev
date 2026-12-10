"""Performans analizi (ödev 4.4): Jaccard benzerliğinin iki yöntemle hesaplanması.

(a) Tüm çiftler  : her akademisyen çifti tek tek karşılaştırılır.
                   n kişi için n(n-1)/2 karşılaştırma -> O(n²).
(b) Ters indeks  : önce "alan -> o alanda çalışan akademisyenler" sözlüğü kurulur;
                   yalnızca aynı listede geçen, yani en az bir ortak alanı olan
                   çiftlere bakılır. Karşılaştırma sayısı Σ C(d, 2), d = alan derecesi.

İki yöntem de aynı sonucu üretir: {(i, j): jaccard}, yalnızca ortak alanı olan
çiftler için. Süreler `time` modülüyle (`time.perf_counter`) ölçülür.

(a) ve (b) bu dosyada, karşılaştırma için yalın biçimde yazılmıştır. Projenin
asıl kullandığı kod graf katmanındaki `AkademikAg._benzerlik_grafi`'dir (ters
indeks yöntemi + `Graf` nesnesine kenar ekleme); o da (c) olarak aynı örneklemde
ölçülür ve kurduğu kenar sayısının (a)/(b) ile aynı olduğu doğrulanır.

Kullanım:
    python performans.py                       # gerçek veri varsa onu, yoksa sentetik veriyi kullanır
    python performans.py --sentetik --boyutlar 100 500 1000 2000 --tekrar 3
    python performans.py --dosya data/processed/akademisyenler.json

Çıktılar `ciktilar/` klasörüne yazılır: performans.md (rapora yapıştırılacak
tablo), performans.csv ve performans.png (süre grafiği).
"""

from __future__ import annotations

import argparse
import csv
import gc
import random
import sys
import time
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

from graf.akademik_ag import AkademikAg, jaccard
from models import Akademisyen

KOK = Path(__file__).resolve().parent
CIKTI_DIZINI = KOK / "ciktilar"
GERCEK_VERI = KOK / "data" / "processed" / "akademisyenler.json"
VARSAYILAN_BOYUTLAR = (100, 250, 500, 1000, 2000, 3000)

Benzerlikler = dict[tuple[int, int], float]


# --- (a) ve (b) yöntemleri ---------------------------------------------------
# Girdi: her akademisyenin normalize alan kümesi (`Akademisyen.alan_anahtarlari`).
# Liste sırası akademisyenin numarasıdır; sonuçtaki (i, j) çiftlerinde i < j.


def benzerlik_tum_ciftler(kumeler: Sequence[frozenset[str]]) -> Benzerlikler:
    """(a) Kaba kuvvet: bütün n(n-1)/2 çift karşılaştırılır. O(n² · m)."""
    sonuc: Benzerlikler = {}
    n = len(kumeler)
    for i in range(n):
        a = kumeler[i]
        for j in range(i + 1, n):
            ortak = len(a & kumeler[j])  # ortak alan sayısı (küme kesişimi)
            if ortak:
                sonuc[(i, j)] = jaccard(ortak, len(a), len(kumeler[j]))
    return sonuc


def ters_indeks_kur(kumeler: Sequence[frozenset[str]]) -> dict[str, list[int]]:
    """alan -> o alanda çalışan akademisyenlerin numaraları (artan sırada)."""
    indeks: dict[str, list[int]] = {}
    for i, alanlar in enumerate(kumeler):
        for alan in alanlar:
            indeks.setdefault(alan, []).append(i)
    return indeks


def benzerlik_ters_indeks(kumeler: Sequence[frozenset[str]]) -> Benzerlikler:
    """(b) Ters indeks: yalnızca en az bir ortak alanı olan çiftlere bakılır.

    Her akademisyen i için, alanlarının indeks listelerindeki (i'den büyük
    numaralı) kişiler sayılır: j kaç listede geçiyorsa i ile o kadar ortak alanı
    vardır. Ortak alanı olmayan j hiçbir listede geçmediği için hiç incelenmez.
    Sonra Jaccard = ortak / (|A| + |B| - ortak). O(n + Σ C(d, 2)).
    """
    indeks = ters_indeks_kur(kumeler)
    sonuc: Benzerlikler = {}
    for i, alanlar in enumerate(kumeler):
        ortak: Counter[int] = Counter()
        for alan in alanlar:
            liste = indeks[alan]  # artan sırada
            # Yalnızca i'den sonrakiler: her çift bir kez sayılsın (i < j).
            ortak.update(liste[bisect_right(liste, i):])
        for j, sayi in ortak.items():
            sonuc[(i, j)] = jaccard(sayi, len(alanlar), len(kumeler[j]))
    return sonuc


def karsilastirma_sayilari(kumeler: Sequence[frozenset[str]]) -> tuple[int, int]:
    """Her yöntemin incelediği çift sayısı: (a) n(n-1)/2, (b) Σ C(d, 2)."""
    n = len(kumeler)
    tum = n * (n - 1) // 2
    indeksli = sum(len(k) * (len(k) - 1) // 2 for k in ters_indeks_kur(kumeler).values())
    return tum, indeksli


# --- ölçüm ---------------------------------------------------------------------
def sure_olc(fonksiyon: Callable, arguman, tekrar: int = 3) -> tuple[float, object]:
    """Fonksiyonu `tekrar` kez çalıştırıp en kısa süreyi (saniye) ve sonucu döndürür.

    En kısa süre alınır, çünkü ölçümü yalnızca dış etkenler (başka programlar,
    işletim sistemi) uzatabilir; en kısa olan algoritmanın gerçek maliyetine en
    yakın olandır (`timeit` modülü de böyle yapar). Ölçüm sırasında çöp toplayıcı
    kapatılır ki rastgele bir anda devreye girip sonucu bozmasın.
    """
    if tekrar < 1:
        raise ValueError("tekrar en az 1 olmalı")
    en_iyi = float("inf")
    sonuc = None
    gc_acikti = gc.isenabled()
    gc.disable()
    try:
        for _ in range(tekrar):
            baslangic = time.perf_counter()
            sonuc = fonksiyon(arguman)
            en_iyi = min(en_iyi, time.perf_counter() - baslangic)
    finally:
        if gc_acikti:
            gc.enable()
    return en_iyi, sonuc


@dataclass
class OlcumSatiri:
    n: int  # akademisyen sayısı
    tum_ciftler_sn: float  # (a)
    ters_indeks_sn: float  # (b)
    karsilastirma_tum: int  # (a)'nın incelediği çift sayısı
    karsilastirma_indeks: int  # (b)'nin incelediği çift sayısı
    benzer_cift: int  # en az bir ortak alanı olan çift (= benzerlik grafının kenarı)
    # (c) Projede gerçekten kullanılan kod: AkademikAg'ın benzerlik grafını
    # kurması (ters indeks + Graf nesnesine kenar ekleme). (a) ve (b) yalnızca
    # Jaccard sözlüğü üretir; (c) ayrıca Graf'ı da kurduğu için biraz daha yavaştır.
    akademik_ag_sn: float | None = None

    @property
    def hizlanma(self) -> float:
        """(b), (a)'dan kaç kat hızlı."""
        return self.tum_ciftler_sn / self.ters_indeks_sn if self.ters_indeks_sn else float("inf")

    @property
    def elenen_oran(self) -> float:
        """(b)'nin hiç bakmadan geçtiği çiftlerin oranı (ortak alanı olmayanlar)."""
        if not self.karsilastirma_tum:
            return 0.0
        return 1 - self.karsilastirma_indeks / self.karsilastirma_tum


def olcum_yap(
    akademisyenler: Sequence[Akademisyen],
    boyutlar: Sequence[int] = VARSAYILAN_BOYUTLAR,
    tekrar: int = 3,
    tohum: int = 0,
    ilerleme: Callable[[str], None] | None = None,
) -> list[OlcumSatiri]:
    """Her boyut için veriden rastgele (sabit tohumlu) bir örneklem alıp iki yöntemi ölçer.

    Örneklem rastgele seçilir; dosyadaki ilk n kişiyi almak birkaç üniversiteyi
    seçmek demek olurdu. Veriden büyük boyutlar atlanır, verinin tamamı her
    zaman son satır olarak ölçülür. İki yöntemin sonucu her boyutta karşılaştırılır;
    farklıysa `AssertionError` fırlatılır (ölçülen şeyin doğru olduğunun kanıtı).
    """
    toplam = len(akademisyenler)
    secilen = sorted({b for b in boyutlar if 0 < b < toplam} | ({toplam} if toplam else set()))
    r = random.Random(tohum)
    satirlar = []
    for n in secilen:
        orneklem = akademisyenler if n == toplam else r.sample(list(akademisyenler), n)
        kumeler = [a.alan_anahtarlari for a in orneklem]
        if ilerleme:
            ilerleme(f"n = {n}: ölçülüyor...")
        sure_a, sonuc_a = sure_olc(benzerlik_tum_ciftler, kumeler, tekrar)
        sure_b, sonuc_b = sure_olc(benzerlik_ters_indeks, kumeler, tekrar)
        if sonuc_a != sonuc_b:
            raise AssertionError(f"n={n}: iki yöntem farklı sonuç verdi!")
        # (c) graf katmanının kendi kurulumu; yalnızca benzerlik grafı yeniden kurulur.
        ag = AkademikAg(orneklem)
        sure_c, graf_c = sure_olc(AkademikAg._benzerlik_grafi, ag, tekrar)
        if len(ag.akademisyenler) == n and graf_c.kenar_sayisi != len(sonuc_a):
            raise AssertionError(f"n={n}: AkademikAg farklı sayıda kenar kurdu!")
        tum, indeksli = karsilastirma_sayilari(kumeler)
        satirlar.append(OlcumSatiri(n, sure_a, sure_b, tum, indeksli, len(sonuc_a), sure_c))
    return satirlar


# --- veri ----------------------------------------------------------------------
def sentetik_akademisyenler(
    n: int,
    alan_sayisi: int = 80,
    universite_sayisi: int = 50,
    zipf_us: float = 1.0,
    tohum: int = 0,
) -> list[Akademisyen]:
    """Gerçekçi dağılımlı yapay veri (yalnızca performans ölçümü için).

    Alan popülerliği Zipf dağılımına uyar: k. alanın seçilme ağırlığı 1 / k^us.
    us = 1 iken 1. alan 2.'nin iki, 3.'nün üç katı sık görülür (gerçek veride de
    "Machine Learning" gibi birkaç alan çok kalabalıktır); us = 0 iken bütün
    alanlar eşit sıklıktadır. Her kişinin 1-6 alanı vardır (OpenAlex en fazla 5
    konu verir, üniversite sayfası birkaç tane ekleyebilir).
    """
    r = random.Random(tohum)
    alanlar = [f"Alan {i:03d}" for i in range(alan_sayisi)]
    agirliklar = [1 / (i + 1) ** zipf_us for i in range(alan_sayisi)]
    return [
        Akademisyen(
            f"Sentetik Kişi {i}",
            birim=f"Sentetik Üniversite {r.randrange(universite_sayisi)} - Bilgisayar Mühendisliği",
            calisma_alanlari=r.choices(alanlar, agirliklar, k=r.randint(1, 6)),
        )
        for i in range(n)
    ]


def gercek_veriyi_yukle(dosya: Path) -> list[Akademisyen]:
    """1. kişinin doğrulayan yükleyicisiyle okur (hatalı satırları raporlar)."""
    from data_loader import akademisyenleri_yukle

    return akademisyenleri_yukle(dosya)


# --- çıktılar --------------------------------------------------------------------
def _sure_metni(saniye: float) -> str:
    return f"{saniye * 1000:.1f} ms" if saniye < 1 else f"{saniye:.2f} s"


def tablo_markdown(satirlar: Sequence[OlcumSatiri], veri_aciklamasi: str = "") -> str:
    """Rapora doğrudan yapıştırılabilecek Markdown tablosu."""
    basliklar = (
        "Akademisyen (n)",
        "(a) Tüm çiftler",
        "(b) Ters indeks",
        "Hızlanma (a/b)",
        "(a) incelenen çift",
        "(b) incelenen çift",
        "Hiç bakılmayan çift",
        "Benzer çift (kenar)",
        "(c) AkademikAg grafı",
    )
    satir_metinleri = [
        (
            f"{s.n:,}",
            _sure_metni(s.tum_ciftler_sn),
            _sure_metni(s.ters_indeks_sn),
            f"{s.hizlanma:.1f}×",
            f"{s.karsilastirma_tum:,}",
            f"{s.karsilastirma_indeks:,}",
            f"%{s.elenen_oran * 100:.1f}",
            f"{s.benzer_cift:,}",
            _sure_metni(s.akademik_ag_sn) if s.akademik_ag_sn is not None else "-",
        )
        for s in satirlar
    ]
    hizala = ["---:"] * len(basliklar)
    cizgiler = ["| " + " | ".join(basliklar) + " |", "|" + "|".join(hizala) + "|"]
    cizgiler += ["| " + " | ".join(m) + " |" for m in satir_metinleri]
    if veri_aciklamasi:
        cizgiler += ["", veri_aciklamasi]
    return "\n".join(cizgiler) + "\n"


def csv_yaz(satirlar: Sequence[OlcumSatiri], yol: Path) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    with yol.open("w", newline="", encoding="utf-8-sig") as f:
        yazici = csv.writer(f)
        yazici.writerow(
            ["n", "tum_ciftler_sn", "ters_indeks_sn", "hizlanma",
             "karsilastirma_tum", "karsilastirma_indeks", "benzer_cift", "akademik_ag_sn"]
        )
        for s in satirlar:
            yazici.writerow(
                [s.n, f"{s.tum_ciftler_sn:.6f}", f"{s.ters_indeks_sn:.6f}", f"{s.hizlanma:.2f}",
                 s.karsilastirma_tum, s.karsilastirma_indeks, s.benzer_cift,
                 "" if s.akademik_ag_sn is None else f"{s.akademik_ag_sn:.6f}"]
            )
    return yol


# Grafik renkleri: doğrulanmış kategorik paletin ilk iki rengi + metin/ızgara tonları.
_RENK_A = "#257de0"  # (a) tüm çiftler - mavi
_RENK_B = "#f47230"  # (b) ters indeks - turuncu
_RENK_C = "#2a9d55"  # (c) AkademikAg - yeşil
_METIN = "#191919"
_IKINCIL = "#666666"
_IZGARA = "#e6e6e6"


def grafik_ciz(satirlar: Sequence[OlcumSatiri], yol: Path, baslik: str = "") -> Path:
    """İki panelli süre grafiği: solda ölçülen süre, sağda incelenen çift sayısı.

    İki ölçü farklı birimde olduğu için tek grafikte iki y ekseni yerine yan yana
    iki panel kullanılır. pyplot yerine nesne tabanlı `Figure` kullanılır; böylece
    ekran/pencere gerektirmez ve menüdeki diğer çizimleri etkilemez.
    """
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter

    if not satirlar:
        raise ValueError("Çizilecek ölçüm yok.")
    n = [s.n for s in satirlar]
    fig = Figure(figsize=(11, 4.6), dpi=150, layout="constrained")
    sol, sag = fig.subplots(1, 2)

    paneller = (
        (sol, "Benzerlik hesabı süresi", "Süre (saniye)",
         [s.tum_ciftler_sn for s in satirlar], [s.ters_indeks_sn for s in satirlar],
         lambda v, _: f"{v:g}",
         [s.akademik_ag_sn for s in satirlar] if all(s.akademik_ag_sn is not None for s in satirlar) else None),
        (sag, "İncelenen akademisyen çifti", "Çift sayısı",
         [s.karsilastirma_tum for s in satirlar], [s.karsilastirma_indeks for s in satirlar],
         lambda v, _: f"{v / 1e6:g} M" if v >= 1e6 else f"{v:,.0f}",
         None),
    )
    for eksen, ad, y_etiketi, a, b, bicim, c in paneller:
        cizgiler = [(a, _RENK_A, "(a) Tüm çiftler"), (b, _RENK_B, "(b) Ters indeks")]
        if c is not None:
            cizgiler.append((c, _RENK_C, "(c) AkademikAg"))
        for degerler, renk, etiket in cizgiler:
            eksen.plot(n, degerler, color=renk, linewidth=2, marker="o", markersize=6,
                       markeredgecolor="white", markeredgewidth=1.5, label=etiket, zorder=3)
            # Doğrudan etiket: çizginin ucunda, rengi taşıyan işaret yanında koyu metin.
            eksen.annotate(etiket, (n[-1], degerler[-1]), xytext=(8, 0), textcoords="offset points",
                           va="center", fontsize=9, color=_METIN)
        eksen.set_title(ad, loc="left", fontsize=11, color=_METIN, pad=10)
        eksen.set_xlabel("Akademisyen sayısı (n)", fontsize=9, color=_IKINCIL)
        eksen.set_ylabel(y_etiketi, fontsize=9, color=_IKINCIL)
        eksen.yaxis.set_major_formatter(FuncFormatter(bicim))
        eksen.set_ylim(bottom=0)
        eksen.set_xlim(left=0, right=max(n) * 1.18)  # sağda etiketlere yer
        # Etiketler için açılan boşlukta, verinin ötesinde eksen işareti görünmesin.
        eksen.set_xticks([t for t in eksen.get_xticks() if 0 <= t <= max(n)])
        eksen.grid(axis="y", color=_IZGARA, linewidth=0.8)
        eksen.set_axisbelow(True)
        for kenar in ("top", "right"):
            eksen.spines[kenar].set_visible(False)
        for kenar in ("left", "bottom"):
            eksen.spines[kenar].set_color(_IZGARA)
        eksen.tick_params(colors=_IKINCIL, labelsize=8)
        eksen.legend(frameon=False, fontsize=8, loc="upper left", labelcolor=_METIN)
    if baslik:
        fig.suptitle(baslik, x=0.01, ha="left", fontsize=12, color=_METIN)

    yol.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(yol, facecolor="white")
    return yol


def raporla(
    satirlar: Sequence[OlcumSatiri], veri_aciklamasi: str, cikti_dizini: Path = CIKTI_DIZINI
) -> dict[str, Path]:
    """Markdown tablo, CSV ve PNG grafiği yazar; dosya yollarını döndürür."""
    cikti_dizini.mkdir(parents=True, exist_ok=True)
    md = cikti_dizini / "performans.md"
    md.write_text(
        "# Benzerlik hesabı: performans karşılaştırması\n\n"
        + tablo_markdown(satirlar, veri_aciklamasi),
        encoding="utf-8",
    )
    yollar = {"md": md, "csv": csv_yaz(satirlar, cikti_dizini / "performans.csv")}
    try:
        yollar["png"] = grafik_ciz(satirlar, cikti_dizini / "performans.png", veri_aciklamasi)
    except ImportError:
        print("Uyarı: matplotlib kurulu değil, grafik çizilmedi (pip install matplotlib).")
    return yollar


# --- komut satırı ------------------------------------------------------------------
def _argumanlar(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Benzerlik hesabı: tüm çiftler vs ters indeks")
    p.add_argument("--dosya", type=Path, default=None, help="akademisyen JSON/CSV dosyası")
    p.add_argument("--sentetik", action="store_true", help="gerçek veri yerine sentetik veri kullan")
    p.add_argument("--sentetik-n", type=int, default=max(VARSAYILAN_BOYUTLAR),
                   help="sentetik veride akademisyen sayısı")
    p.add_argument("--alan-sayisi", type=int, default=80, help="sentetik veride farklı alan sayısı")
    p.add_argument("--zipf", type=float, default=1.0,
                   help="sentetik veride alan popülerliğinin Zipf üssü (0 = hepsi eşit sıklıkta)")
    p.add_argument("--boyutlar", type=int, nargs="+", default=list(VARSAYILAN_BOYUTLAR))
    p.add_argument("--tekrar", type=int, default=3, help="her ölçümün tekrar sayısı (en kısası alınır)")
    p.add_argument("--cikti", type=Path, default=CIKTI_DIZINI)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):  # Windows konsolunda Türkçe/özel karakterler
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = _argumanlar(argv)
    if args.tekrar < 1 or args.sentetik_n < 2 or any(b < 2 for b in args.boyutlar):
        print("Hata: --tekrar en az 1, boyutlar ve --sentetik-n en az 2 olmalı.")
        return 2
    if args.alan_sayisi < 1 or args.zipf < 0:
        print("Hata: --alan-sayisi en az 1, --zipf negatif olmamalı.")
        return 2

    dosya = args.dosya or (GERCEK_VERI if GERCEK_VERI.exists() and not args.sentetik else None)
    if dosya is not None and not args.sentetik:
        if not dosya.exists():
            print(f"Hata: dosya bulunamadı: {dosya}")
            return 2
        akademisyenler = gercek_veriyi_yukle(dosya)
        universite_sayisi = len({a.universite for a in akademisyenler})
        aciklama = f"Veri: {dosya.name} ({len(akademisyenler)} akademisyen, {universite_sayisi} üniversite)"
    else:
        akademisyenler = sentetik_akademisyenler(args.sentetik_n, args.alan_sayisi, zipf_us=args.zipf)
        dagilim = f"Zipf üssü {args.zipf:g}" if args.zipf else "eşit dağılım"
        aciklama = (f"Veri: sentetik ({args.sentetik_n} akademisyen, 50 üniversite, "
                    f"{args.alan_sayisi} alan, {dagilim})")
    if len(akademisyenler) < 2:
        print("Hata: ölçüm için en az 2 akademisyen gerekli.")
        return 2

    print(aciklama)
    satirlar = olcum_yap(akademisyenler, args.boyutlar, args.tekrar, ilerleme=print)
    print()
    print(tablo_markdown(satirlar))
    print("İki yöntem her boyutta aynı sonucu verdi.")
    for tur, yol in raporla(satirlar, aciklama, args.cikti).items():
        print(f"{tur.upper():>4}: {yol}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
