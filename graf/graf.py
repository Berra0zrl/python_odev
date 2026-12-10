"""Kendi yazdığımız yönsüz, ağırlıklı graf yapısı (komşuluk listesi).

İç gösterim: ``{dugum: {komsu: agirlik}}``. Yönsüz olduğu için her kenar
iki düğümün sözlüğünde de saklanır. Düğüm, hash'lenebilen herhangi bir
nesne olabilir (Akademisyen, Alan, Universite).
"""

from __future__ import annotations

from typing import Hashable, Iterable, Iterator

from graf.hatalar import DugumYok


class Graf:
    def __init__(self, ad: str = "") -> None:
        self.ad = ad
        self._komsu: dict[Hashable, dict[Hashable, float]] = {}
        self._kenar_sayisi = 0

    # --- güncelleme ---------------------------------------------------
    def dugum_ekle(self, dugum: Hashable) -> None:
        """Düğüm yoksa ekler; varsa bir şey yapmaz. O(1)."""
        self._komsu.setdefault(dugum, {})

    def kenar_ekle(self, u: Hashable, v: Hashable, agirlik: float = 1) -> None:
        """u-v kenarını verilen ağırlıkla ekler veya ağırlığını değiştirir. O(1)."""
        if u == v:
            raise ValueError(f"Kendine kenar eklenemez: {u}")
        self.dugum_ekle(u)
        self.dugum_ekle(v)
        if v not in self._komsu[u]:
            self._kenar_sayisi += 1
        self._komsu[u][v] = agirlik
        self._komsu[v][u] = agirlik

    def toplu_kenar_ekle(
        self, dugumler: list[Hashable], kenarlar: Iterable[tuple[int, int, float]]
    ) -> None:
        """Numaralı düğüm listesi üzerinden çok sayıda kenarı hızlıca ekler.

        `kenarlar` öğeleri ``(i, j, agirlik)``'dır; i ve j, `dugumler` listesindeki
        sıra numaralarıdır ve i != j olmalıdır. `kenar_ekle` her kenarda düğümleri
        birkaç kez hash'ler ve karşılaştırır; burada her düğümün komşu sözlüğü bir
        kez alınır. Benzerlik grafındaki ~1 milyon kenar için 3-4 kat hızlıdır.
        Sonuç, aynı kenarları `kenar_ekle` ile tek tek eklemekle aynıdır.
        """
        sozlukler = [self._komsu.setdefault(d, {}) for d in dugumler]
        for i, j, agirlik in kenarlar:
            if i == j:
                raise ValueError(f"Kendine kenar eklenemez: {dugumler[i]}")
            sozlukler[i][dugumler[j]] = agirlik
            sozlukler[j][dugumler[i]] = agirlik
        self._kenar_sayisi = sum(len(k) for k in self._komsu.values()) // 2

    def agirlik_artir(self, u: Hashable, v: Hashable, miktar: float = 1) -> None:
        """Kenar yoksa `miktar` ağırlıkla oluşturur, varsa ağırlığına ekler. O(1)."""
        self.kenar_ekle(u, v, self.agirlik(u, v, varsayilan=0) + miktar)

    # --- sorgu --------------------------------------------------------
    def __contains__(self, dugum: object) -> bool:
        return dugum in self._komsu

    def __len__(self) -> int:
        return len(self._komsu)

    def _komsu_sozlugu(self, dugum: Hashable) -> dict[Hashable, float]:
        try:
            return self._komsu[dugum]
        except KeyError:
            raise DugumYok(dugum) from None

    def komsular(self, dugum: Hashable) -> list[Hashable]:
        return list(self._komsu_sozlugu(dugum))

    def komsu_agirliklari(self, dugum: Hashable) -> dict[Hashable, float]:
        """Komşu -> ağırlık sözlüğünün kopyası (dışarıdan değiştirilemesin)."""
        return dict(self._komsu_sozlugu(dugum))

    def derece(self, dugum: Hashable) -> int:
        return len(self._komsu_sozlugu(dugum))

    def agirlik(self, u: Hashable, v: Hashable, varsayilan: float | None = None) -> float:
        """u-v kenarının ağırlığı. Kenar yoksa `varsayilan` döner; o da yoksa hata."""
        agirlik = self._komsu_sozlugu(u).get(v) if u in self._komsu else None
        if agirlik is not None:
            return agirlik
        if varsayilan is not None:
            return varsayilan
        raise DugumYok(f"{u} - {v} kenarı")

    def kenar_var_mi(self, u: Hashable, v: Hashable) -> bool:
        return u in self._komsu and v in self._komsu[u]

    def dugumler(self) -> list[Hashable]:
        return list(self._komsu)

    def kenarlar(self) -> Iterator[tuple[Hashable, Hashable, float]]:
        """Her kenarı bir kez üretir: (u, v, agirlik)."""
        gorulen: set[Hashable] = set()
        for u, komsular in self._komsu.items():
            for v, agirlik in komsular.items():
                if v not in gorulen:
                    yield u, v, agirlik
            gorulen.add(u)

    @property
    def dugum_sayisi(self) -> int:
        return len(self._komsu)

    @property
    def kenar_sayisi(self) -> int:
        return self._kenar_sayisi

    def alt_graf(self, dugumler) -> "Graf":
        """Verilen düğümler ve aralarındaki kenarlardan oluşan alt graf (çizim için)."""
        secilen = set(dugumler)
        alt = Graf(f"{self.ad} (alt graf)")
        for d in secilen:
            if d in self._komsu:
                alt.dugum_ekle(d)
        for u in alt.dugumler():
            for v, agirlik in self._komsu[u].items():
                if v in secilen:
                    alt._komsu[u][v] = agirlik
        alt._kenar_sayisi = sum(len(k) for k in alt._komsu.values()) // 2
        return alt

    def to_networkx(self):
        """Görselleştirme için NetworkX grafına çevirir.

        Düğüm nitelikleri: ``tur`` (sınıf adı) ve ``etiket`` (görünen ad).
        """
        import networkx as nx

        g = nx.Graph(ad=self.ad)
        for d in self._komsu:
            g.add_node(d, tur=type(d).__name__, etiket=getattr(d, "ad", str(d)))
        for u, v, agirlik in self.kenarlar():
            g.add_edge(u, v, weight=agirlik)
        return g

    def __repr__(self) -> str:
        return f"Graf({self.ad!r}, dugum={self.dugum_sayisi}, kenar={self.kenar_sayisi})"
