"""3. modül (exporter) testleri: JSON + CSV çıktı sözleşmesi."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from exporter import ALAN_AYRACI, csv_satiri, csv_yaz, disa_aktar, json_yaz

KAYITLAR = [
    {
        "ad": "Ayşe Demir",
        "unvan": "Prof. Dr.",
        "birim": "Test Üniversitesi - Bilgisayar Mühendisliği",
        "calisma_alanlari": ["Machine Learning", "Computer Vision"],
    },
    {
        "ad": "Mehmet Kaya",
        "unvan": "",
        "birim": "Test Üniversitesi - Bilgisayar Mühendisliği",
        "calisma_alanlari": ["Cybersecurity"],
    },
]


def test_json_yaz_utf8_ve_dort_alan(tmp_path: Path) -> None:
    yol = json_yaz(KAYITLAR, tmp_path / "akademisyenler.json")

    assert yol.exists()
    veri = json.loads(yol.read_text(encoding="utf-8"))
    assert isinstance(veri, list) and len(veri) == 2
    assert veri[0]["ad"] == "Ayşe Demir"
    assert set(veri[0]) == {"ad", "unvan", "birim", "calisma_alanlari"}


def test_csv_alanlari_noktali_virgul_ile_birlesir(tmp_path: Path) -> None:
    yol = csv_yaz(KAYITLAR, tmp_path / "akademisyenler.csv")

    with yol.open(encoding="utf-8-sig", newline="") as dosya:
        okuyucu = csv.DictReader(dosya)
        satirlar = list(okuyucu)

    assert okuyucu.fieldnames == ["ad", "unvan", "birim", "calisma_alanlari"]
    assert satirlar[0]["calisma_alanlari"] == "Machine Learning;Computer Vision"
    assert satirlar[1]["calisma_alanlari"] == "Cybersecurity"
    assert ALAN_AYRACI == ";"


def test_csv_excel_uyumlu_bom_ile_yazilir(tmp_path: Path) -> None:
    yol = csv_yaz(KAYITLAR, tmp_path / "akademisyenler.csv")
    assert yol.read_bytes().startswith(b"\xef\xbb\xbf")


def test_disa_aktar_iki_dosyayi_da_uretir(tmp_path: Path) -> None:
    yollar = disa_aktar(
        KAYITLAR,
        json_yolu=tmp_path / "json" / "a.json",
        csv_yolu=tmp_path / "csv" / "a.csv",
    )

    assert yollar["json"].exists()
    assert yollar["csv"].exists()
    assert yollar["json"].parent.name == "json"
    assert yollar["csv"].parent.name == "csv"


def test_csv_satiri_alanlari_birlestirir() -> None:
    satir = csv_satiri(KAYITLAR[0])
    assert satir["calisma_alanlari"] == "Machine Learning;Computer Vision"
    assert all(isinstance(deger, str) for deger in satir.values())


def test_eksik_alan_valueerror_firlatir(tmp_path: Path) -> None:
    """Programcı hatası sessizce yazılmamalı."""
    with pytest.raises(ValueError, match="eksik alan"):
        json_yaz([{"ad": "Ayşe Demir"}], tmp_path / "a.json")


def test_yazma_gecici_dosya_birakmaz(tmp_path: Path) -> None:
    json_yaz(KAYITLAR, tmp_path / "a.json")
    assert list(tmp_path.glob("*.tmp")) == []
