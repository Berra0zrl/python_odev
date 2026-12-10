# Rapor malzemesi — 3. kişi: ileri sorgular, performans, görselleştirme ve menü

Bu dosya, proje raporunun 3. kişiye ait bölümleri için hazırlanmış
malzemedir. Rapora doğrudan alınabilir ya da kısaltılarak kullanılabilir.
Bütün sayılar ve örnek çıktılar toplanan gerçek veriden alınmıştır
(`data/processed/akademisyenler.json`: 47 üniversite, 4.496 akademisyen,
45 farklı alan). Resimler `ciktilar/` klasöründedir.

---

## 1. Görev tanımı

| Görev | Dosya | Ödevdeki madde |
|---|---|---|
| Sorgu 6–10 algoritmaları | `graf/ileri_sorgular.py` | 4.2 |
| Performans analizi: tüm çiftler ve ters indeks | `performans.py` | 4.4 |
| NetworkX + Matplotlib ile genel ağ ve alt graf çizimleri | `gorsellestirme.py` | 4.5 |
| Hatalı girişte çökmeyen komut satırı menüsü | `uygulama.py` | 4.6 |
| Testler | `tests/test_ileri_sorgular*.py`, `test_performans.py`, `test_gorsellestirme.py`, `test_uygulama.py`, `test_gercek_veri.py` | — |

Bu modüller 1. kişinin veri katmanını (`data_loader.py`, `cleaner.py`) ve
2. kişinin graf katmanını (`models/`, `graf/graf.py`, `graf/akademik_ag.py`,
`graf/sorgular.py`) değiştirmeden, yalnızca onların fonksiyonlarını
çağırarak çalışır. Örneğin danışman önerisinde kullanıcının yazdığı "ML" ya
da "derin öğrenme" gibi terimler 1. kişinin normalizasyon sözlüğüyle
(`cleaner.alan_normalize`), menüde yazılan "ODTÜ" gibi kısaltmalar da 1.
kişinin kısaltma sözlüğüyle (`scrapers/site_configs.KISALTMALAR`) çözülür.

---

## 2. İleri sorgular (6–10)

Dört graf 2. kişinin `AkademikAg` sınıfında kurulur. İleri sorgular bu
grafların komşuluk bilgisini kullanır; hiçbiri veriyi baştan taramaz.

### Sorgu 6 — Üniversitelerin güçlü olduğu alanlar

Üniversite–Alan grafında bir üniversitenin komşuları, o üniversitede
çalışılan alanlardır; kenar ağırlığı o alanda çalışan akademisyen sayısıdır.
Ağırlığa göre en büyük 5 komşu `heapq` ile seçilir (eşitlikte alfabetik).
Karmaşıklık O(d log k), d = üniversitenin derecesi. 47 üniversitenin hepsi
için toplam süre yaklaşık 6 ms.

| Üniversite | En güçlü 5 alan (akademisyen sayısı) |
|---|---|
| Orta Doğu Teknik Üniversitesi | Deep Learning (14), Information Retrieval (14), Computer Vision (13), Optimization (13), Signal Processing (11) |
| Bilkent Üniversitesi | Signal Processing (18), Computer Networks (16), Theory of Computation (13), Computer Vision (12), Optimization (11) |

### Sorgu 7 — Benzer üniversiteler

Her üniversite bir alan profili vektörüyle temsil edilir: alan → o alandaki
akademisyen sayısı (Üniversite–Alan grafındaki komşu ağırlıkları). İki
üniversitenin benzerliği bu vektörlerin **kosinüs benzerliğidir**:

    kosinüs(p, q) = Σ p[a]·q[a] / (‖p‖ · ‖q‖)

Kosinüs seçilmesinin nedeni: üniversitelerin kadro büyüklüğü farklıdır;
kosinüs vektörün uzunluğundan bağımsız olarak yalnızca alan dağılımının
şeklini karşılaştırır. Bütün üniversite çiftleri karşılaştırılır: O(U² · m);
U = 47 için yaklaşık 50 ms.

| Çift | Kosinüs |
|---|---|
| Bursa Uludağ Üniversitesi – Van Yüzüncü Yıl Üniversitesi | 0,938 |
| Marmara Üniversitesi – Van Yüzüncü Yıl Üniversitesi | 0,930 |
| Ondokuz Mayıs Üniversitesi – Sakarya Üniversitesi | 0,927 |

Tek bir üniversite de verilebilir. Örneğin Bilkent'e en benzer üniversiteler:
Boğaziçi (0,85), TOBB ETÜ (0,85), Sabancı (0,84).

### Sorgu 8 — Üniversiteler arası işbirliği önerisi

Benzerlik grafının kenarları zaten "en az bir ortak alanı olan" akademisyen
çiftleridir ve ağırlıkları Jaccard benzerliğidir. Bu kenarlar bir kez
gezilir. Şu çiftler atlanır:

* aynı üniversitedeki çiftler,
* **adı aynı olan çiftler:** OpenAlex aynı kişiyi birden çok kurumda
  listeleyebilir. Ad ve alanları birebir aynı olan bu kayıtlar temizleme
  adımında tek kayda indirilir; alanları farklı olduğu için ayrı bırakılan
  18 ad hâlâ birden fazla üniversitede geçer. Bu kural olmadan sorgu bir
  kişiye kendisiyle işbirliği önerebilirdi.

Kalan çiftler arasından en iyi k tanesi bir **min-heap**'te tutulur.
Sıralama: önce Jaccard, eşitlikte ortak alan sayısı fazla olan. Tek ortak
alanı olan iki kişinin J = 1,0 alması, beş ortak alanı olanlardan daha güçlü
bir eşleşme sayılmaz.

Gerçek verideki benzerlik grafında yaklaşık 1,17 milyon kenar olduğu için iki
hızlandırma yapılır:

1. Jaccard'ı heap'teki en zayıf öneriden düşük olan kenar başka hiçbir işlem
   yapılmadan elenir.
2. Ortak alan sayısı, Jaccard formülünden geri hesaplanır:
   c = J · (|A| + |B|) / (1 + J). Böylece her kenar için küme kesişimi
   yapılmaz.

Karmaşıklık O(E log k). İlk sürüm 3.000 kişilik sentetik veride 12 saniye
sürüyordu; bu iki değişiklikle 1,2 saniyeye indi. Gerçek veride yaklaşık
1,5 saniye sürüyor.

| Akademisyen A | Akademisyen B | J | Ortak alanlar |
|---|---|---|---|
| Abdulkadir Şengür (Fırat) | Elena Battini Sönmez (İstanbul Bilgi) | 1,00 | Computer Vision, Deep Learning, Pattern Recognition, Information Retrieval |
| Ahmet Arslan (Eskişehir Teknik) | Fazlı Can (Bilkent) | 1,00 | Information Retrieval, Natural Language Processing, Database Systems, Data Mining |
| Ali Değirmenci (Ankara Yıldırım Beyazıt) | Masum Shah Junayed (Bahçeşehir) | 1,00 | Machine Learning, Health Informatics, Deep Learning, Computer Vision |

### Sorgu 9 — Nadir alanlar

Üniversite–Alan grafında bir alanın derecesi, o alanın çalışıldığı
üniversite sayısıdır. Derecesi eşik değerinden küçük ya da eşit olan alanlar
listelenir; eşik kullanıcıdan alınır (menüde varsayılan 2, ödevdeki tanım).
Eşiğe uyan alan yoksa menü boş liste yerine en nadir 5 alanı üniversite
sayılarıyla gösterir. Karmaşıklık
O(m log m).

Alanlar normalize edildikten sonra (45 alan) hiçbir alan yalnızca 1–2
üniversitede çalışılmıyor; en nadir iki alan şunlardır:

| Alan | Üniversite sayısı | Üniversiteler |
|---|---|---|
| Mobile Computing | 3 | Karabük, Muğla Sıtkı Koçman, TED |
| Software Testing | 6 | Ankara Yıldırım Beyazıt, Ankara, Boğaziçi, Gebze Teknik, İYTE, Marmara |

Normalizasyondan önce OpenAlex'in ham konu adları (ör. "COVID-19 Digital
Contact Tracing") ayrı alan sayıldığı için tek üniversitede görünen çok
sayıda "nadir alan" vardı; bunlar aslında daha genel bir alanın alt
konularıydı.

### Sorgu 10 — Danışman önerisi

1. Kullanıcının yazdığı ilgi alanları virgülle ayrılır. Her terim veri
   setindeki bir alana çevrilir: önce doğrudan aranır, bulunamazsa 1. kişinin
   normalizasyon sözlüğünden geçirilir ("ML" → Machine Learning,
   "derin öğrenme" → Deep Learning). Tanınmayan terimler atlanır ve
   kullanıcıya bildirilir.
2. Adaylar **ters indeksle** bulunur: Akademisyen–Alan grafında bir alanın
   komşuları o alanda çalışan akademisyenlerdir. Hiçbir ortak alanı olmayan
   akademisyenlere hiç bakılmaz.
3. Skor, kullanıcının alan kümesiyle akademisyenin alan kümesinin Jaccard
   benzerliğidir. Eşitlikte daha çok ilgi alanını karşılayan öne geçer.
4. İsteğe bağlı üniversite filtresi uygulanır.

Örnek: "derin öğrenme, NLP", filtre "metu" (ODTÜ):

| Akademisyen | Skor | Eşleşen alanlar |
|---|---|---|
| Ferda Nur Alpaslan | 0,67 | Deep Learning, Natural Language Processing |
| Melik Dölen | 0,50 | Deep Learning |
| Ahmet Buğra Koku | 0,33 | Deep Learning |

---

## 3. Performans analizi

### Yöntem

Benzerlik hesabı iki yöntemle yapılır. Girdi her akademisyenin normalize
alan kümesidir; çıktı, ortak alanı olan her çift için Jaccard değeridir.

* **(a) Tüm çiftler:** n(n−1)/2 çiftin her biri için küme kesişimi alınır.
  O(n² · m).
* **(b) Ters indeks:** önce `alan → [o alanda çalışan akademisyenler]`
  sözlüğü kurulur. Her akademisyen için, alanlarının listelerinde kendisinden
  sonra gelen kişiler sayılır: bir kişi kaç listede geçiyorsa o kadar ortak
  alan vardır. Ortak alanı olmayan çiftler hiçbir listede birlikte geçmediği
  için hiç incelenmez. İncelenen çift sayısı Σ C(d, 2); d = alanın derecesi.
* **(c) AkademikAg:** (a) ve (b) bu dosyada karşılaştırma için yalın hâliyle
  yazılmıştır. Projenin asıl kullandığı kod 2. kişinin
  `AkademikAg._benzerlik_grafi` metodudur: (b) ile aynı ters indeks yöntemi,
  ek olarak sonucu `Graf` nesnesine kenar olarak yazar. Aynı örneklemde
  ölçülür ve kurduğu kenar sayısının (a)/(b) ile aynı olduğu doğrulanır.

Ölçüm `time.perf_counter` ile yapılır. Her ölçüm 3 kez tekrarlanır ve en
kısa süre alınır: süreyi yalnızca dış etkenler (başka programlar, işletim
sistemi) uzatabilir, en kısası algoritmanın gerçek maliyetine en yakın
olandır. Ölçüm sırasında çöp toplayıcı kapatılır. Her boyut için veriden
sabit tohumlu rastgele bir örneklem alınır; dosyadaki ilk n kişiyi almak
yalnızca birkaç üniversiteyi seçmek olurdu. **İki yöntemin sonucu her
boyutta karşılaştırılır;** farklıysa program hata verir. Yani ölçülen iki
kod gerçekten aynı işi yapıyor.

### Sonuçlar (gerçek veri)

| Akademisyen (n) | (a) Tüm çiftler | (b) Ters indeks | Hızlanma (a/b) | (a) incelenen çift | (b) incelenen çift | Hiç bakılmayan çift | Benzer çift (kenar) | (c) AkademikAg grafı |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 1.2 ms | 0.7 ms | 1.8× | 4,950 | 596 | %88.0 | 543 | 0.9 ms |
| 250 | 7.4 ms | 2.7 ms | 2.7× | 31,125 | 4,011 | %87.1 | 3,787 | 5.4 ms |
| 500 | 30.5 ms | 9.3 ms | 3.3× | 124,750 | 15,220 | %87.8 | 14,264 | 20.6 ms |
| 1,000 | 134.3 ms | 36.4 ms | 3.7× | 499,500 | 62,521 | %87.5 | 59,058 | 83.9 ms |
| 2,000 | 566.5 ms | 157.2 ms | 3.6× | 1,999,000 | 259,126 | %87.0 | 243,893 | 363.0 ms |
| 3,000 | 1.26 s | 335.3 ms | 3.8× | 4,498,500 | 544,321 | %87.9 | 514,354 | 763.8 ms |
| 4,496 | 2.77 s | 770.3 ms | 3.6× | 10,104,760 | 1,243,394 | %87.7 | 1,173,935 | 2.17 s |

Veri: akademisyenler.json (4.496 akademisyen, 47 üniversite). Tablo
`python performans.py` ile yeniden üretilebilir (`ciktilar/performans.md`).

![Performans grafiği](../ciktilar/performans.png)

### Yorum

* İki yöntemin süresi de n ile yaklaşık karesel büyür. n iki katına
  çıktığında (1.000 → 2.000) her ikisi de yaklaşık 4 kat yavaşlar. Ters indeks
  karmaşıklık sınıfını değiştirmez; sabit çarpanı küçültür.
* Ters indeks çiftlerin **%88'ine hiç bakmaz**, çünkü bu çiftlerin ortak
  alanı yoktur. İncelenen çift sayısı yaklaşık 8 kat azalır, süre ise
  yaklaşık 3,7 kat azalır. Fark şuradan gelir: (a)'da tek bir çiftin maliyeti
  C diliyle yazılmış hızlı bir küme kesişimidir; (b)'de her çift için Python
  sözlüğünde bir sayaç artırılır. Çift başına iş (b)'de daha pahalıdır, ama
  çok daha az çift olduğu için toplam süre kısalır.
* Kazanç verinin yapısına bağlıdır. 80 alanlı sentetik veride alanların
  birkaçı çok kalabalık olduğu için çiftlerin yalnızca yaklaşık yarısı
  eleniyordu ve hızlanma 1,8 kattı. Gerçek veride alanlar daha dağınık
  olduğu için hızlanma 3,5–4 kata çıkıyor. Ters indeksin kazancı, "hiç
  bakılmayan çift" oranıyla doğrudan ilişkilidir.
* (b)'nin incelediği çift sayısı (1.243.394), benzer çift sayısından
  (1.173.935) biraz fazladır: aynı çift, birden çok ortak alanın listesinde
  geçtiği için birden çok kez sayılır.
* (c), (b) ile aynı sayımı yapar ama ayrıca 1,17 milyon kenarı `Graf`
  nesnesine yazar; bu yüzden (b)'den yavaş, kaba kuvvetten (a) hızlıdır.
  Kenarlar ilk sürümde tek tek `kenar_ekle` ile ekleniyordu ve (c) kaba
  kuvvetten bile yavaştı (4.496 kişide 5,9 s); toplu ekleme
  (`Graf.toplu_kenar_ekle`) ile 2,2 saniyeye indi.

---

## 4. Görselleştirme

Her çizim iki adımdır: (1) neyin çizileceği NetworkX grafı olarak seçilir,
(2) Matplotlib ile PNG'ye kaydedilir. Seçme adımı ayrı olduğu için hangi
düğümlerin çizime girdiği test edilebilir. Matplotlib'in pencere açan
`pyplot` arayüzü yerine nesne tabanlı `Figure` kullanılır: çizim ekran
gerektirmez, menü kaydedilen dosyayı işletim sisteminin görüntüleyicisiyle
açar. Renkler renk körlüğüne dayanıklı bir paletten seçilmiştir; akademisyen
mavi, alan turuncu, üniversite yeşil.

### 4.1 Genel görünüm

Dört graftan biri bütünüyle çizilir; düğüm boyutu dereceye göredir, en
yüksek dereceli düğümler etiketlenir.

* `spring_layout` her adımda bütün düğüm çiftlerine baktığı için binlerce
  düğümde dakikalar sürer. 500'den fazla düğümde **alan temelli yerleşim**
  kullanılır: önce yalnızca 45 alan Alan grafına göre yerleştirilir, sonra
  her akademisyen alanlarının ortalama konumuna konur. O(n) sürede biter
  (4.541 düğüm yaklaşık 2,5 s) ve benzer akademisyenler kendiliğinden yan
  yana düşer.
* Benzerlik grafında yaklaşık 1,17 milyon kenar vardır. Hepsini çizmek tek bir siyah
  leke verir; en güçlü 6.000 kenar çizilir ve alt başlıkta bu yazılır.
* Bağlantısız küçük parçalar ana kümenin altına dizilir. Aksi hâlde
  `spring_layout` onları köşelere iter ve ana küme resmin ortasında küçücük
  kalır.

![Akademisyen–Alan grafı](../ciktilar/genel_akademisyen-alan.png)

![Alan grafı](../ciktilar/genel_alan.png)

### 4.2 Yakın çevre (alt graf) çizimleri

Yüzlerce düğümlü grafiği tek resimde okumak zor olduğu için asıl inceleme
bu çizimlerle yapılır. Düğümler eş merkezli halkalara yerleştirilir: merkez
ortada, birinci halkada doğrudan komşular, ikinci halkada ilişkili düğümler.

| Çizim | Merkez | 1. halka | 2. halka |
|---|---|---|---|
| `akademisyen_cevresi` | Akademisyen | Alanları | Jaccard'a göre en benzer 12 kişi |
| `alan_cevresi` | Alan | O alandaki akademisyenler | En sık birlikte görüldüğü alanlar (kesikli kenar) |
| `universite_cevresi` | Üniversite | En güçlü 12 alanı | Alan profili en benzer 3 üniversite |

![Sinan Kalkan'ın yakın çevresi](../ciktilar/cevre_akademisyen_sinan_kalkan.png)

![Deep Learning alanının çevresi](../ciktilar/cevre_alan_deep_learning.png)

![ODTÜ'nün çevresi](../ciktilar/cevre_universite_orta_dogu_teknik_universitesi.png)

---

## 5. Komut satırı menüsü

`python uygulama.py` ile açılır; veri dosyası yüklenir ve dört graf kurulur
(4.496 kişide yaklaşık 3 saniye). Menü kodları ödevdeki sorgu numaralarıyla aynıdır
(`1a`, `1b`, `1c`, `2`–`10`), ayrıca performans (`p`), genel çizim (`g`),
çevre çizimi (`c`) ve özet (`o`) seçenekleri vardır.

Hatalı girdide program çökmez:

| Durum | Davranış |
|---|---|
| Bulunamayan ad | En yakın adlar önerilir; tek öneri varsa E/H, birden çoksa numaralı liste |
| Türkçe harf farkı, kısmi ad, kısaltma | "selin celik", "ankara", "ODTÜ", "metu", "boun" tanınır |
| Aynı adda birden çok akademisyen | Üniversiteleriyle listelenir, numarayla seçilir |
| Sayı yerine yazı, sınır dışı sayı | Soru tekrarlanır |
| Menüde olmayan kod | Uyarı verilir, menü tekrar gösterilir |
| Ctrl+C | O anki işlem iptal edilir, menüye dönülür |
| Ctrl+Z / Ctrl+D (girdi sonu) | Program düzgünce kapanır |
| Beklenmeyen bir hata | Mesaj gösterilir, menü açık kalır |

Gerçek veriyle örnek oturum (menü listesi kısaltıldı):

```
Seçiminiz: 1b
Akademisyen adı: sinan kalkn
'sinan kalkn' bulunamadı.
  1) Sinan Kalkan
  2) Sinan Keskin
  3) Sinan Kaya
Bunlardan biri mi (0 = vazgeç) [0]: 1
Sinan Kalkan (Orta Doğu Teknik Üniversitesi) - 3 çalışma alanı:
    1. Deep Learning
    2. Computer Vision
    3. Information Retrieval

Seçiminiz: 6
Üniversite adı (boş = hepsi): odtu
Her üniversite için kaç alan [5]: 3

Orta Doğu Teknik Üniversitesi
  1. Deep Learning - 14 akademisyen
  2. Information Retrieval - 14 akademisyen
  3. Computer Vision - 13 akademisyen

Seçiminiz: 10
İlgi alanlarınız (virgülle ayırın, ör. ML, robotik): derin öğrenme, NLP, astroloji
  'derin öğrenme' -> Deep Learning
  'NLP' -> Natural Language Processing
'astroloji' adında bir alan bulunamadı.
  'astroloji' atlandı.
Üniversite filtresi (boş = hepsi): metu
Kaç öneri [10]: 3
Aranan alanlar: Deep Learning, Natural Language Processing
Önerilen danışmanlar:
    1. Ferda Nur Alpaslan (Orta Doğu Teknik Üniversitesi)  skor=0.67  eşleşen: Deep Learning, Natural Language Processing
    2. Melik Dölen (Orta Doğu Teknik Üniversitesi)  skor=0.50  eşleşen: Deep Learning
    3. Ahmet Buğra Koku (Orta Doğu Teknik Üniversitesi)  skor=0.33  eşleşen: Deep Learning

Seçiminiz: 5
Akademisyen adı: abc
'abc' adında bir akademisyen bulunamadı.
Tekrar deneyin (boş bırakırsanız işlem iptal edilir).
Akademisyen adı:
Hata: Ad girilmedi, işlem iptal edildi.

Seçiminiz: x
'x' menüde yok. Listedeki kodlardan birini yazın (ör. 1a, 7, p).

Seçiminiz: 0

Görüşmek üzere.
```

---

## 6. Test ve doğrulama

3. kişinin dosyaları için 276 otomatik test vardır (projenin tamamında 457;
hepsi geçiyor). Test yaklaşımı:

* **Kaba kuvvetle çapraz kontrol:** sorgu 6–10, rastgele üretilmiş 5 veri
  setinde, grafları hiç kullanmayan düz döngülerle (bütün çiftler,
  `Counter`) hesaplanan sonuçlarla karşılaştırılır. Sıralama dahil birebir
  aynı olmalıdır.
* **Performans yöntemlerinin doğruluğu:** iki yöntem, Python `set`
  işlemleriyle hesaplanan referansla (|A ∩ B| / |A ∪ B|) ve 2. kişinin
  benzerlik grafındaki kenar ağırlıklarıyla birebir aynı çıkmalıdır.
  Ödevdeki örnek ({ML, CV, NLP} ile {ML, NLP, Robotics} → 0,5) ayrıca test
  edilir.
* **Menü:** her seçenek doğru girdilerle uçtan uca çalıştırılır; bulunamayan
  ad, aynı adlı kişi, geçersiz sayı, Ctrl+C ve girdi sonu durumları ayrı ayrı
  denenir. Ayrıca 40 farklı rastgele girdi dizisinin (her biri 80 cevap)
  hiçbiri programı çökertmemelidir.
* **Gerçek veri:** `test_gercek_veri.py`, verinin en az 30 üniversite
  içerdiğini, kayıtlarda yalnızca izin verilen dört alanın bulunduğunu
  (e-posta yok) ve menünün gerçek veride hatasız çalıştığını doğrular.

---

## 7. Sonuçları etkileyen veri sınırları

Bu maddeler 1. kişinin veri toplama bölümünde de anlatılmalıdır; burada
3. kişinin sonuçlarını nasıl etkilediği yazılıdır.

* Veri OpenAlex'ten toplanmıştır. OpenAlex unvan bilgisi vermediği için
  `unvan` alanı boştur.
* `birim` alanındaki bölüm adı ("Bilgisayar Mühendisliği") yapılandırma
  dosyasından gelir. OpenAlex, kurumdaki bilgisayar bilimleri konulu bütün
  yazarları döndürdüğü için aralarında başka bölümlerden kişiler de vardır
  (ör. "Seismology and Earthquake Studies" konusunda yayın yapanlar; bu
  konu temizlemede Signal Processing'e eşlenir). Ayrıca her üniversiteden en
  fazla 100 yazar alınmıştır (`--limit 100`); bu sayı bölümün gerçek kadro
  büyüklüğü değildir. Bu, sorgu 6 ve 7'nin sonuçlarını etkiler.
* OpenAlex aynı yazarı bağlı olduğu her kurumda listeler. Temizleme adımı,
  ad ve alanları birebir aynı olan kayıtları tek kayda indirir (alfabetik
  ilk üniversite tutulur). Alanları farklı olan 18 ad farklı kişiler
  olabileceği için ayrı bırakılmıştır. Sorgu 8 aynı adlı çiftleri atlar;
  menü bu adlarda üniversite sorar.
* Çok sayıda akademisyenin tek bir alanı vardır (4.496 kişiden 2.587'si).
  Bu yüzden birçok çiftin Jaccard değeri tam 1,0 çıkar; sorgu 8 ve
  danışman önerisi eşitlikte ortak alan sayısını öne alır.

---

## 8. Yapay zekâ kullanımı

> **Not:** Ödev, yapay zekâ kullanımının "hangi kısımda ve nasıl"
> belirtilmesini şart koşuyor. Aşağıdaki metin, çalışma sırasında neyin
> yapıldığını olduğu gibi anlatır. Rapora koymadan önce okuyun; kendi
> katkınızı (hangi kararları verdiğiniz, neyi kontrol ettiğiniz, neyi
> değiştirttiğiniz) kendi cümlelerinizle ekleyin.

3. kişinin bölümünde **Claude** (Anthropic; Claude Code aracı üzerinden,
Claude Opus 5.5 modeli) kullanılmıştır. Kullanım şekli:

* **Ödevin ve mevcut kodun incelenmesi:** ödev belgesi ve ekip
  arkadaşlarının kodu yapay zekâya okutularak 3. kişinin görevlerinin mevcut
  koda nasıl entegre edileceğine dair adım adım bir plan çıkarıldı. Plan
  öğrenci tarafından onaylandıktan sonra adım adım uygulandı.
* **Kod yazımı:** `graf/ileri_sorgular.py`, `performans.py`,
  `gorsellestirme.py` ve `uygulama.py` dosyalarının kodu ve bunların testleri
  yapay zekâ tarafından yazıldı. Her adımdan sonra öğrenci sonuçları kontrol
  etti ve bir sonraki adıma geçme kararını verdi.
* **Doğrulama ve hata ayıklama:** testler (kaba kuvvetle çapraz kontrol,
  rastgele girdi testleri) yapay zekâ ile yazılıp çalıştırıldı. Bulunan
  hatalar bu süreçte düzeltildi. Örnekler: sorgu 8'in 12 saniyeden 1,2
  saniyeye indirilmesi; ters indeks yönteminin ilk sürümünün beklenen
  kazancı vermemesi üzerine yeniden yazılması; gerçek veride bir kişinin
  kendisiyle eşleşmesinin fark edilip giderilmesi; gerçek veride bozulan
  çizim yerleşiminin düzeltilmesi.
* **Ekip deposunun kontrolü:** GitHub deposundaki son yüklemede 2. kişinin
  model dosyalarının eski sürümle ezildiği yapay zekâ yardımıyla tespit
  edildi.
* **Veri üretimi:** 1. kişinin yazdığı veri toplama script'i
  (`python main.py openalex --tum-siteler --limit 100`, ardından
  `python main.py temizle`) yapay zekâ aracılığıyla çalıştırıldı ve üretilen
  veri kontrol edildi.
* **Belgeler:** README'deki 8. bölüm ve bu rapor malzemesinin taslağı yapay
  zekâ tarafından yazıldı; sayılar ve örnek çıktılar gerçek çalıştırmalardan
  alındı.

**1. kişi (Berra) ve 2. kişi (Ömer):** Bu iki üye de yapay zekâdan
yararlanmıştır. Kullanım; kod yazımında yardım alma, hata ayıklama, grafik
(görselleştirme) kısımlarında destek ve araştırma ile sınırlıdır. Kodlar ve
rapor metni üyelerin kendisine aittir; rapor kendi cümlelerimizle yazılmıştır.

Ödev her üyenin kodun tamamını açıklayabilmesini istediği için, yapay
zekânın yazdığı kodun bütün bölümleri öğrenci tarafından okunup
açıklanabilir hâle getirilmelidir.
