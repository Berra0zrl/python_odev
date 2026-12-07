"""Akademisyen listesinden dört grafın kurulması.

1. Akademisyen-Alan : akademisyen -- çalıştığı alan (ağırlıksız, 1)
2. Benzerlik        : iki akademisyen, en az bir ortak alan varsa; ağırlık Jaccard
3. Alan             : aynı akademisyende birlikte görülen iki alan; ağırlık birlikte görülme sayısı
4. Üniversite-Alan  : üniversite -- alan; ağırlık o alandaki akademisyen sayısı
"""

from __future__ import annotations

import difflib
from itertools import combinations
from typing import Iterable

from graf.graf import Graf
from graf.hatalar import BelirsizIsimHatasi, BulunamadiHatasi
from models import Akademisyen, Alan, Universite
from models.metin import anahtar


class AkademikAg:
    def __init__(self, akademisyenler: Iterable[Akademisyen]) -> None:
        self.akademisyenler: list[Akademisyen] = []
        self.alanlar: dict[str, Alan] = {}  # anahtar -> Alan
        self.universiteler: dict[str, Universite] = {}  # anahtar -> Universite
        self.atlananlar: list[tuple[Akademisyen, str]] = []

        self._alanlari: dict[Akademisyen, list[Alan]] = {}
        self._universitesi: dict[Akademisyen, Universite] = {}
        self._ad_dizini: dict[str, list[Akademisyen]] = {}

        for akademisyen in akademisyenler:
            self._ekle(akademisyen)

        self.akademisyen_alan = self._akademisyen_alan_grafi()
        self.benzerlik = self._benzerlik_grafi()
        self.alan_grafi = self._alan_grafi()
        self.universite_alan = self._universite_alan_grafi()

    # --- veri hazırlama -----------------------------------------------
    def _ekle(self, a: Akademisyen) -> None:
        if not a.ad or not a.universite:
            self.atlananlar.append((a, "ad veya üniversite boş"))
            return
        if not a.calisma_alanlari:
            self.atlananlar.append((a, "çalışma alanı yok"))
            return
        if a in self._alanlari:
            self.atlananlar.append((a, "aynı kayıt tekrar ediyor"))
            return

        alanlar = []
        for ad in a.calisma_alanlari:
            alan = self.alanlar.setdefault(anahtar(ad), Alan(ad))
            if alan not in alanlar:
                alanlar.append(alan)
        universite = self.universiteler.setdefault(anahtar(a.universite), Universite(a.universite))

        self.akademisyenler.append(a)
        self._alanlari[a] = alanlar
        self._universitesi[a] = universite
        self._ad_dizini.setdefault(anahtar(a.ad), []).append(a)

    def alanlari(self, a: Akademisyen) -> list[Alan]:
        return list(self._alanlari[a])

    def universitesi(self, a: Akademisyen) -> Universite:
        return self._universitesi[a]

    # --- graf kurulumu --------------------------------------------------
    def _akademisyen_alan_grafi(self) -> Graf:
        g = Graf("Akademisyen-Alan")
        for a in self.akademisyenler:
            g.dugum_ekle(a)
            for alan in self._alanlari[a]:
                g.kenar_ekle(a, alan)
        return g

    def _benzerlik_grafi(self) -> Graf:
        """PDF'teki yöntem: bir alanın komşuları o alanda çalışan akademisyenlerdir.

        Her alan için bu listedeki her çiftin ortak alan sayısı bir artırılır, sonra
        Jaccard = ortak / (|A| + |B| - ortak) kenar ağırlığı olur.
        Yalnızca en az bir ortak alanı olan çiftlere bakıldığı için bu, ters indeks
        (alan -> akademisyenler) yöntemidir.
        """
        kisiler = self.akademisyenler
        sira = {a: i for i, a in enumerate(kisiler)}
        # Sayım, nesneler yerine tam sayı indeks çiftleriyle yapılır (daha hızlı hash).
        ortak: dict[tuple[int, int], int] = {}
        for alan in self.alanlar.values():
            calisanlar = sorted(sira[a] for a in self.akademisyen_alan.komsular(alan))
            for cift in combinations(calisanlar, 2):
                ortak[cift] = ortak.get(cift, 0) + 1

        g = Graf("Akademisyen Benzerlik")
        for a in kisiler:
            g.dugum_ekle(a)  # hiç benzeri olmayanlar da bileşen sayılır
        alan_sayisi = [len(self._alanlari[a]) for a in kisiler]
        for (i, j), sayi in ortak.items():
            g.kenar_ekle(kisiler[i], kisiler[j], jaccard(sayi, alan_sayisi[i], alan_sayisi[j]))
        return g

    def _alan_grafi(self) -> Graf:
        g = Graf("Alan")
        for alan in self.alanlar.values():
            g.dugum_ekle(alan)
        for a in self.akademisyenler:
            for x, y in combinations(self._alanlari[a], 2):
                g.agirlik_artir(x, y)
        return g

    def _universite_alan_grafi(self) -> Graf:
        g = Graf("Universite-Alan")
        for a in self.akademisyenler:
            for alan in self._alanlari[a]:
                g.agirlik_artir(self._universitesi[a], alan)
        return g

    # --- ad ile bulma ---------------------------------------------------
    def akademisyen_bul(self, ad: str, universite: str | None = None) -> Akademisyen:
        """Adı (büyük/küçük harf ve Türkçe i duyarsız) eşleşen tek akademisyeni döndürür."""
        adaylar = self._ad_dizini.get(anahtar(ad or ""), [])
        if universite:
            uni = anahtar(universite)
            adaylar = [a for a in adaylar if anahtar(a.universite) == uni]
        if not adaylar:
            raise BulunamadiHatasi("akademisyen", ad, self._oneriler(ad, self._ad_dizini))
        if len(adaylar) > 1:
            raise BelirsizIsimHatasi(ad, adaylar)
        return adaylar[0]

    def alan_bul(self, ad: str) -> Alan:
        alan = self.alanlar.get(anahtar(ad or ""))
        if alan is None:
            raise BulunamadiHatasi("alan", ad, self._oneriler(ad, self.alanlar))
        return alan

    def universite_bul(self, ad: str) -> Universite:
        uni = self.universiteler.get(anahtar(ad or ""))
        if uni is None:
            raise BulunamadiHatasi("üniversite", ad, self._oneriler(ad, self.universiteler))
        return uni

    @staticmethod
    def _oneriler(ad: str, dizin: dict) -> list[str]:
        """Yazım hatasına karşı en yakın 3 adı önerir."""
        yakinlar = difflib.get_close_matches(anahtar(ad or ""), list(dizin), n=3, cutoff=0.6)
        sonuc = []
        for k in yakinlar:
            deger = dizin[k]
            sonuc.append(deger[0].ad if isinstance(deger, list) else deger.ad)
        return sonuc

    def ozet(self) -> dict[str, tuple[int, int]]:
        """Her graf için (düğüm sayısı, kenar sayısı)."""
        graflar = (self.akademisyen_alan, self.benzerlik, self.alan_grafi, self.universite_alan)
        return {g.ad: (g.dugum_sayisi, g.kenar_sayisi) for g in graflar}


def jaccard(ortak: int, a_sayisi: int, b_sayisi: int) -> float:
    """|A ∩ B| / |A ∪ B|; birleşim = |A| + |B| - ortak."""
    birlesim = a_sayisi + b_sayisi - ortak
    return ortak / birlesim if birlesim else 0.0
