"""gorsellestirme.py testleri: neyin çizileceği (alt graf seçimi), yerleşim ve PNG çıktısı."""

import math

import pytest

import gorsellestirme as gz
import performans as p
from graf import AgHatasi, AkademikAg, BelirsizIsimHatasi, BulunamadiHatasi
from models import Akademisyen, Alan, Universite


def _adlar(dugumler, tur=None):
    return sorted(d.ad for d in dugumler if tur is None or isinstance(d, tur))


# --- genel görünüm ---------------------------------------------------------
@pytest.mark.parametrize("graf_adi", list(gz.GRAF_ADLARI))
def test_genel_ag_grafin_tamami(ag, graf_adi):
    cizim = gz.genel_ag(ag, graf_adi)
    kaynak = gz._graf_sec(ag, graf_adi)
    assert cizim.graf.number_of_nodes() == kaynak.dugum_sayisi
    assert cizim.graf.number_of_edges() == kaynak.kenar_sayisi
    # boyut için grafın gerçek dereceleri kullanılır
    assert all(cizim.derece[d] == kaynak.derece(d) for d in cizim.graf.nodes)
    assert cizim.merkez is None


def test_genel_ag_kenar_siniri_en_agir_kenarlari_tutar():
    ag = AkademikAg(p.sentetik_akademisyenler(200, alan_sayisi=15, tohum=2))
    cizim = gz.genel_ag(ag, "benzerlik", en_fazla_kenar=50)
    tutulan = sorted((w for *_, w in cizim.graf.edges(data="weight")), reverse=True)
    tum = sorted((w for *_, w in ag.benzerlik.kenarlar()), reverse=True)
    assert len(tutulan) == 50
    assert tutulan == tum[:50]  # en güçlü 50 kenar
    assert "en güçlü 50" in cizim.alt_baslik


def test_akademisyen_alan_grafi_kesilmez():
    """Ağırlıksız grafta 'en güçlü kenar' olmadığı için sınır uygulanmamalı."""
    ag = AkademikAg(p.sentetik_akademisyenler(200, alan_sayisi=15, tohum=2))
    cizim = gz.genel_ag(ag, "akademisyen-alan", en_fazla_kenar=10)
    assert cizim.graf.number_of_edges() == ag.akademisyen_alan.kenar_sayisi


def test_genel_ag_buyuk_grafta_alan_temelli_yerlesim(ag, monkeypatch):
    monkeypatch.setattr(gz, "BUYUK_GRAF", 5)
    cizim = gz.genel_ag(ag)
    assert cizim.pos is not None and set(cizim.pos) == set(cizim.graf.nodes)
    monkeypatch.setattr(gz, "BUYUK_GRAF", 10_000)
    assert gz.genel_ag(ag).pos is None  # küçük graf: spring_layout


def test_genel_ag_en_yuksek_dereceliler_etiketli(ag):
    cizim = gz.genel_ag(ag, etiket_sayisi=1)
    assert [d.ad for d in cizim.etiketler] == ["Machine Learning"]  # 4 akademisyen


@pytest.mark.parametrize(
    "kwargs", [{"graf_adi": "yok"}, {"en_fazla_kenar": 0}, {"etiket_sayisi": -1}, {"etiket_sayisi": "3"}]
)
def test_genel_ag_gecersiz_parametre(ag, kwargs):
    with pytest.raises(AgHatasi):
        gz.genel_ag(ag, **kwargs)


def test_genel_ag_bos_veri():
    with pytest.raises(AgHatasi):
        gz.genel_ag(AkademikAg([]))


# --- akademisyen çevresi ---------------------------------------------------
def test_akademisyen_cevresi_dugumleri(ag):
    cizim = gz.akademisyen_cevresi(ag, "Ayşe Yılmaz")
    g = cizim.graf
    assert cizim.merkez.ad == "Ayşe Yılmaz"
    assert _adlar(g.nodes, Alan) == ["Computer Vision", "Machine Learning", "Natural Language Processing"]
    # Ayşe ile ortak alanı olan herkes (4 kişi, sınır 12)
    assert _adlar(g.nodes, Akademisyen) == ["Ali Veli", "Ayşe Yılmaz", "Deniz Ateş", "John Smith", "Selin Çelik"]
    # benzerler merkeze yalnızca ortak alanlar üzerinden bağlanır
    assert not any(isinstance(u, Akademisyen) and isinstance(v, Akademisyen) for u, v in g.edges)
    assert cizim.halkalar[0] == [cizim.merkez]


def test_akademisyen_cevresi_en_benzerleri_secer(ag):
    cizim = gz.akademisyen_cevresi(ag, "Ayşe Yılmaz", en_fazla=2)
    benzerler = [d.ad for d in cizim.halkalar[2]]
    assert benzerler == ["Selin Çelik", "John Smith"]  # J = 0.67, 0.50
    assert cizim.etiketler[cizim.halkalar[2][0]].endswith("J=0.67")


def test_akademisyen_cevresi_hatalar(ag):
    with pytest.raises(BulunamadiHatasi):
        gz.akademisyen_cevresi(ag, "Olmayan Kişi")
    with pytest.raises(BelirsizIsimHatasi):
        gz.akademisyen_cevresi(ag, "Ali Veli")  # iki üniversitede var
    assert gz.akademisyen_cevresi(ag, "Ali Veli", "Ankara Örnek Üniversitesi").merkez.unvan == "Dr. Öğr. Üyesi"
    with pytest.raises(AgHatasi):
        gz.akademisyen_cevresi(ag, "Ayşe Yılmaz", en_fazla=0)


# --- alan çevresi -----------------------------------------------------------
def test_alan_cevresi(ag):
    cizim = gz.alan_cevresi(ag, "machine learning", en_fazla_akademisyen=3, en_fazla_alan=2)
    merkez = cizim.merkez
    assert merkez.ad == "Machine Learning"
    kisiler = cizim.halkalar[1]
    assert len(kisiler) == 3
    assert all(merkez in ag.alanlari(a) for a in kisiler)
    # ML ile en çok birlikte görülen: NLP (3 kişi), sonra CV (1) ... ada göre
    assert [a.ad for a in cizim.halkalar[2]] == ["Natural Language Processing", "Computer Vision"]
    kesikli = [(u, v) for u, v, t in cizim.graf.edges(data="tur") if t == "alan-alan"]
    assert len(kesikli) == 2
    assert "birlikte: 3" in cizim.etiketler[cizim.halkalar[2][0]]


def test_alan_cevresi_hatalar(ag):
    with pytest.raises(BulunamadiHatasi):
        gz.alan_cevresi(ag, "Astroloji")
    with pytest.raises(AgHatasi):
        gz.alan_cevresi(ag, "Robotics", en_fazla_alan=0)


# --- üniversite çevresi -----------------------------------------------------
def test_universite_cevresi(ag):
    cizim = gz.universite_cevresi(ag, "İstanbul Deneme Üniversitesi", en_fazla_alan=2, benzer_sayisi=1)
    assert [a.ad for a in cizim.halkalar[1]] == ["Machine Learning", "Natural Language Processing"]
    assert [u.ad for u in cizim.halkalar[2]] == ["Ankara Örnek Üniversitesi"]  # kosinüs 0.71
    assert cizim.kenar_etiketleri[(cizim.merkez, cizim.halkalar[1][0])] == "2"
    assert all(isinstance(d, (Alan, Universite)) for d in cizim.graf.nodes)


def test_universite_cevresi_benzersiz_ve_hatalar(ag):
    cizim = gz.universite_cevresi(ag, "Bursa Test Üniversitesi", benzer_sayisi=0)
    assert cizim.halkalar[2] == []
    with pytest.raises(BulunamadiHatasi):
        gz.universite_cevresi(ag, "Olmayan Üniversite")
    with pytest.raises(AgHatasi):
        gz.universite_cevresi(ag, "Bursa Test Üniversitesi", benzer_sayisi=-1)


# --- yerleşim ---------------------------------------------------------------
def test_halka_yerlesimi_yaricaplar(ag):
    cizim = gz.akademisyen_cevresi(ag, "Ayşe Yılmaz")
    pos = gz.halka_yerlesimi(cizim.graf, cizim.halkalar)
    assert pos[cizim.merkez] == (0.0, 0.0)
    for seviye, halka in enumerate(cizim.halkalar[1:], start=1):
        for d in halka:
            assert math.hypot(*pos[d]) == pytest.approx(seviye)


def test_alan_temelli_yerlesim_belirlenimci(ag):
    a = gz.alan_temelli_yerlesim(ag, list(ag.akademisyen_alan.dugumler()))
    b = gz.alan_temelli_yerlesim(ag, list(ag.akademisyen_alan.dugumler()))
    assert a == b and len(a) == ag.akademisyen_alan.dugum_sayisi


def test_cakisan_etiketler_atilir():
    pos = {"a": (0, 0), "b": (0.001, 0), "c": (1, 1)}
    secilen = gz._cakismayanlar({"a": "A", "b": "B", "c": "C"}, pos, {"a": 3, "b": 2, "c": 1})
    assert secilen == {"a": "A", "c": "C"}  # b, daha büyük olan a'ya çok yakın


@pytest.mark.parametrize(
    "girdi, beklenen",
    [("Ayşe Yılmaz", "ayse_yilmaz"), ("İstanbul Teknik Üniversitesi", "istanbul_teknik_universitesi"),
     ("C++ / Ağlar", "c_aglar"), ("???", "cizim")],
)
def test_dosya_adi(girdi, beklenen):
    assert gz._dosya_adi(girdi) == beklenen


# --- PNG çıktısı ------------------------------------------------------------
@pytest.mark.parametrize(
    "uret",
    [
        lambda ag: gz.genel_ag(ag),
        lambda ag: gz.genel_ag(ag, "benzerlik"),
        lambda ag: gz.genel_ag(ag, "alan"),
        lambda ag: gz.genel_ag(ag, "universite-alan"),
        lambda ag: gz.akademisyen_cevresi(ag, "Ayşe Yılmaz"),
        lambda ag: gz.alan_cevresi(ag, "Robotics"),
        lambda ag: gz.universite_cevresi(ag, "Ankara Örnek Üniversitesi"),
    ],
)
def test_ciz_png_uretir(ag, tmp_path, uret):
    cizim = uret(ag)
    yol = gz.ciz(cizim, tmp_path / "x.png")
    assert yol.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_ciz_varsayilan_dosya_adi(ag, tmp_path, monkeypatch):
    monkeypatch.setattr(gz, "CIKTI_DIZINI", tmp_path)
    yol = gz.ciz(gz.akademisyen_cevresi(ag, "Selin Çelik"))
    assert yol == tmp_path / "cevre_akademisyen_selin_celik.png" and yol.exists()


def test_ciz_buyuk_veride(tmp_path):
    ag = AkademikAg(p.sentetik_akademisyenler(700, tohum=4))  # > BUYUK_GRAF düğüm
    yol = gz.ciz(gz.genel_ag(ag), tmp_path / "buyuk.png")
    assert yol.stat().st_size > 10_000


def test_ciz_bos_graf(tmp_path):
    import networkx as nx

    with pytest.raises(AgHatasi):
        gz.ciz(gz.Cizim(graf=nx.Graph(), baslik="boş"), tmp_path / "x.png")


def test_alan_cevresi_turkce_ve_kisaltma_tanir(ag):
    assert gz.alan_cevresi(ag, "Robotik").merkez.ad == "Robotics"
    assert gz.alan_cevresi(ag, "ML").merkez.ad == "Machine Learning"


def test_parcali_yerlesim_yalniz_dugumleri_alta_dizer():
    import networkx as nx

    g = nx.path_graph(20)  # ana parça: 0..19
    g.add_nodes_from(["yalniz1", "yalniz2"])
    g.add_edge("a", "b")  # küçük parça
    pos = gz.parcali_yerlesim(g)
    assert set(pos) == set(g.nodes)
    ana = [pos[i] for i in range(20)]
    assert max(max(abs(x), abs(y)) for x, y in ana) == pytest.approx(1.0)  # ana parça tüm alana yayılır
    assert all(pos[d][1] < -1.05 for d in ("yalniz1", "yalniz2", "a", "b"))  # küçükler altta
    assert pos["yalniz1"] != pos["yalniz2"]
    assert gz.parcali_yerlesim(nx.path_graph(3)).keys() == {0, 1, 2}  # tek parça: düz spring_layout
