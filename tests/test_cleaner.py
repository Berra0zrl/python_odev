"""2. modül (cleaner) testleri: normalizasyon, unvan ve birleştirme."""

from __future__ import annotations

import pytest

from cleaner import (
    _ALAN_VARYANTLARI,
    ad_normalize,
    alan_normalize,
    alanlari_normalize,
    birim_normalize,
    temizle,
    unvan_normalize,
)


# ---------------------------------------------------------------------------
# Çalışma alanı normalizasyonu
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "girdi, beklenen",
    [
        ("ML", "Machine Learning"),
        ("ml", "Machine Learning"),
        ("machine learning", "Machine Learning"),
        ("  machine-learning  ", "Machine Learning"),
        ("Makine Öğrenmesi", "Machine Learning"),
        ("makine ogrenmesi", "Machine Learning"),
        ("Yapay Zekâ", "Artificial Intelligence"),
        ("AI", "Artificial Intelligence"),
        ("NLP", "Natural Language Processing"),
        ("Doğal Dil İşleme", "Natural Language Processing"),
        ("Bilgisayar Ağları", "Computer Networks"),
        ("Siber Güvenlik", "Cybersecurity"),
        ("Veri Madenciliği", "Data Mining"),
        ("Yazılım Mühendisliği", "Software Engineering"),
        ("Bilgisayarlı Görü", "Computer Vision"),
        ("Pekiştirmeli Öğrenme", "Reinforcement Learning"),
        ("Derin Öğrenme", "Deep Learning"),
        ("Doğal Dil İşleme", "Natural Language Processing"),
        ("", ""),
    ],
)
def test_alan_normalize(girdi: str, beklenen: str) -> None:
    assert alan_normalize(girdi) == beklenen


@pytest.mark.parametrize(
    "girdi, beklenen",
    [
        ("Advanced Vision and Imaging", "Computer Vision"),
        ("Gaze Tracking and Assistive Technology", "Human-Computer Interaction"),
        ("Video Coding and Compression Technologies", "Image Processing"),
        ("Machine Learning for Healthcare", "Machine Learning"),
        ("Web Data Mining and Analysis", "Data Mining"),
        ("Bilinmeyen Alan", "Bilinmeyen Alan"),
    ],
)
def test_alan_normalize_anahtar_kelime(girdi: str, beklenen: str) -> None:
    """Sözlükte birebir olmayan OpenAlex konuları anahtar kelimeyle eşleşmeli."""
    assert alan_normalize(girdi) == beklenen


def test_alan_listesi_tekillestirir() -> None:
    alanlar = alanlari_normalize(["ML", "Makine Öğrenmesi", "ml", "AI"])
    assert alanlar == ["Machine Learning", "Artificial Intelligence"]


def test_sozluk_kanonik_adlari_icerir() -> None:
    """Her kanonik alan adı kendi sözlük anahtarına sahip olmalı."""
    for kanonik, varyantlar in _ALAN_VARYANTLARI.items():
        assert varyantlar, f"{kanonik} için varyant yok"
        assert alan_normalize(kanonik) == kanonik


def test_sozluk_yeterince_kapsamli() -> None:
    """Proje beklentisi: kapsamlı bir normalizasyon sözlüğü."""
    assert len(_ALAN_VARYANTLARI) >= 40


# ---------------------------------------------------------------------------
# Unvan normalizasyonu
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "girdi, beklenen",
    [
        ("Prof.Dr.", "Prof. Dr."),
        ("Profesör", "Prof. Dr."),
        ("Doç.Dr.", "Doç. Dr."),
        ("Doçent", "Doç. Dr."),
        ("Dr. Öğretim Üyesi", "Dr. Öğr. Üyesi"),
        ("yardımcı doçent", "Dr. Öğr. Üyesi"),
        ("Dr. Öğr. Üyesi", "Dr. Öğr. Üyesi"),
        ("Arş. Gör.", "Arş. Gör."),
        ("Öğr. Gör.", "Öğr. Gör."),
        ("Dr.", "Dr."),
        ("", ""),
    ],
)
def test_unvan_normalize(girdi: str, beklenen: str) -> None:
    assert unvan_normalize(girdi) == beklenen


# ---------------------------------------------------------------------------
# Ad / birim normalizasyonu
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "girdi, beklenen",
    [
        ("Prof. Dr. Ayşe Demir", "Ayşe Demir"),
        ("AYŞE DEMİR", "Ayşe Demir"),
        ("Ayşe Demir (Bölüm Başkanı)", "Ayşe Demir"),
        ("Ayşe  Demir", "Ayşe Demir"),
        ("", ""),
    ],
)
def test_ad_normalize(girdi: str, beklenen: str) -> None:
    assert ad_normalize(girdi) == beklenen


def test_birim_normalize_tireyi_duzeltir() -> None:
    assert (
        birim_normalize("Test  Üniversitesi – Bilgisayar Mühendisliği")
        == "Test Üniversitesi - Bilgisayar Mühendisliği"
    )
    # Bitişik tire üniversite adının parçası olabilir, korunmalı
    assert (
        birim_normalize("İstanbul Üniversitesi-Cerrahpaşa - Bilgisayar Mühendisliği")
        == "İstanbul Üniversitesi-Cerrahpaşa - Bilgisayar Mühendisliği"
    )


# ---------------------------------------------------------------------------
# temizle(): doğrulama + birleştirme
# ---------------------------------------------------------------------------
def _kayit(ad: str, birim: str, alanlar: list[str], unvan: str = "") -> dict:
    return {"ad": ad, "unvan": unvan, "birim": birim, "calisma_alanlari": alanlar}


BIRIM = "Test Üniversitesi - Bilgisayar Mühendisliği"


def test_temizle_ayni_kaydi_birlestirir() -> None:
    kayitlar = [
        _kayit("Ayşe Demir", BIRIM, ["ML"], "Doç. Dr."),
        _kayit("Ayşe Demir", BIRIM, ["Computer Vision"], "Prof. Dr."),
    ]
    sonuc, rapor = temizle(kayitlar)

    assert len(sonuc) == 1
    assert sonuc[0]["unvan"] == "Prof. Dr."  # daha yüksek unvan korunur
    assert sonuc[0]["calisma_alanlari"] == ["Machine Learning", "Computer Vision"]
    assert rapor.birlestirilen == 1


def test_temizle_bulanik_eslesme_bas_harf() -> None:
    kayitlar = [
        _kayit("A. Aydın Alatan", BIRIM, ["Computer Vision"]),
        _kayit("Aydın Alatan", BIRIM, ["Deep Learning"]),
    ]
    sonuc, _ = temizle(kayitlar)
    assert len(sonuc) == 1
    assert set(sonuc[0]["calisma_alanlari"]) == {"Computer Vision", "Deep Learning"}


def test_temizle_farkli_kisileri_birlestirmez() -> None:
    kayitlar = [
        _kayit("Ali Kaya", BIRIM, ["ML"]),
        _kayit("Ayşe Kaya", BIRIM, ["NLP"]),
    ]
    sonuc, _ = temizle(kayitlar)
    assert len(sonuc) == 2


def test_temizle_farkli_universiteleri_birlestirmez() -> None:
    kayitlar = [
        _kayit("Ayşe Demir", "A Üniversitesi - Bilgisayar Mühendisliği", ["ML"]),
        _kayit("Ayşe Demir", "B Üniversitesi - Bilgisayar Mühendisliği", ["NLP"]),
    ]
    sonuc, _ = temizle(kayitlar)
    assert len(sonuc) == 2


def test_temizle_gecersiz_kayitlari_atlar() -> None:
    kayitlar = [
        _kayit("Ayşe Demir", BIRIM, ["ML"]),
        _kayit("", BIRIM, ["ML"]),  # ad boş
        _kayit("Mehmet Kaya", "", ["ML"]),  # birim boş
        _kayit("Elif Şahin", BIRIM, []),  # alan yok
        "sözlük değil",  # tip hatalı
    ]
    sonuc, rapor = temizle(kayitlar)

    assert len(sonuc) == 1
    assert rapor.gecersiz == 4
    assert rapor.girdi == 5
    assert len(rapor.hatalar) == 4


def test_temizle_sadece_dort_alan_dondurur() -> None:
    kayitlar = [
        {
            "ad": "Prof. Dr. Ayşe Demir",
            "unvan": "Prof. Dr.",
            "birim": BIRIM,
            "calisma_alanlari": ["ML"],
            "email": "ayse@ornek.edu.tr",  # izin verilmeyen alan
        }
    ]
    sonuc, _ = temizle(kayitlar)
    assert set(sonuc[0]) == {"ad", "unvan", "birim", "calisma_alanlari"}
    assert "@" not in str(sonuc)


def test_temizle_ciktisi_sirali() -> None:
    kayitlar = [
        _kayit("Zeynep Arslan", "Z Üniversitesi - Bilgisayar Mühendisliği", ["ML"]),
        _kayit("Ali Vural", "A Üniversitesi - Bilgisayar Mühendisliği", ["ML"]),
    ]
    sonuc, _ = temizle(kayitlar)
    assert [k["birim"][0] for k in sonuc] == ["A", "Z"]


# ---------------------------------------------------------------------------
# Gerçek OpenAlex verisinde görülen bozuk adlar ve konular
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "girdi, beklenen",
    [
        ("Abdullah AKGÜN", "Abdullah Akgün"),  # yalnızca soyadı büyük
        ("Burhan BARAKLI", "Burhan Baraklı"),
        ("Ali Değırmencı", "Ali Değirmenci"),  # yanlış küçültülmüş I -> ı
        ("Burak Benlıgıray", "Burak Benligiray"),
        ("Behçet Uğur Töreyın", "Behçet Uğur Töreyin"),
        ("Esra KARADENIZ", "Esra Karadeniz"),
        ("Ayhan Küçükmanіşa", "Ayhan Küçükmanişa"),  # Kiril і
        ("Asιm Evren Yantaç", "Asım Evren Yantaç"),  # Yunanca iota
        ("Selma Sülog̃lu", "Selma Süloğlu"),  # g + birleşik tilde
        ("Chang‐Woo Park", "Chang-Woo Park"),
        # Ünlü uyumuna uyan ya da birleşik soyadlar bozulmamalı
        ("Ahmet Eryılmaz", "Ahmet Eryılmaz"),
        ("Ece Özışık", "Ece Özışık"),
        ("Mustafa Ersan ÇİNKILIÇ", "Mustafa Ersan Çinkılıç"),
        ("Ayşe Günaydın", "Ayşe Günaydın"),
        ("Ouml", ""),  # tek kelime: bozuk kayıt
    ],
)
def test_ad_normalize_bozuk_openalex_adlari(girdi: str, beklenen: str) -> None:
    assert ad_normalize(girdi) == beklenen


@pytest.mark.parametrize(
    "girdi, beklenen",
    [
        ("Topic Modeling", "Natural Language Processing"),
        ("Cryptography and Residue Arithmetic", "Cryptography"),
        ("AI in cancer detection", "Health Informatics"),
        ("Error Correcting Code Techniques", "Information Theory"),
        ("Computer Science and Engineering", ""),  # ayırt edici değil
    ],
)
def test_alan_normalize_openalex_konulari(girdi: str, beklenen: str) -> None:
    assert alan_normalize(girdi) == beklenen


def test_temizle_ad_yazimlarini_cogunluga_cevirir() -> None:
    kayitlar = [
        _kayit("Ali Şahin", BIRIM, ["ML"]),
        _kayit("Veli Şahin", BIRIM, ["NLP"]),
        _kayit("Can Şahın", BIRIM, ["Robotics"]),
    ]
    sonuc, rapor = temizle(kayitlar)
    assert sorted(k["ad"] for k in sonuc) == ["Ali Şahin", "Can Şahin", "Veli Şahin"]
    assert rapor.ad_duzeltilen == 1


def test_temizle_coklu_kurum_ayni_profili_birlestirir() -> None:
    """OpenAlex aynı yazarı iki kurumda da listeler: ad ve alanlar birebir aynı."""
    kayitlar = [
        _kayit("Ayşe Demir", "B Üniversitesi - Bilgisayar Mühendisliği", ["ML", "NLP"]),
        _kayit("Ayşe Demir", "A Üniversitesi - Bilgisayar Mühendisliği", ["NLP", "ML"]),
    ]
    sonuc, rapor = temizle(kayitlar)
    assert len(sonuc) == 1
    assert sonuc[0]["birim"].startswith("A ")  # alfabetik ilk birim tutulur
    assert rapor.birlestirilen == 1
