"""Akademisyen sınıfı.

Veri katmanıyla sözleşme korunur::

    Akademisyen(ad, unvan, birim, calisma_alanlari)

`data_loader.py` bu sınıfı ``from models import Akademisyen`` ile kullanır.
Graf katmanı için ek olarak `universite`, `bolum` ve `alan_anahtarlari`
özellikleri vardır.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from models.metin import anahtar

BIRIM_AYRACI = " - "
_AYIRAC = re.compile(r"[;,\n]+")


def _alan_listesi(deger: Any) -> list[str]:
    """Gelen değeri (str | iterable | None) tekrarsız alan listesine çevirir."""
    if deger is None:
        return []
    if isinstance(deger, str):
        parcalar: Iterable[Any] = _AYIRAC.split(deger)
    elif isinstance(deger, (list, tuple, set, frozenset)):
        parcalar = deger
    else:
        parcalar = [str(deger)]

    sonuc: list[str] = []
    gorulen: set[str] = set()
    for parca in parcalar:
        temiz = " ".join(str(parca).split())
        if not temiz:
            continue
        k = anahtar(temiz)
        if k in gorulen:
            continue
        gorulen.add(k)
        sonuc.append(temiz)
    return sonuc


class Akademisyen:
    """Tek bir akademisyen: ad, unvan, birim ve çalışma alanları."""

    def __init__(
        self,
        ad: str,
        unvan: str = "",
        birim: str = "",
        calisma_alanlari: Any = None,
    ) -> None:
        self.ad = " ".join((ad or "").split())
        self.unvan = (unvan or "").strip()
        self.birim = (birim or "").strip()
        self.calisma_alanlari = _alan_listesi(calisma_alanlari)

    @property
    def universite(self) -> str:
        """Birimin ayraçtan önceki kısmı: "ODTÜ - Bilgisayar Müh." -> "ODTÜ"."""
        return self.birim.split(BIRIM_AYRACI, 1)[0].strip()

    @property
    def bolum(self) -> str:
        parcalar = self.birim.split(BIRIM_AYRACI, 1)
        return parcalar[1].strip() if len(parcalar) > 1 else ""

    @property
    def alan_anahtarlari(self) -> frozenset[str]:
        """Karşılaştırma için normalize edilmiş alan kümesi (Jaccard bununla hesaplanır)."""
        return frozenset(anahtar(a) for a in self.calisma_alanlari)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ad": self.ad,
            "unvan": self.unvan,
            "birim": self.birim,
            "calisma_alanlari": list(self.calisma_alanlari),
        }

    @classmethod
    def from_dict(cls, veri: dict[str, Any]) -> "Akademisyen":
        """Sözlükten nesne üretir. Doğrulama `data_loader` katmanının işidir."""
        return cls(
            ad=veri.get("ad", ""),
            unvan=veri.get("unvan", ""),
            birim=veri.get("birim", ""),
            calisma_alanlari=veri.get("calisma_alanlari", []),
        )

    def __repr__(self) -> str:
        return (
            f"Akademisyen(ad={self.ad!r}, unvan={self.unvan!r}, "
            f"birim={self.birim!r}, calisma_alanlari={self.calisma_alanlari!r})"
        )

    def __str__(self) -> str:
        unvan = f"{self.unvan} " if self.unvan else ""
        return f"{unvan}{self.ad} ({self.universite})"

    # Nesne graf düğümü ve sözlük anahtarı olarak çok sık hash'lenir. Kimlik bir kez
    # hesaplanıp saklanır; dört alandan biri yeniden atanırsa önbellek silinir.
    # (calisma_alanlari listesi yerinde değiştirilmemelidir.)
    _KIMLIK_ALANLARI = frozenset({"ad", "unvan", "birim", "calisma_alanlari"})

    def __setattr__(self, isim: str, deger: Any) -> None:
        if isim in Akademisyen._KIMLIK_ALANLARI:
            self.__dict__.pop("_kimlik_onbellek", None)
        super().__setattr__(isim, deger)

    def _kimlik(self) -> tuple:
        kimlik = self.__dict__.get("_kimlik_onbellek")
        if kimlik is None:
            kimlik = (self.ad, self.unvan, self.birim, self.alan_anahtarlari)
            self.__dict__["_kimlik_onbellek"] = (kimlik, hash(kimlik))
            return kimlik
        return kimlik[0]

    def __eq__(self, diger: object) -> bool:
        if not isinstance(diger, Akademisyen):
            return NotImplemented
        return self._kimlik() == diger._kimlik()

    def __hash__(self) -> int:
        # Graflarda her kenar işleminde çağrılır; önbellek varken tek sözlük okuması.
        onbellek = self.__dict__.get("_kimlik_onbellek")
        if onbellek is None:
            self._kimlik()
            onbellek = self.__dict__["_kimlik_onbellek"]
        return onbellek[1]
