"""Veri modeli: diğer katmanlar sınıfları buradan import eder.

    from models import Akademisyen, Alan, Universite
"""

from models.akademisyen import Akademisyen
from models.alan import Alan, Universite

__all__ = ["Akademisyen", "Alan", "Universite"]
