"""uygulama.py (komut satırı menüsü) testleri.

Klavye yerine hazır cevap listesi verilir; liste bitince girdi kapanmış sayılır
(EOF) ve menü düzgünce kapanmalıdır. `hata_ayikla=True` ile beklenmeyen bir
hata gizlenmez, test başarısız olur: "menü çökmüyor" iddiası böyle sınanır.
"""

import random

import pytest

import uygulama as u
from graf import AkademikAg


class Klavye:
    """Sırayla cevap veren sahte `input`; cevaplar bitince EOFError.

    Gerçek terminaldeki gibi soruyu ve verilen cevabı ekrana yazar; böylece
    "Bunu mu demek istediniz?" gibi sorular da çıktıda aranabilir.
    """

    def __init__(self, cevaplar):
        self.cevaplar = list(cevaplar)

    def __call__(self, soru):
        print(soru, end="")
        if not self.cevaplar:
            raise EOFError
        cevap = self.cevaplar.pop(0)
        if isinstance(cevap, BaseException):
            raise cevap
        print(cevap)
        return cevap


@pytest.fixture
def calistir(ag, tmp_path, capsys):
    """Menüyü verilen cevaplarla çalıştırır; (çıktı, açılan dosyalar) döndürür."""

    def _calistir(*cevaplar):
        acilan = []
        app = u.Uygulama(ag, "test verisi", Klavye(cevaplar), acilan.append, tmp_path)
        app.hata_ayikla = True
        app.calistir()
        return capsys.readouterr().out, acilan

    return _calistir


# --- her menü seçeneği uçtan uca --------------------------------------------
@pytest.mark.parametrize(
    "cevaplar, beklenen",
    [
        (["1a", "machine learning"], ["Machine Learning alanında çalışan 4 akademisyen", "Ayşe Yılmaz"]),
        (["1a", "ML"], ["Machine Learning alanında çalışan 4"]),  # kısaltma da tanınır
        (["1b", "Ayşe Yılmaz"], ["3 çalışma alanı", "Computer Vision"]),
        (["1c", "Bursa Test Üniversitesi"], ["Bursa Test Üniversitesi: 3 akademisyen", "Zeynep Ak"]),
        (["2", "Ayşe Yılmaz", "John Smith"], ["Ayşe Yılmaz → Machine Learning → John Smith", "Uzaklık: 2 kenar"]),
        (["3", "1"], ["1. Prof. Dr. Ayşe Yılmaz", "1. Machine Learning - 4 akademisyen"]),
        (["4"], ["Bileşen sayısı      : 4", "En büyük bileşen    : 6"]),
        (["5", "Ayşe Yılmaz", "2"], ["Selin Çelik", "J=0.67", "ortak: Machine Learning, Natural Language Processing"]),
        (["6", "", "5"], ["Bursa Test Üniversitesi", "1. Robotics - 2 akademisyen"]),
        (["6", "Bursa Test Üniversitesi", "1"], ["1. Robotics - 2 akademisyen"]),
        (["7", "", ""], ["Ankara Örnek Üniversitesi - İstanbul Deneme Üniversitesi  (kosinüs 0.71)"]),
        (["8", "", "1"], ["Ayşe Yılmaz (Ankara Örnek Üniversitesi)  <->  Dr. Öğr. Üyesi Selin Çelik"]),
        (["9", "1"], ["En fazla 1 üniversitede çalışılan 5 alan", "Quantum Computing"]),
        (["10", "ML, robotik", "", "3"], ["'ML' -> Machine Learning", "1. Doç. Dr. John Smith", "skor=0.67"]),
        (["o"], ["Akademisyen-Alan", "20", "19"]),
    ],
)
def test_menu_secenekleri(calistir, cevaplar, beklenen):
    cikti, _ = calistir(*cevaplar, "0")
    for metin in beklenen:
        assert metin in cikti
    assert "Hata" not in cikti
    assert cikti.rstrip().endswith("Görüşmek üzere.")


def test_danisman_universite_filtresi(calistir):
    cikti, _ = calistir("10", "Machine Learning", "Ankara Örnek Üniversitesi", "")
    oneriler = cikti.split("Önerilen danışmanlar:")[1]
    assert "Ankara Örnek Üniversitesi" in oneriler and "İstanbul" not in oneriler


# --- yanlış girdiler -----------------------------------------------------------
def test_menude_olmayan_kod(calistir):
    cikti, _ = calistir("99", "abc", "")
    assert "'99' menüde yok" in cikti and "'abc' menüde yok" in cikti


def test_gecersiz_sayilar_tekrar_sorulur(calistir):
    cikti, _ = calistir("3", "on", "-2", "0", "2")
    assert "'on' bir tam sayı değil" in cikti
    assert cikti.count("Sayı en az 1 aralığında olmalı") == 2
    assert "2. Doç. Dr. John Smith" in cikti and "3. Dr. Öğr." not in cikti


def test_bulunamayan_ad_ve_iptal(calistir):
    cikti, _ = calistir("1b", "Kimse Yok", "", "4")
    assert "'Kimse Yok' adında bir akademisyen bulunamadı." in cikti
    assert "Hata: Ad girilmedi, işlem iptal edildi." in cikti
    assert "Bileşen sayısı" in cikti  # menü çalışmaya devam etti


def test_turkce_harf_farki_onerilir(calistir):
    cikti, _ = calistir("1b", "selin celik", "e")
    assert "Bunu mu demek istediniz: Selin Çelik?" in cikti
    assert "Selin Çelik (İstanbul Deneme Üniversitesi) - 2 çalışma alanı" in cikti


def test_oneri_reddedilince_tekrar_sorulur(calistir):
    cikti, _ = calistir("1b", "selin celik", "h", "Ayşe Yılmaz")
    assert "Tekrar deneyin" in cikti and "Ayşe Yılmaz" in cikti


def test_kismi_ad_birden_cok_oneri(calistir):
    cikti, _ = calistir("1c", "üniversitesi", "3")
    assert "1) Ankara Örnek Üniversitesi" in cikti
    assert "İstanbul Deneme Üniversitesi: 4 akademisyen" in cikti


def test_ayni_adli_akademisyen_secilir(calistir):
    cikti, _ = calistir("1b", "Ali Veli", "2")
    assert "'Ali Veli' adında 2 akademisyen var" in cikti
    assert "Prof. Dr. Ali Veli (İstanbul Deneme Üniversitesi) - 1 çalışma alanı" in cikti


def test_ayni_adli_akademisyende_vazgecme(calistir):
    cikti, _ = calistir("1b", "Ali Veli", "0", "")
    assert "Tekrar deneyin" in cikti and "işlem iptal" in cikti


def test_ctrl_c_islemi_iptal_eder_menuye_doner(calistir):
    cikti, _ = calistir("1a", KeyboardInterrupt(), "4")
    assert "İşlem iptal edildi." in cikti and "Bileşen sayısı" in cikti


def test_ctrl_c_ana_menude_cikar(calistir):
    cikti, _ = calistir(KeyboardInterrupt(), "4")
    assert "Bileşen sayısı" not in cikti and "Görüşmek üzere." in cikti


def test_islem_ortasinda_girdi_biterse_duzgun_kapanir(calistir):
    cikti, _ = calistir("2", "Ayşe Yılmaz")  # 2. ad sorulurken EOF
    assert cikti.rstrip().endswith("Görüşmek üzere.")


def test_hic_taninmayan_ilgi_alani(calistir):
    cikti, _ = calistir("10", "astroloji, simya")
    assert "'astroloji' atlandı." in cikti
    assert "Hata: Tanınan bir ilgi alanı yok" in cikti


def test_uzun_liste_sorarak_devam_eder(calistir, monkeypatch):
    monkeypatch.setattr(u, "LISTE_SINIRI", 2)
    cikti, _ = calistir("1a", "Machine Learning", "h")
    assert "2 sonuç daha var" in cikti and "3." not in cikti.split("sonuç daha var")[1]
    cikti, _ = calistir("1a", "Machine Learning", "e")
    assert "4. Dr. Öğr. Üyesi Selin Çelik" in cikti


def test_beklenmeyen_hata_menuyu_kapatmaz(ag, capsys, monkeypatch):
    def bozuk(*_):
        raise ZeroDivisionError("deneme")

    monkeypatch.setattr(u.sorgular, "baglantili_bilesenler", bozuk)
    u.Uygulama(ag, girdi=Klavye(["4", "o"]), dosya_acici=None).calistir()
    cikti = capsys.readouterr().out
    assert "Beklenmeyen bir hata oluştu (ZeroDivisionError: deneme)" in cikti
    assert "Akademisyen-Alan" in cikti  # sonraki seçenek yine çalıştı


# --- çizim ve performans ------------------------------------------------------
@pytest.mark.parametrize(
    "cevaplar, dosya",
    [
        (["g", "1"], "genel_akademisyen-alan.png"),
        (["g", "4"], "genel_universite-alan.png"),
        (["c", "1", "Ayşe Yılmaz", "3"], "cevre_akademisyen_ayse_yilmaz.png"),
        (["c", "2", "robotik"], "cevre_alan_robotics.png"),
        (["c", "3", "bursa", "e"], "cevre_universite_bursa_test_universitesi.png"),
    ],
)
def test_cizimler_kaydedilir_ve_acilir(calistir, tmp_path, cevaplar, dosya):
    _, acilan = calistir(*cevaplar)
    assert acilan == [tmp_path / dosya]
    assert (tmp_path / dosya).read_bytes()[:4] == b"\x89PNG"


def test_cizimden_vazgecme(calistir):
    _, acilan = calistir("g", "0", "c", "")
    assert acilan == []


def test_performans_sentetik(calistir, tmp_path):
    cikti, acilan = calistir("p", "2", "120", "1")
    assert "| 120 |" in cikti and "İki yöntem her boyutta aynı sonucu verdi." in cikti
    assert acilan == [tmp_path / "performans.png"]
    assert "sentetik (120 akademisyen" in (tmp_path / "performans.md").read_text(encoding="utf-8")


def test_performans_yuklu_veri(calistir, tmp_path):
    cikti, _ = calistir("p", "1", "1")
    assert "| 10 |" in cikti
    assert "Veri: test verisi (10 akademisyen, 3 üniversite)" in (tmp_path / "performans.md").read_text(
        encoding="utf-8"
    )


# --- rastgele girdi: hiçbir dizi menüyü çökertmemeli ----------------------------
_HAVUZ = [
    "1a", "1b", "1c", "2", "3", "4", "5", "6", "7", "8", "9", "10", "o", "x", "",
    "0", "1", "2", "3", "-1", "999", "abc", "e", "h", "E", "evet",
    "Ali Veli", "ayse yilmaz", "Machine Learning", "ML", "robotik", "bursa", "üniversitesi",
    "Ankara Örnek Üniversitesi", "Kimse", "ML, nlp, astroloji", ";;,", "  ", "İ", "ı",
]


@pytest.mark.parametrize("tohum", range(40))
def test_rastgele_girdi_cokertmez(ag, capsys, tohum):
    r = random.Random(tohum)
    cevaplar = [r.choice(_HAVUZ) for _ in range(80)]
    cevaplar = [c for c in cevaplar if c != "0"] + ["0"]  # sonuna kadar dolaşsın
    u.Uygulama(ag, girdi=Klavye(cevaplar), dosya_acici=None).calistir()
    cikti = capsys.readouterr().out
    assert "Beklenmeyen" not in cikti
    assert cikti.rstrip().endswith("Görüşmek üzere.")


# --- yardımcılar ve giriş noktası ----------------------------------------------
@pytest.mark.parametrize(
    "girdi, beklenen",
    [("Selin Çelik", "selin celik"), ("ODTÜ", "odtu"), ("İĞNEADA", "igneada"), ("ışık", "isik"), ("", "")],
)
def test_katla(girdi, beklenen):
    assert u.katla(girdi) == beklenen


def test_yakin_adlar():
    adlar = ["Ankara Örnek Üniversitesi", "Ankara Üniversitesi", "Bursa Test Üniversitesi"]
    assert u.yakin_adlar("ankara universitesi", adlar) == ["Ankara Üniversitesi"]
    assert u.yakin_adlar("ankara", adlar) == ["Ankara Örnek Üniversitesi", "Ankara Üniversitesi"]
    assert u.yakin_adlar("üniversitesi", adlar, en_fazla=2) == adlar[:2]
    assert u.yakin_adlar("  ", adlar) == []


def test_gercek_veri_yoksa_ornek_veri(monkeypatch, tmp_path):
    monkeypatch.setattr(u, "GERCEK_VERI", tmp_path / "yok.json")
    kisiler, aciklama = u.veriyi_yukle()
    assert len(kisiler) == 10 and "ÖRNEK VERİ" in aciklama


def test_gercek_veri_bossa_ornek_veri(monkeypatch, tmp_path, capsys):
    bos = tmp_path / "akademisyenler.json"
    bos.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(u, "GERCEK_VERI", bos)
    kisiler, aciklama = u.veriyi_yukle()
    assert len(kisiler) == 10 and "ÖRNEK VERİ" in aciklama
    assert "örnek veri yükleniyor" in capsys.readouterr().out


def test_gercek_veri_varsa_o_kullanilir(monkeypatch):
    monkeypatch.setattr(u, "GERCEK_VERI", u.ORNEK_VERI)  # var olan bir dosya
    _, aciklama = u.veriyi_yukle()
    assert "gerçek veri" in aciklama


def test_main_olmayan_dosya(capsys):
    assert u.main(["--dosya", "olmayan.json"]) == 2
    assert "dosya bulunamadı" in capsys.readouterr().out


def test_main_bos_veri(tmp_path, capsys):
    bos = tmp_path / "bos.json"
    bos.write_text("[]", encoding="utf-8")
    assert u.main(["--dosya", str(bos)]) == 2
    assert "geçerli akademisyen kaydı yok" in capsys.readouterr().out


def test_main_menuyu_acar_ve_kapatir(monkeypatch, capsys):
    klavye = Klavye(["o", "0"])
    monkeypatch.setattr("builtins.input", klavye)
    assert u.main(["--dosya", str(u.ORNEK_VERI), "--acma"]) == 0
    cikti = capsys.readouterr().out
    assert "AKADEMİK UZMANLIK AĞI" in cikti and "Akademisyen-Alan" in cikti


def test_bos_ag_ile_menu(capsys):
    u.Uygulama(AkademikAg([]), girdi=Klavye(["3", "", "4", "7", "", "", "9", ""]), dosya_acici=None).calistir()
    cikti = capsys.readouterr().out
    assert "Beklenmeyen" not in cikti and "Bileşen sayısı      : 0" in cikti


# --- üniversite kısaltmaları (1. kişinin KISALTMALAR sözlüğü) --------------------
@pytest.mark.parametrize(
    "girdi, beklenen",
    [("ODTÜ", "Orta Doğu Teknik Üniversitesi"), ("metu", "Orta Doğu Teknik Üniversitesi"),
     ("İTÜ", "İstanbul Teknik Üniversitesi"), ("TOBB  ETÜ", "TOBB Ekonomi ve Teknoloji Üniversitesi"),
     ("Bilkent", None), ("", None)],
)
def test_kisaltmayi_ac(girdi, beklenen):
    assert u.kisaltmayi_ac(girdi) == beklenen


def test_menu_kisaltmayla_universite_bulur(capsys):
    from models import Akademisyen

    kisiler = [
        Akademisyen("Ayşe Kaya", birim="Orta Doğu Teknik Üniversitesi - Bilgisayar Mühendisliği",
                    calisma_alanlari=["Robotics"]),
        Akademisyen("Can Ak", birim="Bilkent Üniversitesi - Bilgisayar Mühendisliği",
                    calisma_alanlari=["Robotics"]),
    ]
    app = u.Uygulama(AkademikAg(kisiler), girdi=Klavye(["1c", "ODTÜ", "1c", "itu", ""]), dosya_acici=None)
    app.hata_ayikla = True
    app.calistir()
    cikti = capsys.readouterr().out
    assert "Orta Doğu Teknik Üniversitesi: 1 akademisyen" in cikti  # soru sormadan bulundu
    assert "Bunu mu" not in cikti.split("itu")[0]
    assert "'itu' adında bir üniversite bulunamadı." in cikti  # veride İTÜ yok: normal hata
