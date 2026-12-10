"""6-10 numaralı sorguların testleri (örnek veri: ornek_veri/ornek_akademisyenler.json)."""

import math

import pytest

from graf import AgHatasi, AkademikAg, BulunamadiHatasi
from graf import ileri_sorgular as q
from models import Akademisyen


def _ad(dugumler):
    return [d.ad for d in dugumler]


# --- 6: güçlü alanlar ------------------------------------------------------
def test_universitenin_guclu_alanlari_agirliga_sonra_ada_gore(ag):
    sonuc = q.universitenin_guclu_alanlari(ag, "bursa test üniversitesi")
    assert [(a.ad, n) for a, n in sonuc] == [
        ("Robotics", 2),
        ("Computer Vision", 1),
        ("Control Systems", 1),
        ("Quantum Computing", 1),
    ]


def test_guclu_alanlar_k_ile_sinirlanir(ag):
    sonuc = q.universitenin_guclu_alanlari(ag, "İstanbul Deneme Üniversitesi", k=2)
    assert [(a.ad, n) for a, n in sonuc] == [
        ("Machine Learning", 2),
        ("Natural Language Processing", 2),
    ]


def test_tum_universiteler_her_biri_icin_en_fazla_k_alan(ag):
    sonuc = q.tum_universitelerin_guclu_alanlari(ag, k=3)
    assert len(sonuc) == 3
    assert all(len(alanlar) <= 3 for alanlar in sonuc.values())
    ankara = next(u for u in sonuc if u.ad.startswith("Ankara"))
    assert sonuc[ankara][0][0].ad == "Machine Learning"


def test_guclu_alanlar_olmayan_universite_hata_verir(ag):
    with pytest.raises(BulunamadiHatasi):
        q.universitenin_guclu_alanlari(ag, "Olmayan Üniversite")


# --- 7: benzer üniversiteler ----------------------------------------------
def test_kosinus_temel_durumlar():
    assert q.kosinus({"a": 1}, {"a": 5}) == pytest.approx(1.0)  # aynı yön
    assert q.kosinus({"a": 1}, {"b": 1}) == 0.0  # ortak boyut yok
    assert q.kosinus({}, {"a": 1}) == 0.0
    assert q.kosinus({"a": 1, "b": 1}, {"a": 1}) == pytest.approx(1 / math.sqrt(2))


def test_benzer_universiteler_kosinus_degerleri(ag):
    sonuc = q.benzer_universiteler(ag)
    assert [(u.ad[:6], v.ad[:6]) for u, v, _ in sonuc] == [
        ("Ankara", "İstanb"),
        ("Bursa ", "İstanb"),
        ("Ankara", "Bursa "),
    ]
    # Ankara {ML:2, CV, NLP, Networks, Cyber} · İstanbul {ML:2, NLP:2, Robotics, Cyber, Crypto, DB}
    assert sonuc[0][2] == pytest.approx(7 / math.sqrt(8 * 12))


def test_benzer_universiteler_tek_universite_icin(ag):
    sonuc = q.benzer_universiteler(ag, universite_adi="Bursa Test Üniversitesi")
    assert all(u.ad == "Bursa Test Üniversitesi" for u, _, _ in sonuc)
    assert [s for _, _, s in sonuc] == sorted((s for _, _, s in sonuc), reverse=True)


# --- 8: işbirliği önerisi -------------------------------------------------
def test_isbirligi_yalnizca_farkli_universiteler(ag):
    for o in q.isbirligi_onerileri(ag, k=100):
        assert ag.universitesi(o.a) != ag.universitesi(o.b)
        assert o.ortak_alanlar  # en az bir ortak alan


def test_isbirligi_en_benzer_cift_once(ag):
    ilk = q.isbirligi_onerileri(ag, k=1)[0]
    assert {ilk.a.ad, ilk.b.ad} == {"Ayşe Yılmaz", "Selin Çelik"}
    assert ilk.benzerlik == pytest.approx(2 / 3)
    assert _ad(ilk.ortak_alanlar) == ["Machine Learning", "Natural Language Processing"]


def test_isbirligi_esit_jaccardda_cok_ortak_alan_one_gecer(ag):
    sonuc = q.isbirligi_onerileri(ag, k=3)
    # Ayşe-John (0.5, 2 ortak alan) Ali Veli-Selin'den (0.5, 1 ortak alan) önce gelmeli.
    assert {sonuc[1].a.ad, sonuc[1].b.ad} == {"Ayşe Yılmaz", "John Smith"}
    assert {sonuc[2].a.ad, sonuc[2].b.ad} == {"Ali Veli", "Selin Çelik"}


def test_isbirligi_universite_filtresi(ag):
    sonuc = q.isbirligi_onerileri(ag, universite_adi="Bursa Test Üniversitesi")
    assert sonuc
    assert all(ag.universitesi(o.a).ad == "Bursa Test Üniversitesi" for o in sonuc)


# --- 9: nadir alanlar -----------------------------------------------------
def test_nadir_alanlar_tek_universite(ag):
    sonuc = q.nadir_alanlar(ag, 1)
    assert _ad(a for a, _ in sonuc) == [
        "Computer Networks",
        "Control Systems",
        "Cryptography",
        "Databases",
        "Quantum Computing",
    ]
    assert all(len(unis) == 1 for _, unis in sonuc)


def test_nadir_alanlar_varsayilan_iki_universite(ag):
    # Örnek veride hiçbir alan üç üniversitenin üçünde birden yok -> hepsi listede,
    # önce tek üniversitede olanlar gelir.
    sonuc = q.nadir_alanlar(ag)
    assert len(sonuc) == len(ag.alanlar)
    sayilar = [len(u) for _, u in sonuc]
    assert sayilar == sorted(sayilar)
    assert dict((a.ad, len(u)) for a, u in sonuc)["Cybersecurity"] == 2  # Ankara + İstanbul


def test_nadir_alanlar_her_yerde_olan_alani_dislar():
    ag = AkademikAg(
        Akademisyen(f"K{i}", birim=f"U{i} - CS", calisma_alanlari=["ML"] + (["Nadir"] if i == 0 else []))
        for i in range(3)
    )
    assert _ad(a for a, _ in q.nadir_alanlar(ag)) == ["Nadir"]


@pytest.mark.parametrize("esik", [0, -1, "2"])
def test_nadir_alanlar_gecersiz_esik(ag, esik):
    with pytest.raises(AgHatasi):
        q.nadir_alanlar(ag, esik)


# --- 10: danışman önerisi -------------------------------------------------
def test_danisman_kisaltma_ve_turkce_terimleri_cevirir(ag):
    sonuc = q.danisman_onerisi(ag, "ML, nlp; robotik")
    assert _ad(sonuc.taninan) == ["Machine Learning", "Natural Language Processing", "Robotics"]
    assert sonuc.donusumler == {
        "ML": "Machine Learning",
        "nlp": "Natural Language Processing",
        "robotik": "Robotics",
    }
    ilk = sonuc.oneriler[0]
    assert ilk.akademisyen.ad == "John Smith" and ilk.skor == pytest.approx(1.0)


def test_danisman_skorlari_azalan_ve_jaccard(ag):
    sonuc = q.danisman_onerisi(ag, ["Machine Learning", "Natural Language Processing"])
    skorlar = [o.skor for o in sonuc.oneriler]
    assert skorlar == sorted(skorlar, reverse=True)
    selin = next(o for o in sonuc.oneriler if o.akademisyen.ad == "Selin Çelik")
    assert selin.skor == pytest.approx(1.0)  # {ML, NLP} == {ML, NLP}


def test_danisman_taninmayan_terim_oneriyle_raporlanir(ag):
    sonuc = q.danisman_onerisi(ag, "Machine Learning, Robotiks")
    assert _ad(sonuc.taninan) == ["Machine Learning"]
    assert len(sonuc.taninmayan) == 1
    assert "Robotics" in sonuc.taninmayan[0].oneriler


def test_danisman_universite_filtresi(ag):
    sonuc = q.danisman_onerisi(ag, "Machine Learning", universite_adi="ankara örnek üniversitesi")
    assert sonuc.oneriler
    assert all(o.akademisyen.universite == "Ankara Örnek Üniversitesi" for o in sonuc.oneriler)


def test_danisman_filtrede_kimse_yoksa_bos_liste(ag):
    sonuc = q.danisman_onerisi(ag, "Quantum Computing", universite_adi="Ankara Örnek Üniversitesi")
    assert sonuc.oneriler == []


@pytest.mark.parametrize("girdi", ["", "  , ; ", [], "Astroloji"])
def test_danisman_gecersiz_girdi_anlasilir_hata(ag, girdi):
    with pytest.raises(AgHatasi):
        q.danisman_onerisi(ag, girdi)


def test_danisman_olmayan_universite(ag):
    with pytest.raises(BulunamadiHatasi):
        q.danisman_onerisi(ag, "ML", universite_adi="Olmayan Üniversite")


# --- ortak ----------------------------------------------------------------
@pytest.mark.parametrize("k", [0, -3, 2.5, "5"])
def test_gecersiz_k_degerleri(ag, k):
    with pytest.raises(AgHatasi):
        q.benzer_universiteler(ag, k=k)
    with pytest.raises(AgHatasi):
        q.isbirligi_onerileri(ag, k=k)


def test_bos_ag_cokmez():
    bos = AkademikAg([])
    assert q.tum_universitelerin_guclu_alanlari(bos) == {}
    assert q.benzer_universiteler(bos) == []
    assert q.isbirligi_onerileri(bos) == []
    assert q.nadir_alanlar(bos) == []
    with pytest.raises(AgHatasi):
        q.danisman_onerisi(bos, "ML")


def test_tek_universiteli_agda_isbirligi_yok():
    ag = AkademikAg(
        [
            Akademisyen("A", birim="U - CS", calisma_alanlari=["ML"]),
            Akademisyen("B", birim="U - CS", calisma_alanlari=["ML"]),
        ]
    )
    assert q.isbirligi_onerileri(ag) == []
    assert q.benzer_universiteler(ag) == []


def test_isbirligi_ayni_adli_kisiyi_kendisiyle_eslestirmez():
    """OpenAlex aynı kişiyi iki kurumda listeleyebilir; bu çift öneri olmamalı."""
    alanlar = ["Computer Vision", "Deep Learning"]
    ag = AkademikAg([
        Akademisyen("Erkut Erdem", birim="Hacettepe Üniversitesi - CS", calisma_alanlari=alanlar),
        Akademisyen("ERKUT ERDEM", birim="Koç Üniversitesi - CS", calisma_alanlari=alanlar),
        Akademisyen("Aykut Erdem", birim="Koç Üniversitesi - CS", calisma_alanlari=alanlar),
    ])
    oneriler = q.isbirligi_onerileri(ag, k=10)
    assert [(o.a.ad, o.b.ad) for o in oneriler] == [
        ("Aykut Erdem", "Erkut Erdem")  # J = 1.0; aynı adlı çift (Hacettepe-Koç) yok
    ]
