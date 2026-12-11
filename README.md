# Pico Camera Auto 3.1

Windows'ta `Baslat.cmd` dosyasını açın. Mevcut Pico firmware'iyle çalışır.

Mor renk paletiyle hazırlanan PySide6 Qt arayüzünü `Baslat_PySide6.cmd` dosyasıyla açabilirsiniz.

- Ana, otomatik test ve tam ekran görüntülerinde tekerlek imleç çevresinde yakınlaştırır. Tekerleğe basılı tutup sürükleyerek yakınlaştırılmış görüntüyü kaydırabilirsiniz. **Yakınlaştırmayı sıfırla** ilk görünüme döner.
- Listeler, günlük ve kaydırılabilir paneller tekerlekle hareket eder.
- **Kamera ayarları** penceresinden DroidCam veya Hikrobot kaynağını ve kamera numarasını seçin. Hikrobot pozlama, gain ve kamera destekliyorsa kare hızı değerlerini girebilir veya kaydırıcıyla seçebilirsiniz. Değişiklikler anında uygulanır. **Ayarları kaydet** değerleri sonraki açılış için saklar.
- Kontrast, parlaklık ve filtreler görüntü önizlemesini değiştirir. Telefon tanıma ve parlaklık ölçümü ham kareleri kullanır.
- 3.1 önceki kalibrasyon ve otomatik test ayarlarını okuyabilir ve kamera profillerini kendi klasörüne kaydeder.

## Sürüm geçmişi

### Pico Camera Auto 2.8.1 — sensör altında dikdörtgen tarama

**Eski pencereyi kapatıp Baslat_Auto_2_8_1.cmd ile açın. Firmware gerekmiyor.** Ekrana göre çalışma modu ve 2.7 çalışan sürüm yedeği korunur. Önceki 2.8 ZIP'i yerindedir.

Sensör/çentik altındaki ek zigzag kaldırıldı. Yerine üst bantta bir kapalı dikdörtgen turu ve biraz daha aşağı kaydırılmış ikinci dikdörtgen turu yapılır. İlk tur ekran yüksekliğinin %5–9,5, ikinci tur %8–12,5 aralığında; ikisi de genişliğin %8–92 aralığındadır. İkinciye geçiş aynı yandaki kısa bağlantıyla olur. Dişli/zigzag hareket yoktur.

Merkezden başlangıç ve 400 ms ilk temas korunur. Ana desen ve ek turlar boyunca Z kalkmaz; ikinci turun son noktasında Z kaldırılır ve sonra X=0'a dönülür. Önizleme aynı yeni yolu gösterir. Hız, Z, kalibrasyon ve rampa ayarları değiştirilmez.

---

## 2.8 — ekrana göre bağımsız çalışma

**Yeni sürüm ayrı `PicoCamera_Auto_2_8` klasöründedir. `Baslat_Auto_2_8.cmd` ile açın.** Firmware aynı 2.3; yeniden yükleme gerekmez. Çalışan 2.7 kaynakları/arşivi değiştirilmedi; koruma kaydı `PicoCamera_2_7_KORUMA_KAYDI.json`, ayar anlık yedeği `PicoCamera_2_7_AYAR_YEDEGI_2026-11-26.zip` ana klasördedir.

Kaynaklar ve mevcut PC ayarlarıyla ayrıca **PicoCamera_2_7_CALISAN_SURUM_2026-11-26.zip** oluşturuldu. 2.7'nin orijinal klasörü ve başlatıcısı da yerinde durur.

## Kullanım

1. Eski PC programının COM bağlantısını kapatıp programdan çıkın. 2.8'i açın. İlk açılışta 2.7'nin motor/kamera/otomatik JSON ayarları yalnız eksik dosyalar için **kopyalanır**; 2.7 dosyaları değiştirilmez. 2.8 kendi `%LOCALAPPDATA%\PicoCameraAuto_2_8` klasörüne kaydeder. Kayıtlı 2.8 ayarları sonraki açılışlarda üzerine yazılmaz.
2. Pico bağlantısı, XYZ sıfırları, X=0 kamera pozu ve ekran kalibrasyonu hazır olsun. **Çalışma modu: Ekrana göre** seçili olsun. Başlat'a basın; Begin sayfasını görmesi şart değildir. LCD, ses, flaş veya başka desteklenen bir sayfadan doğrudan başlayabilir.
3. Görünen sayfa beş ardışık güncel karede doğrulanır; yalnız o sayfanın işlemi yapılır. Sonraki görünür sayfa herhangi bir sırada olabilir. Liste önceki satırları yapılmış gibi işaretlemez: Görülmedi/Görüldü/Bekleniyor/İşlemde/İşlendi durumlarını gösterir.
4. Aynı sayfa değişmeden duruyorsa otomatik tekrar basılmaz. Gerekirse **Görünen sayfayı yeniden işle** kullanın. Sağ tık da ilgili sayfayı tekrar işlemeye izin verir; telefonu başka sayfaya geçirmez. **Bu aşamayı atla**, görünen sayfayı bu görünüm boyunca susturur. Akışı sonlandır ve Acil STOP korunur.

## Sayfa davranışları

| Görülen sayfa | İşlem |
|---|---|
| Begin | Begin'e dokunur |
| Proximity | Öğretilmiş sensör çizgisini uygular; ayar eksikse o sayfada bekleyip mesaj gösterir. Bu eksik ayar diğer ekranların işlenmesini engellemez |
| Siyah / beyaz | Kanıt görüntüsünü saklar, ortasına dokunur; kalite değerlendirmesi yapmaz |
| LCD / Glass | Kullanıcı isteğiyle Looks Good |
| Brightness | Yerel parlaklık gözlemi yapar; izlerken ekranın kararmasını ayrı siyah LCD sayfası sayıp tıklamaz. Düğmeler döndüğünde Good/No seçer. Başka bilinen sayfa çıkarsa o sayfaya geçer |
| Fiziksel butonlar, fotoğraf çekimi, Please Wait | İşlem yapmadan izler |
| Titreşim / flaş / kulaklık sesi | İstenen Yes onayı |
| Üç kamera onayı | Üç hedefi aynı karede bulup tek işte onaylar, sonra X=0'a döner. Geri geldikten sonra aktif düğme durumu değişmiş ve eksik onay kalmışsa kalanlara yeni iş yapılabilir |
| Dokunmatik | Merkezden başlar, ana desen + tek çentik altı zigzagı yapar, bittiği yerde Z kaldırıp X=0'a döner. Kalan baloncuklar için yerel tekrar sınırı korunur |
| Ses kaydı hazır | Ready/Both Sound Good onayı. Aynı hazır sayfaya sürekli basılmaz; yeni Please Wait döngüsü veya kararlı yeni kayıt durumu yeni onaya izin verir |
| Tanınmayan sayfa | Hareket yapmaz; süre doldu diye global test sırasını kapatmadan izlemeye devam eder |

Ekrana göre modunda 'üç ses onayı yapınca tüm akışı bitir' kuralı yoktur; **Akışı sonlandır** diyene kadar izler. Hareket zaman aşımı, bağlantı/izin kaybı ve STOP güvenliği korunur. Motor hareketi/yenileme sırasında yeni sayfaya işlem yapılmaz. Hedef bulunamazsa hareket başlamadan uyarı verip görüntü yeniden beklenir. Bu mod sıra bağımsızdır; sayfa tanıma veya gerçek temas başarısı garantisi değildir. Hazırlık sırasında gerçek motor/kamera/COM kullanılmadı.

İsterseniz Başlat öncesinde **Sıralı (2.7)** seçerek önceki akış davranışını bu klasörde de kullanabilirsiniz. Orijinal 2.7, eski klasöründeki kendi başlatıcısıyla değişmeden kullanılabilir. `python tools/demo_screen_mode.py` gerçek referansları karışık sırada çevrimdışı doğrular.

---

Aşağıdaki bölümler önceki sürümlerin tarihsel özellik kayıtlarıdır.

## Pico Camera Auto 2.7 — hareketli el / otomatik sensör geçişi

**Eski programı kapatıp Baslat_Auto_2_7.cmd ile açın. Firmware yüklemesi gerekmez.** Önceki 2.6.3 ZIP'i korunur; tek zigzag, yerinde Z kaldırma, merkez başlangıcı, üçlü kamera işi ve aşama menüleri korunur.

- **Hareketli el:** Proximity başlığı animasyonun dışındaki sabit başlık alanında doğrulanır. El şekli telefon çiziminin içinde konumdan bağımsız ve aynalanmış haliyle aranır. Başlık ile el birlikte doğrulanmalıdır; elin eski fotoğraftaki sabit yeri aranmaz. Gönderilen hareketli el karesi yaklaşık %92 eşleşmeyle tanındı. Bu işlem referans eşleştirmesidir; dış AI/OCR hizmeti gerekmez.
- **Begin → doğrudan siyah ekran:** Sensör aşaması beklenirken beş ardışık, yeni ve geçerli siyah ekran karesi gelirse uygulamanın sensör sayfasını otomatik geçtiği kabul edilir. Gereksiz sensör çizgisi hareketi yapılmaz. Siyah ekranın ortasına dokunulur, ardından normal beyaz ekran/LCD akışı sürer. Listede sensör satırı **Oto geçti**, raporda `proximity.result=AUTO_ADVANCED` olur. Bu, sensörün fiziksel performansının ölçüldüğü anlamına gelmez; yalnız uygulamanın sayfa geçişi kaydedilir.
- Eski kare, hareket/yenileme sırasında gelen kare, tek kararma veya henüz Begin yapılmadan görülen siyah ekran bu geçişi başlatmaz. Araya farklı sayfa girmesi/duraklatma, siyah kare birikimini temizler. Görüntüden Z/hız/kalibrasyon değiştirilmez.

---

## 2.6.3 — tek zigzag, yerinde Z kaldırma

**Baslat_Auto_2_6_3.cmd** ile açın. Firmware değişmedi; tekrar yüklenmez. Önceki 2.6.2 ZIP'i korunur.

Dokunmatik merkezde temas/400 ms bekleme ile başlar, ana deseni tamamlar ve çentik altında **yalnız bir zigzag geçişi** yapar. Ters yönde ikinci zigzag kaldırıldı. Zigzag bittiğinde ekran merkezine dönülmez: uç son XY noktasında kalırken önce Z geçiş yüksekliğine kalkar, ardından X=0'a döner. Aynı kural kalan baloncuk tekrarları ve önizleme için de geçerlidir. Z/hız/kalibrasyon ayarları korunur.

---

## 2.6.2 — çentik altına iki ek zigzag (önceki davranış)

**Eski programı kapatıp Baslat_Auto_2_6_2.cmd ile açın; başlıkta 2.6.2 görünmeli.** Firmware değişmedi; tekrar yükleme gerekmez. Merkezden başlama düzeltmesi de bu pakettedir.

Ana dokunmatik deseninden sonra, Z kalkmadan kamera/çentik altındaki üst ekran bandına **iki ek zigzag geçişi** eklenir. İlki bir yönde, ikincisi ters yöndedir. Bu bölgede algılanan baloncukların merkezleri her iki geçişe de dahil edilir; aradaki boşluklar için ek dişler oluşturulur. Tarama siyah çentiğin kendisine değil altındaki dokunulabilir banda yönlendirilir (ekran yüksekliğinin yaklaşık %5–17 arası, genişliğin %8–92 arası). Önizleme de ek yolu gösterir.

İlk temas ekran merkezinde, 400 ms bekleme ile yapılır. Ana desen ve iki ek geçiş aynı Z temasında yürütülür; en sonunda merkezden Z kaldırılır ve X=0'a dönülür. Kalan baloncuk tekrarında da merkez başlangıcı ve iki ek geçiş kullanılır. Hız, kalibrasyon ve Z değerleriniz değiştirilmez; mevcut PC geometrik filtre ve Pico yol planlayıcısı geçerlidir.

---

## 2.6.1 — baloncuk rotası da merkezden başlar

**Eski açık programı kapatıp Baslat_Auto_2_6_1.cmd ile açın; başlıkta 2.6.1 görünmeli.** Açık pencere, dosyalar güncellenince kendiliğinden yeni kodu yüklemez. Firmware yüklenmez; ayarlar/kalibrasyon korunur. Önceki 2.6 ZIP'i korunur.

Önceki sürüm merkezde ilk temas noktası eklese de baloncuk rotasının kendisi/analiz önizlemesi köşeden başlıyordu. Artık tam desenin çerçeve/çapraz yürüyüşü, **merkeze en yakın baloncuktan** başlayacak şekilde döndürülür. Başlangıç tam ekran merkezidir, ilk baloncuk merkez yakınındadır; oradan dışarı ilerlenir, kenarlar ve çaprazlar tamamlanır. Önizleme ve yürütülen yol aynı merkez başlangıcını kullanır. Mevcut rota noktaları korunur; tam desen merkezde biter.

İş sırası: Z geçiş → XY ekran merkezi → Z temas → **400 ms merkezde bekleme** → Z kalkmadan merkezden dışa baloncuk rotası → Z kaldırma → X=0. Tekrar taramasında da ilk temas merkezde yapılır; ilk kalan baloncuk merkeze en yakın olan seçilir. Yalnız köşede nokta kaldıysa bile Z önce merkezde iner. Günlükte `Dokunmatik başlangıcı: EKRAN ORTASI` ve hesaplanan XY değerleri görülür.

---

## 2.6 — beyaz ekran / siyah çentik bulma

**Baslat_Auto_2_6.cmd** ile açın. Firmware aynı: yeniden yükleme gerekmez. 2.5 ZIP'i ve çalışan 1.7 korunur. Üçlü kamera işi, merkezden dokunmatik, aşama atlama ve sonlandırma korunur.

- **Ekranı ve sensörü otomatik bul:** Önce parlak ekranın dış sınırı, telefon biçimi ve kısa kenara bağlı siyah çentik aranır. Sayfadaki yazıların tek tek eşleşmesi gerekmez. Sonra gerektiğinde eski referans eşleştirmesine dönülür. Çok küçük, görüntü dışındaki veya telefon biçimine uymayan alan kabul edilmez.
- Yeşil ekran kutusu ile ekran alıntılarındaki renkli arayüz çizgileri yeni ekranın kendisi sayılmaz. Gönderdiğiniz iki Begin görüntüsünde gerçek beyaz telefon alanı ve çentik bulundu; eski yanlış küçük/geniş kutu yerine bu alan kullanılır.
- Açık kamera, X=0 ve geçerli A/B/C/D/E kalibrasyonu varsa Otomatik sekmesi geçersiz/eksik ekran alanını arka planda yeniden arar. Begin beklerken sayfa tanınmıyorsa da yeniden ekran sınırı aranır. Herhangi bir motor hareketi sürerken alan değişmez; eski kamera/kalibrasyon isteğinin sonucu uygulanmaz. Manuel köşe/sensör öğretimi sırasında otomatik arama araya girmez.
- Sensör tarama çizgisi **görünen siyah çentik boyunca** yerleştirilir. Bu, siyah camın altındaki gerçek sensörü optik olarak teşhis ettiği anlamına gelmez; çentiği kapsayan bir tarama önerisidir. Turuncu çizgiyi görüntüde kontrol edin; gerekirse iki ucunu elle seçebilirsiniz. Kayıtlı Sensör Z/hız/rampalar ve motor referansları değiştirilmez. Görüntüden sensörün Z yüksekliği çıkarılmaz.
- Doğrulanmamış %22 gibi düşük benzerlikteki sayfa adları artık kullanıcıya tanınmış bir sayfa gibi gösterilmez. Tanınmadığında yalnız **Tanınmadı • Doğrulanmış sayfa yok; işlem yapılmıyor** yazılır. Son Begin alıntısı dış sınırla yeniden kırpıldığında yaklaşık %91 eşleşmeyle Begin olarak tanındı.

**Kullanım:** Kamera açık ve fikstür X=0 iken Otomatik sekmesini açın. Beyaz Begin ekranı görünür olsun. Gerekirse Öğretim → Ekranı ve sensörü otomatik bul düğmesine basın. Yeşil kutu ve turuncu çizgiyi kontrol edip Öğretimi ve ayarları kaydet ile saklayın; ardından Başlat kullanın. Sensör Z hâlâ gerçek mekanik yaklaşma değeriniz olmalıdır. Bu sürüm hazırlanırken gerçek motor/temas denenmedi.

---

## 2.5 — üçlü kamera onayı / merkezden dokunmatik

**Baslat_Auto_2_5.cmd** ile açın. Bu PC güncellemesidir; mevcut **2.3 firmware** ile çalışır, yeniden yükleme gerekmez. Önceki 2.4.2 ZIP'i ve 1.7 korunur. Motor/Z/kalibrasyon ayarları değiştirilmez.

- **Üç kamera onayı tek iş:** Telefon X=0'da görüntüdeyken üç Looks Good alanı birlikte tespit edilir; aktif düğmelerin tamamı kalibrasyonla makine koordinatına çevrilip sınırları kontrol edilir. Sonra sırayla yaklaşma → Z temas → 120 ms bekleme → Z kaldırma → 200 ms bekleme yapılır. Ara onaylarda X=0'a dönülmez; son aktif onaydan sonra yalnız bir kez dönülüp yeni kamera görüntüsü beklenir. Yeni görüntü geldiğinde flaş aşamasına geçilir. Hareket sırasında yeni buton araması yapılmaz.
- **Açık mavi de Looks Good:** Üçlü kamera sayfasına özel renk/konum kontrolü camgöbeği ve parlaklık değişimlerini kabul eder. Kararı yalnız genel doygunluk eşiği vermez. Önceden onaylanıp kararan, yazısı görünen alan tespit edilirse yeniden basılmaz; kalan aktif düğmeler tamamlanır. Kullanıcının son iki görüntüsündeki ilk kararmış / iki açık mavi düğme doğru ayrılır.
- **Dokunmatik hep merkezden:** Her ilk tarama ve kalan baloncuk tekrarı, telefon kırpmasının tam merkezine gelir. Z orada iner, 150 ms temas beklenir ve Z kalkmadan baloncuk yolu izlenir. Merkezden sonra önceki çerçeve/çapraz yol korunur; sonunda Z kalkıp X=0'a dönülür. Kalan noktalar köşede olsa bile başlangıç yine merkezdir.

Aşama atlama, sağ tık/Buraya atla, Akışı sonlandır ve Acil STOP korunur. Tek iş sırasında sonlandırmak kalan onayları iptal edip yumuşak duruş ister; otomatik devam edilmez. Üç onayın tamamı bitmeden aşama seçimi yapılmaz. Kalite değerlendirmesi yapılmaz; kamera onayları kullanıcının isteğiyle verilir.

---

## 2.4.2 — DroidCam / siyah sonuç sayfası düzeltmesi

**Baslat_Auto_2_4_2.cmd** ile açın. PC güncellemesidir; firmware yüklemek gerekmez. Önceki 2.4.1 ZIP'i korunur; aşama atlama/sağ tık menüsü korunur.

- Kullanıcının son ekranındaki siyah Glass/sonuç sayfasının Baloncuk yolu sanılması yeniden üretildi ve düzeltildi. Koyu zemindeki iki geniş çerçeveli sonuç düğmesi artık sayfa tanımasına ek kanıttır. Looks Good ve No bu iki gerçek düğmenin merkezlerinden seçilir.
- Sabit DroidCam şeridine ek olarak, telefon kırpmasında farklı sütuna taşınan uzun/dar yazı grupları analizde maskelenir. Bu maske ekran tanıma ve baloncuk aramasında kullanılır; canlı görüntüden yazı silinmez.
- Yalnız 20 daire bulunması baloncuk sayfası sayılmak için yeterli değildir. Noktaların ekranın dört tarafında dağılımı aranır; yazı harfleri tek başına dokunmatik yol oluşturmaz. Kalan baloncukları takip eden mevcut sınırlı tekrar akışı korunur.
- Son ekran görüntüsünden alınan küçük telefon kırpması `assets/system_references/glass_live_regression.png` içinde test verisidir. Bu, kullanıcı arayüzü çizgilerini de içeren bir ekran alıntısıdır; kameradan ham fotoğraf değildir.

Kalite değerlendirmesi eklenmedi; siyah sonuçta önceki isteğinizle Looks Good kullanılır. Motor/Z/kalibrasyon veya aşama atlama davranışı değiştirilmedi.

---

## 2.4.1 — aşama atlama ve seçme

**Baslat_Auto_2_4_1.cmd** ile açın. Firmware değişmedi; tekrar yükleme gerekmez. Önceki 2.4 ZIP'i korunur.

- **Bu aşamayı atla:** İçinde bulunulan aşamayı çalıştırmadan sıradakine geçer. Liste/raporda **Atlandı** olarak işaretlenir. Son ses kaydı aşaması atlanırsa akış tamamlanır. Kamera sonuçlarında aşamanın kalan kamera onayları, ses kayıtlarında kalan kayıt onayları atlanır.
- **Aşama satırına sağ tık → Buraya atla:** İleri veya geri gidip o aşamadan devam eder. Akış kapalıysa normal başlangıç kontrollerinden sonra seçilen aşamada açılır. Kamera onayları yeniden seçildiğinde ilk kameradan; ses kayıtları yeniden seçildiğinde ilk kayıttan başlar. Atlamadan sonra duraklatma kalkar.
- Hareket, X=0 dönüşü veya yeni kare beklenirken aşama değiştirilmez; bitmesini bekleyip düğmeye yeniden basın. Atlamak motor komutu göndermez ve telefonun sayfasını kendiliğinden değiştirmez. Seçilen aşamanın sayfası güncel kamerada doğrulanınca o aşamanın işlemi yapılır. Gerekirse telefon sayfasını elle ilerletin.
- Geçişte eski görüntü analizi ve biriktirilen kareler temizlenir. İleri/geri seçimler rapordaki `navigation` bölümünde saklanır; kalite testi başarılı sayılmaz. Ses kayıt/Please Wait bölümü ayrıca seçilebilir satırdır.

---

## 2.4: Ekran tanıma ve akış kontrolü

26 Kasım 2026. **Baslat_Auto_2_4.cmd** ile açın. **Pico'da 2.3 firmware varsa yeniden yükleme gerekmez.** Önceki 2.3.1 ZIP'i korunur; 1.7 değişmedi. Motor ve Z ayarları değiştirilmez.

- **Akışı sonlandır:** Yeni otomatik adımları iptal eder. Motor hareketi varsa mevcut iş kuyruğunu silip yumuşak duruş ister; kendiliğinden Z kaldırma/X dönüşü veya yeniden başlama yapmaz. Hareket sırasında sonlandırıldıysa devam için hareket izni yeniden açılır. Bekleme sırasında sonlandırma motor komutu göndermez. Acil STOP/Esc ayrı kalır.
- **Begin tanıma düzeltildi:** Ekran köşeleri yatay kamera görüntüsüne göre seçilmiş olsa da dört okuma yönü arka planda denenir. Telefon yönü 21 gerçek referansla doğrulanıp ekran köşelerinin sırası düzeltilir. Tıklama da düzeltilen aynı dönüşümle gerçek makine koordinatına gider. A/B/C/D/E motor referansları değiştirilmez. İsterseniz test kapalıyken Öğretimi ve ayarları kaydet ile düzeltilen ekran sırasını saklayın.
- Mavi Begin düğmesi içeren sayfa artık düz beyaz ekran sayılmaz. 640 piksel kamera görüntüsünde Please Wait / Both Sound Good ayrımı iyileştirildi. Görülen sayfa ve eşleşme bilgisi görüntünün üstünde görünür.
- Gönderilen 21 kaynağın SHA-256 değerleri yerel gerçek ekran dosyalarıyla karşılaştırıldı; referans kırpmaları yeniden üretildi. `assets/system_references/validation_2_4.json` çevrimdışı tanıma kaydıdır. Sinir ağı eğitimi veya dış yapay zekâ servisi kullanılmaz; referansa dayalı OpenCV tanıması kullanılır.

**Kullanım:** Begin sayfasını kameraya getirin; mevcut kalibrasyon, sensör çizgisi/Z ve hareket iznini kontrol edip Başlat'a basın. Program güncel karelerde sayfayı art arda doğrular, sonra Begin'e dokunur. Kamera görüntüsü donmuş bir fotoğraf dosyası olmamalıdır; açık kamera gerekir. Başlatma hatası üstte ve günlükte gösterilir. Gerçek makinedeki tıklama/temas bu sürüm hazırlanırken çalıştırılmadı.

---

Aşağıdaki bölümler önceki sürümlerin özellik/kullanım kayıtlarıdır.

**2.3.1 PC düzeltmesi:** Başlatma hataları artık görüntünün altında kaybolmaz; Başlat satırının hemen altında ve ana günlükte görünür. Sensör Z, geçiş Z değerinden küçük/eşitse iki değer birlikte açıklanır. Örneğin sensör Z=1 ve geçiş Z=30 iken test başlamaz: gerçek sensör yaklaşma Z değeri Öğretim bölümüne girilmelidir (Z aşağı indikçe artar). Yazılım kaydedilmiş Z değerlerini otomatik değiştirmez. `Baslat_Auto_2_3_1.cmd` ile açın. **Pico'da 2.3 firmware zaten varsa yeniden firmware yüklenmez.** 2.3 arşivi korunmuştur.

**Bu sürüm yeni firmware gerektirir.** [2.3 yükleme ve deneme talimatları](AKICI_HAREKET_2_3.md): Pico köküne `controller.py`, `path_motion.py`, `main.py` yüklenir. PC'de **Baslat_Auto_2_3.cmd** açılır. Yeni protokol 5, firmware kimliği `PicoCamera-2.3-PATH` olur. Çalışan 1.7 korunmuştur; önceki 2.2 kaynakları `PicoCamera_Auto_2_2_FirmwareOncesi.zip` içinde yedeklidir.

2.3, PC şekil filtresine tamponlu yol ve ileriye bakarak hız planlama ekler. Aynı kaydırmanın ara çizgilerinde ayrı duruş/kalkış yapılmaz; virajlarda otomatik yavaşlanır. Z, yaklaşma, bekleme ve X=0 dönüşü ayrı kalır. Hız girişine yeni üst sınır yoktur. Uç rampalarını kapatmak viraj planlamasını kapatmaz. 512 noktadan uzun yollar tampon sınırında durabilir; noktalar atılmaz.

23 Kasım 2026. Kullanıcının verdiği 21 gerçek kamera görüntüsü ve işlem tablosu esas alınmıştır. **Çalışan 1.7 değiştirilmedi.** Kaynak/ayar yedeği ana klasördeki PicoCamera_1_7_CALISAN_SURUM_2026-11-23.zip ve CALISAN_SURUM_1_7.json ile korunur. Önceki Auto V2 kaynakları PicoCamera_Auto_V2_AkisGenisletmeOncesi.zip içindedir.

## 2.2: Özel çizim ve kaydırmada PC yol filtresi

2.2'de eklenen PC filtresi 2.3'te de korunur. Kamera sekmesindeki özel kaydırmalar, çizim sekmesindeki yollar ve otomatik testin sensör/baloncuk çizgileri filtrelenir. Piksel noktaları önce kalibrasyon/yükseklik/ince ayarla gerçek makine mm koordinatına çevrilir; filtre ondan sonra uygulanır. Kamera çözünürlüğü değişince aynı mm toleransı korunur.

**Kamera veya Otomatik → Hareket → PC çizim / kaydırma filtresi**:

- **Yakın noktaları birleştir / köşeleri yuvarla:** Aç/kapat. Yeni varsayılan açıktır. Kapalıyken önceki yol kullanılır.
- **En fazla yol sapması:** Başlangıç **0,25 mm**. Küçük değer şekli daha sıkı korur; büyük değer daha fazla nokta azaltabilir. Bu yazılımsal geometri bütçesidir, fiziksel makine hassasiyeti garantisi değildir.
- **İstenen köşe yarıçapı:** Başlangıç **1 mm**. Sık örneklenmiş keskin dönüşlere dairesel yay yaklaşımı eklenir. Komşu mesafe veya sapma sınırı gerektirirse gerçek yarıçap küçültülür; büyük, bilerek verilmiş seyrek köşeler otomatik bozulmaz.
- **Yakın nokta eşiği:** Başlangıç **1 mm**. Sık noktaların bulunduğu bölgeleri belirler. Sert minimum parça boyu değildir: doğruluğu, uçları veya gerekli dönüşleri korumak için kısa parça kalabilir.
- **Filtre ayarlarını kaydet:** Bütün kamera/çizim/otomatik görünümde ortak ayarları saklar. Kamera profilini veya otomatik ayarları kaydetmek de bunu saklar. Ortak kayıt `%LOCALAPPDATA%\PicoCameraAuto_V2\path_filter.json` dosyasıdır.

Gereksiz ara noktalar azaltılır; küçük keskin dönüşler sınırlandırılmış dairesel köşe yaylarıyla değiştirilir. Başlangıç, bitiş, kapalı yolun kapanışı ve belirgin ileri–geri yön dönüşleri korunur. Yakın noktaları birleştirme bir ileri–geri hareketi yanlışlıkla tek gidişe çeviremez. Z iniş/kalkış, bekleme, yaklaşma ve X=0 dönüş adımları birleştirilmez. Tek tıklama/ABS/Jog etkilenmez. Hız komutuna yeni bir üst sınır eklenmez; açık/kapalı rampa tercihleriniz değiştirilmez.

Ölçülen örnekler: 1001 noktalı titreşimli düz çizgi **2**, 1001 noktalı dairesel yol **33** noktaya indi; uçlar aynı kaldı. Özel yol başladığında günlükte `PC yol filtresi: önce → sonra` görülür. Otomatik raporda da nokta sayıları/ayarlar bulunur. Kamera görüntüsündeki turuncu çizgi ham algılanan yolu gösterir; yürütülen yol ayarlanan mm bütçesi içinde filtrelenebilir.

**2.3 farkı:** İşaretlenmiş kaydırma/çizim parçaları artık ayrı `line` komutları olarak yürütülmez; Pico'ya tek yol olarak yüklenir. PC filtresi köşeleri geometrik olarak yuvarlar; firmware ortak hız akışını sürdürür. Titreşimin ve adım kaçırmanın fiziksel olarak bittiği iddia edilmez; kayıp adım olduysa gerçek sıfır referansını tekrar doğrulayın. Mevcut kalkış/duruş rampaları kapalıysa filtre bunları gizlice açmaz.

Önce havada ve düşük hızda deneyin; şekil farkı fazla gelirse sapmayı küçültün. Kritik küçük şekilleri korumak için filtreyi kapatabilirsiniz. Çalışan 1.7 değişmedi; 2.1 kaynağı PicoCamera_Auto_2_1_YolFiltresiOncesi.zip içinde yedeklendi.

## Başlatma

**Baslat_Auto_2_3.cmd** veya mevcut **Baslat_Auto_V2.cmd** ile açın. Başlık **Pico Camera Auto 2.3** olmalı. Çalışan 1.7 programının COM bağlantısını önce kapatın; aynı port iki programda açılamaz.

**Pico firmware'i 2.3 olarak güncellenmelidir; üç dosya da gereklidir.** Başlatıcı bu bilgisayardaki mevcut Python ortamını kullanır. Başka bilgisayarda Kurulum.ps1 ile kendi ortamını kurar. Paket bağımlılıkları requirements.txt içindedir; ilk kurulum internet isteyebilir, çalışmada internet gerekmez. Program kendiliğinden kameraya/COM portuna bağlanmaz ve testi başlatmaz.

Ayarlar yalnız `%LOCALAPPDATA%\PicoCameraAuto_V2` klasörüne yazılır. Eski Auto ayarları okunur; yeni akış için sensör çizgisinin iki ucu ayrıca öğretilmelidir. 1.7 motor/referans dosyaları salt okunur başlangıç kaynağıdır.

## Yeni otomatik ekran

Sol tarafta büyük **sürekli canlı kamera**, üstte **Başlat / Duraklat–Devam / Acil STOP**, sağda **Akış / Öğretim / Hareket** bölümleri bulunur. Beklenen adım ve görülen sayfa ayrı gösterilir. “Geçildi” hareket akışındaki ilerlemeyi belirtir; kalite testinin başarılı olduğunu söylemez.

- **Telefonu büyüt** yalnız telefonun çevresini görüntüye sığdırır; tıklama ham kamera pikseline doğru geri çevrilir.
- **F11** tam ekran kameradır, tekrar F11 normal görünüme döner. **Esc daima Acil STOP** olarak kalır.
- Ekran alanı yeşil, sensör çizgisi turuncu gösterilir. Baloncuk sayfasında planlanan sürükleme yolu da görüntü üzerinde görünür.
- Görüntü işleme arka plandadır; canlı görüntü ve USB heartbeat ağır OpenCV işlemini beklemez. Eski kare veya eski işlem sonucu hareket başlatmaz.

## İlk kurulum

1. COM portuna bağlanın. XYZ sıfırlarını aynı fiziksel referansta doğru tanımlayın ve hareket iznini açın. Çizim ucu için **Geçiş Z / Dokunma Z** değerlerini kontrol edin.
2. **Öğretim → A/B/C/D/E**: gerçek motor konumları kayıtlıysa yalnız **Görüntüde seç** ile canlı X=0 görüntüsünde merkezleri işaretleyin ve eşleştirin. XY kaydet düğmesi mevcut sayaç değerini gerçek referans olarak yazar; gereksiz basmayın. A/B/C/D/E yüzeydeki keyfi referanslardır, telefon köşesi olmak zorunda değildir.
3. Telefonda Begin ekranı açıkken **OpenCV ile ekranı bul** seçin. Yeşil çerçeveyi kontrol edin. Bulunamazsa **Ekranın 4 köşesini bu görüntüde seç** ile telefonun kendi dik görünümündeki sol üst, sağ üst, sağ alt, sol alt köşelerini seçin. Ön kameranın olduğu taraf telefonun üstüdür; yatay telefonda da bu sıra korunur. Bunlar A/B/C/D/E'den ayrı telefon ekran köşeleridir.
4. **Çizginin iki ucunu görüntüde seç** ile gerçek ön kamera/proximity sensörünün üzerinden geçecek çizgiyi öğretin. Proximity sayfasındaki çizim telefonun gerçek sensör konumu değildir.
5. **Sensör Z** alanını gerçek mekanizmanıza göre belirleyin. Bilerek boş bırakılmıştır. Z aşağı indikçe artar. Önce havada ve düşük hızda doğrulayın. Bekleme varsayılan 1 saniyedir; çizgi sürüldükten sonra geri çekilmeden uygulanır.
6. **Hareket** bölümünde geçiş/dokunma Z, XY/Z hızları, kaydırma hızı, dönüşte bekleme ve kamera rampaları ayarlanabilir. Bunlar kamera sekmesindeki değerlerle ortaktır. **Ayarları kaydet** kamera numarası/altyapısı, Z/hızlar, rampalar ve otomatik ayarları da kaydeder.
7. Telefonda tekrar Begin sayfasına dönüp **Başlat** seçin. Z/hız ve sensör ayarları o testin başında sabitlenir; sonradan değişiklikler sonraki teste uygulanır. Başlangıçta sağlam siyah/beyaz optik referansı alma zorunluluğu ve eski kalite onay kutusu kaldırılmıştır.

Kamera açısı, çözünürlüğü, telefon modeli veya fikstürdeki yeri değişirse telefon ekranını ve sensör çizgisini yeniden öğretin. Motor/sıfır referansı değişirse A/B/C/D/E eşleştirmesini de doğrulayın. Görüntüde seçmek motoru oynatmaz.

## Tablonuzun karşılığı

| Sıra | Görülen sayfa | Otomatik işlem |
|---|---|---|
| 1 | Start | Gerçek Begin düğmesini bulup basar. |
| 2 | Proximity | Öğretilen gerçek sensör çizgisine yaklaşır, Z aşağıda çizgiyi sürer, bekler ve çekilir. |
| 3 | Düz siyah | Kanıt karesini kaydeder; ortasına basar. Kalite değerlendirmesi yapılmaz. |
| 4 | Düz beyaz | Kanıt karesini kaydeder; ortasına basar. Kalite değerlendirmesi yapılmaz. |
| 5 | LCD sonucu | İsteğinizle Looks Good seçer; değerlendirme yapılmadığını raporlar. |
| 6 | Siyah/Glass sonucu | İsteğinizle Looks Good seçer; değerlendirme yapılmadığını raporlar. |
| 7 | Brightness | Süre boyunca parlaklığın artıp azalmasını izler. Değişim varsa Looks Good, yoksa No. |
| 8 | Fiziksel butonlar | Power/Volume/Flip Switch sayfalarında hiçbir düğmeye basmaz; titreşim sayfasını bekler. Fiziksel testleri operatör yapar. |
| 9 | Vibration | Doğrudan Yes, I feel it seçer. Titreşim ölçümü yapmaz. |
| 10 | Kamera çekimleri | Rear/Front/Taking Photo sayfalarında dokunmaz; üç resimli sonucu bekler. |
| 11 | Üç resimli kamera sonucu | Üst, orta, alt Looks Good düğmelerine sırayla basar. Fotoğrafların kalitesini değerlendirmez. |
| 12 | Flashlight | Doğrudan Yes, it's on seçer; flaşı ölçmez. |
| 13 | Dokunmatik | OpenCV ile baloncukları bulup çerçeve ve iki çaprazı tek Z inişiyle sürükler. Tek tek in/kalk yapmaz. |
| 14 | Ses | Yes / Both Sound Good seçer; Please Wait görünürken bekler. Sesin kalitesini ölçmez. |

**LCD/siyah sonuçlarında her zaman Looks Good seçilmesi kullanıcının bu sürüm için açık tercihidir.** Bu sürümde yapay zekâ, ölü piksel, çizik veya fotoğraf/ses/titreşim kalitesi değerlendirmesi yoktur. JSON raporunda siyah/beyaz için `SKIPPED`, diğer doğrudan onaylarda `quality_evaluated:false` bulunur. Bu onaylar cihazın sağlam olduğunu kanıtlayan ölçüm sonucu değildir.

## Parlaklık ve beklemeler

Varsayılan parlaklık gözlem süresi **10 saniye**, en az fark **%15**'tir. Telefonun iç alanı ölçülür; fikstürün sabit bir bölgesi kamera pozlama değişimini azaltan referans olarak kullanılır. Hem artış hem azalış gerekir; yalnız tek ışık sıçraması yeterli sayılmaz. Tam kararma fazı da kaydedilir; sonuç düğmesine basmak için Brightness sayfasının yeniden görünmesi beklenir. Işık/fokus/otomatik pozlama sonucu etkileyebilir; bu basit görsel eşikleri gerçek düzeneğinizde doğrulayın.

Ses kayıt onay sayısı başlangıçta **3**'tür (Bottom/Rear/Front Mic). İlgili cihazın akışına göre Akış bölümünden değiştirilebilir. Aynı Both Sound Good karesine tekrar tekrar basılmaz: yeni Please Wait döngüsü veya mikrofon durum değişimi aranır. Tanınmayan sayfada, kamera çekiminde ve Please Wait sırasında rastgele No/Skip seçilmez.

Her hareket işi Z'yi kaldırıp X=0'a döner, yeni canlı kareyi ve sayfayı doğrular. Baloncuk yolu sırasında Z aşağıda kalır. Kalan baloncuklar için varsayılan en fazla 3 sürekli tarama yapılır; sonrası durur. Plan örneği assets/system_references/touch_plan.png içindedir. Perspektif/optik çözünürlük nedeniyle ilk fiziksel taramada baloncukların gerçekten temizlendiğini kontrol edin.

**Duraklat** başlamış hareketi yarıda kesmez; o iş X=0'a tamamlanır ve yeni komut gönderilmez. **Acil STOP/Esc** ise hareketi ve otomatik kuyruğu hemen iptal eder. Bağlantı/izin kaybı veya zaman aşımı otomatik devam ettirmez. İlk Begin beklemesi 180, sonraki sayfalar 300, bir hareket işi 240 saniye sınırındadır. İptal edilen hareketin referansı tekrar doğrulanmalıdır.

## Kayıt ve doğrulama

Raporlar `%LOCALAPPDATA%\PicoCameraAuto_V2\reports\<İstanbul zamanı>` klasöründedir. Siyah/beyaz görüntü kanıtları, atlanan değerlendirmeler, parlaklık değişimi ölçüleri ve gönderilen onaylar kaydedilir. Programın DONE durumu tablodaki hareket akışının tamamlandığını belirtir; kapsam dışı kalite sonucu veya telefonun nihai başarı raporu değildir.

**165 otomatik test geçti.** Gönderilen 21 gerçek görüntünün sayfa tanıması, yatay telefonun perspektifi/yönü, düğme merkezleri, Please Wait ayrımı, baloncuk yolu, tam 14 adım, bekleme/durma/yeniden başlatma ve Auto ekranının koordinat/kayıt davranışı test edildi. **Gerçek Pico/kamera/telefon üzerinde bu yeni otomatik akış çalıştırılmadı.** İlk fiziksel denemede sensör çizgisi/Z ve baloncuk temizlenmesini gözleyin.

COM/kamera açmayan çevrimdışı gösterim:

```powershell
..\PicoCamera\PicoCamera\.venv\Scripts\python.exe tools\demo_auto.py
..\PicoCamera\PicoCamera\.venv\Scripts\python.exe tools\demo_auto.py --sabit-parlaklik
```

İlk gösterimde yapay artış/azalış serisi Brightness Looks Good, ikinci gösterimde sabit seri No seçer. İkisinde de kalite değerlendirmesi yapılmadan bütün tablo oynatılır. Testler: `python -m unittest discover -s tests -q`.

Kaynak görüntülerin hashleri assets/system_references/source_hashes.json, kırpma/perspektif tanımları manifest.json içindedir. tools/build_system_references.py bu referansları yeniden üretir; masaüstündeki orijinaller değiştirilmez. Görüntü işlemede OpenCV özellik eşleştirmesi, şablon/kenar karşılaştırması, HSV düğme alanları ve Hough baloncukları kullanılır; harici AI servisi yoktur. Manuel motor ayrıntıları MANUEL_1_7_KULLANIMI.md içindedir.
