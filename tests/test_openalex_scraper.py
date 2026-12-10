"""OpenAlex kazıyıcısının testleri (çevrimdışı, sahte API yanıtları).

Gerçek API'ye istek atılmaz; `fetch_json` monkeypatch ile değiştirilir.
Bu sayede "hangi yazar CS sayılır", "alanlar nasıl seçilir" gibi iş
kuralları internet olmadan doğrulanabilir.
"""

from __future__ import annotations

from typing import Any, Optional

from scrapers.openalex_scraper import OpenAlexScraper


# ---------------------------------------------------------------------------
# Yardımcılar: sahte OpenAlex yükleri
# ---------------------------------------------------------------------------
def _konu(ad: str, alan: str = "Computer Science", adet: int = 10) -> dict[str, Any]:
    """OpenAlex 'topic' nesnesi üretir."""
    return {"display_name": ad, "count": adet, "field": {"display_name": alan}}


def _yazar(
    ad: str,
    konular: Optional[list] = None,
    kavramlar: Optional[list] = None,
) -> dict[str, Any]:
    """OpenAlex 'author' nesnesi üretir."""
    return {"display_name": ad, "topics": konular or [], "x_concepts": kavramlar or []}


def _kaziyici() -> OpenAlexScraper:
    return OpenAlexScraper(delay=0, check_robots=False)


# ---------------------------------------------------------------------------
# Kurum bulma
# ---------------------------------------------------------------------------
def test_kurum_bul_id_kisaltir(monkeypatch) -> None:
    kaziyici = _kaziyici()
    monkeypatch.setattr(
        kaziyici,
        "fetch_json",
        lambda url, params=None: {
            "results": [
                {
                    "id": "https://openalex.org/I123",
                    "display_name": "Middle East Technical University",
                    "country_code": "TR",
                }
            ]
        },
    )
    kurum = kaziyici.kurum_bul("Middle East Technical University")
    assert kurum == {"id": "I123", "display_name": "Middle East Technical University"}


def test_kurum_bulunamazsa_none(monkeypatch) -> None:
    kaziyici = _kaziyici()
    monkeypatch.setattr(kaziyici, "fetch_json", lambda url, params=None: {"results": []})
    assert kaziyici.kurum_bul(["Olmayan Üniversite"]) is None


def test_kurum_aramasi_turkce_ve_ingilizce_adi_dener(monkeypatch) -> None:
    """İlk ad bulunamazsa ikinci ad denenmeli."""
    kaziyici = _kaziyici()
    denenen: list[str] = []

    def sahte(url, params=None):
        denenen.append(params["search"])
        if params["search"] == "Middle East Technical University":
            return {"results": [{"id": "https://openalex.org/I1", "display_name": "METU"}]}
        return {"results": []}

    monkeypatch.setattr(kaziyici, "fetch_json", sahte)
    kurum = kaziyici.kurum_bul(
        ["Orta Doğu Teknik Üniversitesi", "Middle East Technical University"]
    )
    assert kurum is not None and kurum["id"] == "I1"
    assert denenen == ["Orta Doğu Teknik Üniversitesi", "Middle East Technical University"]


# ---------------------------------------------------------------------------
# Yazar -> kayıt dönüşümü
# ---------------------------------------------------------------------------
def test_scrape_universite_cs_alanlari_secer(monkeypatch) -> None:
    kaziyici = _kaziyici()

    yazarlar = [
        _yazar(
            "Ayşe Demir",
            konular=[
                _konu("Machine Learning", adet=30),
                _konu("Computer Vision", adet=20),
                _konu("Protein Folding", alan="Biology", adet=50),
            ],
        ),
        _yazar("Mehmet Kaya", konular=[_konu("Cardiology", alan="Medicine", adet=40)]),
        _yazar(
            "Elif Şahin",
            kavramlar=[
                {"display_name": "Computer science", "score": 0.8},
                {"display_name": "Artificial intelligence", "score": 0.6},
            ],
        ),
    ]

    def sahte(url, params=None):
        if url.endswith("/institutions"):
            return {"results": [{"id": "https://openalex.org/I123", "display_name": "METU"}]}
        return {"meta": {"next_cursor": None}, "results": yazarlar}

    monkeypatch.setattr(kaziyici, "fetch_json", sahte)

    kayitlar = kaziyici.scrape_universite(
        "Orta Doğu Teknik Üniversitesi",
        openalex_adi="Middle East Technical University",
        limit=10,
    )

    assert [k["ad"] for k in kayitlar] == ["Ayşe Demir", "Elif Şahin"]
    assert kayitlar[0]["calisma_alanlari"] == ["Machine Learning", "Computer Vision"]
    assert kayitlar[0]["unvan"] == ""  # OpenAlex unvan vermez
    assert kayitlar[0]["birim"] == "Orta Doğu Teknik Üniversitesi - Bilgisayar Mühendisliği"
    # topics boşsa x_concepts yedeği devreye girer
    assert kayitlar[1]["calisma_alanlari"] == ["Artificial intelligence"]


def test_scrape_universite_kurum_yoksa_bos_liste(monkeypatch) -> None:
    kaziyici = _kaziyici()
    monkeypatch.setattr(kaziyici, "fetch_json", lambda url, params=None: {"results": []})
    assert kaziyici.scrape_universite("Olmayan Üniversite") == []


def test_meta_yoksa_sayfalama_tek_sayfada_durur(monkeypatch) -> None:
    """API meta bilgisi dönmezse sonsuz döngüye girilmemeli."""
    kaziyici = _kaziyici()
    cagri = {"sayi": 0}

    def sahte(url, params=None):
        if url.endswith("/institutions"):
            return {"results": [{"id": "https://openalex.org/I9", "display_name": "X"}]}
        cagri["sayi"] += 1
        return {"results": [_yazar("Ayşe Demir", konular=[_konu("Machine Learning")])]}

    monkeypatch.setattr(kaziyici, "fetch_json", sahte)
    kayitlar = kaziyici.scrape_universite("X Üniversitesi", limit=50)
    assert len(kayitlar) == 1
    assert cagri["sayi"] == 1


def test_alanlar_konu_sayisina_gore_siralanir(monkeypatch) -> None:
    """En çok çalışılan konu başta olmalı."""
    kaziyici = _kaziyici()
    yazar = _yazar(
        "Ayşe Demir",
        konular=[
            _konu("Computer Vision", adet=5),
            _konu("Machine Learning", adet=50),
        ],
    )
    assert kaziyici._alanlari_bul(yazar) == ["Machine Learning", "Computer Vision"]


def test_yazar_sorgusuna_cs_alani_filtresi_eklenir(monkeypatch) -> None:
    """Üniversitenin tüm bölümleri değil, yalnızca CS alanı istenmeli."""
    kaziyici = _kaziyici()
    yakalanan: dict = {}

    def sahte(url, params=None):
        if url.endswith("/institutions"):
            return {"results": [{"id": "https://openalex.org/I1", "display_name": "X"}]}
        yakalanan.update(params)
        return {"meta": {"next_cursor": None}, "results": []}

    monkeypatch.setattr(kaziyici, "fetch_json", sahte)
    kaziyici.scrape_universite("X Üniversitesi", limit=5)

    assert "last_known_institutions.id:I1" in yakalanan["filter"]
    assert "topics.field.id:17" in yakalanan["filter"]


def test_cs_olmayan_yazar_elenir(monkeypatch) -> None:
    kaziyici = _kaziyici()
    yazar = _yazar("Mehmet Kaya", konular=[_konu("Cardiology", alan="Medicine")])
    assert kaziyici._alanlari_bul(yazar) == []
