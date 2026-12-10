"""performans.py testleri: iki yöntemin doğruluğu, ölçüm ve çıktılar."""

import csv
import gc
import random

import pytest

import performans as p
from graf import AkademikAg


def _rastgele_kumeler(tohum: int, n: int = 120, alan: int = 15) -> list[frozenset[str]]:
    r = random.Random(tohum)
    return [frozenset(r.sample(range(alan), r.randint(1, 4))) for _ in range(n)]


def _kume_ile_jaccard(kumeler):
    """Bağımsız referans: Python set'leriyle |A ∩ B| / |A ∪ B| (ödevdeki tanım)."""
    return {
        (i, j): len(kumeler[i] & kumeler[j]) / len(kumeler[i] | kumeler[j])
        for i in range(len(kumeler))
        for j in range(i + 1, len(kumeler))
        if kumeler[i] & kumeler[j]
    }


# --- iki yöntemin doğruluğu -----------------------------------------------
def test_odevdeki_ornek_0_5():
    kumeler = [frozenset({"ML", "CV", "NLP"}), frozenset({"ML", "NLP", "Robotics"})]
    assert p.benzerlik_tum_ciftler(kumeler) == {(0, 1): 0.5}
    assert p.benzerlik_ters_indeks(kumeler) == {(0, 1): 0.5}


@pytest.mark.parametrize("tohum", range(6))
def test_iki_yontem_ve_referans_ayni(tohum):
    kumeler = _rastgele_kumeler(tohum)
    beklenen = _kume_ile_jaccard(kumeler)
    assert p.benzerlik_tum_ciftler(kumeler) == pytest.approx(beklenen)
    assert p.benzerlik_ters_indeks(kumeler) == pytest.approx(beklenen)


def test_ortak_alani_olmayan_cift_sonucta_yok():
    kumeler = [frozenset({"a"}), frozenset({"b"}), frozenset({"a", "b"})]
    for yontem in (p.benzerlik_tum_ciftler, p.benzerlik_ters_indeks):
        sonuc = yontem(kumeler)
        assert (0, 1) not in sonuc
        assert sonuc == {(0, 2): 0.5, (1, 2): 0.5}


@pytest.mark.parametrize("kumeler", [[], [frozenset({"x"})]])
def test_bos_ve_tek_kisi(kumeler):
    assert p.benzerlik_tum_ciftler(kumeler) == {}
    assert p.benzerlik_ters_indeks(kumeler) == {}


def test_ayni_kumeler_benzerlik_1():
    kumeler = [frozenset({"a", "b"})] * 3
    assert p.benzerlik_ters_indeks(kumeler) == {(0, 1): 1.0, (0, 2): 1.0, (1, 2): 1.0}


def test_ters_indeks_takim_arkadasinin_benzerlik_grafiyla_ayni():
    """(b), 2. kişinin AkademikAg.benzerlik grafındaki kenar ağırlıklarını birebir üretmeli."""
    kisiler = p.sentetik_akademisyenler(300, alan_sayisi=30, tohum=5)
    ag = AkademikAg(kisiler)
    kumeler = [a.alan_anahtarlari for a in ag.akademisyenler]
    sonuc = p.benzerlik_ters_indeks(kumeler)
    assert len(sonuc) == ag.benzerlik.kenar_sayisi
    no = {a: i for i, a in enumerate(ag.akademisyenler)}
    for u, v, agirlik in ag.benzerlik.kenarlar():
        i, j = sorted((no[u], no[v]))
        assert sonuc[(i, j)] == pytest.approx(agirlik)


def test_karsilastirma_sayilari():
    # a: {0,1,2}  b: {0,3}  c: {}  -> (a) 4*3/2 = 6, (b) C(3,2) + C(2,2) = 4
    kumeler = [frozenset({"a", "b"}), frozenset({"a"}), frozenset({"a", "b"}), frozenset({"c"})]
    assert p.karsilastirma_sayilari(kumeler) == (6, 4)


# --- ölçüm ---------------------------------------------------------------
def test_sure_olc_en_kisa_sureyi_ve_sonucu_dondurur():
    cagri = []
    sure, sonuc = p.sure_olc(lambda x: cagri.append(x) or x * 2, 21, tekrar=4)
    assert sonuc == 42 and len(cagri) == 4 and sure >= 0


def test_sure_olc_cop_toplayiciyi_eski_haline_getirir():
    assert gc.isenabled()
    with pytest.raises(ZeroDivisionError):
        p.sure_olc(lambda x: 1 / x, 0)
    assert gc.isenabled()


def test_sure_olc_gecersiz_tekrar():
    with pytest.raises(ValueError):
        p.sure_olc(len, [], tekrar=0)


def test_olcum_yap_boyutlari_suzer_ve_tum_veriyi_ekler():
    kisiler = p.sentetik_akademisyenler(250, tohum=1)
    satirlar = p.olcum_yap(kisiler, boyutlar=[50, 100, 100, 999, 0], tekrar=1)
    assert [s.n for s in satirlar] == [50, 100, 250]
    for s in satirlar:
        assert s.karsilastirma_tum == s.n * (s.n - 1) // 2
        assert s.benzer_cift <= s.karsilastirma_indeks <= s.karsilastirma_tum
        assert s.tum_ciftler_sn > 0 and s.ters_indeks_sn > 0
        assert 0 <= s.elenen_oran <= 1


def test_olcum_yap_tekrarlanabilir():
    kisiler = p.sentetik_akademisyenler(200, tohum=3)
    a = p.olcum_yap(kisiler, [80], tekrar=1)
    b = p.olcum_yap(kisiler, [80], tekrar=1)
    assert [(s.karsilastirma_indeks, s.benzer_cift) for s in a] == [
        (s.karsilastirma_indeks, s.benzer_cift) for s in b
    ]


def test_olcum_yap_bos_veri():
    assert p.olcum_yap([], [10, 20]) == []


def test_sentetik_veri_belirlenimci_ve_gecerli():
    a = p.sentetik_akademisyenler(50, tohum=9)
    b = p.sentetik_akademisyenler(50, tohum=9)
    assert [x.to_dict() for x in a] == [x.to_dict() for x in b]
    assert all(1 <= len(x.calisma_alanlari) <= 6 and x.universite for x in a)


def test_zipf_us_sifir_esit_dagilim_daha_az_benzer_cift():
    populer = [k.alan_anahtarlari for k in p.sentetik_akademisyenler(400, zipf_us=1.0)]
    esit = [k.alan_anahtarlari for k in p.sentetik_akademisyenler(400, zipf_us=0.0)]
    assert len(p.benzerlik_ters_indeks(esit)) < len(p.benzerlik_ters_indeks(populer))


# --- çıktılar ------------------------------------------------------------
@pytest.fixture
def satirlar():
    return [
        p.OlcumSatiri(100, 0.0009, 0.0005, 4950, 2600, 2300),
        p.OlcumSatiri(2000, 1.5, 0.25, 1999000, 300000, 280000),
    ]


def test_tablo_markdown(satirlar):
    tablo = p.tablo_markdown(satirlar, "Veri: deneme")
    satir = tablo.strip().splitlines()
    assert satir[0].startswith("| Akademisyen (n)")
    assert satir[1].startswith("|---:")
    assert "| 2,000 | 1.50 s | 250.0 ms | 6.0× |" in satir[3]
    assert "%85.0" in satir[3]  # 1 - 300000/1999000
    assert satir[-1] == "Veri: deneme"


def test_raporla_dosyalari_yazar(satirlar, tmp_path):
    yollar = p.raporla(satirlar, "Veri: deneme", tmp_path)
    assert set(yollar) == {"md", "csv", "png"}
    assert "| 100 |" in yollar["md"].read_text(encoding="utf-8")
    with yollar["csv"].open(encoding="utf-8-sig") as f:
        okunan = list(csv.DictReader(f))
    assert [int(r["n"]) for r in okunan] == [100, 2000]
    assert yollar["png"].read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_grafik_bos_olcumde_hata(tmp_path):
    with pytest.raises(ValueError):
        p.grafik_ciz([], tmp_path / "x.png")


# --- komut satırı --------------------------------------------------------
def test_main_sentetik_calisir(tmp_path, capsys):
    kod = p.main(["--sentetik", "--sentetik-n", "120", "--boyutlar", "40", "80",
                  "--tekrar", "1", "--cikti", str(tmp_path)])
    assert kod == 0
    cikti = capsys.readouterr().out
    assert "aynı sonucu verdi" in cikti
    assert (tmp_path / "performans.png").exists()


@pytest.mark.parametrize(
    "argv",
    [
        ["--tekrar", "0"],
        ["--boyutlar", "1"],
        ["--sentetik", "--zipf", "-1"],
        ["--sentetik", "--alan-sayisi", "0"],
        ["--dosya", "olmayan_dosya.json"],
    ],
)
def test_main_gecersiz_argumanlar_cokmez(argv, tmp_path, capsys):
    assert p.main(argv + ["--cikti", str(tmp_path)]) == 2
    assert "Hata" in capsys.readouterr().out


def test_main_ornek_veri_dosyasiyla(tmp_path, capsys):
    ornek = p.KOK / "ornek_veri" / "ornek_akademisyenler.json"
    kod = p.main(["--dosya", str(ornek), "--tekrar", "1",
                  "--cikti", str(tmp_path)])
    assert kod == 0
    assert "10 akademisyen, 3 üniversite" in capsys.readouterr().out
