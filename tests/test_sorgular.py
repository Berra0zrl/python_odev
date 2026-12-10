import pytest

from graf import AgHatasi, AkademikAg, BelirsizIsimHatasi, BulunamadiHatasi
from graf import sorgular as s
from models import Akademisyen


# --- 1 ---
def test_alandaki_akademisyenler(ag):
    adlar = [a.ad for a in s.alandaki_akademisyenler(ag, "machine learning")]
    assert adlar == ["Ali Veli", "Ayşe Yılmaz", "John Smith", "Selin Çelik"]


def test_akademisyenin_alanlari(ag):
    alanlar = [a.ad for a in s.akademisyenin_alanlari(ag, "Can Demir")]
    assert alanlar == ["Robotics", "Control Systems"]


def test_universitedeki_akademisyenler(ag):
    adlar = [a.ad for a in s.universitedeki_akademisyenler(ag, "Bursa Test Üniversitesi")]
    assert adlar == ["Can Demir", "Deniz Ateş", "Zeynep Ak"]


# --- 2 ---
def _gecerli_yol(ag, yol):
    return all(ag.akademisyen_alan.kenar_var_mi(u, v) for u, v in zip(yol, yol[1:]))


def test_en_kisa_yol_bfs(ag):
    yol = s.en_kisa_yol(ag, "Ayşe Yılmaz", "Can Demir")
    # Ayşe → (ML/NLP/CV) → (John/Deniz) → Robotics → Can : 5 düğüm
    assert len(yol) == 5
    assert yol[0].ad == "Ayşe Yılmaz" and yol[-1].ad == "Can Demir"
    assert _gecerli_yol(ag, yol)
    metin = s.yol_metni(yol)
    assert metin.startswith("Ayşe Yılmaz → ") and metin.endswith("Robotics → Can Demir")


def test_en_kisa_yol_dogrudan_ortak_alan(ag):
    yol = s.en_kisa_yol(ag, "Ayşe Yılmaz", "John Smith")
    assert len(yol) == 3 and _gecerli_yol(ag, yol)


def test_en_kisa_yol_baglanti_yok(ag):
    assert s.en_kisa_yol(ag, "Ayşe Yılmaz", "Zeynep Ak") is None
    assert s.yol_metni(None) == "Bu iki akademisyen arasında bağlantı yok."


def test_en_kisa_yol_ayni_kisi(ag):
    yol = s.en_kisa_yol(ag, "Elif Kaya", "elif kaya")
    assert [d.ad for d in yol] == ["Elif Kaya"]


def test_en_kisa_yol_hatali_girdi(ag):
    with pytest.raises(BulunamadiHatasi):
        s.en_kisa_yol(ag, "Ayşe Yılmaz", "Olmayan Kişi")
    with pytest.raises(BelirsizIsimHatasi):
        s.en_kisa_yol(ag, "Ali Veli", "Ayşe Yılmaz")
    yol = s.en_kisa_yol(ag, "Ali Veli", "Ayşe Yılmaz", universite1="Ankara Örnek Üniversitesi")
    assert len(yol) == 3


# --- 3 ---
def test_en_cok_alanli_akademisyenler(ag):
    sonuc = s.en_cok_alanli_akademisyenler(ag, k=3)
    assert [(a.ad, d) for a, d in sonuc] == [
        ("Ayşe Yılmaz", 3),
        ("John Smith", 3),
        ("Can Demir", 2),
    ]


def test_en_kalabalik_alanlar(ag):
    sonuc = s.en_kalabalik_alanlar(ag, k=2)
    assert [(a.ad, d) for a, d in sonuc] == [
        ("Machine Learning", 4),
        ("Natural Language Processing", 3),
    ]


def test_k_gecersiz(ag):
    with pytest.raises(AgHatasi):
        s.en_kalabalik_alanlar(ag, k=0)
    with pytest.raises(AgHatasi):
        s.benzer_akademisyenler(ag, "Ayşe Yılmaz", k="5")


# --- 4 ---
def test_baglantili_bilesenler(ag):
    ozet = s.baglantili_bilesenler(ag)
    assert ozet.sayi == 4
    assert ozet.en_buyuk == 6
    assert ozet.yalniz_sayisi == 2
    assert sorted(len(b) for b in ozet.bilesenler) == [1, 1, 2, 6]
    assert sum(len(b) for b in ozet.bilesenler) == len(ag.akademisyenler)


def test_bilesenler_jaccard_esigi_zayif_kenarlari_yok_sayar():
    # A-B Jaccard 1/3 (zayıf), B-C Jaccard 1.0 (güçlü)
    kisiler = [
        Akademisyen("Ali Bir", "", "U - B", ["X", "Y"]),
        Akademisyen("Can Iki", "", "U - B", ["Y", "Z"]),
        Akademisyen("Ece Uc", "", "U - B", ["Y", "Z"]),
    ]
    ag = AkademikAg(kisiler)
    assert s.baglantili_bilesenler(ag).sayi == 1
    ozet = s.baglantili_bilesenler(ag, 0.5)
    assert ozet.sayi == 2 and ozet.en_buyuk == 2 and ozet.yalniz_sayisi == 1


@pytest.mark.parametrize("esik", [-0.1, 1.5])
def test_bilesenler_gecersiz_esik(ag, esik):
    with pytest.raises(AgHatasi):
        s.baglantili_bilesenler(ag, esik)


def test_bilesenler_bos_ag():
    ozet = s.baglantili_bilesenler(AkademikAg([]))
    assert ozet.sayi == 0 and ozet.en_buyuk == 0


def test_bilesenler_uzun_zincirde_ozyineleme_siniri_yok():
    # 3000 kişilik zincir: i. kişi {i, i+1} alanlarında
    kisiler = [Akademisyen(f"K{i}", "", "U - B", [f"A{i}", f"A{i + 1}"]) for i in range(3000)]
    ozet = s.baglantili_bilesenler(AkademikAg(kisiler))
    assert ozet.sayi == 1 and ozet.en_buyuk == 3000


# --- 5 ---
def test_benzer_akademisyenler(ag):
    sonuc = s.benzer_akademisyenler(ag, "Ayşe Yılmaz")
    assert [a.ad for a, _ in sonuc] == ["Selin Çelik", "John Smith", "Ali Veli", "Deniz Ateş"]
    assert [round(j, 3) for _, j in sonuc] == [0.667, 0.5, 0.333, 0.25]


def test_benzer_akademisyenler_k_siniri_ve_yalniz_kisi(ag):
    assert len(s.benzer_akademisyenler(ag, "Ayşe Yılmaz", k=2)) == 2
    assert s.benzer_akademisyenler(ag, "Zeynep Ak") == []
