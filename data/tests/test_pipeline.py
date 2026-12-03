"""Uçtan uca veri hattı testi: ham kayıt -> temizle -> dışa aktar -> yükle.

Bu test, dört modülün birbirine gerçekten bağlandığını tek akışta doğrular.
"""

from __future__ import annotations

import csv
from pathlib import Path

from cleaner import temizle
from data_loader import yukle_detayli
from exporter import disa_aktar
from models import Akademisyen

HAM_KAYITLAR = [
    # OpenAlex'ten gelen (unvan boş, alanlar OpenAlex konu adları)
    {
        "ad": "A. Aydın Alatan",
        "unvan": "",
        "birim": "Orta Doğu Teknik Üniversitesi - Bilgisayar Mühendisliği",
        "calisma_alanlari": ["Advanced Vision and Imaging", "Machine Learning"],
    },
    # Üniversite sayfasından gelen aynı kişi (unvan dolu, Türkçe alanlar)
    {
        "ad": "Aydın Alatan",
        "unvan": "Prof. Dr.",
        "birim": "Orta Doğu Teknik Üniversitesi - Bilgisayar Mühendisliği",
        "calisma_alanlari": ["Bilgisayarlı Görü", "Yapay Zeka"],
    },
    # İkinci kişi, farklı üniversite
    {
        "ad": "Zeynep Arslan",
        "unvan": "Doç. Dr.",
        "birim": "Test Üniversitesi - Bilgisayar Mühendisliği",
        "calisma_alanlari": ["Doğal Dil İşleme", "Veri Madenciliği"],
    },
    # Kasıtlı hatalı kayıt: çalışma alanı yok -> hattan düşmeli
    {
        "ad": "Eksik Kayıt",
        "unvan": "Dr.",
        "birim": "Test Üniversitesi - Bilgisayar Mühendisliği",
        "calisma_alanlari": [],
    },
]


def test_uctan_uca_hat(tmp_path: Path) -> None:
    # 2. modül: temizle + birleştir
    temiz, temizlik_raporu = temizle(HAM_KAYITLAR)
    assert len(temiz) == 2
    assert temizlik_raporu.gecersiz == 1
    assert temizlik_raporu.birlestirilen == 1

    # 3. modül: JSON + CSV
    yollar = disa_aktar(
        temiz,
        json_yolu=tmp_path / "akademisyenler.json",
        csv_yolu=tmp_path / "akademisyenler.csv",
    )
    assert yollar["json"].exists() and yollar["csv"].exists()

    # 4. modül: iki formatı da oku, aynı nesneleri üret
    json_nesneler, json_rapor = yukle_detayli(yollar["json"])
    csv_nesneler, csv_rapor = yukle_detayli(yollar["csv"])

    assert len(json_nesneler) == len(csv_nesneler) == 2
    assert json_rapor.hatalar == [] and csv_rapor.hatalar == []

    for nesne in json_nesneler + csv_nesneler:
        assert isinstance(nesne, Akademisyen)
        assert set(nesne.to_dict()) == {"ad", "unvan", "birim", "calisma_alanlari"}
        assert nesne.calisma_alanlari

    assert json_nesneler == csv_nesneler

    alatan = next(n for n in json_nesneler if "Alatan" in n.ad)
    assert alatan.unvan == "Prof. Dr."
    assert set(alatan.calisma_alanlari) == {
        "Computer Vision",
        "Machine Learning",
        "Artificial Intelligence",
    }


def test_csv_alan_ayraci_ve_sutun_duzeni(tmp_path: Path) -> None:
    temiz, _ = temizle(HAM_KAYITLAR)
    yol = tmp_path / "a.csv"
    disa_aktar(temiz, json_yolu=tmp_path / "a.json", csv_yolu=yol)

    with yol.open(encoding="utf-8-sig", newline="") as dosya:
        okuyucu = csv.DictReader(dosya)
        satirlar = list(okuyucu)

    assert okuyucu.fieldnames == ["ad", "unvan", "birim", "calisma_alanlari"]
    assert all(";" in satir["calisma_alanlari"] for satir in satirlar)
    assert all("," not in satir["calisma_alanlari"] for satir in satirlar)


def test_bozuk_ham_veri_hatti_durdurmaz() -> None:
    """Ham veri tamamen çöp olsa bile temizleme çökmemeli."""
    cop = [None, 42, "metin", {}, {"ad": None, "birim": None}]
    temiz, rapor = temizle(cop)
    assert temiz == []
    assert rapor.gecersiz == len(cop)
