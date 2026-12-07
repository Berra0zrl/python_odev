"""İsim ve alan karşılaştırması için ortak normalizasyon."""

# Türkçe I/İ/ı farkı aramayı bozmasın: hepsi "i" kabul edilir.
_TR = str.maketrans({"İ": "i", "I": "i", "ı": "i"})


def anahtar(metin: str) -> str:
    """Büyük/küçük harf, Türkçe i ve fazla boşluk farklarını yok sayan arama anahtarı."""
    return " ".join(metin.translate(_TR).casefold().split())
