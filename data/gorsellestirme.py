"""Görselleştirme (ödev 4.5): NetworkX + Matplotlib ile iki tür çizim.

1. Genel görünüm  : dört graftan birinin tamamı; düğüm boyutu dereceye göre.
2. Yakın çevre    : seçilen bir akademisyenin, alanın veya üniversitenin çevresi
                    (alt graf). Yüzlerce düğümlü grafik tek resimde okunamadığı
                    için asıl incelemeler bu çizimlerle yapılır.

Her çizim iki adımdır:
    cizim = akademisyen_cevresi(ag, "Ayşe Yılmaz")   # 1) neyi çizeceğimizi seç (NetworkX grafı)
    yol = ciz(cizim)                                  # 2) Matplotlib ile PNG olarak kaydet

Seçme adımı çizimden ayrı olduğu için hangi düğümlerin seçildiği test edilebilir.
Çizimler `ciktilar/` klasörüne kaydedilir. pyplot yerine nesne tabanlı `Figure`
kullanılır: ekran/pencere gerektirmez, menü çizimden sonra dosyayı açar.
"""

from __future__ import annotations

import heapq
import math
import random
import re
import textwrap
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import networkx as nx

from graf.akademik_ag import AkademikAg
from graf.graf import Graf
from graf.hatalar import AgHatasi
from graf.ileri_sorgular import alani_coz, benzer_universiteler
from graf.sorgular import _ada_gore
from models import Akademisyen, Alan

CIKTI_DIZINI = Path(__file__).resolve().parent / "ciktilar"

# Doğrulanmış kategorik paletin ilk üç rengi (üçü her çiftte renk körlüğüne dayanıklı).
TUR_RENKLERI = {"Akademisyen": "#257de0", "Alan": "#f47230", "Universite": "#00b894"}
TUR_ADLARI = {"Akademisyen": "Akademisyen", "Alan": "Çalışma alanı", "Universite": "Üniversite"}
_METIN = "#191919"
_IKINCIL = "#666666"
_KENAR = "#b4b4b4"

BUYUK_GRAF = 500  # bu kadar düğümden fazlası için hızlı (alan temelli) yerleşim

GRAF_ADLARI = {
    "akademisyen-alan": "Akademisyen–Alan",
    "benzerlik": "Akademisyen benzerlik",
    "alan": "Alan",
    "universite-alan": "Üniversite–Alan",
}


@dataclass
class Cizim:
    """Çizilecek alt graf ve görünüm bilgileri (çizimden bağımsız, test edilebilir)."""

    graf: nx.Graph
    baslik: str
    alt_baslik: str = ""
    merkez: object = None  # yakın çevre çizimlerinde ortadaki düğüm
    derece: dict = field(default_factory=dict)  # düğüm -> boyut için kullanılan derece
    etiketler: dict = field(default_factory=dict)  # düğüm -> yazı
    kenar_etiketleri: dict = field(default_factory=dict)  # (u, v) -> yazı
    agirlikli: bool = False  # kenar kalınlığı ağırlığa göre mi
    dosya_adi: str = "cizim"
    pos: dict | None = None  # önceden hesaplanmış yerleşim
    halkalar: list | None = None  # yakın çevre: [[merkez], 1 adım uzaktakiler, 2 adım ...]


# --- yardımcılar ------------------------------------------------------------
def _tur(d) -> str:
    return type(d).__name__


def _kisa(metin: str, genislik: int = 18) -> str:
    """Uzun adları (ör. OpenAlex konuları) iki satıra böler."""
    satirlar = textwrap.wrap(metin, genislik)
    if len(satirlar) > 2:
        satirlar = satirlar[:2]
        satirlar[1] = satirlar[1][: genislik - 1] + "…"
    return "\n".join(satirlar) or metin


def _dosya_adi(metin: str) -> str:
    """'Ayşe Yılmaz' -> 'ayse_yilmaz' (dosya adında Türkçe karakter/boşluk olmasın)."""
    metin = metin.replace("ı", "i").replace("İ", "I")
    sade = unicodedata.normalize("NFKD", metin).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", sade.lower()).strip("_")[:60] or "cizim"


def _graf_sec(ag: AkademikAg, graf_adi: str) -> Graf:
    graflar = {
        "akademisyen-alan": ag.akademisyen_alan,
        "benzerlik": ag.benzerlik,
        "alan": ag.alan_grafi,
        "universite-alan": ag.universite_alan,
    }
    try:
        return graflar[graf_adi]
    except KeyError:
        raise AgHatasi(
            f"Bilinmeyen graf: {graf_adi!r}. Seçenekler: {', '.join(graflar)}"
        ) from None


def _pozitif(sayi: int, ad: str) -> None:
    if not isinstance(sayi, int) or sayi <= 0:
        raise AgHatasi(f"{ad} pozitif bir tam sayı olmalı (verilen: {sayi!r}).")


# --- 1) Genel görünüm -------------------------------------------------------
def genel_ag(
    ag: AkademikAg, graf_adi: str = "akademisyen-alan", en_fazla_kenar: int = 6000,
    etiket_sayisi: int = 12,
) -> Cizim:
    """Seçilen grafın tamamı; düğüm boyutu dereceye göre, en yüksek dereceliler etiketli.

    Ağırlıklı graflarda kenar sayısı `en_fazla_kenar`'ı aşarsa yalnızca en ağır
    kenarlar gösterilir (benzerlik grafı binlerce kişide milyonlarca kenar içerir;
    hepsini çizmek hem dakikalar sürer hem de tek bir siyah leke olarak görünür).
    Akademisyen–Alan grafı ağırlıksız olduğu için ("en güçlü" kenar yoktur) her
    zaman tamamı çizilir; kenar sayısı zaten kişi başına birkaç tanedir.
    Düğüm boyutları grafın gerçek derecelerine göredir. Yerleşim için bkz.
    `alan_temelli_yerlesim`.
    """
    _pozitif(en_fazla_kenar, "Kenar sınırı")
    _pozitif(etiket_sayisi, "Etiket sayısı")
    kaynak = _graf_sec(ag, graf_adi)
    if kaynak.dugum_sayisi == 0:
        raise AgHatasi("Çizilecek veri yok: graf boş.")

    toplam_kenar = kaynak.kenar_sayisi
    if toplam_kenar > en_fazla_kenar and graf_adi != "akademisyen-alan":
        kenarlar = heapq.nlargest(en_fazla_kenar, kaynak.kenarlar(), key=lambda k: k[2])
        g = nx.Graph()
        g.add_weighted_edges_from(kenarlar)
        alt_baslik = (f"{toplam_kenar:,} kenarın en güçlü {en_fazla_kenar:,} tanesi gösteriliyor"
                      f" · {g.number_of_nodes():,}/{kaynak.dugum_sayisi:,} düğüm")
    else:
        g = nx.Graph()
        g.add_nodes_from(kaynak.dugumler())
        g.add_weighted_edges_from(kaynak.kenarlar())
        alt_baslik = f"{kaynak.dugum_sayisi:,} düğüm · {toplam_kenar:,} kenar"

    derece = {d: kaynak.derece(d) for d in g.nodes}
    en_buyukler = heapq.nlargest(etiket_sayisi, g.nodes, key=lambda d: (derece[d], -len(d.ad)))
    return Cizim(
        graf=g,
        baslik=f"{GRAF_ADLARI[graf_adi]} grafı — genel görünüm",
        alt_baslik=alt_baslik + " · düğüm boyutu = derece",
        derece=derece,
        etiketler={d: _kisa(d.ad) for d in en_buyukler},
        agirlikli=graf_adi != "akademisyen-alan",
        dosya_adi=f"genel_{graf_adi}",
        # Küçük graflarda spring_layout hızlıdır ve daha iyi dağıtır; binlerce düğümde
        # O(n²) olduğu için yavaşlar, o zaman alan temelli yerleşim kullanılır.
        pos=alan_temelli_yerlesim(ag, g.nodes) if g.number_of_nodes() > BUYUK_GRAF else None,
    )


def parcali_yerlesim(g: nx.Graph, **ayarlar) -> dict:
    """Bağlantısız parçaları olan graf için spring_layout.

    spring_layout birbirine bağlı olmayan parçaları birbirinden iter; tek bir
    yalnız düğüm bile köşeye savrulur ve asıl küme resmin ortasında küçücük
    kalır. Bu yüzden en büyük parça tek başına yerleştirilir ([-1, 1] karesine
    yayılır), küçük parçalar (yalnız düğümler dâhil) altına bir ızgara hâlinde
    dizilir.
    """
    parcalar = sorted(nx.connected_components(g), key=len, reverse=True)
    if len(parcalar) <= 1:
        return nx.spring_layout(g, seed=42, **ayarlar)
    pos = nx.spring_layout(g.subgraph(parcalar[0]), seed=42, **ayarlar)
    kucukler = parcalar[1:]
    sutun = max(4, math.ceil(math.sqrt(3 * len(kucukler))))  # geniş, alçak bir şerit
    adim = 2.0 / sutun
    for i, parca in enumerate(kucukler):
        satir, kolon = divmod(i, sutun)
        merkez = (-1 + adim * (kolon + 0.5), -1.1 - adim * (satir + 0.5))  # ana parçanın altında
        if len(parca) == 1:
            pos[next(iter(parca))] = merkez
        else:
            alt = nx.spring_layout(g.subgraph(parca), seed=42, scale=adim * 0.35, center=merkez)
            pos.update(alt)
    return {d: (float(x), float(y)) for d, (x, y) in pos.items()}


def alan_temelli_yerlesim(ag: AkademikAg, dugumler, sapma: float = 0.04) -> dict:
    """Genel görünümler için hızlı ve anlamlı yerleşim, O(n).

    Binlerce düğümde spring_layout her adımda bütün düğüm çiftlerine baktığı için
    (O(n²)) 3000 kişide ~20 saniye sürer. Bunun yerine:
      1. Yalnızca alanlar, Alan grafına göre spring_layout ile yerleştirilir
         (birkaç yüz düğüm, anında biter; sık birlikte görülen alanlar yakın düşer).
      2. Her akademisyen, alanlarının ortalama konumuna konur; üniversite, alanlarının
         akademisyen sayısıyla ağırlıklı ortalamasına. Üst üste binmesinler diye
         küçük (sabit tohumlu) bir rastgele sapma eklenir.
    Böylece ortak alanı çok olan, yani benzer akademisyenler kendiliğinden yan yana
    düşer ve dört genel görünüm aynı "harita" üzerinde durur.
    """
    alan_g = nx.Graph()
    alan_g.add_nodes_from(ag.alanlar.values())
    agirliklar = list(ag.alan_grafi.kenarlar())
    en_agir = max((w for *_, w in agirliklar), default=1)
    for u, v, w in agirliklar:  # ağırlık 0-1 arasına çekilir, büyük sayılar her şeyi tek noktaya toplamasın
        alan_g.add_edge(u, v, weight=w / en_agir)
    k = 1.5 / math.sqrt(max(alan_g.number_of_nodes(), 1))
    alan_pos = parcali_yerlesim(alan_g, k=k, weight="weight", iterations=200)

    r = random.Random(42)
    pos = {}
    for d in dugumler:
        if isinstance(d, Alan):
            pos[d] = tuple(alan_pos[d])
            continue
        if isinstance(d, Akademisyen):
            agirlikli_alanlar = [(a, 1.0) for a in ag.alanlari(d)]
        else:  # Universite
            agirlikli_alanlar = list(ag.universite_alan.komsu_agirliklari(d).items())
        toplam = sum(w for _, w in agirlikli_alanlar) or 1
        x = sum(alan_pos[a][0] * w for a, w in agirlikli_alanlar) / toplam
        y = sum(alan_pos[a][1] * w for a, w in agirlikli_alanlar) / toplam
        pos[d] = (x + r.gauss(0, sapma), y + r.gauss(0, sapma))
    return pos


# --- 2) Yakın çevre çizimleri -----------------------------------------------
def akademisyen_cevresi(
    ag: AkademikAg, ad: str, universite: str | None = None, en_fazla: int = 12
) -> Cizim:
    """Akademisyen, alanları ve ona en benzer `en_fazla` akademisyen.

    Akademisyen–Alan grafından alt graf: benzer kişiler merkezle yalnızca ortak
    alanları üzerinden bağlanır, böylece neden benzer oldukları görünür.
    Benzerler, benzerlik grafındaki Jaccard ağırlığına göre seçilir.
    """
    _pozitif(en_fazla, "Kişi sayısı")
    merkez = ag.akademisyen_bul(ad, universite)
    alanlar = ag.alanlari(merkez)
    benzerler = heapq.nsmallest(
        en_fazla, ag.benzerlik.komsu_agirliklari(merkez).items(),
        key=lambda x: (-x[1], _ada_gore(x[0])),
    )
    dugumler = {merkez, *alanlar, *(a for a, _ in benzerler)}
    g = _indirgenmis(ag.akademisyen_alan, dugumler)

    etiketler = {merkez: _kisa(merkez.ad)}
    etiketler.update({a: _kisa(a.ad) for a in alanlar})
    etiketler.update({a: f"{_kisa(a.ad)}\nJ={j:.2f}" for a, j in benzerler})
    toplam_benzer = ag.benzerlik.derece(merkez)
    return Cizim(
        graf=g,
        baslik=f"{merkez.ad} ({merkez.universite}) — yakın çevre",
        alt_baslik=(f"{len(alanlar)} alanı ve ortak alanı olan {toplam_benzer} kişiden "
                    f"en benzer {len(benzerler)} tanesi (J = Jaccard benzerliği)"),
        merkez=merkez,
        derece={d: ag.akademisyen_alan.derece(d) for d in g.nodes},
        etiketler=etiketler,
        dosya_adi=f"cevre_akademisyen_{_dosya_adi(merkez.ad)}",
        halkalar=[[merkez], alanlar, [a for a, _ in benzerler]],
    )


def alan_cevresi(
    ag: AkademikAg, alan_adi: str, en_fazla_akademisyen: int = 15, en_fazla_alan: int = 8
) -> Cizim:
    """Alan, o alanda çalışan akademisyenler ve en çok birlikte görüldüğü alanlar.

    İlişkili alanlar Alan grafından (birlikte görülme sayısı) gelir; merkeze kesikli
    çizgiyle bağlanır ve sayı yazılır. Akademisyenler, ilişkili alanlardan kaçında
    da çalıştıklarına göre seçilir; böylece alanların bağlantısı kişiler üzerinden görünür.
    """
    _pozitif(en_fazla_akademisyen, "Kişi sayısı")
    _pozitif(en_fazla_alan, "Alan sayısı")
    merkez = alani_coz(ag, alan_adi)  # "ML", "Robotik" gibi yazımları da tanır
    iliskili = heapq.nsmallest(
        en_fazla_alan, ag.alan_grafi.komsu_agirliklari(merkez).items(),
        key=lambda x: (-x[1], _ada_gore(x[0])),
    )
    iliskili_kume = {a for a, _ in iliskili}
    calisanlar = ag.akademisyen_alan.komsular(merkez)
    secilen = heapq.nsmallest(
        en_fazla_akademisyen, calisanlar,
        key=lambda a: (-len(iliskili_kume.intersection(ag.alanlari(a))), _ada_gore(a)),
    )
    g = _indirgenmis(ag.akademisyen_alan, {merkez, *iliskili_kume, *secilen})
    for alan, sayi in iliskili:  # Alan grafından gelen kenar (kesikli çizilir)
        g.add_edge(merkez, alan, weight=sayi, tur="alan-alan")

    etiketler = {d: _kisa(d.ad) for d in g.nodes}
    etiketler.update({a: f"{_kisa(a.ad)}\nbirlikte: {int(n)}" for a, n in iliskili})
    return Cizim(
        graf=g,
        baslik=f"{merkez.ad} — yakın çevre",
        alt_baslik=(f"İç halka: bu alanda çalışan {len(calisanlar)} kişiden {len(secilen)} tanesi · "
                    f"dış halka: en çok birlikte görüldüğü {len(iliskili)} alan "
                    "(kesikli çizgi; sayı = kaç akademisyende birlikte görüldüğü)"),
        merkez=merkez,
        derece={d: ag.akademisyen_alan.derece(d) for d in g.nodes},
        etiketler=etiketler,
        dosya_adi=f"cevre_alan_{_dosya_adi(merkez.ad)}",
        halkalar=[[merkez], secilen, [a for a, _ in iliskili]],
    )


def universite_cevresi(
    ag: AkademikAg, universite_adi: str, en_fazla_alan: int = 12, benzer_sayisi: int = 3
) -> Cizim:
    """Üniversite, en güçlü alanları ve alan profili en çok benzeyen üniversiteler.

    Üniversite–Alan grafından alt graf; kenar kalınlığı ve yazısı o alandaki
    akademisyen sayısıdır. Benzer üniversiteler 7. sorgudaki kosinüs benzerliğiyle
    seçilir ve yalnızca bu alanlara olan kenarlarıyla gösterilir.
    """
    _pozitif(en_fazla_alan, "Alan sayısı")
    if not isinstance(benzer_sayisi, int) or benzer_sayisi < 0:
        raise AgHatasi(f"Benzer üniversite sayısı negatif olamaz (verilen: {benzer_sayisi!r}).")
    merkez = ag.universite_bul(universite_adi)
    guclu = heapq.nsmallest(
        en_fazla_alan, ag.universite_alan.komsu_agirliklari(merkez).items(),
        key=lambda x: (-x[1], _ada_gore(x[0])),
    )
    benzerler = (
        benzer_universiteler(ag, benzer_sayisi, merkez.ad) if benzer_sayisi else []
    )
    dugumler = {merkez, *(a for a, _ in guclu), *(v for _, v, _ in benzerler)}
    g = _indirgenmis(ag.universite_alan, dugumler)

    etiketler = {d: _kisa(d.ad) for d in g.nodes}
    etiketler.update({v: f"{_kisa(v.ad)}\nkosinüs={s:.2f}" for _, v, s in benzerler})
    return Cizim(
        graf=g,
        baslik=f"{merkez.ad} — yakın çevre",
        alt_baslik=(f"En güçlü {len(guclu)} alanı ve alan profili en çok benzeyen "
                    f"{len(benzerler)} üniversite · kenar yazısı/kalınlığı = akademisyen sayısı"),
        merkez=merkez,
        derece={d: ag.universite_alan.derece(d) for d in g.nodes},
        etiketler=etiketler,
        kenar_etiketleri={(merkez, a): str(int(n)) for a, n in guclu},
        agirlikli=True,
        dosya_adi=f"cevre_universite_{_dosya_adi(merkez.ad)}",
        halkalar=[[merkez], [a for a, _ in guclu], [v for _, v, _ in benzerler]],
    )


def _indirgenmis(kaynak: Graf, dugumler: set) -> nx.Graph:
    """Kaynak graftan, verilen düğümler ve aralarındaki kenarlardan oluşan NetworkX grafı."""
    alt = kaynak.alt_graf(dugumler)  # 2. kişinin Graf.alt_graf metodu
    g = nx.Graph()
    g.add_nodes_from(alt.dugumler())
    for u, v, w in alt.kenarlar():
        g.add_edge(u, v, weight=w)
    return g


# --- çizim ------------------------------------------------------------------
def _boyutlar(dugumler, derece: dict, en_kucuk: float, en_buyuk: float) -> dict:
    """Her düğümün nokta alanı (points²); bütün düğümler için TEK ölçek kullanılır.

    Ölçek dereceye göre doğrusaldır ama karekökle sıkıştırılır: 1500 dereceli bir
    alan, 3 dereceli bir akademisyenden belirgin biçimde büyük görünür, yine de
    bütün resmi kaplamaz.
    """
    kok = {d: math.sqrt(max(derece.get(d, 1), 1)) for d in dugumler}
    alt, ust = min(kok.values(), default=1), max(kok.values(), default=1)
    if ust == alt:
        return {d: (en_kucuk + en_buyuk) / 2 for d in kok}
    return {d: en_kucuk + (v - alt) / (ust - alt) * (en_buyuk - en_kucuk) for d, v in kok.items()}


def halka_yerlesimi(g: nx.Graph, halkalar: list[list]) -> dict:
    """Eş merkezli halkalar: k. halka merkezden k adım uzaktakiler, yarıçap k.

    İlk halka verilen sırayla eşit aralıklı dizilir. Sonraki halkalarda her düğüm,
    bir önceki halkada bağlı olduğu düğümlerin açılarının ortalamasına göre sıralanır
    (ağırlık merkezi / barycenter yöntemi); böylece kenarlar daha az kesişir.
    """
    pos = {halkalar[0][0]: (0.0, 0.0)}
    aci: dict = {}
    for seviye, halka in enumerate(halkalar[1:], start=1):
        if not halka:
            continue
        if seviye > 1:
            def ortalama_aci(d):
                komsu_acilari = [aci[k] for k in g.neighbors(d) if k in aci]
                if not komsu_acilari:
                    return 0.0
                return math.atan2(sum(map(math.sin, komsu_acilari)),
                                  sum(map(math.cos, komsu_acilari))) % (2 * math.pi)
            halka = sorted(halka, key=ortalama_aci)
        kaydirma = math.pi / len(halka) if seviye % 2 == 0 else 0.0  # halkalar hizalanmasın
        for i, d in enumerate(halka):
            a = 2 * math.pi * i / len(halka) + kaydirma
            aci[d] = a
            pos[d] = (seviye * math.cos(a), seviye * math.sin(a))
    return pos


def _yerlesim(cizim: Cizim) -> dict:
    if cizim.pos is not None:
        return cizim.pos
    if cizim.halkalar:
        return halka_yerlesimi(cizim.graf, cizim.halkalar)
    g = cizim.graf
    n = g.number_of_nodes()
    k = 1.6 / math.sqrt(max(n, 1))  # düğümler arası ideal uzaklık
    if cizim.merkez is not None and n > 1:
        return nx.spring_layout(g, k=k, seed=42, pos={cizim.merkez: (0.0, 0.0)},
                                fixed=[cizim.merkez], iterations=200)
    return parcali_yerlesim(g, k=k, iterations=60 if n > 1000 else 100)


def _cakismayanlar(etiketler: dict, pos: dict, boyut: dict, oran: float = 0.06) -> dict:
    """Büyükten küçüğe giderek, yazısı kabul edilmiş düğümlere uzaklığı çizim
    genişliğinin `oran` katından az olan düğümlerin yazısını atar (açgözlü seçim)."""
    xs = [x for x, _ in pos.values()]
    ys = [y for _, y in pos.values()]
    esik = oran * max(max(xs) - min(xs), max(ys) - min(ys), 1e-9)
    secilen: dict = {}
    for d in sorted((d for d in etiketler if d in pos), key=boyut.get, reverse=True):
        x, y = pos[d]
        if all(math.hypot(x - pos[k][0], y - pos[k][1]) >= esik for k in secilen):
            secilen[d] = etiketler[d]
    return secilen


def ciz(cizim: Cizim, yol: Path | None = None) -> Path:
    """Çizimi PNG olarak kaydeder ve dosya yolunu döndürür."""
    from matplotlib.figure import Figure
    from matplotlib.lines import Line2D

    g = cizim.graf
    if g.number_of_nodes() == 0:
        raise AgHatasi("Çizilecek düğüm yok.")
    yol = yol or CIKTI_DIZINI / f"{cizim.dosya_adi}.png"
    genel = cizim.merkez is None
    buyuk = g.number_of_nodes() > 300

    fig = Figure(figsize=(13, 10) if genel else (12, 9), dpi=150, layout="constrained")
    ax = fig.add_subplot()
    ax.set_axis_off()
    pos = _yerlesim(cizim)

    # Kenarlar: üyelik kenarları ince gri; ağırlıklı kenarlar ağırlığa göre kalın;
    # Alan grafından gelen (alan-alan) kenarlar kesikli.
    duz = [(u, v) for u, v, t in g.edges(data="tur") if t != "alan-alan"]
    kesikli = [(u, v) for u, v, t in g.edges(data="tur") if t == "alan-alan"]
    if cizim.agirlikli and duz:
        agirliklar = [g[u][v]["weight"] for u, v in duz]
        ust = max(agirliklar)
        taban, olcek = (0.15, 1.2) if buyuk else (0.4, 4.0)
        kalinlik = [taban + olcek * w / ust for w in agirliklar]
    else:
        kalinlik = 0.3 if buyuk else 1.0
    nx.draw_networkx_edges(g, pos, edgelist=duz, ax=ax, width=kalinlik, edge_color=_KENAR,
                           alpha=0.35 if buyuk else 0.8)
    if kesikli:
        nx.draw_networkx_edges(g, pos, edgelist=kesikli, ax=ax, width=1.4, style="--",
                               edge_color=TUR_RENKLERI["Alan"], alpha=0.8)

    # Düğümler: renk = tür, boyut = derece (tüm düğümler için ortak ölçek).
    # Her tür ayrı çizilir ki lejant doğru olsun; küçükler büyüklerin üstünde kalsın
    # diye her türün içinde büyükten küçüğe sıralanır.
    n = g.number_of_nodes()
    en_kucuk, en_buyuk = (4, 350) if n > 300 else (20, 700) if n > 60 else (150, 1600)
    boyut = _boyutlar(g.nodes, cizim.derece, en_kucuk, en_buyuk)
    if cizim.merkez is not None:  # merkez düğüm hep en büyük ve koyu çerçeveli
        boyut[cizim.merkez] = en_buyuk
    turler = sorted({_tur(d) for d in g.nodes}, key=list(TUR_RENKLERI).index)
    for tur in turler:
        dugumler = sorted((d for d in g.nodes if _tur(d) == tur), key=boyut.get, reverse=True)
        nx.draw_networkx_nodes(
            g, pos, nodelist=dugumler, ax=ax, node_color=TUR_RENKLERI[tur],
            node_size=[boyut[d] for d in dugumler],
            edgecolors=[_METIN if d is cizim.merkez else "white" for d in dugumler],
            linewidths=[2.5 if d is cizim.merkez else (0.3 if buyuk else 1.2) for d in dugumler],
        )

    # Yazılar düğümün hemen altında: rengi kapatmasın. Beyaz yarı saydam kutu,
    # çizgilerin üstünde de okunur kalmasını sağlar. Genel görünümde, daha önce
    # yazı konmuş bir düğüme çok yakın olan düğüme yazı konmaz (üst üste binmesin).
    etiketler = cizim.etiketler
    if genel:
        etiketler = _cakismayanlar(etiketler, pos, boyut)
    for d, metin in etiketler.items():
        if d not in pos:
            continue
        yaricap = math.sqrt(boyut[d] / math.pi)  # node_size bir alan (points²)
        ax.annotate(
            metin, pos[d], xytext=(0, -(yaricap + 2)), textcoords="offset points",
            fontsize=7.5 if genel else 8, color=_METIN, ha="center", va="top", zorder=5,
            fontweight="bold" if d is cizim.merkez else "normal",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8),
        )
    if cizim.kenar_etiketleri:
        nx.draw_networkx_edge_labels(
            g, pos, edge_labels={k: v for k, v in cizim.kenar_etiketleri.items() if g.has_edge(*k)},
            ax=ax, font_size=7, font_color=_IKINCIL,
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85),
        )

    if len(turler) > 1:  # tek tür varsa başlık zaten söylüyor, lejant gereksiz
        ax.legend(
            handles=[Line2D([], [], marker="o", linestyle="", markersize=9,
                            markerfacecolor=TUR_RENKLERI[t], markeredgecolor="white",
                            label=TUR_ADLARI[t]) for t in turler],
            loc="upper left", frameon=False, fontsize=9, labelcolor=_METIN,
        )
    ax.set_title(cizim.baslik, loc="left", fontsize=13, color=_METIN, pad=22)
    ax.text(0, 1.005, cizim.alt_baslik, transform=ax.transAxes, fontsize=9,
            color=_IKINCIL, va="bottom")

    yol.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(yol, facecolor="white")
    return yol
