"""pytest yapılandırması: proje kökünü import yoluna ekler."""

import sys
from pathlib import Path

PROJE_KOKU = Path(__file__).resolve().parent
if str(PROJE_KOKU) not in sys.path:
    sys.path.insert(0, str(PROJE_KOKU))


# --- Graf katmanı: örnek veriden kurulan ortak ağ ---------------------------
import json  # noqa: E402

import pytest  # noqa: E402

from graf import AkademikAg  # noqa: E402
from models import Akademisyen  # noqa: E402

ORNEK_AG_VERISI = Path(__file__).resolve().parent / "ornek_veri" / "ornek_akademisyenler.json"


@pytest.fixture
def ag() -> AkademikAg:
    kayitlar = json.loads(ORNEK_AG_VERISI.read_text(encoding="utf-8"))
    return AkademikAg(Akademisyen.from_dict(k) for k in kayitlar)
