import pytest

from graf import AkademikAg, BelirsizIsimHatasi, BulunamadiHatasi, jaccard
from models import Akademisyen, Alan, Universite


def test_dugum_ve_kenar_sayilari(ag):
    assert len(ag.akademisyenler) == 10
    assert len(ag.alanlar) == 10
    assert len(ag.universiteler) == 3
    # Akademisyen-Alan: her akademisyen-alan çifti bir kenar
    assert ag.akademisyen_alan.dugum_sayisi == 20
    assert ag.akademisyen_alan.kenar_sayisi == 19  # 3+3+2+2+2+1+1+1+2+2
    assert ag.benzerlik.dugum_sayisi == 10


def test_pdf_jaccard_ornegi(ag):
    # {ML, CV, NLP} ve {ML, NLP, Robotics}: 2 / 4 = 0.5
    ayse = ag.akademisyen_bul("Ayşe Yılmaz")
    john = ag.akademisyen_bul("John Smith")
    assert ag.benzerlik.agirlik(ayse, john) == pytest.approx(0.5)
    assert jaccard(2, 3, 3) == pytest.approx(0.5)


def test_benzerlik_yalnizca_ortak_alani_olanlari_baglar(ag):
    elif_ = ag.akademisyen_bul("Elif Kaya")
    ayse = ag.akademisyen_bul("Ayşe Yılmaz")
    zeynep = ag.akademisyen_bul("Zeynep Ak")
    assert not ag.benzerlik.kenar_var_mi(elif_, ayse)
    assert ag.benzerlik.derece(zeynep) == 0


def test_benzerlik_kaba_kuvvetle_ayni(ag):
    """Ters indeksle kurulan graf, tüm çiftleri karşılaştırmakla aynı sonucu vermeli."""
    kisiler = ag.akademisyenler
    for i, a in enumerate(kisiler):
        for b in kisiler[i + 1:]:
            A, B = a.alan_anahtarlari, b.alan_anahtarlari
            beklenen = len(A & B) / len(A | B)
            assert ag.benzerlik.agirlik(a, b, varsayilan=0) == pytest.approx(beklenen)


def test_alan_grafi_birlikte_gorulme_sayisi(ag):
    ml, nlp = ag.alan_bul("Machine Learning"), ag.alan_bul("Natural Language Processing")
    # Ayşe, John ve Selin ikisinde birden çalışıyor
    assert ag.alan_grafi.agirlik(ml, nlp) == 3
    assert ag.alan_grafi.derece(ag.alan_bul("Quantum Computing")) == 0


def test_universite_alan_agirligi(ag):
    aou = ag.universite_bul("Ankara Örnek Üniversitesi")
    ml = ag.alan_bul("machine learning")
    assert ag.universite_alan.agirlik(aou, ml) == 2  # Ayşe ve Ali Veli
    assert isinstance(aou, Universite) and isinstance(ml, Alan)


def test_isim_aramasi_harf_ve_turkce_i_duyarsiz(ag):
    assert ag.akademisyen_bul("  ayşe   YILMAZ ").ad == "Ayşe Yılmaz"
    assert ag.universite_bul("istanbul deneme üniversitesi").ad.startswith("İstanbul")


def test_olmayan_isim_oneri_ile_hata_verir(ag):
    with pytest.raises(BulunamadiHatasi) as hata:
        ag.akademisyen_bul("Ayse Yilmz")
    assert "Ayşe Yılmaz" in str(hata.value)
    with pytest.raises(BulunamadiHatasi):
        ag.alan_bul("Astroloji")
    with pytest.raises(BulunamadiHatasi):
        ag.akademisyen_bul("")


def test_ayni_isim_universiteyle_ayrilir(ag):
    with pytest.raises(BelirsizIsimHatasi) as hata:
        ag.akademisyen_bul("Ali Veli")
    assert len(hata.value.adaylar) == 2
    ali = ag.akademisyen_bul("Ali Veli", universite="İstanbul Deneme Üniversitesi")
    assert ali.unvan == "Prof. Dr."


def test_hatali_kayitlar_atlanir_ve_raporlanir():
    kayitlar = [
        Akademisyen("A", "", "U - B", ["X"]),
        Akademisyen("A", "", "U - B", ["X"]),  # tekrar
        Akademisyen("B", "", "U - B", []),  # alan yok
        Akademisyen("", "", "U - B", ["X"]),  # ad yok
    ]
    ag = AkademikAg(kayitlar)
    assert len(ag.akademisyenler) == 1
    assert len(ag.atlananlar) == 3


def test_bos_veri_cokmez():
    ag = AkademikAg([])
    assert ag.ozet() == {
        "Akademisyen-Alan": (0, 0),
        "Akademisyen Benzerlik": (0, 0),
        "Alan": (0, 0),
        "Universite-Alan": (0, 0),
    }
