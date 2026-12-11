# Pico Camera 1.7 — Büyük kamera görüntüsü

Pico Camera, çalışan V3'ten ayrı klasörde oluşturulmuştur. V3 kaynakları değiştirilmedi. Tarihli **PicoXYZ_V3_Yedek_2026-11-20.zip** arşivine V3 kaynakları ve mevcut motor ayarları dahil edildi. Sanal ortam arşivde yoktur; requirements.txt ile yeniden kurulabilir. Yedek fiziksel sıfır konumunu geri getirmez.


## 1.7: Büyük görüntü

- Program Windows'ta büyütülmüş pencereyle açılır.
- Kamera sekmesindeki **Görüntüyü büyüt [F11]** düğmesi veya **F11** kamera görüntüsünü ayrı tam ekran görünümüne taşır. Ayarlar ve ana programın günlük alanı görüntünün yerini kaplamaz. Canlı görüntü, tek tık ve serbest kaydırma aynı şekilde çalışır.
- **F11** veya **Normal görünüme dön** düğmesiyle çıkılır. **Esc hâlâ Acil STOP'tur; tam ekrandan çıkış tuşu değildir.** Tam ekranın üstünde de kırmızı Acil STOP düğmesi bulunur.
- Normal kamera görünümünde **Ayarları gizle / Ayarları göster** yan paneli kapatıp açar ve görüntüye daha fazla yer verir.
- Görünüm değişimi görüntünün ham piksel → makine koordinat hesabını ve kalibrasyonu değiştirmez. Tamamlanmamış basılı fare çizimi sırasında F11 ile görünüm değişirse o yarım seçim iptal olur; yeniden çizin. Başlamış motor işi görünüm değişiminden etkilenmez.

Yalnız görüntü yerleşimi değişti. Kamera çözünürlüğü, referanslar, yükseklik telafisi, hızlar, rampalar ve hareket sırası aynıdır. Görüntü büyütmek kamera kaynağının gerçek ayrıntısını artırmaz; hedef seçimini daha geniş alanda yapmanızı sağlar.

## 1.6: Sürekli canlı kamera

**Kamerayı aç** seçtikten sonra görüntü sürekli yenilenir. Bu yalnız X=0'a varınca tetiklenen tek kare değildir: motor bağlantısı olmadan, tabla başka konumdayken ve hareket sırasında da canlı video gösterilir. Görüntü kontrol döngüsü 33 ms aralıkla çalışır; gerçek yenileme hızı DroidCam/kamera ve bilgisayara bağlıdır.

- Dokunma/kaydırma sonunda Z kalkar, X=0'a dönülür ve ayarlı ekran bekleme süresinden sonraki kareyle hedef seçimi hazır olur. **Video bundan sonra donmaz; gelen bütün yeni karelerle güncellenmeye devam eder.** Telefon ekranının geç açılan penceresini/güncellemelerini görebilirsiniz. Yeniden tetikleme gerekmez.
- Üstteki **Canlı görüntüye dön** düğmesi her zaman kullanılabilir; çalışan hareketin kuyruğunu iptal etmez ve motor hareketi başlatmaz. Sabit görüntüden tekrar canlıya geçer. Geçerli aynı kamera X=0 eşleştirmesi korunur; referansları yeniden işaretlemek gerekmez.
- Video hareket sırasında görünür; ancak hareketli veya X=0 dışındaki yeni video karesinden eski X=0 dönüşümüyle hedef gönderilmez. X=0'a elle veya iş sonunda dönüp yeni kare geldiğinde aynı sabit kamera eşleştirmesi kendiliğinden yeniden kullanılabilir. Referanslar canlı video hareket ederken yanlış yerlerde çizilmez.
- Hedefe fareyle bastığınızda **o görüntü kısa süre sabitlenir**. Tek tıklama/serbest kaydırma yolu aynı kare üzerinde tamamlanır. Fare bırakılıp iş başladığında canlı video devam eder. **Hedef önizleme**, referans işaretleme ve ekran ince ayarı sırasında seçim korunabilsin diye sabit görüntü tutulur; Canlı görüntüye dön ile çıkılır.
- **Görüntüyü sabitle** ile bilinçli olarak durdurabilirsiniz. Geçerli eşleştirmeyle durdurup canlıya dönmek kalibrasyonu silmez. Fotoğraf dosyası canlı video değildir; kamerayı ayrıca açın.
- Kamerayı fiziksel olarak oynatıp/açısını değiştirirseniz eski eşleştirmeyi kullanmayın: X=0'a dönün, **A merkezi** moduyla referansları yeniden işaretleyin ve eşleştirin. İlk referans değişikliği eski görüntü dönüşümünü temizler. Yeni kamera açma, çözünürlük, motor sıfırı/kalibrasyonu veya bağlantı değişiminde eski dönüşüm korunmaz. Görüntü yenilemek fiziksel kamera açı değişimini algılamaz.
- Güncel kare gelmiyorsa eski görüntüden canlı hedef seçilemez. Akış geri geldiğinde X=0 ve aynı geçerli eşleştirme varsa otomatik toparlanır. Bu, STOP'tan sonra bir hareketi otomatik devam ettirmez; hareket kuyruğu iptal kalır.

Önceki tek kare açıklamaları yerine 1.6'nın bu sürekli görüntü davranışı geçerlidir. A/B/C/D ve isteğe bağlı E, otomatik tek tık/serbest kaydırma, yükseklik telafisi ve rampa anahtarları korunur.

## 1.5: Noktalar köşe değil; E merkez referansı

**A/B/C/D yüzeyde işaretlediğiniz herhangi dört noktadır.** Ekranın, telefonun veya fikstürün tam köşesi olmaları ve A–B–D–C çevre sırasına uymaları gerekmez. Program noktaları adları üzerinden eşleştirir: görüntüdeki A ↔ gerçek makine A, B ↔ B, vb. Noktalar çakışmamalı ve geometrinin tek bir düzlemsel dönüşümü hesaplamaya yetecek şekilde dağılması gerekir. Tamamının tek çizgide olması gibi matematiksel olarak çözülemeyen durumlarda eşleştirme yapılamaz. Nominal uzunluk toleransı engeli yoktur.

**E ortalara yerleştirilen isteğe bağlı beşinci yüzey referansıdır.** Kullanımı:

1. A/B/C/D'yi her zamanki gibi ucu gerçek işaretin merkezine getirip XY kaydedin; mevcut kayıtlarınız korunur.
2. Ucu aynı referans yüzeyindeki **E merkezine** getirip **E XY kaydet** seçin. Bu düğme motoru hareket ettirmez; o anki konumu kaydeder.
3. X=0 kamera görüntüsünde A/B/C/D'yi ve **E merkezi** seçeneğiyle E'nin merkezini işaretleyin.
4. **Referansları eşleştir (4 / 5)** seçin. Durum satırında **5 yüzey referansı** görünmeli. **Kaydet** ile E'nin gerçek XYZ kaydı kalıcı olur. Yeni açılış/yeni kamera açısında görüntü işaretleri yeniden seçilir; aynı sabit kameranın otomatik X=0 yenilemelerinde beşi de korunur.
5. E kullanmak istemezseniz **E referansını kaldır (4 noktaya dön)** seçip yeniden eşleştirin ve Kaydet'e basın. A/B/C/D silinmez.

E yalnız ekranda gösterilen bir kontrol işareti değildir; **beş noktanın tamamı** normalize edilmiş DLT ile düzlemsel dönüşüm hesabına katılır. Ölçüm/lens hatası varsa beş eşleşme birlikte en uygun homografiyle değerlendirilir; beşinde de sıfır fiziksel hata garantisi verilmez. E görüntüde tanımlanmışsa gerçek XY'si de, gerçek kaydı varsa görüntü işareti de gereklidir. Bu, bir tolerans kontrolü değildir; eşleşmenin iki tarafını tamamlar.

Noktalar **aynı fiziksel referans düzleminde** olmalı. E'yi telefonun 8 mm daha yüksek ekranına, diğerlerini alt fikstür yüzeyine karışık yerleştirmeyin. Telefon ekranındaki ek doğrulama/ölçümler için ayrı **Ekran yüzeyi / kenar ince ayarı** kullanılır. 170 mm mesafe / 8 mm yükseklik ayarları korunmuştur.

**Noktalar çalışma sınırı oluşturmaz.** Görüntüde bu noktaların arasına/çevresine kapanmış bir dörtgen çizilmez; hedeflerin referans alanı dışında olması nedeniyle hareket engellenmez. Önceki profilde ABCD alanı kısıtı kapalı/açık kaydedilmiş olsa da PC arayüzü artık bu sınırlamayı uygulamaz. X/Y/Z motor sınırları korunur. Referanslardan uzak bölgelerde doğruluğu ayrıca havada ölçün.

E eklemek/gerçek referansları değiştirmek eski ekran ince ayarını temizler; yeni temel eşleştirmeden sonra gerekirse yeniden öğretin.

## Başlatma

- **Baslat_PicoCamera.cmd**: gerçek kullanım.
- **Demo_PicoCamera.cmd**: seri port yerine simülatörle açılır; ardından kamera sekmesinde **Demo** seçin. Fotoğraf sizin verdiğiniz fikstür görselidir; demo motor referansları temsilidir ve gerçek motorda kullanılamaz.
- Bu bilgisayarda Python 3.10 sanal ortamı ve bağımlılıklar kuruldu. Yeni bilgisayarda Python 3.10 (64 bit), Tcl/Tk ve Python Launcher gerekir. Başlatıcı ilk kullanımda Kurulum.ps1'i çalıştırır. İlk bağımlılık indirmesi internet ister; çalışma sırasında gerekmez.

**Pico üzerinde 1.3 firmware varsa 1.4 için yeniden yükleme gerekmez.** Daha eski firmware varsa güncelleyin. Bu paketin **firmware/main.py** ve **firmware/controller.py** dosyalarını Pico'ya yükleyip yeniden başlatın. Önce Pico Camera'nın COM bağlantısını kapatın. Thonny “Device is busy” diyorsa V3_KULLANIMI.md içindeki GP15 bakım modu adımlarını izleyin. 1.3 firmware 0 ms rampayı gerçekten destekler; eski firmware bağlantıda açıklamalı biçimde reddedilir. Aynı COM portunu aynı anda V3, Thonny ve Pico Camera açamaz.

## 1.3: Rampa anahtarları

- **Hareket** sekmesinde her eksenin **Kalkış açık** ve **Duruş açık** kutuları normal jog/ABS/tam tur ve çizim hareketleri içindir. İşareti kaldırmak ilgili rampayı tamamen kapatır (0 ms); tekrar açınca süre alanındaki değer kullanılır. Normal anahtarlar bilgisayarda saklanır.
- **Pico Camera** sekmesindeki **Dokunma / kaydırma rampaları** bölümünde X/Y/Z için ayrı kalkış/duruş kutuları vardır. Bunlar normal hareket anahtarlarından bağımsızdır; süreleri Hareket sekmesindeki alanlardan alır. Değişiklik sonraki dokunma/kaydırma işinde uygulanır. **Kaydet** ile profilinizde kalıcı olur.
- Bildirdiğiniz X sorunu için kamera bölümünde **X → Kalkış açık** ve **X → Duruş açık** işaretlerini kaldırın. Hareket sekmesindeki X rampalarını açık bırakabilirsiniz. Dokunma/kaydırmanın yaklaşma, temas ve kaldırma adımları kamera ayarlarını; **iş sonundaki X=0 dönüşü normal X ayarlarını** kullanır. **Kamera konumuna git** düğmesi de normal rampaları kullanır.
- Koordineli XY'nin yolu bozulmasın diye çapraz hareket tek ortak hız profili kullanır: hareket eden eksenlerden birinde ilgili rampa kapalıysa o XY adımında ortak rampa kapanır. Sabit kalan eksenin anahtarı diğer ekseni etkilemez. İkisi de açıksa uzun süre kullanılır. X/Y için birbirinden bağımsız zamanlama uygulanmaz.
- Rampa kapalıyken komutlanan hıza doğrudan geçilir. **Yumuşak duruş** düğmesi yine frenleme yapar; planlı duruş rampası kapalıysa 150 ms frenleme hedeflenir, kalan mesafeye sığması gerekir. **Acil STOP** ve bağlantı kopması rampa beklemez.
- Varsayılan bütün anahtarlar açıktır; mevcut profiller bu varsayılanlarla yüklenir. Hız üst sınırı eklenmedi. Motor ve fikstür referansları korunur; bağlantı sonrası fiziksel sıfırları yeniden doğru tanımlayın.

Önce düşük hızda havada deneyin: normal X jog hareketi yumuşak kalmalı, kamera X rampaları kapatılan dokunma/kaydırma adımları doğrudan başlamalı ve bitmeli; son X=0 dönüşü yeniden normal rampalı olmalıdır. Z geçiş/dokunma değerleri 70/100 mm olarak korunur.

Motorlar, hareket sınırları ve yönler aynı: X tablayı 0–235, Y kafayı 0–217, Z yukarı 0'dan aşağı 110 mm'ye hareket ettirir. S eğrileri, STOP, soft stop ve USB kopma güvenliği korunmuştur. Yazılımsal hız üst sınırı eklenmedi.

## A/B/C/D nasıl kullanılacak?

Örnek fotoğraftaki A/B/C/D isimleri işaretleri tanımlar; programda sol/sağ/üst/alt köşe anlamına gelmez. E ortalara konan ek işarettir.

| Merkezler | Mesafe |
|---|---:|
| A–B | 62 mm |
| B–D | 123 mm |
| D–C | 64 mm |
| A–C | 121 mm |

Noktaların çapı **2 mm**; hem uçla dokunurken hem görüntüde seçerken **merkez** esas alınır. Mesafeler merkezler arasıdır.

Bu merkez mesafeleri, referans noktalarının tam geometrisini tek başına belirlemez. Program köşeleri dikdörtgen varsayarak uydurmaz. Dört noktayı gerçek uçla öğretirken kaydedilen **gerçek makine X/Y değerleri** esas alınır. Verilen mesafeler yalnız bilgi olarak gösterilir. **Dört gerçek nokta tanımlandıysa mesafe farkı nedeniyle reddedilmez.** Program nominal ölçülere göre noktaları değiştirmez; doğrudan öğrettiğiniz koordinatlarla çalışır. Mesafe/tolerans kabul engeli ve tolerans alanı kaldırılmıştır.

## 1. Gerçek referansları bir kez öğretin

1. Gerçek COM portuna bağlanın. Her zamanki motor kalibrasyonunu kontrol edin; X/Y/Z sıfırlarını aynı fiziksel referanslarda tanımlayın ve hareket iznini açın.
2. Hareket sekmesindeki küçük jog/ABS hareketleriyle ucu **A noktasının merkezine** doğru biçimde dokundurun. Hareket bittikten sonra kamera sekmesindeki **A XY kaydet** seçin. Bu düğme motoru hareket ettirmez; mevcut XYZ sayacını okur.
3. Aynısını B, C ve D merkezleri için yapın. Tabla her noktada başka X konumunda olacaktır; bu normaldir.
4. AB/BD/DC/AC mesafeleri sağ panelde yalnız bilgi olarak gösterilir. Nominal değerlerden fark olması kaydetmeyi, eşleştirmeyi veya hareketi engellemez; öğretilen dört merkez kabul edilir.
5. **Geçiş Z / Dokunma Z** alanlarını yeni fikstür yüzeyi için kontrol edin. Önceki sistemden gelen başlangıçlar **70 / 100 mm**'dir; kamera veya dört nokta otomatik yüzey/kuvvet sensörü değildir. Fikstürde yüzey yüksekliği farklıysa bu değerleri ölçerek değiştirin.
6. **Kaydet** seçin. Dört gerçek XYZ referansı, motor kalibrasyonu kimliği, kamera numarası/altyapısı ve Z/hız ayarları kalıcı dosyada saklanır.

Kayıt yolu: `%LOCALAPPDATA%\PicoCamera\fixture_calibration.json`. Motor ayarları `%LOCALAPPDATA%\PicoCamera\settings.json` içindedir. Program sonraki açılışta varsayılan profili kendiliğinden okur. Farklı profil dosyası için **Profil aç** kullanılabilir. Sıfır durumu sensörle ölçülmediğinden her bağlantıda motor referansını yeniden doğru tanımlamak gerekir.

Fikstürün tabladaki yeri veya makine sıfırı fiziksel olarak değişirse, yahut motor mm/yön kalibrasyonu değiştirilirse dört gerçek referansı yeniden öğretin. **Yeni gerçek profil** yalnız bellekte yeni kayıt başlatır; eski dosya Kaydet seçilene kadar korunur. Motor kalibrasyonu farklıysa eski kayıtla hareket engellenir.

## 2. DroidCam / Windows görüntüsü alın

1. Bilgisayarda DroidCam istemcisini çalıştırın ve telefon görüntüsünün Windows kamera kaynağı olarak kullanılmasını sağlayın. Başka program aynı kamerayı tutuyorsa kapatın.
2. Pico Camera'da **Windows kamera no** alanından 0 ile başlayın ve **Kamerayı aç** seçin. Yanlış kamera gelirse 1/2 gibi başka numarayı deneyin. DSHOW çalışmazsa **MSMF** deneyin.
3. Açma/okuma ayrı iş parçacığında yapılır; motor heartbeat döngüsü görüntü okumaya bağlanmaz. Kamera otomatik açılmaz; gerçek kameranız testler sırasında açılmadı.
4. Kamerayı makineye göre sabit tutun; kamera hareketli Y kafasına bağlı olmamalı. **Kamera konumuna git • X=0 • Yeni görüntü** seçin. Program önce Z geçiş konumuna, sonra X=0 konumuna gider ve canlı kareleri göstermeye devam eder. A/B/C/D bu görüntüde görünmeli. Fotoğraf dosyasıyla tek iş denenebilir; dosya işlem sonrasında otomatik yeni ekran sağlayamaz.

## 3. Sabit görüntüde dört merkezi işaretleyin

1. Üstte **A merkezi** seçin ve fotoğraftaki A'nın merkezine tıklayın; sonra B, C ve D gelir. Referans seçimi motoru hareket ettirmez.
2. Sağdaki yakın görünüm merkezlemeye yardımcı olur. Ok tuşları, son işaretlenen merkezi görüntünün özgün çözünürlüğünde 1 piksel düzeltir.
3. **Referansları eşleştir (4 / 5)** seçin. Dört gerçek motor konumu ile dört görüntü noktası arasında düzlemsel perspektif dönüşümü hesaplanır. Yalnız dört noktada eşleşme olması, bütün alanda aynı doğruluğun sağlandığını tek başına kanıtlamaz.
4. **Hedef önizleme** modunda bir hedefe tıklayın. Alt satırda hesaplanan **gerçek makine X/Y** hedefi görünür. Önce **Seçimi havada dene** ile Z geçiş düzleminde doğrulayın.
5. Uygunsa **Seçimi uygula** seçin veya çalışma modunu **Otomatik dokun / kaydır** yapın. Çalışma modunda fareyi bıraktığınızda tıklama veya sürükleme otomatik algılanır.

İş sırası: **Z geçiş konumu → koordineli X/Y hedefi → Z dokunma konumu → Z geçiş konumu → X=0 → bekle → yeni kamera karesi**. Y son konumunda kalır. Havada denemede dokunma inişi yoktur; dönüş ve yeni kare yine yapılır. Bir iş sürerken veya yeni kare beklenirken başka hedef kuyruğa alınmaz. STOP, yumuşak duruş veya bağlantı kaybı kalan adımları iptal eder; otomatik X=0 dönüşü veya Z kaldırma yapılmaz.

Referanslar bir çalışma alanı sınırı değildir. Görüntünün diğer bölgelerine de hedef seçilebilir; bu bölgelerde doğruluğu ayrıca kontrol edin. Motorun fiziksel sınırları her durumda uygulanır.

## 4. Tek hareketle dokunma veya serbest kaydırma

Dört nokta eşleştirildiğinde **Otomatik dokun / kaydır** seçilir. Dokunma/kaydırma türünü seçmeniz gerekmez:

- Basıp aynı yerde bırakın: tek dokunma. Küçük el titremeleri (ekranda 5 pikselden az uzaklaşma) dokunma sayılır.
- Basılı tutup istediğiniz yolu çizin ve bırakın: serbest kaydırma. Kıvrım, köşe, geri dönüş ve kapalı halka yolu saklanır. Aynı doğrultudaki gereksiz fare olayları en fazla 0,35 ekran pikseli geometrik toleransla sadeleştirilir; köşeler ve halkalar korunur. Motor, yol noktalarını sırayla izler; yalnız başlangıç ve bitişi birleştirmez.
- Fare basılır basılmaz motor başlamaz; bırakınca bütün yol doğrulanır ve iş başlar. Yolun bir parçası görüntü dışına çıkarsa işlem başlatılmaz.
- **Hedef önizleme** aynı otomatik ayrımı hareket başlatmadan yapar. Önce **Seçimi havada dene**, uygunsa yeni görüntüde tekrar çizip **Seçimi uygula** kullanabilirsiniz. Havada deneme de X=0 dönüşü/yeni kareyle biter; eski seçim silinir.

Sıra: **Z geçiş → XY başlangıç → Z dokunma → Z aşağıda kalırken bütün XY yol noktaları → Z geçiş → X=0 → yeni ekran**. **Kaydırma mm/s** temas sırasındaki hızı belirler. Fare hareketinin zamanlaması, basıncı ve ekranda bekleme süresi kaydedilmez; geometrik yol izlenir. Kamera işi sırasında komut takibi 10 ms aralıkla yapılır. Yol, seri protokolde koordineli kısa XY parçalarıyla yürütülür; parçalar arasında haberleşme/ayar kaynaklı bekleme olabilir. Mevcut rampa anahtarları her hareket parçasında geçerlidir. Gerçek cihazda kaydırma hızını ve X/Y kamera rampalarını buna göre deneyin.

## 5. Kenar sapması: 170 mm lens mesafesi, yaklaşık 8 mm ekran yüksekliği

Sizin verdiğiniz bilgiye göre **Lens → ekran = 170 mm**, **Ekran → ABCD yüzeyi = 8 mm** başlangıç olarak girildi. **Dik kamera: yükseklik telafisi açık** varsayılan açıktır; eski profiller de bu yeni varsayılanları alır. Bu alanlar yalnız XY hedef hesabını etkiler; **Z dokunma 100 / geçiş 70 mm değerlerini değiştirmez.** Ayarları Kaydet ile saklayın.

Kamera ekrana yaklaşık dik, telefon ekranı ile ABCD düzlemi paralelse hedefler görüntü merkezinin makine karşılığı etrafında **170 / (170+8) = 0,95506** oranıyla düzeltilir. Merkez sabit kalır, merkeze göre uzaklık yaklaşık %4,49 azalır. Bu, 8 mm daha yakındaki ekranı ABCD düzlemiymiş gibi hesaplamaktan doğan dışa taşma için yaklaşık telafidir. Verdiğiniz “20 yerine 22” örneği ölçülmüş değer kabul edilmedi ve programa %10 düzeltme eklenmedi.

**Kamera eğikse bu yaklaşık model tam telafi sağlamaz.** Görüntü merkezi gerçek optik merkeze yaklaşık kabul edilir. 17 cm tek başına lensin bozulma katsayılarını vermez. Lens bozulması, yanlış dokundurulmuş referans, motor mm/rev hatası ve mekanik boşluk da sapma oluşturabilir. Referans noktaları zaten telefon ekranıyla aynı yükseklikteyse yükseklik farkını 0 girin veya telafiyi kapatın. Önce merkez ve ayrı kenar kontrol noktalarını havada deneyin.

### Gerçek ekran üzerinde çok noktalı ince ayar

Merkez ve kenarlardaki ölçülen hatayı birlikte düzeltmek için:

1. Telefon ve kamera sabitken X=0 görüntüsünde dört ABCD merkezini normal şekilde eşleştirin. Lens/ekran mesafesi ve yükseklik ayarını önce tamamlayın. Ekranda sabit ve kolay görülen merkez/köşe işaretleri kullanın.
2. **İnce ayar noktası** modunu seçip görüntüde bir ekran işaretinin merkezine tıklayın. Bu seçim motoru hareket ettirmez.
3. **Hareket** sekmesindeki jog/ABS ile ucu o işaretin gerçek merkezine hizalayın. Ekrana zarar vermeden önce havada kontrol edin. Görüntünün sabit kalması normaldir; X hareketi o eski görüntüdeki hedefi makinenin altına getirir.
4. Kamera sekmesindeki **Seçili ekran noktası → mevcut XY kaydet** düğmesine basın. Görüntüden hesaplanan nominal hedef ve elle doğruladığınız gerçek makine XY ayrı kaydedilir.
5. En az üç doğrusal olmayan nokta gerekir; **merkez + dört köşe (5 nokta)** veya ekran geneline dağıtılmış 9 nokta önerilir. Üç nokta yalnız genel ölçek/eğiklik telafisine yeter; yerel kenar hataları için daha fazla nokta gerekir. Merkezleri doğru öğretin; uzunluk toleransı engeli yoktur.
6. Üç geçerli noktadan sonra **Öğretilmiş ekran düzeltmesini kullan** açılır. **Kaydet** ile kalıcı saklayın. Bağımsız, öğretmediğiniz bir noktada havada doğrulayın. Otomatik çalışma moduna dönün.

Bu ince ayar, homografi ve isteğe bağlı yükseklik telafisinden sonra gerçek ekran yüzeyinde ölçülen artık hatayı bir ince plaka spline alanıyla düzeltir. Lensin fiziksel kalibrasyonu veya 3B rekonstrüksiyonu değildir; öğretilmeyen bölgelerdeki hata ayrıca ölçülmelidir. Kaydırma yolu da bu düzeltmeden geçer; doğrusal olmayan telafide ara örnekler kontrol edilir.

Kamera/açı/zoom/telefonun fikstürdeki yeri veya ekran yüksekliği değişirse **Ekran ince ayarını temizle** ve yeniden öğretin. Yeni gerçek ABCD kaydı ince ayarı temizler. Yükseklik telafisi ayarı değiştirilmiş eski ince ayar hareket için kullanılmaz; ince ayarı kapatın veya temizleyip yeniden öğretin. Son yanlış noktayı **Son ince ayar noktasını sil** ile kaldırabilirsiniz. Kamera açı değişimini yazılım kendiliğinden algılamaz.

## İşlem sonrası yeni ekran

İlk görüntü eşleştirmesini **X=0** konumunda yapın. Aynı kamera, çözünürlük, bağlantı ve motor kalibrasyonu korunduğunda her iş sonrası X=0'a dönülür; aynı 4/5 noktalı eşleştirme güncel canlı karelerde korunur. Referansları yeniden tıklamadan sonraki hedefi seçebilirsiniz. Önceki hedef/ok temizlenir.

**Yeni ekran bekleme ms** varsayılan 500 ms'dir; X=0 hareketi tamamlandıktan sonra ekranın/telefon uygulamasının oturmasını bekler. DroidCam gecikmesi fazlaysa artırın. Bu süreden sonra gelen güncel kareyle hedef seçimi açılır ve görüntü sürekli yenilenir; program telefonun uygulama içeriğini tanımaz. Güncel kare 5 saniye içinde gelmezse eski ekranla yeni hareket başlatılmaz. Kamerayı kontrol edin; akış geri geldiğinde aynı sabit kamera ve X=0 eşleştirmesiyle otomatik devam eder. Gerekirse kamera konumuna dönüş düğmesini kullanın.

Kamera fiziksel olarak sabit kalmalıdır. Kamera açısı/yeri değişirse X=0 görüntüsünde A/B/C/D ve varsa E merkezlerini yeniden seçip eşleştirin; kayıtlı gerçek motor referanslarını yeniden dokundurmaya gerek yoktur. Program kamera açısının fiziksel değişimini otomatik algılamaz. Kamera açma/değiştirme mevcut görüntü eşleştirmesini temizler. Canlı görüntüye dön düğmesi aynı kameranın geçerli X=0 eşleştirmesini korur.

Önceki eşleştirme X=0 dışında yapıldıysa ilk dönüşten sonra X=0 karesindeki dört merkezi bir kez işaretleyip eşleştirin. Sonraki dokunma/kaydırmalarda bu eşleştirme korunur. Yeni bağlantıda da görüntü eşleştirmesi yeniden yapılır; öğretilmiş gerçek motor noktaları dosyada kalır.

Bu dönüşüm doğrudan **gerçek motor koordinatı** üretir. V3'teki `170−kâğıtX` işlemi ikinci kez uygulanmaz. X tablayı hareket ettirdiği için gereken yön ve hizalama, gerçek dört motor kaydının içinde zaten yer alır.

## Geçerlilik ve ilk fiziksel doğrulama

- Referanslar ve hedefler **aynı düzlemde** olmalıdır. Daha yüksekte bir parça üzerindeki hedef, özellikle eğik kamerada konum hatası oluşturabilir. Dört düzlemsel referans tek başına 3B yükseklik telafisi sağlamaz.
- Homografi perspektifi düzeltir; geniş açı/balık gözü lens eğriliği otomatik düzeltilmez. Kâğıt/fikstür kayması, mekanik boşluk ve adım kaçırma algılanmaz.
- İlk denemede dört referanstan farklı, bildiğiniz bir kontrol noktasını seçin. Önce havada gidip fiziksel X/Y hatasını ölçün. Referansların merkezine tekrar ulaşmayı da test edin. Kullanacağınız bütün alan boyunca yeterli doğruluk olmadan doğrudan dokunma modunu kullanmayın.
- Z inişi ayarlanan konuma kadardır; temas sensörü veya otomatik basınç kontrolü yoktur. Referanslarda kaydedilen Z değerleri denetim içindir; hedefte otomatik yüzey yüksekliği hesaplanmaz.
- Gerçek makine V3 protokol kimliğini doğrular, hareket izni ve XYZ sıfırları olmadan hedef işi başlatılmaz. Demo referansları ve simülatörde öğretilen noktalar gerçek motorda kullanılamaz ve varsayılan gerçek kalibrasyon dosyasına yazılmaz.

## Test ve dosyalar

**116 otomatik test geçti** (son sayı TEST_RAPORU.md içindedir). Testler gerçek kamerayı/COM portunu açmaz. Geometri, kalıcı profil, benzetilmiş Windows kamera kaynağı, dokunma/kaydırma→Z kaldırma→X=0→yeni kare ve iptal akışı kontrol edilir. **Gerçek DroidCam/Pico/motor/temas doğruluğu testi yapılmadı.** Masaüstü kilitli olduğu için son görsel pencere kontrolü tamamlanamadı; Tk arayüzü otomatik testlerde çalıştırıldı.

- `pc/camera_geometry.py`: referans doğrulama ve perspektif hesabı.
- `pc/camera_capture.py`: Windows kamera okuyucusu.
- `pc/camera_panel.py`: kalıcı referanslar, görüntü, tıklama ve hedef işi.
- `pc/app.py`, `pc/link.py`, `firmware/`: V3 motor bağlantısı ve hareket sistemi.
- `assets/ornek_fikstur.png`: sizin verdiğiniz fotoğraf; Demo modunda yalnız temsili motor koordinatlarıyla kullanılır.
- `V3_KULLANIMI.md`: eski çizim, GPIO ve firmware bakım modu açıklaması.

Teknik kaynaklar: [OpenCV VideoCapture](https://docs.opencv.org/4.x/d8/dfe/classcv_1_1VideoCapture.html), [düzlemsel homografi](https://docs.opencv.org/4.x/d1/de0/tutorial_py_feature_homography.html). Kamera izinleri Windows/DroidCam tarafından yönetilir; program bunları kendiliğinden değiştirmez.

## 1.1 güncellemesi

Mesafe/tolerans reddi kaldırıldı. Eski profil dosyalarındaki tolerance alanı yok sayılır; öğretilmiş noktalar korunur. Bu davranış 1.2 sürümünde de korunur. 1.1/1.2 güncellemelerinde firmware değişmemişti; 1.3 için yukarıdaki yeni firmware gereklidir. Kaydedilmemiş, yalnız eski programın belleğinde kalan noktalar yeniden açılışta aktarılmaz; dört noktayı yeniden öğretip Kaydet seçin. Dönüşüm hesabının matematiksel olarak yapılabilmesi ve motorun fiziksel sınırlarıyla ilgili kontroller devam eder.

## 1.2 güncellemesi — 23 Kasım 2026

PC programını kapatıp **Baslat_PicoCamera.cmd** ile yeniden açın; başlıkta **Pico Camera 1.2** görünür. 1.1/1.2 güncellemelerinde firmware değişmemişti; 1.3 için yukarıdaki yeni firmware gereklidir. Eski profil dosyaları ve öğretilmiş gerçek referanslar uyumludur; yeni kaydırma/bekleme ayarları Kaydet ile saklanır. Güncelleme öncesi kaynak ve kayıtlı ayarlar `PicoCamera_1_1_Yedek_2026-11-20.zip` içinde korunmuştur.

## 1.3 kurulumu ve geri dönüş — 23 Kasım 2026

PC programını kapatıp firmware dosyalarını yükledikten sonra **Baslat_PicoCamera.cmd** ile açın; başlıkta **Pico Camera 1.3** görünür. Güncelleme öncesi 1.2 kaynakları ve kayıtlı JSON ayarları **PicoCamera_1_2_RampaOncesi.zip** içinde korunmuştur. Önceki sürüme dönülecekse o sürümün PC ve Pico dosyaları birlikte kullanılmalıdır.

## 1.4 güncellemesi — 23 Kasım 2026

PC'yi kapatıp **Baslat_PicoCamera.cmd** ile yeniden açın. Başlık **Pico Camera 1.4** olmalıdır. 1.3 firmware aynı kalmıştır; daha eski firmware için paket içindeki dosyalar yüklenir. Güncelleme öncesi kaynaklar ve mevcut JSON ayarları **PicoCamera_1_3_JestOncesi.zip** içinde korundu. Fiziksel kamera/motor testi yapılmadı.

Optik model için kaynak: [OpenCV kamera kalibrasyonu](https://docs.opencv.org/4.12.0/dc/dbb/tutorial_py_calibration.html). Radyal lens bozulması görüntü merkezinden uzaklaştıkça artabilir; tam kamera kalibrasyonu mesafeden fazlasını gerektirir. Bu projedeki ince ayar ölçülen düzlemsel hata alanını düzeltir.

## 1.5 güncellemesi — 23 Kasım 2026

PC programını yeniden açın; başlık **Pico Camera 1.5** olmalıdır. Firmware 1.3 ile aynıdır; yeniden Pico yüklemesi gerekmiyor. Eski dört noktalı profiller uyumludur. Güncelleme öncesi kaynak ve mevcut JSON kayıtları **PicoCamera_1_4_EOncesi.zip** içinde korundu. Gerçek kamera/motor/fikstür testi yapılmadı.

## 1.6 güncellemesi — 23 Kasım 2026

Programı kapatıp **Baslat_PicoCamera.cmd** ile yeniden açın; başlık **Pico Camera 1.6** görünür. Firmware değişmedi; Pico'da 1.3 firmware varsa yeniden yükleme gerekmiyor. 1.5 kaynakları ve mevcut JSON kayıtları **PicoCamera_1_5_CanliOncesi.zip** içinde korunmuştur. Gerçek kamera/motor ile fiziksel test yapılmadı.

## 1.7 güncellemesi — 23 Kasım 2026

Programı kapatıp **Baslat_PicoCamera.cmd** ile yeniden açın; başlık **Pico Camera 1.7** görünür. Firmware değişmedi. Önceki kaynak ve mevcut JSON kayıtları **PicoCamera_1_6_BuyukGoruntuOncesi.zip** içinde korunmuştur.
