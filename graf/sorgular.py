"""1-5 numaralı sorgular.

Her fonksiyon bir `AkademikAg` alır. Olmayan ad verilirse `BulunamadiHatasi`,
aynı adda birden çok akademisyen varsa `BelirsizIsimHatasi` fırlatılır;
arayüz bunları yakalayıp mesajı gösterir.
"""

from __future__ import annotations

import heapq
from collections import deque
from dataclasses import dataclass
from typing import Iterable

from graf.akademik_ag import AkademikAg
from graf.hatalar import AgHatasi
from models import Akademisyen, Alan
from models.metin import anahtar


def _k_kontrol(k: int) -> None:
    if not isinstance(k, int) or k <= 0:
        raise AgHatasi(f"Sonuç sayısı pozitif bir tam sayı olmalı (verilen: {k!r}).")


def _ada_gore(d) -> str:
    return anahtar(d.ad)


# --- Sorgu 1: temel listeler -------------------------------------------
def alandaki_akademisyenler(ag: AkademikAg, alan_adi: str) -> list[Akademisyen]:
    """Bir alanda çalışan akademisyenler. O(d log d), d = alanın derecesi."""
    alan = ag.alan_bul(alan_adi)
    return sorted(ag.akademisyen_alan.komsular(alan), key=_ada_gore)


def akademisyenin_alanlari(
    ag: AkademikAg, ad: str, universite: str | None = None
) -> list[Alan]:
    """Bir akademisyenin alanları (veri setindeki sırasıyla). O(d)."""
    return ag.alanlari(ag.akademisyen_bul(ad, universite))


def universitedeki_akademisyenler(ag: AkademikAg, universite_adi: str) -> list[Akademisyen]:
    """Bir üniversitedeki akademisyenler. O(n log n)."""
    uni = ag.universite_bul(universite_adi)
    return sorted((a for a in ag.akademisyenler if ag.universitesi(a) == uni), key=_ada_gore)


# --- Sorgu 2: en kısa bağlantı yolu (BFS) -------------------------------
def en_kisa_yol(
    ag: AkademikAg,
    ad1: str,
    ad2: str,
    universite1: str | None = None,
    universite2: str | None = None,
) -> list | None:
    """Akademisyen-Alan grafında iki akademisyen arasındaki en kısa yol.

    Yol akademisyen ve alan düğümlerini sırayla içerir. Bağlantı yoksa None.
    BFS: O(V + E).
    """
    baslangic = ag.akademisyen_bul(ad1, universite1)
    hedef = ag.akademisyen_bul(ad2, universite2)
    if baslangic == hedef:
        return [baslangic]

    graf = ag.akademisyen_alan
    onceki = {baslangic: None}
    kuyruk = deque([baslangic])
    while kuyruk:
        dugum = kuyruk.popleft()
        for komsu in graf.komsular(dugum):
            if komsu in onceki:
                continue
            onceki[komsu] = dugum
            if komsu == hedef:
                return _yolu_kur(onceki, hedef)
            kuyruk.append(komsu)
    return None


def _yolu_kur(onceki: dict, hedef) -> list:
    yol = []
    dugum = hedef
    while dugum is not None:
        yol.append(dugum)
        dugum = onceki[dugum]
    yol.reverse()
    return yol


def yol_metni(yol: list | None) -> str:
    """Örnek: Ayşe Yılmaz → Machine Learning → John Smith"""
    if not yol:
        return "Bu iki akademisyen arasında bağlantı yok."
    return " → ".join(d.ad for d in yol)


# --- Sorgu 3: merkezi düğümler (derece) ---------------------------------
def en_cok_alanli_akademisyenler(ag: AkademikAg, k: int = 10) -> list[tuple[Akademisyen, int]]:
    """Akademisyen-Alan grafında derecesi en yüksek akademisyenler. O(n log k)."""
    _k_kontrol(k)
    derece = ag.akademisyen_alan.derece
    return heapq.nsmallest(
        k,
        ((a, derece(a)) for a in ag.akademisyenler),
        key=lambda x: (-x[1], _ada_gore(x[0])),
    )


def en_kalabalik_alanlar(ag: AkademikAg, k: int = 10) -> list[tuple[Alan, int]]:
    """En çok akademisyenin çalıştığı alanlar. O(m log k), m = alan sayısı."""
    _k_kontrol(k)
    derece = ag.akademisyen_alan.derece
    return heapq.nsmallest(
        k,
        ((alan, derece(alan)) for alan in ag.alanlar.values()),
        key=lambda x: (-x[1], _ada_gore(x[0])),
    )


# --- Sorgu 4: bağlantılı bileşenler -------------------------------------
@dataclass
class BilesenOzeti:
    bilesenler: list[list[Akademisyen]]  # büyükten küçüğe

    @property
    def sayi(self) -> int:
        return len(self.bilesenler)

    @property
    def en_buyuk(self) -> int:
        return len(self.bilesenler[0]) if self.bilesenler else 0

    @property
    def yalniz_sayisi(self) -> int:
        """Kimseyle ortak alanı olmayan (tek kişilik bileşen) akademisyen sayısı."""
        return sum(1 for b in self.bilesenler if len(b) == 1)


def baglantili_bilesenler(ag: AkademikAg, en_az_jaccard: float = 0.0) -> BilesenOzeti:
    """Benzerlik grafındaki bağlantılı bileşenler. Döngüsel BFS: O(V + E).

    Benzerlik grafında tek bir ortak alan kenar için yeterlidir; gerçek veride
    "Deep Learning" gibi kalabalık alanlar herkesi birbirine bağladığından graf
    neredeyse tek parçadır. `en_az_jaccard` verilirse yalnızca Jaccard'ı bu
    değere eşit ya da büyük kenarlar sayılır ve gerçek alt topluluklar görünür.
    """
    if not 0.0 <= en_az_jaccard <= 1.0:
        raise AgHatasi(f"Jaccard eşiği 0 ile 1 arasında olmalı (verilen: {en_az_jaccard!r}).")
    graf = ag.benzerlik
    if en_az_jaccard > 0:
        def komsular_al(dugum: Akademisyen) -> Iterable[Akademisyen]:
            return (k for k, j in graf.komsu_agirliklari(dugum).items() if j >= en_az_jaccard)
    else:
        komsular_al = graf.komsular
    ziyaret: set[Akademisyen] = set()
    bilesenler = []
    for kaynak in ag.akademisyenler:
        if kaynak in ziyaret:
            continue
        ziyaret.add(kaynak)
        bilesen = [kaynak]
        kuyruk = deque([kaynak])
        while kuyruk:
            for komsu in komsular_al(kuyruk.popleft()):
                if komsu not in ziyaret:
                    ziyaret.add(komsu)
                    bilesen.append(komsu)
                    kuyruk.append(komsu)
        bilesenler.append(bilesen)
    bilesenler.sort(key=len, reverse=True)
    return BilesenOzeti(bilesenler)


# --- Sorgu 5: en benzer akademisyenler (Jaccard) ------------------------
def benzer_akademisyenler(
    ag: AkademikAg, ad: str, k: int = 5, universite: str | None = None
) -> list[tuple[Akademisyen, float]]:
    """Seçilen akademisyene Jaccard benzerliği en yüksek k akademisyen.

    Benzerlik grafında yalnızca komşulara bakılır (ortak alanı olmayanların
    benzerliği 0'dır). O(d log k), d = akademisyenin benzerlik derecesi.
    """
    _k_kontrol(k)
    akademisyen = ag.akademisyen_bul(ad, universite)
    komsular = ag.benzerlik.komsu_agirliklari(akademisyen)
    return heapq.nsmallest(k, komsular.items(), key=lambda x: (-x[1], _ada_gore(x[0])))
