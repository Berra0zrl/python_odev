"""Graf katmanının kullanıcıya gösterilebilir hataları.

Arayüz bu hataları yakalayıp `str(hata)` mesajını göstermelidir; program çökmez.
"""

from __future__ import annotations


class AgHatasi(Exception):
    """Graf katmanındaki tüm beklenen hataların temel sınıfı."""


class DugumYok(AgHatasi, KeyError):
    def __init__(self, dugum: object) -> None:
        super().__init__(f"Düğüm grafta yok: {dugum}")
        self.dugum = dugum

    def __str__(self) -> str:  # KeyError mesajı tırnaklı basmasın
        return self.args[0]


class BulunamadiHatasi(AgHatasi):
    """Aranan akademisyen, alan veya üniversite yok. `oneriler` benzer adları tutar."""

    def __init__(self, tur: str, ad: str, oneriler: list[str] | None = None) -> None:
        self.oneriler = oneriler or []
        mesaj = f"'{ad}' adında bir {tur} bulunamadı."
        if self.oneriler:
            mesaj += " Bunu mu demek istediniz: " + ", ".join(self.oneriler) + "?"
        super().__init__(mesaj)


class BelirsizIsimHatasi(AgHatasi):
    """Aynı adı taşıyan birden çok akademisyen var; üniversite belirtilmeli."""

    def __init__(self, ad: str, adaylar: list) -> None:
        self.adaylar = adaylar
        secenekler = ", ".join(a.universite for a in adaylar)
        super().__init__(
            f"'{ad}' adında {len(adaylar)} akademisyen var ({secenekler}). "
            "Lütfen üniversiteyi de belirtin."
        )
