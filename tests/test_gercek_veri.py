"""Toplanan gerçek veriyle uçtan uca kontroller.

`data/processed/akademisyenler.json` yoksa (veri henüz üretilmediyse) bu testler
atlanır. Veri varsa ödevin veri şartlarını ve menünün gerçek veride
çökmediğini sınar.
"""

import pytest

import uygulama as u
from graf import AkademikAg
from graf import ileri_sorgular as ileri
from graf import sorgular

pytestmark = pytest.mark.skipif(not u.GERCEK_VERI.exists(), reason="gerçek veri yok")


@pytest.fixture(scope="module")
def gercek_ag():
    from data_loader import akademisyenleri_yukle

    return AkademikAg(akademisyenleri_yukle(u.GERCEK_VERI, rapor_yazdir=False))


def test_odev_veri_sartlari(gercek_ag):
    ag = gercek_ag
    assert len(ag.universiteler) >= 30  # "En az 30 üniversitedeki hocaların bilgileri"
    assert not ag.atlananlar
    assert all(a.calisma_alanlari and a.universite for a in ag.akademisyenler)


def test_kisisel_veri_yok():
    import json

    kayitlar = json.loads(u.GERCEK_VERI.read_text(encoding="utf-8"))
    assert all(set(k) == {"ad", "unvan", "birim", "calisma_alanlari"} for k in kayitlar)
    assert "@" not in u.GERCEK_VERI.read_text(encoding="utf-8")  # e-posta yok


def test_universite_sorgulari_anlamli(gercek_ag):
    ag = gercek_ag
    assert ileri.benzer_universiteler(ag, 5)
    assert all(o.a.universite != o.b.universite for o in ileri.isbirligi_onerileri(ag, 20))
    # Temiz veride her alan en az 3 üniversitede var; daha geniş eşikte bulunmalı.
    nadir = ileri.nadir_alanlar(ag, 10)
    assert 0 < len(nadir) < len(ag.alanlar)
    assert sorgular.baglantili_bilesenler(ag).en_buyuk > len(ag.akademisyenler) // 2


def test_menu_gercek_veride_calisir(gercek_ag, capsys):
    cevaplar = ["1a", "Deep Learning", "h", "1c", "ODTÜ", "h", "3", "", "6", "Bilkent", "", "7", "", "5",
                "8", "", "5", "9", "", "10", "ML, robotik", "", "5", "o", "0"]
    kalan = iter(cevaplar)
    app = u.Uygulama(gercek_ag, "gerçek veri", girdi=lambda _soru: next(kalan), dosya_acici=None)
    app.hata_ayikla = True
    app.calistir()
    cikti = capsys.readouterr().out
    assert "Hata" not in cikti and "Beklenmeyen" not in cikti
    assert "Orta Doğu Teknik Üniversitesi:" in cikti
    assert "Önerilen danışmanlar:" in cikti
