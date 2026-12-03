"""pytest yapılandırması: proje kökünü import yoluna ekler."""

import sys
from pathlib import Path

PROJE_KOKU = Path(__file__).resolve().parent
if str(PROJE_KOKU) not in sys.path:
    sys.path.insert(0, str(PROJE_KOKU))
