import pytest

from graf import DugumYok, Graf


def test_kenar_yonsuz_ve_iki_dugum_de_eklenir():
    g = Graf()
    g.kenar_ekle("a", "b", 2)
    assert "a" in g and "b" in g
    assert g.komsular("a") == ["b"] and g.komsular("b") == ["a"]
    assert g.agirlik("a", "b") == g.agirlik("b", "a") == 2
    assert g.kenar_sayisi == 1


def test_agirlik_artir_kenar_yoksa_olusturur_varsa_ekler():
    g = Graf()
    g.agirlik_artir("a", "b")
    g.agirlik_artir("b", "a")
    g.agirlik_artir("a", "b", 3)
    assert g.agirlik("a", "b") == 5
    assert g.kenar_sayisi == 1


def test_ayni_kenar_tekrar_eklenince_kenar_sayisi_artmaz():
    g = Graf()
    g.kenar_ekle("a", "b")
    g.kenar_ekle("b", "a", 7)
    assert g.kenar_sayisi == 1
    assert g.agirlik("a", "b") == 7


def test_kendine_kenar_reddedilir():
    with pytest.raises(ValueError):
        Graf().kenar_ekle("a", "a")


def test_olmayan_dugum_anlasilir_hata_verir():
    g = Graf()
    g.dugum_ekle("a")
    with pytest.raises(DugumYok, match="yok"):
        g.komsular("x")
    with pytest.raises(DugumYok):
        g.derece("x")
    with pytest.raises(DugumYok):
        g.agirlik("a", "x")
    assert g.agirlik("a", "x", varsayilan=0) == 0


def test_yalniz_dugum_derecesi_sifir():
    g = Graf()
    g.dugum_ekle("a")
    assert g.derece("a") == 0 and g.komsular("a") == []


def test_kenarlar_her_kenari_bir_kez_uretir():
    g = Graf()
    g.kenar_ekle("a", "b")
    g.kenar_ekle("b", "c")
    g.kenar_ekle("a", "c")
    kenarlar = {frozenset((u, v)) for u, v, _ in g.kenarlar()}
    assert len(list(g.kenarlar())) == 3
    assert kenarlar == {frozenset("ab"), frozenset("bc"), frozenset("ac")}


def test_komsu_agirliklari_kopya_doner():
    g = Graf()
    g.kenar_ekle("a", "b")
    g.komsu_agirliklari("a")["z"] = 9
    assert g.komsular("a") == ["b"]


def test_alt_graf_yalnizca_secilen_dugumler_arasindaki_kenarlari_alir():
    g = Graf()
    g.kenar_ekle("a", "b")
    g.kenar_ekle("b", "c")
    g.kenar_ekle("c", "d")
    alt = g.alt_graf(["a", "b", "c", "yok"])
    assert alt.dugum_sayisi == 3 and alt.kenar_sayisi == 2
    assert not alt.kenar_var_mi("c", "d")


def test_to_networkx():
    nx = pytest.importorskip("networkx")
    g = Graf("t")
    g.kenar_ekle("a", "b", 0.5)
    g.dugum_ekle("c")
    n = g.to_networkx()
    assert isinstance(n, nx.Graph)
    assert n.number_of_nodes() == 3 and n.number_of_edges() == 1
    assert n["a"]["b"]["weight"] == 0.5
