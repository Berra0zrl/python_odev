"""6-10 numaralı sorguların bağımsız çapraz kontrolü.

Her sorgu burada grafları HİÇ kullanmadan, doğrudan akademisyen listesi üzerinde
düz `set` / `Counter` işlemleriyle (kaba kuvvet) yeniden hesaplanır ve graf
tabanlı sonuçla karşılaştırılır. Veri rastgele üretilir; birkaç farklı tohum
(seed) ile tekrarlanır.
"""

import math
import random
from collections import Counter, defaultdict
from itertools import combinations

import pytest

from graf import AkademikAg
from graf import ileri_sorgular as q
from models import Akademisyen
from models.metin import anahtar

TOHUMLAR = [1, 2, 3, 7, 42]


def _rastgele_kisiler(tohum: int, n: int = 90, uni_sayisi: int = 7) -> list[Akademisyen]:
    r = random.Random(tohum)
    # Birkaç alan çok popüler, kuyruktakiler seyrek -> nadir alan (sorgu 9) da oluşur.
    alanlar = [f"Alan {i}" for i in range(25)]
    agirlik = [1 / (i + 1) ** 1.5 for i in range(len(alanlar))]
    kisiler = []
    for i in range(n):
        secim = r.choices(alanlar, agirlik, k=r.randint(1, 5))  # tekrar içerebilir
        kisiler.append(
            Akademisyen(f"Kişi {i:03d}", birim=f"Üniversite {r.randrange(uni_sayisi)} - CS",
                        calisma_alanlari=secim)
        )
    return kisiler


@pytest.fixture(params=TOHUMLAR)
def veri(request):
    kisiler = _rastgele_kisiler(request.param)
    ag = AkademikAg(kisiler)
    assert len(ag.akademisyenler) == len(kisiler)  # hiçbiri atlanmamalı
    # Kaba kuvvet için düz veri: kişi -> (üniversite, alan kümesi)
    duz = {a: (a.universite, set(a.calisma_alanlari)) for a in kisiler}
    return ag, duz


# --- 6 ---------------------------------------------------------------------
def test_guclu_alanlar_kaba_kuvvetle_ayni(veri):
    ag, duz = veri
    sayac: dict[str, Counter] = defaultdict(Counter)
    for uni, alanlar in duz.values():
        sayac[uni].update(alanlar)
    for uni, c in sayac.items():
        beklenen = sorted(c.items(), key=lambda x: (-x[1], anahtar(x[0])))[:5]
        bulunan = [(a.ad, n) for a, n in q.universitenin_guclu_alanlari(ag, uni)]
        assert bulunan == beklenen


# --- 7 ---------------------------------------------------------------------
def test_benzer_universiteler_kaba_kuvvetle_ayni(veri):
    ag, duz = veri
    profil: dict[str, Counter] = defaultdict(Counter)
    for uni, alanlar in duz.values():
        profil[uni].update(alanlar)

    def kos(p, r):
        carpim = sum(p[x] * r[x] for x in p)
        return carpim / (math.sqrt(sum(v * v for v in p.values())) * math.sqrt(sum(v * v for v in r.values())))

    beklenen = []
    for u, v in combinations(sorted(profil, key=anahtar), 2):
        s = kos(profil[u], profil[v])
        if s > 0:
            beklenen.append((u, v, s))
    beklenen.sort(key=lambda x: (-x[2], anahtar(x[0]), anahtar(x[1])))

    bulunan = q.benzer_universiteler(ag, k=1000)
    assert [(u.ad, v.ad) for u, v, _ in bulunan] == [(u, v) for u, v, _ in beklenen]
    assert [s for *_, s in bulunan] == pytest.approx([s for *_, s in beklenen])


# --- 8 ---------------------------------------------------------------------
def _isbirligi_kaba_kuvvet(duz, hedef_uni=None):
    sirali = sorted(duz, key=lambda a: anahtar(a.ad))
    sonuc = []
    for a, b in combinations(sirali, 2):  # TÜM çiftler (ters indeks yok)
        (ua, aa), (ub, ab) = duz[a], duz[b]
        ortak = aa & ab
        if ua == ub or not ortak or anahtar(a.ad) == anahtar(b.ad):
            continue
        if hedef_uni is not None:
            if ub == hedef_uni:
                a, b = b, a
            elif ua != hedef_uni:
                continue
        sonuc.append((a.ad, b.ad, len(ortak) / len(aa | ab), len(ortak)))
    sonuc.sort(key=lambda x: (-x[2], -x[3], anahtar(x[0]), anahtar(x[1])))
    return sonuc


@pytest.mark.parametrize("k", [1, 7, 25, 100000])
def test_isbirligi_kaba_kuvvetle_ayni(veri, k):
    ag, duz = veri
    beklenen = _isbirligi_kaba_kuvvet(duz)[:k]
    bulunan = q.isbirligi_onerileri(ag, k=k)
    assert [(o.a.ad, o.b.ad) for o in bulunan] == [(a, b) for a, b, *_ in beklenen]
    assert [o.benzerlik for o in bulunan] == pytest.approx([j for _, _, j, _ in beklenen])
    for o in bulunan:
        assert {x.ad for x in o.ortak_alanlar} == duz[o.a][1] & duz[o.b][1]


def test_isbirligi_universite_filtresi_kaba_kuvvetle_ayni(veri):
    ag, duz = veri
    uni = "Üniversite 3"
    beklenen = _isbirligi_kaba_kuvvet(duz, uni)[:10]
    bulunan = q.isbirligi_onerileri(ag, k=10, universite_adi=uni)
    assert [(o.a.ad, o.b.ad) for o in bulunan] == [(a, b) for a, b, *_ in beklenen]


# --- 9 ---------------------------------------------------------------------
@pytest.mark.parametrize("esik", [1, 2, 3])
def test_nadir_alanlar_kaba_kuvvetle_ayni(veri, esik):
    ag, duz = veri
    universiteler = defaultdict(set)
    for uni, alanlar in duz.values():
        for alan in alanlar:
            universiteler[alan].add(uni)
    beklenen = sorted(
        ((alan, sorted(u, key=anahtar)) for alan, u in universiteler.items() if len(u) <= esik),
        key=lambda x: (len(x[1]), anahtar(x[0])),
    )
    bulunan = [(a.ad, [u.ad for u in us]) for a, us in q.nadir_alanlar(ag, esik)]
    assert bulunan == beklenen


# --- 10 --------------------------------------------------------------------
@pytest.mark.parametrize(
    "ilgi, uni",
    [
        (["Alan 0"], None),
        # (yalnızca her tohumda kesin oluşan popüler alanlar 0-5 kullanılır)
        (["Alan 1", "Alan 5", "Alan 3"], None),
        (["alan 2", "ALAN 3"], "Üniversite 1"),  # büyük/küçük harf duyarsız
        (["Alan 5", "Alan 0", "Alan 4", "Alan 2"], "Üniversite 0"),
    ],
)
def test_danisman_kaba_kuvvetle_ayni(veri, ilgi, uni):
    ag, duz = veri
    ilgi_kumesi = {ag.alan_bul(x).ad for x in ilgi}
    beklenen = []
    for a, (a_uni, alanlar) in duz.items():  # TÜM akademisyenler taranır
        ortak = ilgi_kumesi & alanlar
        if ortak and (uni is None or a_uni == uni):
            beklenen.append((a.ad, len(ortak) / len(ilgi_kumesi | alanlar), len(ortak)))
    beklenen.sort(key=lambda x: (-x[1], -x[2], anahtar(x[0])))

    sonuc = q.danisman_onerisi(ag, ilgi, universite_adi=uni, k=10)
    assert [o.akademisyen.ad for o in sonuc.oneriler] == [ad for ad, *_ in beklenen[:10]]
    assert [o.skor for o in sonuc.oneriler] == pytest.approx([s for _, s, _ in beklenen[:10]])
