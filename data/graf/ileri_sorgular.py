"""6-10 numaralı sorgular (3. kişi).

Hepsi 2. kişinin kurduğu `AkademikAg` nesnesindeki graflar üzerinde çalışır:

6. Üniversitelerin güçlü olduğu alanlar   -> Üniversite-Alan grafı (kenar ağırlıkları)
7. Benzer üniversiteler                   -> Üniversite-Alan grafı (kosinüs benzerliği)
8. Üniversiteler arası işbirliği önerisi  -> Akademisyen Benzerlik grafı (Jaccard)
9. Nadir alanlar                          -> Üniversite-Alan grafı (alan dereceleri)
10. Danışman önerisi                      -> Akademisyen-Alan grafı (ters indeks + Jaccard)

Hata davranışı `sorgular.py` ile aynıdır: olmayan ad verilirse `BulunamadiHatasi`,
geçersiz parametrede `AgHatasi` fırlatılır; arayüz bunları yakalayıp mesajı gösterir.
"""

from __future__ import annotations

import heapq
import math
import re
from dataclasses import dataclass, field
from itertools import combinations
from typing import Iterable

from graf.akademik_ag import AkademikAg, jaccard
from graf.hatalar import AgHatasi, BulunamadiHatasi
from graf.sorgular import _ada_gore, _k_kontrol
from models import Akademisyen, Alan, Universite

# Kullanıcının yazdığı alan adını ("ML", "yapay zeka") veri setindeki kanonik ada
# ("Machine Learning", "Artificial Intelligence") çevirmek için 1. kişinin
# normalizasyon sözlüğü kullanılır. Modül yoksa graf katmanı yine de çalışsın.
try:
    from cleaner import alan_normalize
except ImportError:  # pragma: no cover - cleaner projede hep var
    def alan_normalize(alan: str) -> str:
        return alan


# --- Sorgu 6: üniversitelerin güçlü olduğu alanlar -----------------------
def universitenin_guclu_alanlari(
    ag: AkademikAg, universite_adi: str, k: int = 5
) -> list[tuple[Alan, int]]:
    """Bir üniversitede en çok akademisyenin çalıştığı k alan.

    Üniversite-Alan grafında üniversitenin komşuları alanlardır; kenar ağırlığı
    o alanda çalışan akademisyen sayısıdır. O(d log k), d = üniversitenin derecesi.
    """
    _k_kontrol(k)
    uni = ag.universite_bul(universite_adi)
    return _en_agir_k(ag.universite_alan.komsu_agirliklari(uni), k)


def tum_universitelerin_guclu_alanlari(
    ag: AkademikAg, k: int = 5
) -> dict[Universite, list[tuple[Alan, int]]]:
    """Her üniversite için en güçlü k alan; üniversiteler ada göre sıralı."""
    _k_kontrol(k)
    return {
        uni: _en_agir_k(ag.universite_alan.komsu_agirliklari(uni), k)
        for uni in sorted(ag.universiteler.values(), key=_ada_gore)
    }


def _en_agir_k(agirliklar: dict, k: int) -> list[tuple]:
    """Ağırlığa göre azalan, eşitlikte ada göre artan sırada ilk k öğe."""
    return heapq.nsmallest(
        k, ((d, int(w)) for d, w in agirliklar.items()), key=lambda x: (-x[1], _ada_gore(x[0]))
    )


# --- Sorgu 7: benzer üniversiteler ---------------------------------------
def kosinus(p: dict, q: dict) -> float:
    """İki seyrek vektörün (sözlük) kosinüs benzerliği: p·q / (|p| |q|).

    Jaccard yalnızca alanın var olup olmadığına bakar; kosinüs ise o alanda kaç
    akademisyen olduğunu da hesaba katar. Böylece 20 kişilik ML grubu olan
    üniversite, 1 kişilik ML'ci olanla "aynı" sayılmaz.
    """
    if len(p) > len(q):  # kısa olan üzerinde dönmek daha hızlı
        p, q = q, p
    carpim = sum(w * q[x] for x, w in p.items() if x in q)
    if not carpim:
        return 0.0
    norm_p = math.sqrt(sum(w * w for w in p.values()))
    norm_q = math.sqrt(sum(w * w for w in q.values()))
    return carpim / (norm_p * norm_q)


def universite_profili(ag: AkademikAg, uni: Universite) -> dict[Alan, int]:
    """Üniversitenin alan profili: alan -> o alandaki akademisyen sayısı."""
    return ag.universite_alan.komsu_agirliklari(uni)


def benzer_universiteler(
    ag: AkademikAg, k: int = 10, universite_adi: str | None = None
) -> list[tuple[Universite, Universite, float]]:
    """Alan profili birbirine en çok benzeyen k üniversite çifti (kosinüs).

    `universite_adi` verilirse yalnızca o üniversiteyi içeren çiftler döner
    ("ODTÜ'ye en çok benzeyen üniversiteler"). Üniversite sayısı U, alan
    sayısı m ise O(U² · m); U birkaç düzine olduğu için bu yeterince hızlıdır.
    """
    _k_kontrol(k)
    profiller = {u: universite_profili(ag, u) for u in ag.universiteler.values()}

    if universite_adi:
        secilen = ag.universite_bul(universite_adi)
        ciftler = ((secilen, u) for u in profiller if u != secilen)
    else:
        ciftler = combinations(profiller, 2)

    sonuclar = []
    for u, v in ciftler:
        skor = kosinus(profiller[u], profiller[v])
        if skor > 0:
            # Çiftin içinde de ada göre sıralı olsun (çıktı kararlı olsun).
            if not universite_adi and _ada_gore(v) < _ada_gore(u):
                u, v = v, u
            sonuclar.append((u, v, skor))
    return heapq.nsmallest(
        k, sonuclar, key=lambda x: (-x[2], _ada_gore(x[0]), _ada_gore(x[1]))
    )


# --- Sorgu 8: üniversiteler arası işbirliği önerisi ----------------------
@dataclass
class IsbirligiOnerisi:
    a: Akademisyen
    b: Akademisyen
    benzerlik: float  # Jaccard
    ortak_alanlar: list[Alan]


def isbirligi_onerileri(
    ag: AkademikAg, k: int = 10, universite_adi: str | None = None
) -> list[IsbirligiOnerisi]:
    """Farklı üniversitelerde çalışan, birbirine en benzer k akademisyen çifti.

    Benzerlik grafının kenarları zaten "en az bir ortak alanı olan" çiftlerdir;
    bunlardan üniversitesi farklı olanlar Jaccard'a göre sıralanır. Eşit
    Jaccard'da ortak alan sayısı fazla olan öne geçer (tek ortak alanı olan iki
    kişinin 1.0 alması, üç ortak alanı olanlardan daha güçlü bir eşleşme değildir).

    Adı aynı olan iki kişi önerilmez: OpenAlex aynı akademisyeni birden çok
    kurumda listeleyebildiği için bu çift büyük olasılıkla aynı kişidir ve
    "kendisiyle işbirliği" önerisi anlamsızdır.

    `universite_adi` verilirse yalnızca o üniversiteden birinin yer aldığı
    öneriler döner (o kişi çiftte hep solda durur). O(E log k), E = benzerlik
    grafının kenar sayısı.
    """
    _k_kontrol(k)
    secilen = ag.universite_bul(universite_adi) if universite_adi else None

    # Gerçek veride benzerlik grafı milyonlarca kenar içerebilir (3000 kişide ~2
    # milyon). Bu yüzden:
    #  * her akademisyenin bilgisi önceden tek bir demete çevrilir
    #    (üniversite no, alan sayısı, ada göre sıra, ad anahtarı) -> kenar başına 2 sözlük araması;
    #  * en iyi k çift bir min-heap'te tutulur; Jaccard'ı heap'teki en zayıf
    #    çiftten düşük olan kenar hiçbir arama yapılmadan elenir;
    #  * ortak alan listesi yalnızca sonuçtaki k çift için kurulur.
    uni_no = {uni: i for i, uni in enumerate(ag.universiteler.values())}
    ad_sirasi = {a: i for i, a in enumerate(sorted(ag.akademisyenler, key=_ada_gore))}
    bilgi = {
        a: (uni_no[ag.universitesi(a)], len(ag.alanlari(a)), ad_sirasi[a], _ada_gore(a))
        for a in ag.akademisyenler
    }
    hedef = uni_no[secilen] if secilen is not None else None

    heap: list = []  # (sıralama anahtarı, u, v); heap[0] en zayıf öneri
    for u, v, j in ag.benzerlik.kenarlar():
        if len(heap) == k and j < heap[0][0][0]:
            continue  # en zayıf öneriden bile kötü
        bu, bv = bilgi[u], bilgi[v]
        if bu[0] == bv[0] or bu[3] == bv[3]:
            continue  # aynı üniversite ya da aynı ad (büyük olasılıkla aynı kişi)
        if hedef is None:
            if bv[2] < bu[2]:  # çiftin içi ada göre sıralı olsun
                u, v, bu, bv = v, u, bv, bu
        elif bv[0] == hedef:  # seçilen üniversitenin hocası solda dursun
            u, v, bu, bv = v, u, bv, bu
        elif bu[0] != hedef:
            continue
        # Jaccard = c / (|A| + |B| - c)  =>  ortak alan sayısı c = j(|A|+|B|) / (1+j)
        ortak = round(j * (bu[1] + bv[1]) / (1 + j))
        # Büyük olan daha iyi: Jaccard, sonra ortak alan sayısı, sonra ada göre önce gelen.
        # (ad sıraları her çift için farklı olduğundan anahtarlar hiç eşit olmaz.)
        sira = (j, ortak, -bu[2], -bv[2])
        if len(heap) < k:
            heapq.heappush(heap, (sira, u, v))
        elif sira > heap[0][0]:
            heapq.heapreplace(heap, (sira, u, v))

    heap.sort(key=lambda x: x[0], reverse=True)
    return [IsbirligiOnerisi(u, v, sira[0], ortak_alanlar(ag, u, v)) for sira, u, v in heap]


def ortak_alanlar(ag: AkademikAg, a: Akademisyen, b: Akademisyen) -> list[Alan]:
    """a'nın alan sırasını koruyarak iki akademisyenin ortak alanları."""
    b_alanlari = set(ag.alanlari(b))
    return [alan for alan in ag.alanlari(a) if alan in b_alanlari]


# --- Sorgu 9: nadir alanlar ----------------------------------------------
def nadir_alanlar(
    ag: AkademikAg, en_fazla_universite: int = 2
) -> list[tuple[Alan, list[Universite]]]:
    """Yalnızca 1..`en_fazla_universite` üniversitede çalışılan alanlar.

    Üniversite-Alan grafında bir alanın derecesi, o alanın çalışıldığı
    üniversite sayısıdır. Sıralama: önce en nadir olan, sonra ada göre. O(m log m).
    """
    if not isinstance(en_fazla_universite, int) or en_fazla_universite <= 0:
        raise AgHatasi(
            f"Üniversite eşiği pozitif bir tam sayı olmalı (verilen: {en_fazla_universite!r})."
        )
    graf = ag.universite_alan
    sonuc = []
    for alan in ag.alanlar.values():
        universiteler = graf.komsular(alan)
        if len(universiteler) <= en_fazla_universite:
            sonuc.append((alan, sorted(universiteler, key=_ada_gore)))
    sonuc.sort(key=lambda x: (len(x[1]), _ada_gore(x[0])))
    return sonuc


# --- Sorgu 10: danışman önerisi ------------------------------------------
@dataclass
class DanismanOnerisi:
    akademisyen: Akademisyen
    skor: float  # Jaccard(ilgi alanları, akademisyenin alanları)
    eslesen_alanlar: list[Alan]


@dataclass
class DanismanSonucu:
    oneriler: list[DanismanOnerisi]
    taninan: list[Alan]  # veri setinde karşılığı bulunan ilgi alanları
    donusumler: dict[str, str] = field(default_factory=dict)  # "ML" -> "Machine Learning"
    taninmayan: list[BulunamadiHatasi] = field(default_factory=list)  # öneriyle birlikte


_ILGI_AYRACI = re.compile(r"[,;\n]+")


def ilgi_alanlarini_ayristir(ilgi_alanlari: str | Iterable[str]) -> list[str]:
    """Virgül/noktalı virgülle ayrılmış metni listeye çevirir, boşları atar.

    Örnek: ``"ML, robotik; NLP"`` -> ``["ML", "robotik", "NLP"]``
    """
    if isinstance(ilgi_alanlari, str):
        ilgi_alanlari = _ILGI_AYRACI.split(ilgi_alanlari)
    return [" ".join(str(x).split()) for x in ilgi_alanlari if str(x).strip()]


def alani_coz(ag: AkademikAg, terim: str) -> Alan:
    """Kullanıcının yazdığı terimi veri setindeki bir alana çevirir.

    Önce olduğu gibi aranır ("machine learning"), bulunamazsa normalizasyon
    sözlüğünden geçirilip tekrar aranır ("ML" -> "Machine Learning").
    """
    try:
        return ag.alan_bul(terim)
    except BulunamadiHatasi as ilk_hata:
        kanonik = alan_normalize(terim)
        if kanonik and kanonik != terim:
            try:
                return ag.alan_bul(kanonik)
            except BulunamadiHatasi:
                pass
        raise ilk_hata


def danisman_onerisi(
    ag: AkademikAg,
    ilgi_alanlari: str | Iterable[str],
    universite_adi: str | None = None,
    k: int = 10,
) -> DanismanSonucu:
    """Kullanıcının ilgi alanlarına en uygun k akademisyen.

    Skor, kullanıcının ilgi alanı kümesi ile akademisyenin alan kümesi
    arasındaki Jaccard benzerliğidir; eşitlikte daha çok ilgi alanını karşılayan
    öne geçer. Adaylar ters indeksle bulunur: Akademisyen-Alan grafında her ilgi
    alanının komşuları o alanda çalışanlardır, yani hiç ortak alanı olmayan
    akademisyenlere hiç bakılmaz. `universite_adi` verilirse sonuçlar o
    üniversiteyle sınırlanır.
    """
    _k_kontrol(k)
    terimler = ilgi_alanlarini_ayristir(ilgi_alanlari)
    if not terimler:
        raise AgHatasi("En az bir ilgi alanı girmelisiniz (ör. Machine Learning, NLP).")
    # Filtre üniversitesi yanlışsa, alan çözümlemesine geçmeden hemen bildir.
    secilen = ag.universite_bul(universite_adi) if universite_adi else None

    taninan: list[Alan] = []
    donusumler: dict[str, str] = {}
    taninmayan: list[BulunamadiHatasi] = []
    for terim in terimler:
        try:
            alan = alani_coz(ag, terim)
        except BulunamadiHatasi as hata:
            taninmayan.append(hata)
            continue
        if alan not in taninan:
            taninan.append(alan)
        if alan.anahtar != Alan(terim).anahtar:
            donusumler[terim] = alan.ad

    if not taninan:
        mesajlar = " ".join(str(h) for h in taninmayan)
        raise AgHatasi(f"Girilen ilgi alanlarının hiçbiri veri setinde yok. {mesajlar}")

    # Ters indeks: ilgi alanı -> o alanda çalışanlar; her biri için ortak sayısı.
    eslesen: dict[Akademisyen, list[Alan]] = {}
    for alan in taninan:
        for a in ag.akademisyen_alan.komsular(alan):
            if secilen is None or ag.universitesi(a) == secilen:
                eslesen.setdefault(a, []).append(alan)

    n = len(taninan)
    puanli = [
        DanismanOnerisi(a, jaccard(len(alanlar), n, len(ag.alanlari(a))), alanlar)
        for a, alanlar in eslesen.items()
    ]
    oneriler = heapq.nsmallest(
        k, puanli, key=lambda o: (-o.skor, -len(o.eslesen_alanlar), _ada_gore(o.akademisyen))
    )
    return DanismanSonucu(oneriler, taninan, donusumler, taninmayan)
