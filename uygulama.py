"""Akademik Uzmanlık Ağı - komut satırı menüsü.

Bütün sorgulara (1-10), performans karşılaştırmasına ve çizimlere tek bir
menüden ulaşılır. Menü kendi başına hesap yapmaz: kullanıcıdan girdiyi alır,
`graf/`, `performans.py` ve `gorsellestirme.py` içindeki fonksiyonları çağırır
ve sonucu okunur biçimde yazar.

Hatalı girdide program çökmez:
  * bulunamayan ad   -> en yakın ad önerilir ("Bunu mu demek istediniz? (E/H)")
  * aynı adda iki kişi -> üniversite listesinden seçilir
  * sayı yerine yazı, sınır dışı sayı -> soru tekrarlanır
  * Ctrl+C           -> o anki işlem iptal edilir, menüye dönülür
  * Ctrl+Z / Ctrl+D (girdi sonu) -> program düzgünce kapanır

Kullanım:
    python uygulama.py                     # gerçek veri varsa onu, yoksa örnek veriyi yükler
    python uygulama.py --dosya veri.json   # başka bir JSON/CSV dosyası
    python uygulama.py --acma              # çizimleri kaydet ama otomatik açma
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Callable, Iterable, Sequence

import gorsellestirme as gz
import performans
from graf import AgHatasi, AkademikAg, BelirsizIsimHatasi, BulunamadiHatasi
from graf import ileri_sorgular as ileri
from graf import sorgular
from models import Akademisyen
from models.metin import anahtar

KOK = Path(__file__).resolve().parent
GERCEK_VERI = KOK / "data" / "processed" / "akademisyenler.json"
ORNEK_VERI = KOK / "ornek_veri" / "ornek_akademisyenler.json"

try:  # 1. kişinin kısaltma sözlüğü ("odtu" -> "Orta Doğu Teknik Üniversitesi")
    from scrapers.site_configs import KISALTMALAR
except ImportError:  # kazıma kütüphaneleri kurulu değilse menü yine çalışsın
    KISALTMALAR = {}

LISTE_SINIRI = 30  # uzun listelerde önce bu kadarı gösterilir, kalanı sorulur
CIZGI = "─" * 64


class Cikis(Exception):
    """Kullanıcı girdiyi kapattı (Ctrl+Z / Ctrl+D): programdan çıkılır."""


def katla(metin: str) -> str:
    """Karşılaştırma için Türkçe harfleri sadeleştirir: "Çelik" -> "celik", "ODTÜ" -> "odtu"."""
    ayrik = unicodedata.normalize("NFKD", anahtar(metin or ""))
    return "".join(h for h in ayrik if not unicodedata.combining(h))


def yakin_adlar(ad: str, adlar: Iterable[str], en_fazla: int = 10) -> list[str]:
    """Yazılan ada uyan adlar: önce harf farkı dışında aynı olanlar, sonra adı içerenler.

    Ör. "Selin Celik" -> "Selin Çelik", "ankara" -> "Ankara Örnek Üniversitesi".
    """
    hedef = katla(ad)
    if not hedef:
        return []
    adlar = list(dict.fromkeys(adlar))
    ayni = [x for x in adlar if katla(x) == hedef]
    iceren = sorted((x for x in adlar if hedef in katla(x) and x not in ayni), key=katla)
    return (ayni + iceren)[:en_fazla]


def kisaltmayi_ac(ad: str) -> str | None:
    """Bilinen kısaltmanın tam adı: "ODTÜ" -> "Orta Doğu Teknik Üniversitesi"; yoksa None."""
    return KISALTMALAR.get(" ".join(katla(ad).split()))


# --- veri ------------------------------------------------------------------
def veriyi_yukle(dosya: Path | None = None) -> tuple[list[Akademisyen], str]:
    """Akademisyenleri yükler; (liste, veri kaynağının açıklaması) döndürür.

    Dosya verilmezse önce toplanan gerçek veri, o yoksa ya da boşsa örnek veri
    kullanılır. Örnek veri kullanılıyorsa bu açıklamada açıkça yazar.
    """
    from data_loader import akademisyenleri_yukle

    if dosya is not None:
        return akademisyenleri_yukle(dosya), f"{Path(dosya).name}"
    if GERCEK_VERI.exists():
        kisiler = akademisyenleri_yukle(GERCEK_VERI)
        if kisiler:
            return kisiler, f"{GERCEK_VERI.name} (toplanan gerçek veri)"
        print("Uyarı: gerçek veri dosyası boş ya da okunamadı, örnek veri yükleniyor.")
    return (
        akademisyenleri_yukle(ORNEK_VERI, rapor_yazdir=False),
        "ÖRNEK VERİ (10 kurgusal kişi; gerçek veri toplanınca otomatik olarak o kullanılır)",
    )


def dosyayi_ac(yol: Path) -> None:
    """PNG'yi işletim sisteminin varsayılan programıyla açar; açamazsa yolu söyler."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(yol)  # type: ignore[attr-defined]  (yalnızca Windows'ta var)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(yol)])
        else:
            subprocess.Popen(["xdg-open", str(yol)], stderr=subprocess.DEVNULL)
    except OSError:
        print("(Dosya otomatik açılamadı; yukarıdaki yoldan açabilirsiniz.)")


# --- menü --------------------------------------------------------------------
class Uygulama:
    """Menü döngüsü ve her seçeneğin işleyicisi.

    `girdi` ve `dosya_acici` dışarıdan verilebilir; testler bunlarla klavye
    yerine hazır cevaplar verir ve dosya açmayı engeller.
    """

    def __init__(
        self,
        ag: AkademikAg,
        veri_aciklamasi: str = "",
        girdi: Callable[[str], str] | None = None,
        dosya_acici: Callable[[Path], None] | None = dosyayi_ac,
        cikti_dizini: Path = gz.CIKTI_DIZINI,
    ) -> None:
        self.ag = ag
        self.veri_aciklamasi = veri_aciklamasi
        self._girdi = girdi or (lambda soru: input(soru))  # varsayılan: klavye
        self.dosya_acici = dosya_acici
        self.cikti_dizini = cikti_dizini
        self.hata_ayikla = False  # True ise beklenmeyen hatalar gizlenmez (testler için)

        # (tuş, açıklama, işleyici); None bir grup başlığıdır.
        self.secenekler: list[tuple[str, str, Callable[[], None] | None]] = [
            ("", "Temel sorgular", None),
            ("1a", "Bir alanda çalışan akademisyenler", self.alandakiler),
            ("1b", "Bir akademisyenin çalışma alanları", self.akademisyenin_alanlari),
            ("1c", "Bir üniversitedeki akademisyenler", self.universitedekiler),
            ("2", "İki akademisyen arasındaki en kısa bağlantı yolu", self.en_kisa_yol),
            ("3", "En merkezi akademisyenler ve alanlar (derece)", self.merkezi_dugumler),
            ("4", "Bağlantılı bileşenler (benzerlik grafı)", self.bilesenler),
            ("5", "Bir akademisyene en benzer akademisyenler (Jaccard)", self.benzer_akademisyenler),
            ("", "İleri sorgular", None),
            ("6", "Üniversitelerin en güçlü alanları", self.guclu_alanlar),
            ("7", "Alan profili birbirine benzeyen üniversiteler", self.benzer_universiteler),
            ("8", "Üniversiteler arası işbirliği önerileri", self.isbirligi),
            ("9", "Nadir alanlar (yalnızca 1-2 üniversitede çalışılan)", self.nadir_alanlar),
            ("10", "Danışman önerisi (ilgi alanlarına göre)", self.danisman),
            ("", "Analiz ve görselleştirme", None),
            ("p", "Performans: tüm çiftler vs ters indeks", self.performans),
            ("g", "Ağın genel çizimi", self.genel_cizim),
            ("c", "Bir akademisyenin / alanın / üniversitenin çevresini çiz", self.cevre_cizimi),
            ("o", "Veri ve graf özeti", self.ozet),
            ("0", "Çıkış", None),
        ]
        self._isleyiciler = {t: f for t, _, f in self.secenekler if t and f}

    # --- döngü -------------------------------------------------------------
    def calistir(self) -> None:
        print(f"\nAKADEMİK UZMANLIK AĞI\nVeri: {self.veri_aciklamasi}")
        self._veri_satiri()
        while True:
            self._menuyu_yaz()
            try:
                secim = self._sor("Seçiminiz").lower()
            except (Cikis, KeyboardInterrupt):
                break
            if secim in ("0", "q", "çıkış", "cikis"):
                break
            isleyici = self._isleyiciler.get(secim)
            if isleyici is None:
                if secim:
                    print(f"'{secim}' menüde yok. Listedeki kodlardan birini yazın (ör. 1a, 7, p).")
                continue
            if not self._isle(isleyici):
                break
        print("\nGörüşmek üzere.")

    def _isle(self, isleyici: Callable[[], None]) -> bool:
        """Bir seçeneği çalıştırır; hataları yakalar. Programdan çıkılacaksa False."""
        print(CIZGI)
        try:
            isleyici()
        except Cikis:
            return False
        except KeyboardInterrupt:
            print("\nİşlem iptal edildi.")
        except AgHatasi as hata:  # beklenen hatalar: mesaj kullanıcıya göre yazılmış
            print(f"Hata: {hata}")
        except Exception as hata:  # beklenmeyen bir şey olsa bile menü kapanmasın
            if self.hata_ayikla:
                raise
            print(f"Beklenmeyen bir hata oluştu ({type(hata).__name__}: {hata}).")
        return True

    def _menuyu_yaz(self) -> None:
        print(f"\n{CIZGI}")
        for tus, aciklama, isleyici in self.secenekler:
            if not tus:
                print(f"  {aciklama}")
            else:
                print(f"   {tus:>3}  {aciklama}")
        print(CIZGI)

    def _veri_satiri(self) -> None:
        ag = self.ag
        print(
            f"{len(ag.akademisyenler)} akademisyen, {len(ag.universiteler)} üniversite, "
            f"{len(ag.alanlar)} alan yüklendi."
        )
        if ag.atlananlar:
            print(f"({len(ag.atlananlar)} kayıt eksik/tekrar olduğu için ağa alınmadı.)")

    # --- girdi yardımcıları ----------------------------------------------------
    def _sor(self, soru: str) -> str:
        """Bir satır okur; girdi kapanmışsa (EOF) `Cikis` fırlatır."""
        try:
            return self._girdi(f"{soru}: ").strip()
        except EOFError:
            raise Cikis from None

    def _evet_mi(self, soru: str) -> bool:
        while True:
            cevap = self._sor(f"{soru} (E/H)").casefold()
            if cevap in ("e", "evet", "y", "yes"):
                return True
            if cevap in ("h", "hayır", "hayir", "n", "no", ""):
                return False
            print("Lütfen E (evet) ya da H (hayır) yazın.")

    def _sayi_sor(self, soru: str, varsayilan: int, en_az: int = 1, en_cok: int | None = None) -> int:
        """Tam sayı sorar; boş bırakılırsa varsayılan. Geçersizse tekrar sorar."""
        sinir = f"{en_az}-{en_cok}" if en_cok is not None else f"en az {en_az}"
        while True:
            metin = self._sor(f"{soru} [{varsayilan}]")
            if not metin:
                return varsayilan
            try:
                sayi = int(metin)
            except ValueError:
                print(f"'{metin}' bir tam sayı değil ({sinir}).")
                continue
            if sayi < en_az or (en_cok is not None and sayi > en_cok):
                print(f"Sayı {sinir} aralığında olmalı.")
                continue
            return sayi

    def _listeden_sec(self, ogeler: Sequence, soru: str, yaz: Callable = str):
        """Numaralı listeden seçim; 0 ya da boş = vazgeç (None)."""
        for i, oge in enumerate(ogeler, 1):
            print(f"  {i}) {yaz(oge)}")
        secim = self._sayi_sor(f"{soru} (0 = vazgeç)", 0, en_az=0, en_cok=len(ogeler))
        return ogeler[secim - 1] if secim else None

    def _bul(
        self, soru: str, bulucu: Callable[[str], object], adlar: Iterable[str], bos_olabilir: bool = False
    ):
        """Kullanıcının yazdığı adı ağdaki düğüme çevirir.

        Bulunamazsa önerilerden (`adlar` içinden) seçtirir; aynı adda birden çok akademisyen varsa
        üniversitesini seçtirir. Boş girdi: `bos_olabilir` ise None (= "hepsi"),
        değilse işlem iptal edilir.
        """
        adlar = list(adlar)  # her denemede yeniden kullanılacak
        while True:
            ad = self._sor(soru)
            if not ad:
                if bos_olabilir:
                    return None
                raise AgHatasi("Ad girilmedi, işlem iptal edildi.")
            sonuc = self._coz(ad, bulucu, adlar)
            if sonuc is not None:
                return sonuc
            print("Tekrar deneyin" + (" (boş bırakırsanız hepsi)." if bos_olabilir else " (boş bırakırsanız işlem iptal edilir)."))

    def _coz(self, ad: str, bulucu: Callable[[str], object], adlar: Iterable[str] = ()):
        """`ad`'ı çözer; olmuyorsa öneriden seçtirir. Seçilmezse None."""
        try:
            return bulucu(ad)
        except BelirsizIsimHatasi as hata:
            print(f"'{ad}' adında {len(hata.adaylar)} akademisyen var:")
            return self._listeden_sec(
                hata.adaylar, "Hangisi", lambda a: f"{a} - {a.bolum}" if a.bolum else str(a)
            )
        except BulunamadiHatasi as hata:
            # Grafın yazım hatası önerileri + Türkçe harf/kısmi ad eşleşmeleri.
            yakinlar = yakin_adlar(ad, adlar)
            oneriler = list(dict.fromkeys(yakinlar[:1] + hata.oneriler + yakinlar[1:]))
            if not oneriler:
                print(str(hata))
                return None
            print(f"'{ad}' bulunamadı.")
            if len(oneriler) == 1:
                oneri = oneriler[0] if self._evet_mi(f"Bunu mu demek istediniz: {oneriler[0]}?") else None
            else:
                oneri = self._listeden_sec(oneriler, "Bunlardan biri mi")
            return self._coz(oneri, bulucu) if oneri else None

    def _akademisyen(self, soru: str = "Akademisyen adı") -> Akademisyen:
        return self._bul(soru, self.ag.akademisyen_bul, (a.ad for a in self.ag.akademisyenler))

    def _alan_bulucu(self, ad: str):
        return ileri.alani_coz(self.ag, ad)  # "ML", "robotik" gibi kısaltma/Türkçe adları da tanır

    def _alan(self, soru: str = "Alan adı"):
        return self._bul(soru, self._alan_bulucu, (a.ad for a in self.ag.alanlar.values()))

    def _universite_bulucu(self, ad: str):
        """Önce yazıldığı gibi, olmazsa kısaltma olarak arar ("ODTÜ", "itu", "boun")."""
        try:
            return self.ag.universite_bul(ad)
        except BulunamadiHatasi:
            tam_ad = kisaltmayi_ac(ad)
            if tam_ad and anahtar(tam_ad) in self.ag.universiteler:
                return self.ag.universite_bul(tam_ad)
            raise

    def _universite(self, soru: str = "Üniversite adı", bos_olabilir: bool = False):
        adlar = (u.ad for u in self.ag.universiteler.values())
        return self._bul(soru, self._universite_bulucu, adlar, bos_olabilir)

    def _liste_yaz(self, ogeler: Sequence, yaz: Callable = str, baslik: str = "") -> None:
        """Numaralı liste; uzunsa önce LISTE_SINIRI kadarını gösterir."""
        if baslik:
            print(baslik)
        if not ogeler:
            print("  (sonuç yok)")
            return
        for i, oge in enumerate(ogeler, 1):
            if i == LISTE_SINIRI + 1 and not self._evet_mi(
                f"{len(ogeler) - LISTE_SINIRI} sonuç daha var. Hepsini göstereyim mi?"
            ):
                return
            print(f"  {i:>3}. {yaz(oge)}")

    def _ciz_ve_ac(self, cizim: gz.Cizim) -> None:
        print("Çiziliyor...")
        yol = gz.ciz(cizim, self.cikti_dizini / f"{cizim.dosya_adi}.png")
        print(f"Kaydedildi: {yol}")
        if self.dosya_acici:
            self.dosya_acici(yol)

    # --- 1. sorgu: temel listeler ------------------------------------------------
    def alandakiler(self) -> None:
        alan = self._alan()
        kisiler = sorgular.alandaki_akademisyenler(self.ag, alan.ad)
        self._liste_yaz(kisiler, baslik=f"{alan.ad} alanında çalışan {len(kisiler)} akademisyen:")

    def akademisyenin_alanlari(self) -> None:
        a = self._akademisyen()
        alanlar = sorgular.akademisyenin_alanlari(self.ag, a.ad, a.universite)
        self._liste_yaz(alanlar, lambda x: x.ad, f"{a} - {len(alanlar)} çalışma alanı:")

    def universitedekiler(self) -> None:
        uni = self._universite()
        kisiler = sorgular.universitedeki_akademisyenler(self.ag, uni.ad)
        self._liste_yaz(
            kisiler,
            lambda a: f"{a.unvan} {a.ad}".strip() + (f" - {a.bolum}" if a.bolum else ""),
            f"{uni.ad}: {len(kisiler)} akademisyen",
        )

    # --- 2-5. sorgular -----------------------------------------------------------
    def en_kisa_yol(self) -> None:
        a = self._akademisyen("1. akademisyen")
        b = self._akademisyen("2. akademisyen")
        yol = sorgular.en_kisa_yol(self.ag, a.ad, b.ad, a.universite, b.universite)
        print(sorgular.yol_metni(yol))
        if yol and len(yol) > 1:
            print(f"Uzaklık: {len(yol) - 1} kenar ({len(yol) // 2} ortak alan üzerinden)")

    def merkezi_dugumler(self) -> None:
        k = self._sayi_sor("Kaç sonuç", 10)
        self._liste_yaz(
            sorgular.en_cok_alanli_akademisyenler(self.ag, k),
            lambda x: f"{x[0]} - {x[1]} alan",
            "En çok alanda çalışan akademisyenler:",
        )
        print()
        self._liste_yaz(
            sorgular.en_kalabalik_alanlar(self.ag, k),
            lambda x: f"{x[0].ad} - {x[1]} akademisyen",
            "En çok akademisyenin çalıştığı alanlar:",
        )

    def bilesenler(self) -> None:
        ozet = sorgular.baglantili_bilesenler(self.ag)
        print(f"Bileşen sayısı      : {ozet.sayi}")
        print(f"En büyük bileşen    : {ozet.en_buyuk} akademisyen")
        print(f"Yalnız akademisyen  : {ozet.yalniz_sayisi} (kimseyle ortak alanı yok)")
        gruplar = [b for b in ozet.bilesenler if len(b) > 1]
        if not gruplar:
            return
        print("\nEn büyük bileşenler:")
        for i, bilesen in enumerate(gruplar[:5], 1):
            adlar = ", ".join(a.ad for a in bilesen[:8])
            devam = f" ... (+{len(bilesen) - 8})" if len(bilesen) > 8 else ""
            print(f"  {i}. {len(bilesen)} kişi: {adlar}{devam}")

    def benzer_akademisyenler(self) -> None:
        a = self._akademisyen()
        k = self._sayi_sor("Kaç sonuç", 5)
        sonuc = sorgular.benzer_akademisyenler(self.ag, a.ad, k, a.universite)
        self._liste_yaz(
            sonuc,
            lambda x: f"{x[0]}  J={x[1]:.2f}  ortak: "
            + ", ".join(al.ad for al in ileri.ortak_alanlar(self.ag, a, x[0])),
            f"{a} kişisine en benzer akademisyenler:",
        )

    # --- 6-10. sorgular ----------------------------------------------------------
    def guclu_alanlar(self) -> None:
        uni = self._universite("Üniversite adı (boş = hepsi)", bos_olabilir=True)
        k = self._sayi_sor("Her üniversite için kaç alan", 5)
        if uni is not None:
            sonuc = {uni: ileri.universitenin_guclu_alanlari(self.ag, uni.ad, k)}
        else:
            sonuc = ileri.tum_universitelerin_guclu_alanlari(self.ag, k)
        for u, alanlar in sonuc.items():
            print(f"\n{u.ad}")
            for i, (alan, sayi) in enumerate(alanlar, 1):
                print(f"  {i}. {alan.ad} - {sayi} akademisyen")

    def benzer_universiteler(self) -> None:
        uni = self._universite("Üniversite adı (boş = tüm çiftler)", bos_olabilir=True)
        k = self._sayi_sor("Kaç sonuç", 10)
        sonuc = ileri.benzer_universiteler(self.ag, k, uni.ad if uni else None)
        self._liste_yaz(
            sonuc,
            lambda x: f"{x[0].ad} - {x[1].ad}  (kosinüs {x[2]:.2f})",
            "Alan profili en çok benzeyen üniversiteler:",
        )

    def isbirligi(self) -> None:
        uni = self._universite("Üniversite adı (boş = hepsi)", bos_olabilir=True)
        k = self._sayi_sor("Kaç öneri", 10)
        sonuc = ileri.isbirligi_onerileri(self.ag, k, uni.ad if uni else None)
        self._liste_yaz(
            sonuc,
            lambda o: f"{o.a}  <->  {o.b}\n"
            f"         J={o.benzerlik:.2f}, ortak alanlar: {', '.join(al.ad for al in o.ortak_alanlar)}",
            "Farklı üniversitelerden, birbirine en benzer akademisyenler:",
        )

    def nadir_alanlar(self) -> None:
        # Ödevdeki tanım: yalnızca bir veya iki üniversitede çalışılan alanlar.
        esik = self._sayi_sor("En fazla kaç üniversitede çalışılan alanlar", 2)
        sonuc = ileri.nadir_alanlar(self.ag, esik)
        if not sonuc and self.ag.universiteler:
            # Normalize edilmiş veride her alan birkaç üniversitede olabilir;
            # boş liste yerine en nadir alanlar üniversite sayılarıyla gösterilir.
            print(f"Yalnızca {esik} ya da daha az üniversitede çalışılan alan yok.")
            sonuc = ileri.nadir_alanlar(self.ag, len(self.ag.universiteler))[:5]
            baslik = "En nadir 5 alan (üniversite sayısıyla):"
        else:
            baslik = f"En fazla {esik} üniversitede çalışılan {len(sonuc)} alan:"
        self._liste_yaz(
            sonuc,
            lambda x: f"{x[0].ad} ({len(x[1])} üniversite) - {', '.join(u.ad for u in x[1])}",
            baslik,
        )

    def danisman(self) -> None:
        metin = self._sor("İlgi alanlarınız (virgülle ayırın, ör. ML, robotik)")
        alanlar = self._ilgi_alanlarini_coz(ileri.ilgi_alanlarini_ayristir(metin))
        if not alanlar:
            raise AgHatasi("Tanınan bir ilgi alanı yok, öneri yapılamadı.")
        uni = self._universite("Üniversite filtresi (boş = hepsi)", bos_olabilir=True)
        k = self._sayi_sor("Kaç öneri", 10)
        sonuc = ileri.danisman_onerisi(self.ag, [a.ad for a in alanlar], uni.ad if uni else None, k)
        print(f"Aranan alanlar: {', '.join(a.ad for a in sonuc.taninan)}")
        self._liste_yaz(
            sonuc.oneriler,
            lambda o: f"{o.akademisyen}  skor={o.skor:.2f}  eşleşen: "
            + ", ".join(a.ad for a in o.eslesen_alanlar),
            "Önerilen danışmanlar:",
        )

    def _ilgi_alanlarini_coz(self, terimler: Iterable[str]) -> list:
        """Her terimi bir alana çevirir; tanınmayan için öneri sunar, yoksa atlar."""
        alanlar = []
        for terim in terimler:
            alan = self._coz(terim, self._alan_bulucu, (a.ad for a in self.ag.alanlar.values()))
            if alan is None:
                print(f"  '{terim}' atlandı.")
                continue
            if alan.ad.casefold() != terim.casefold():
                print(f"  '{terim}' -> {alan.ad}")
            if alan not in alanlar:
                alanlar.append(alan)
        return alanlar

    # --- analiz ve çizim --------------------------------------------------------
    def performans(self) -> None:
        print("Hangi veriyle ölçülsün?")
        print(f"  1) Yüklü veri ({len(self.ag.akademisyenler)} akademisyen)")
        print("  2) Sentetik veri (Zipf dağılımlı, boyut seçilebilir)")
        secim = self._sayi_sor("Seçim", 1 if len(self.ag.akademisyenler) >= 500 else 2, 1, 2)
        if secim == 1:
            kisiler = self.ag.akademisyenler
            if len(kisiler) < 2:
                raise AgHatasi("Ölçüm için en az 2 akademisyen gerekli.")
            kaynak = self.veri_aciklamasi.split(" (")[0]
            aciklama = f"Veri: {kaynak} ({len(kisiler)} akademisyen, {len(self.ag.universiteler)} üniversite)"
        else:
            n = self._sayi_sor("Akademisyen sayısı", 3000, 2, 20000)
            kisiler = performans.sentetik_akademisyenler(n)
            aciklama = f"Veri: sentetik ({n} akademisyen, 50 üniversite, 80 alan, Zipf üssü 1)"
        tekrar = self._sayi_sor("Her ölçümün tekrar sayısı", 3, 1, 10)
        print("Ölçülüyor (büyük veride birkaç saniye sürebilir; iptal için Ctrl+C)...")
        satirlar = performans.olcum_yap(kisiler, tekrar=tekrar, ilerleme=lambda m: print(f"  {m}"))
        print()
        print(performans.tablo_markdown(satirlar))
        print("İki yöntem her boyutta aynı sonucu verdi.")
        yollar = performans.raporla(satirlar, aciklama, self.cikti_dizini)
        for tur, yol in yollar.items():
            print(f"{tur.upper():>4}: {yol}")
        if "png" in yollar and self.dosya_acici:
            self.dosya_acici(yollar["png"])

    def genel_cizim(self) -> None:
        print("Hangi graf çizilsin?")
        adlar = list(gz.GRAF_ADLARI)
        graf_adi = self._listeden_sec(adlar, "Graf", lambda ad: gz.GRAF_ADLARI[ad])
        if graf_adi is None:
            return
        self._ciz_ve_ac(gz.genel_ag(self.ag, graf_adi))

    def cevre_cizimi(self) -> None:
        print("Kimin çevresi çizilsin?")
        tur = self._listeden_sec(["Akademisyen", "Alan", "Üniversite"], "Tür")
        if tur == "Akademisyen":
            a = self._akademisyen()
            k = self._sayi_sor("En fazla kaç benzer akademisyen", 12, 1, 50)
            cizim = gz.akademisyen_cevresi(self.ag, a.ad, a.universite, k)
        elif tur == "Alan":
            alan = self._alan()
            cizim = gz.alan_cevresi(self.ag, alan.ad)
        elif tur == "Üniversite":
            uni = self._universite()
            cizim = gz.universite_cevresi(self.ag, uni.ad)
        else:
            return
        self._ciz_ve_ac(cizim)

    def ozet(self) -> None:
        print(f"Veri: {self.veri_aciklamasi}")
        self._veri_satiri()
        print(f"\n{'Graf':<22}{'Düğüm':>10}{'Kenar':>12}")
        for ad, (dugum, kenar) in self.ag.ozet().items():
            print(f"{ad:<22}{dugum:>10,}{kenar:>12,}")


# --- giriş noktası -------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stdin):  # Windows konsolunda Türkçe karakterler
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8", errors="replace")
    ayristirici = argparse.ArgumentParser(description="Akademik Uzmanlık Ağı - menü")
    ayristirici.add_argument("--dosya", type=Path, help="akademisyen JSON/CSV dosyası")
    ayristirici.add_argument("--acma", action="store_true", help="çizimleri otomatik açma")
    args = ayristirici.parse_args(argv)

    if args.dosya is not None and not args.dosya.exists():
        print(f"Hata: dosya bulunamadı: {args.dosya}")
        return 2
    kisiler, aciklama = veriyi_yukle(args.dosya)
    ag = AkademikAg(kisiler)
    if not ag.akademisyenler:
        print("Hata: geçerli akademisyen kaydı yok, menü açılamadı.")
        return 2
    Uygulama(ag, aciklama, dosya_acici=None if args.acma else dosyayi_ac).calistir()
    return 0


if __name__ == "__main__":
    sys.exit(main())
