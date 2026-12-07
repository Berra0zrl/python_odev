"""Akademisyen veri sınıfı.

DİKKAT - EKİP SÖZLEŞMESİ
========================
Bu sınıfın asıl sahibi graf katmanını yazan ekip arkadaşıdır. Buradaki
sürüm, veri katmanının (benim modüllerim) bağımsız çalışabilmesi ve test
edilebilmesi için yazılmış **geçici bir sözleşme uygulamasıdır**.

Değişmez sözleşme::

    Akademisyen(ad, unvan, birim, calisma_alanlari)

* `ad`, `unvan`, `birim`  -> str
* `calisma_alanlari`      -> list[str] (tekilleştirilmiş, sırası korunmuş)

Arkadaşımın sınıfı bu imzayı koruduğu sürece `data_loader.py` içinde tek
satırlık bir import değişikliğiyle onun sınıfı kullanılabilir. Bu yüzden
`data_loader` burada tanımlı sınıfa değil, `models` paketinin dışa aktardığı
`Akademisyen` adına bağlı kalmalıdır.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

_AYIRAC = re.compile(r"[;,\n]+")


def _alan_listesi(deger: Any) -> list[str]:
    """Gelen değeri (str | iterable | None) tekilleştirilmiş listeye çevirir."""
    if deger is None:
        return []
    if isinstance(deger, str):
        parcalar: Iterable[str] = _AYIRAC.split(deger)
    elif isinstance(deger, (list, tuple, set, frozenset)):
        parcalar = deger
    else:  # beklenmeyen tip: tek elemanlı liste gibi davran
        parcalar = [str(deger)]

    sonuc: list[str] = []
    gorulen: set[str] = set()
    for parca in parcalar:
        temiz = str(parca).strip()
        if not temiz:
            continue
        anahtar = temiz.casefold()
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        sonuc.append(temiz)
    return sonuc


class Akademisyen:
    """Tek bir akademisyeni temsil eden veri sınıfı (geçici sözleşme).

    Args:
        ad: Akademisyenin adı soyadı.
        unvan: "Prof. Dr.", "Doç. Dr.", "Dr. Öğr. Üyesi" gibi unvan.
        birim: "Üniversite - Bölüm" biçiminde birim bilgisi.
        calisma_alanlari: Çalışma alanları listesi veya ";" ile ayrılmış metin.
    """

    def __init__(
        self,
        ad: str,
        unvan: str = "",
        birim: str = "",
        calisma_alanlari: Any = None,
    ) -> None:
        self.ad = (ad or "").strip()
        self.unvan = (unvan or "").strip()
        self.birim = (birim or "").strip()
        self.calisma_alanlari = _alan_listesi(calisma_alanlari)

    # ------------------------------------------------------------------ #
    # Dönüşümler
    # ------------------------------------------------------------------ #
    def to_dict(self) -> dict[str, Any]:
        """Nesneyi yalnızca izin verilen 4 anahtarlı sözlüğe çevirir."""
        return {
            "ad": self.ad,
            "unvan": self.unvan,
            "birim": self.birim,
            "calisma_alanlari": list(self.calisma_alanlari),
        }

    @classmethod
    def from_dict(cls, veri: dict[str, Any]) -> "Akademisyen":
        """Sözlükten nesne üretir; eksik alanları boş kabul eder.

        Doğrulama yapmaz: geçerlilik kontrolü `data_loader` katmanının işidir.
        """
        return cls(
            ad=veri.get("ad", ""),
            unvan=veri.get("unvan", ""),
            birim=veri.get("birim", ""),
            calisma_alanlari=veri.get("calisma_alanlari", []),
        )

    # ------------------------------------------------------------------ #
    # Python protokolü
    # ------------------------------------------------------------------ #
    def __repr__(self) -> str:
        return (
            f"Akademisyen(ad={self.ad!r}, unvan={self.unvan!r}, "
            f"birim={self.birim!r}, calisma_alanlari={self.calisma_alanlari!r})"
        )

    def __eq__(self, diger: object) -> bool:
        if not isinstance(diger, Akademisyen):
            return NotImplemented
        return (
            self.ad == diger.ad
            and self.unvan == diger.unvan
            and self.birim == diger.birim
            and {a.casefold() for a in self.calisma_alanlari}
            == {a.casefold() for a in diger.calisma_alanlari}
        )

    def __hash__(self) -> int:
        return hash((self.ad, self.unvan, self.birim, tuple(sorted(self.calisma_alanlari))))

    def __str__(self) -> str:
        alanlar = "; ".join(self.calisma_alanlari) or "-"
        return f"{self.ad} ({self.unvan or 'unvan yok'}) | {self.birim} | {alanlar}"
