"""4. modül (data_loader) testleri: okuma, doğrulama, hata raporu.

En kritik beklenti: **hatalı veri programı çökertmez**. Bu dosyadaki her
test, bozuk girdiye karşı "boş liste + açıklayıcı rapor" davranışını
doğrular.
"""

from __future__ import annotations

import json
from pathlib import Path

from data_loader import akademisyenleri_yukle, yukle_detayli
from models import Akademisyen

GECERLI = {
    "ad": "Ayşe Demir",
    "unvan": "Prof. Dr.",
    "birim": "Test Üniversitesi - Bilgisayar Mühendisliği",
    "calisma_alanlari": ["Machine Learning", "Computer Vision"],
}


def _json_yaz(tmp_path: Path, veri, ad: str = "veri.json") -> Path:
    yol = tmp_path / ad
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol


# ---------------------------------------------------------------------------
# Mutlu yol
# ---------------------------------------------------------------------------
def test_json_gecerli_kayitlari_nesneye_cevirir(tmp_path: Path) -> None:
    yol = _json_yaz(tmp_path, [GECERLI])

    nesneler, rapor = yukle_detayli(yol)

    assert len(nesneler) == 1
    assert isinstance(nesneler[0], Akademisyen)
    assert nesneler[0].ad == "Ayşe Demir"
    assert nesneler[0].unvan == "Prof. Dr."
    assert nesneler[0].calisma_alanlari == ["Machine Learning", "Computer Vision"]
    assert rapor.okunan == 1 and rapor.gecerli == 1 and rapor.atlanan == 0
    assert rapor.hatalar == []


def test_csv_gecerli_kayitlari_okur(tmp_path: Path) -> None:
    yol = tmp_path / "veri.csv"
    yol.write_text(
        "ad,unvan,birim,calisma_alanlari\n"
        "Ayşe Demir,Prof. Dr.,Test Üniversitesi - Bilgisayar Mühendisliği,"
        "Machine Learning;Computer Vision\n",
        encoding="utf-8",
    )

    nesneler, rapor = yukle_detayli(yol)

    assert len(nesneler) == 1
    assert nesneler[0].calisma_alanlari == ["Machine Learning", "Computer Vision"]
    assert rapor.bicim == "CSV"


def test_unvan_bos_olabilir(tmp_path: Path) -> None:
    """OpenAlex unvan vermez; bu kayıt geçersiz sayılmamalı."""
    veri = dict(GECERLI, unvan="")
    nesneler, _ = yukle_detayli(_json_yaz(tmp_path, [veri]))
    assert len(nesneler) == 1
    assert nesneler[0].unvan == ""


def test_kayitlar_sarmali_kabul_edilir(tmp_path: Path) -> None:
    nesneler, _ = yukle_detayli(_json_yaz(tmp_path, {"kayitlar": [GECERLI]}))
    assert len(nesneler) == 1


# ---------------------------------------------------------------------------
# Hata durumları: çökme yok, rapor var
# ---------------------------------------------------------------------------
def test_dosya_yoksa_bos_liste_ve_rapor(tmp_path: Path, capsys) -> None:
    nesneler = akademisyenleri_yukle(tmp_path / "yok.json")

    assert nesneler == []
    cikti = capsys.readouterr().out
    assert "Dosya bulunamadı" in cikti
    assert "VERİ YÜKLEME RAPORU" in cikti


def test_bozuk_json_satir_numarasi_verir(tmp_path: Path) -> None:
    yol = tmp_path / "bozuk.json"
    yol.write_text('[\n  {"ad": "Ayşe",}\n]', encoding="utf-8")

    nesneler, rapor = yukle_detayli(yol)

    assert nesneler == []
    assert len(rapor.hatalar) == 1
    assert "satır" in rapor.hatalar[0].konum
    assert "JSON" in rapor.hatalar[0].neden


def test_bos_dosya(tmp_path: Path) -> None:
    yol = tmp_path / "bos.json"
    yol.write_text("   ", encoding="utf-8")
    nesneler, rapor = yukle_detayli(yol)
    assert nesneler == []
    assert "boş" in rapor.hatalar[0].neden.lower()


def test_hatali_kayitlar_atlanir_gecerliler_kalir(tmp_path: Path) -> None:
    veri = [
        GECERLI,
        {"ad": "", "unvan": "", "birim": "X", "calisma_alanlari": ["AI"]},
        {"ad": "Mehmet Kaya", "unvan": "", "birim": "", "calisma_alanlari": ["AI"]},
        {"ad": "Elif Şahin", "unvan": "", "birim": "X", "calisma_alanlari": []},
        {"ad": 42, "unvan": "", "birim": "X", "calisma_alanlari": ["AI"]},
        "sözlük değil",
    ]
    nesneler, rapor = yukle_detayli(_json_yaz(tmp_path, veri))

    assert len(nesneler) == 1
    assert rapor.okunan == 6
    assert rapor.atlanan == 5
    assert len(rapor.hatalar) == 5
    # JSON'da satır numarası raporlanmalı
    assert all("satır" in hata.konum for hata in rapor.hatalar)


def test_csv_zorunlu_sutun_eksikse_bos_liste(tmp_path: Path) -> None:
    yol = tmp_path / "eksik.csv"
    yol.write_text("ad,birim\nAyşe Demir,Test Üniversitesi\n", encoding="utf-8")

    nesneler, rapor = yukle_detayli(yol)

    assert nesneler == []
    assert "Zorunlu sütun" in rapor.hatalar[0].neden


def test_csv_kisa_satir_atlanir(tmp_path: Path) -> None:
    yol = tmp_path / "kisa.csv"
    yol.write_text(
        "ad,unvan,birim,calisma_alanlari\n"
        "Ayşe Demir,Prof. Dr.,Test Üniversitesi - Bilgisayar Mühendisliği\n"
        "Mehmet Kaya,,Test Üniversitesi - Bilgisayar Mühendisliği,Cybersecurity\n",
        encoding="utf-8",
    )

    nesneler, rapor = yukle_detayli(yol)

    assert len(nesneler) == 1
    assert nesneler[0].ad == "Mehmet Kaya"
    assert rapor.atlanan == 1
    assert "satır 2" in rapor.hatalar[0].konum


def test_desteklenmeyen_uzanti(tmp_path: Path) -> None:
    yol = tmp_path / "veri.txt"
    yol.write_text("ad,unvan\nAyşe,Prof.\n", encoding="utf-8")

    nesneler, rapor = yukle_detayli(yol)

    assert nesneler == []
    assert "Desteklenmeyen" in rapor.hatalar[0].neden


def test_rapor_yazdir_false_sessiz(tmp_path: Path, capsys) -> None:
    akademisyenleri_yukle(_json_yaz(tmp_path, [GECERLI]), rapor_yazdir=False)
    assert capsys.readouterr().out == ""


def test_noktali_virgul_ayracili_csvde_okunur(tmp_path: Path) -> None:
    """Excel'in Türkçe yerel ayarında kaydettiği ';' ayraçlı CSV."""
    yol = tmp_path / "excel.csv"
    yol.write_text(
        "ad;unvan;birim;calisma_alanlari\n"
        'Ayşe Demir;Prof. Dr.;Test Üniversitesi - Bilgisayar Mühendisliği;'
        '"Machine Learning;Computer Vision"\n',
        encoding="utf-8",
    )

    nesneler, _ = yukle_detayli(yol)

    assert len(nesneler) == 1
    assert nesneler[0].calisma_alanlari == ["Machine Learning", "Computer Vision"]
