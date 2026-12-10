"""3. Modül — Çift formatlı dışa aktarım (JSON + CSV).

Neden iki format?
-----------------
JSON, graf katmanının programatik olarak okuduğu biçimdir (liste yapısı ve
Türkçe karakterler bozulmadan). CSV ise ekip arkadaşlarının ve hocanın
Excel/LibreOffice ile gözle inceleyebildiği biçimdir.

CSV kuralı
----------
Bir akademisyenin birden fazla çalışma alanı olabildiği için
``calisma_alanlari`` sütunu **tek bir metin** olarak, alanlar ``;`` ile
ayrılarak yazılır::

    ad,unvan,birim,calisma_alanlari
    Ayşe Demir,Prof. Dr.,ODTÜ - Bilgisayar Mühendisliği,Machine Learning;Computer Vision

* CSV sütun ayracı ``,`` (standart), alan ayracı ``;``.
* Dosya ``utf-8-sig`` ile yazılır: Excel'de Türkçe karakterler bozulmaz.

Örnek::

    from exporter import disa_aktar

    yollar = disa_aktar(temiz_kayitlar)
    print(yollar["json"], yollar["csv"])
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Any, Iterable

from config import ALLOWED_FIELDS, FINAL_CSV_PATH, FINAL_JSON_PATH
from text_utils import alanlari_metne_cevir

#: CSV dosyalarında kullanılan kodlama (Excel uyumu için BOM'lu UTF-8).
CSV_KODLAMA = "utf-8-sig"
#: Çalışma alanlarını tek hücrede ayıran karakter.
ALAN_AYRACI = ";"


def _kayitlari_dogrula(kayitlar: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dışa aktarılacak kayıtların 4 alan sözleşmesine uyduğunu denetler.

    Bu bir **programcı hatası** kontrolüdür: eksik alan varsa sessizce
    yazmak yerine anlaşılır bir ``ValueError`` fırlatılır.
    """
    liste = list(kayitlar)
    for sira, kayit in enumerate(liste, start=1):
        if not isinstance(kayit, dict):
            raise ValueError(f"{sira}. kayıt sözlük değil: {type(kayit).__name__}")
        eksik = [alan for alan in ALLOWED_FIELDS if alan not in kayit]
        if eksik:
            raise ValueError(f"{sira}. kayıtta eksik alan(lar): {', '.join(eksik)}")
    return liste


def json_yaz(kayitlar: Iterable[dict[str, Any]], yol: Any = FINAL_JSON_PATH) -> Path:
    """Kayıtları UTF-8 JSON dosyasına yazar.

    Yazma işlemi geçici dosyaya yapılır, sonra yerine taşınır; böylece
    yarıda kalan bir yazma eski dosyayı bozmaz.

    Returns:
        Yazılan dosyanın yolu.
    """
    liste = _kayitlari_dogrula(kayitlar)
    hedef = Path(yol)
    hedef.parent.mkdir(parents=True, exist_ok=True)

    gecici = hedef.with_name(hedef.name + ".tmp")
    with gecici.open("w", encoding="utf-8") as dosya:
        json.dump(liste, dosya, ensure_ascii=False, indent=2)
        dosya.write("\n")
    os.replace(gecici, hedef)
    return hedef


def csv_satiri(kayit: dict[str, Any]) -> dict[str, str]:
    """Bir kaydı CSV satırına (tüm değerler metin) çevirir."""
    return {
        "ad": str(kayit.get("ad", "")),
        "unvan": str(kayit.get("unvan", "")),
        "birim": str(kayit.get("birim", "")),
        "calisma_alanlari": alanlari_metne_cevir(
            kayit.get("calisma_alanlari", []), ALAN_AYRACI
        ),
    }


def csv_yaz(kayitlar: Iterable[dict[str, Any]], yol: Any = FINAL_CSV_PATH) -> Path:
    """Kayıtları CSV dosyasına yazar (çalışma alanları ``;`` ile ayrılmış).

    Args:
        kayitlar: Temizlenmiş kayıtlar.
        yol: Hedef CSV dosyası.

    Returns:
        Yazılan dosyanın yolu.
    """
    liste = _kayitlari_dogrula(kayitlar)
    hedef = Path(yol)
    hedef.parent.mkdir(parents=True, exist_ok=True)

    gecici = hedef.with_name(hedef.name + ".tmp")
    with gecici.open("w", encoding=CSV_KODLAMA, newline="") as dosya:
        yazici = csv.DictWriter(
            dosya,
            fieldnames=list(ALLOWED_FIELDS),
            delimiter=",",
            quoting=csv.QUOTE_MINIMAL,
        )
        yazici.writeheader()
        for kayit in liste:
            yazici.writerow(csv_satiri(kayit))
    os.replace(gecici, hedef)
    return hedef


def disa_aktar(
    kayitlar: Iterable[dict[str, Any]],
    json_yolu: Any = FINAL_JSON_PATH,
    csv_yolu: Any = FINAL_CSV_PATH,
) -> dict[str, Path]:
    """Temiz veri setini hem JSON hem CSV olarak yazar.

    Args:
        kayitlar: Temizlenmiş kayıtlar.
        json_yolu: JSON çıktı yolu.
        csv_yolu: CSV çıktı yolu.

    Returns:
        ``{"json": Path, "csv": Path}``
    """
    liste = _kayitlari_dogrula(kayitlar)
    return {
        "json": json_yaz(liste, json_yolu),
        "csv": csv_yaz(liste, csv_yolu),
    }


__all__ = ["ALAN_AYRACI", "CSV_KODLAMA", "json_yaz", "csv_yaz", "csv_satiri", "disa_aktar"]
