from models import Akademisyen, Alan, Universite


def test_sozlesme_imzasi_ve_donusumler():
    a = Akademisyen("Ayşe  Yılmaz", "Prof. Dr.", "ODTÜ - Bilgisayar Müh.", "ML; CV;ml")
    assert a.ad == "Ayşe Yılmaz"
    assert a.calisma_alanlari == ["ML", "CV"]
    assert Akademisyen.from_dict(a.to_dict()) == a
    assert set(a.to_dict()) == {"ad", "unvan", "birim", "calisma_alanlari"}


def test_universite_ve_bolum_birimden_ayrilir():
    a = Akademisyen("X", birim="Hacettepe Üniversitesi - Bilgisayar Mühendisliği")
    assert a.universite == "Hacettepe Üniversitesi"
    assert a.bolum == "Bilgisayar Mühendisliği"
    b = Akademisyen("Y", birim="Sadece Üniversite")
    assert b.universite == "Sadece Üniversite" and b.bolum == ""


def test_esitlik_alan_sirasina_ve_harf_buyuklugune_bakmaz():
    a = Akademisyen("X", "", "U", ["ML", "CV"])
    b = Akademisyen("X", "", "U", ["cv", "ml"])
    assert a == b and hash(a) == hash(b)
    assert a != Akademisyen("X", "", "Baska", ["ML", "CV"])


def test_alan_ve_universite_turleri_karismaz():
    assert Alan("Robotics") == Alan("robotics")
    assert Alan("Robotics") != Universite("Robotics")
    assert len({Alan("AI"), Universite("AI")}) == 2


def test_turkce_i_farki_esitligi_bozmaz():
    assert Universite("İSTANBUL ÜNİVERSİTESİ") == Universite("istanbul üniversitesi")
    assert Alan("Bilgi Işleme") == Alan("bilgi işleme")
