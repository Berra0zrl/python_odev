"""text_utils.py testleri."""

import pytest

from text_utils import unvani_ayir


@pytest.mark.parametrize(
    "metin, unvan, ad",
    [
        ("Assoc. Prof. Dr. Emre Akbaş", "Assoc. Prof. Dr.", "Emre Akbaş"),
        ("Asst. Prof. Dr. Hakan Yıldız", "Asst. Prof. Dr.", "Hakan Yıldız"),
        ("Dr. Cevat Şener", "Dr.", "Cevat Şener"),
        ("Prof. Dr. Ahmet Coşar", "Prof. Dr.", "Ahmet Coşar"),
        ("Dr. Öğr. Üyesi Ali Veli", "Dr. Öğr. Üyesi", "Ali Veli"),
    ],
)
def test_unvani_ayir_ingilizce_unvanlar(metin, unvan, ad):
    assert unvani_ayir(metin) == (unvan, ad)


@pytest.mark.parametrize(
    "ham, beklenen",
    [
        ("Assoc. Prof. Dr.", "Doç. Dr."),
        ("Associate Professor", "Doç. Dr."),
        ("Asst. Prof. Dr.", "Dr. Öğr. Üyesi"),
        ("Assistant Professor", "Dr. Öğr. Üyesi"),
        ("Prof. Dr.", "Prof. Dr."),
        ("Dr.", "Dr."),
    ],
)
def test_unvan_normalize_ingilizce(ham, beklenen):
    from cleaner import unvan_normalize

    assert unvan_normalize(ham) == beklenen