"""4. Modül — Veri okuma, doğrulama ve hata raporlama katmanı.

Bu modül, ana uygulamanın veriye açılan tek kapısıdır::

    from data_loader import akademisyenleri_yukle

    akademisyenler = akademisyenleri_yukle("data/processed/akademisyenler.json")

Davranış sözleşmesi
-------------------
* Dosya uzantısına göre otomatik okuyucu seçilir (``.json`` / ``.csv``).
* **Program asla çökmez.** Dosya yoksa, boşsa, JSON bozuksa, sütun eksikse
  ya da tek bir kayıt hatalıysa yalnızca rapor üretilir; geçerli kayıtlar
  döndürülmeye devam eder.
* Hatalı kayıtlar ana listeye alınmaz; her biri için **satır/kayıt numarası**
  ve **neden** bilgisi terminale basılır.
* Geçerli her kayıt, ekip sözleşmesindeki
  ``Akademisyen(ad, unvan, birim, calisma_alanlari)`` nesnesine dönüştürülür.

Zorunlu alanlar: ``ad``, ``birim``, ``calisma_alanlari``. ``unvan`` boş
olabilir (OpenAlex unvan vermez).
"""

from __future__ import annotations

import bisect
import csv
import io
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from config import REQUIRED_FIELDS
from models import Akademisyen
from text_utils import (
    alan_listesi_temizle,
    alanlari_metinden_ayir,
    duzenle_unvan,
    temizle_metin,
)

logger = logging.getLogger(__name__)

#: Raporda gösterilecek en fazla hata sayısı (dosya çok bozuksa kırpılır).
VARSAYILAN_HATA_LIMITI = 100


# ---------------------------------------------------------------------------
# Rapor veri yapıları
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class KayitHatasi:
    """Tek bir hata kaydı: nerede, neden, hangi ham veri."""

    konum: str
    neden: str
    ham: str = ""

    def __str__(self) -> str:
        if self.ham:
            return f"{self.konum}: {self.neden} | {self.ham[:70]}"
        return f"{self.konum}: {self.neden}"


@dataclass
class YuklemeRaporu:
    """Bir yükleme işleminin sayısal özeti ve hata listesi."""

    dosya: str
    bicim: str = "-"
    okunan: int = 0
    gecerli: int = 0
    atlanan: int = 0
    hatalar: list[KayitHatasi] = field(default_factory=list)

    def ozet(self) -> str:
        """Terminale basılacak ayrıntılı rapor metnini üretir."""
        satirlar = [
            "=== VERİ YÜKLEME RAPORU ===",
            f"Dosya   : {self.dosya}",
            f"Biçim   : {self.bicim}",
            f"Okunan  : {self.okunan} kayıt",
            f"Geçerli : {self.gecerli}",
            f"Atlanan : {self.atlanan}",
        ]
        if self.hatalar:
            satirlar.append(f"Hatalar ({len(self.hatalar)}):")
            satirlar.extend(f"  - {hata}" for hata in self.hatalar)
        else:
            satirlar.append("Hata yok — tüm kayıtlar geçerli.")
        return "\n".join(satirlar)


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def _hata_ekle(
    rapor: YuklemeRaporu,
    konum: str,
    neden: str,
    ham: Any = "",
    limit: int = VARSAYILAN_HATA_LIMITI,
) -> None:
    """Rapora hata ekler; limit aşılırsa sessizce durur."""
    if len(rapor.hatalar) < limit:
        rapor.hatalar.append(
            KayitHatasi(konum=konum, neden=neden, ham=str(ham) if ham else "")
        )


def _json_satir_numaralari(metin: str) -> list[int]:
    """JSON dizisindeki her elemanın başladığı satır numarasını bulur.

    ``json.loads`` satır bilgisi vermediği için, dosya geçerliyken eleman
    başlangıçları ``JSONDecoder.raw_decode`` ile taranır. Tarama başarısız
    olursa boş liste döner (rapor yalnızca kayıt numarasıyla yetinir).
    """
    yeni_satirlar = [sira for sira, karakter in enumerate(metin) if karakter == "\n"]
    konum = metin.find("[")
    if konum < 0:
        return []

    cozucu = json.JSONDecoder()
    konum += 1
    satirlar: list[int] = []
    while konum < len(metin):
        while konum < len(metin) and metin[konum] in " \t\r\n,":
            konum += 1
        if konum >= len(metin) or metin[konum] == "]":
            break
        satirlar.append(bisect.bisect_right(yeni_satirlar, konum) + 1)
        try:
            _, konum = cozucu.raw_decode(metin, konum)
        except ValueError:
            break
    return satirlar


def _csv_ayracini_bul(baslik: str) -> str:
    """Başlık satırına bakarak CSV ayracını tahmin eder (Excel uyumu)."""
    return ";" if baslik.count(";") > baslik.count(",") else ","


# ---------------------------------------------------------------------------
# Biçim okuyucuları
# ---------------------------------------------------------------------------
def _json_ham(
    yol: Path,
    rapor: YuklemeRaporu,
    hata_limiti: int,
) -> list[tuple[str, Any]]:
    """JSON dosyasını okur; yapısal hataları rapora yazar, çökmez."""
    rapor.bicim = "JSON"
    try:
        metin = yol.read_text(encoding="utf-8-sig")
    except OSError as hata:
        _hata_ekle(rapor, "dosya", f"Dosya okunamadı: {hata}", limit=hata_limiti)
        return []

    if not metin.strip():
        _hata_ekle(rapor, "dosya", "Dosya boş", limit=hata_limiti)
        return []

    try:
        veri = json.loads(metin)
    except json.JSONDecodeError as hata:
        _hata_ekle(
            rapor,
            f"satır {hata.lineno}, sütun {hata.colno}",
            f"JSON biçimi bozuk: {hata.msg}",
            limit=hata_limiti,
        )
        return []

    if isinstance(veri, dict):
        # Tolerans: {"kayitlar": [...]} sarmalı da kabul edilir
        if isinstance(veri.get("kayitlar"), list):
            veri = veri["kayitlar"]
        else:
            _hata_ekle(
                rapor,
                "dosya",
                "Üst düzeyde liste bekleniyordu (veya {'kayitlar': [...]})",
                limit=hata_limiti,
            )
            return []

    if not isinstance(veri, list):
        _hata_ekle(
            rapor,
            "dosya",
            f"Üst düzeyde liste bekleniyordu, {type(veri).__name__} bulundu",
            limit=hata_limiti,
        )
        return []

    satirlar = _json_satir_numaralari(metin)
    sonuc: list[tuple[str, Any]] = []
    for sira, kayit in enumerate(veri):
        konum = f"kayıt #{sira + 1}"
        if sira < len(satirlar):
            konum += f" (satır {satirlar[sira]})"
        sonuc.append((konum, kayit))
    return sonuc


def _csv_ham(
    yol: Path,
    rapor: YuklemeRaporu,
    hata_limiti: int,
) -> list[tuple[str, Any]]:
    """CSV dosyasını okur; eksik sütunları rapora yazar, çökmez."""
    rapor.bicim = "CSV"
    sonuc: list[tuple[str, Any]] = []

    try:
        metin = yol.read_text(encoding="utf-8-sig")
        if not metin.strip():
            _hata_ekle(rapor, "dosya", "Dosya boş", limit=hata_limiti)
            return []

        ilk_satir = metin.splitlines()[0] if metin.splitlines() else ""
        ayrac = _csv_ayracini_bul(ilk_satir)
        okuyucu = csv.DictReader(io.StringIO(metin, newline=""), delimiter=ayrac)
        alanlar = okuyucu.fieldnames or []

        eksik = [alan for alan in REQUIRED_FIELDS if alan not in alanlar]
        if eksik:
            _hata_ekle(
                rapor,
                "başlık satırı",
                f"Zorunlu sütun(lar) eksik: {', '.join(eksik)} "
                f"(bulunan: {', '.join(alanlar) or 'yok'})",
                limit=hata_limiti,
            )
            return []

        for satir in okuyucu:
            konum = f"satır {okuyucu.line_num}"
            if None in satir:
                _hata_ekle(
                    rapor,
                    konum,
                    "Satırda beklenenden fazla sütun var",
                    limit=hata_limiti,
                )
                continue
            if not any(
                (deger or "").strip() for deger in satir.values() if isinstance(deger, str)
            ):
                continue  # tamamen boş satır
            sonuc.append((konum, satir))
    except csv.Error as hata:
        _hata_ekle(rapor, "dosya", f"CSV ayrıştırma hatası: {hata}", limit=hata_limiti)
    except OSError as hata:
        _hata_ekle(rapor, "dosya", f"Dosya okunamadı: {hata}", limit=hata_limiti)

    return sonuc


# ---------------------------------------------------------------------------
# Kayıt doğrulama
# ---------------------------------------------------------------------------
def _metin_alani(ham: dict[str, Any], alan: str) -> Optional[str]:
    """Alanı metin olarak döndürür; tip uygunsuzsa ``None``.

    ``None`` dönmesi "alan yok" ile "alan metin değil" durumlarını ayırt
    etmek için kullanılmaz; ikisi de geçersiz kayıt sayılır.
    """
    deger = ham.get(alan)
    if deger is None:
        return ""
    if isinstance(deger, str):
        return temizle_metin(deger)
    return None


def _unvan_alani(ham: dict[str, Any]) -> Optional[str]:
    """Unvanı, sondaki nokta korunarak döndürür (``Prof. Dr.`` -> ``Prof. Dr.``).

    `temizle_metin` sondaki noktayı attığı için unvan ayrı işlenir.
    """
    deger = ham.get("unvan")
    if deger is None:
        return ""
    if isinstance(deger, str):
        return duzenle_unvan(deger)
    return None


def _kayittan_nesne(
    ham: Any,
    konum: str,
    rapor: YuklemeRaporu,
    hata_limiti: int,
) -> Optional[Akademisyen]:
    """Tek bir ham kaydı doğrular ve `Akademisyen` nesnesine çevirir.

    Geçersizse ``None`` döner ve nedeni rapora yazılır.
    """
    if not isinstance(ham, dict):
        _hata_ekle(
            rapor,
            konum,
            f"Kayıt sözlük değil ({type(ham).__name__})",
            limit=hata_limiti,
        )
        return None

    ad = _metin_alani(ham, "ad")
    birim = _metin_alani(ham, "birim")
    unvan = _unvan_alani(ham)

    if ad is None:
        _hata_ekle(rapor, konum, "'ad' alanı metin değil", ham=ham, limit=hata_limiti)
        return None
    if birim is None:
        _hata_ekle(rapor, konum, "'birim' alanı metin değil", ham=ham, limit=hata_limiti)
        return None
    if unvan is None:
        _hata_ekle(rapor, konum, "'unvan' alanı metin değil", ham=ham, limit=hata_limiti)
        return None

    if not ad:
        _hata_ekle(rapor, konum, "'ad' alanı boş", ham=ham, limit=hata_limiti)
        return None
    if not birim:
        _hata_ekle(
            rapor, konum, "'birim' (üniversite/bölüm) alanı boş", ham=ham, limit=hata_limiti
        )
        return None

    ham_alanlar = ham.get("calisma_alanlari")
    if isinstance(ham_alanlar, str):
        alanlar = alanlari_metinden_ayir(ham_alanlar)
    elif isinstance(ham_alanlar, (list, tuple, set, frozenset)):
        alanlar = alan_listesi_temizle(ham_alanlar)
    elif ham_alanlar is None:
        alanlar = []
    else:
        _hata_ekle(
            rapor,
            konum,
            "'calisma_alanlari' listesi veya metni bekleniyordu "
            f"({type(ham_alanlar).__name__} bulundu)",
            ham=ham,
            limit=hata_limiti,
        )
        return None

    if not alanlar:
        _hata_ekle(
            rapor, konum, "'calisma_alanlari' alanı boş", ham=ham, limit=hata_limiti
        )
        return None

    return Akademisyen(ad=ad, unvan=unvan, birim=birim, calisma_alanlari=alanlar)


# ---------------------------------------------------------------------------
# Genel giriş noktası
# ---------------------------------------------------------------------------
def yukle_detayli(
    yol: Any,
    *,
    hata_limiti: int = VARSAYILAN_HATA_LIMITI,
) -> tuple[list[Akademisyen], YuklemeRaporu]:
    """Dosyayı okur; hem geçerli nesneleri hem de ayrıntılı raporu döndürür.

    Rapor basmaz (testler ve programatik kullanım için). Terminale basmak
    isteyen `akademisyenleri_yukle` fonksiyonunu kullanmalıdır.

    Args:
        yol: Okunacak dosya (``.json`` veya ``.csv``).
        hata_limiti: Raporda tutulacak en fazla hata sayısı.

    Returns:
        ``(nesneler, rapor)``. Fonksiyon **hiçbir koşulda exception atmaz**.
    """
    dosya = Path(yol)
    rapor = YuklemeRaporu(dosya=str(dosya))
    nesneler: list[Akademisyen] = []

    ham_listesi: list[tuple[str, Any]] = []
    try:
        if not dosya.exists():
            _hata_ekle(
                rapor, "dosya", "Dosya bulunamadı", limit=hata_limiti
            )
        elif not dosya.is_file():
            _hata_ekle(
                rapor, "dosya", "Yol bir dosya değil (klasör olabilir)", limit=hata_limiti
            )
        elif dosya.suffix.lower() == ".json":
            ham_listesi = _json_ham(dosya, rapor, hata_limiti)
        elif dosya.suffix.lower() == ".csv":
            ham_listesi = _csv_ham(dosya, rapor, hata_limiti)
        else:
            _hata_ekle(
                rapor,
                "dosya",
                f"Desteklenmeyen uzantı: '{dosya.suffix or '(yok)'}'. "
                ".json veya .csv beklenir",
                limit=hata_limiti,
            )
    except Exception as hata:  # beklenmeyen her durumda bile çökme yok
        logger.exception("Veri yüklenirken beklenmeyen hata: %s", dosya)
        _hata_ekle(
            rapor, "dosya", f"Beklenmeyen hata: {hata}", limit=hata_limiti
        )

    for konum, ham in ham_listesi:
        rapor.okunan += 1
        nesne = _kayittan_nesne(ham, konum, rapor, hata_limiti)
        if nesne is None:
            rapor.atlanan += 1
        else:
            nesneler.append(nesne)
            rapor.gecerli += 1

    if rapor.hatalar:
        logger.warning(
            "%s: %d/%d kayıt geçersiz, %d kayıt yüklendi",
            dosya,
            rapor.atlanan,
            rapor.okunan,
            rapor.gecerli,
        )
    else:
        logger.info("%s: %d kayıt yüklendi", dosya, rapor.gecerli)

    return nesneler, rapor


def akademisyenleri_yukle(
    yol: Any,
    *,
    rapor_yazdir: bool = True,
    hata_limiti: int = VARSAYILAN_HATA_LIMITI,
) -> list[Akademisyen]:
    """JSON/CSV dosyasını okuyup doğrulanmış `Akademisyen` listesi döndürür.

    Uygulamanın kullanacağı ana fonksiyon budur. Ayrıntılı rapor terminale
    basılır; hatalı kayıtlar listeye alınmaz.

    Args:
        yol: Okunacak dosya (``.json`` veya ``.csv``).
        rapor_yazdir: True ise ayrıntılı rapor terminale basılır.
        hata_limiti: Raporda tutulacak en fazla hata sayısı.

    Returns:
        Geçerli kayıtlardan oluşan liste. Hata durumunda boş liste döner.
    """
    nesneler, rapor = yukle_detayli(yol, hata_limiti=hata_limiti)
    if rapor_yazdir:
        print(rapor.ozet())
    return nesneler


#: Kısa kullanım için Türkçe olmayan takma ad.
load_academicians = akademisyenleri_yukle


__all__ = [
    "KayitHatasi",
    "YuklemeRaporu",
    "yukle_detayli",
    "akademisyenleri_yukle",
    "load_academicians",
]
