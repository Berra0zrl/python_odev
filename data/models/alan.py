"""Çalışma alanı ve üniversite düğüm sınıfları."""

from __future__ import annotations

from models.metin import anahtar


class _AdliDugum:
    """Adıyla tanımlanan düğüm. Eşitlik büyük/küçük harf duyarsızdır."""

    __slots__ = ("ad", "anahtar")

    def __init__(self, ad: str) -> None:
        temiz = " ".join((ad or "").split())
        if not temiz:
            raise ValueError(f"{type(self).__name__} adı boş olamaz")
        self.ad = temiz
        self.anahtar = anahtar(temiz)

    def __eq__(self, diger: object) -> bool:
        # Farklı türler (Alan ve Universite) aynı adı taşısa da eşit değildir.
        if type(diger) is not type(self):
            return NotImplemented
        return self.anahtar == diger.anahtar

    def __hash__(self) -> int:
        return hash((type(self).__name__, self.anahtar))

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.ad!r})"

    def __str__(self) -> str:
        return self.ad


class Alan(_AdliDugum):
    """Bir çalışma alanı, ör. "Machine Learning"."""


class Universite(_AdliDugum):
    """Bir üniversite, ör. "Orta Doğu Teknik Üniversitesi"."""
