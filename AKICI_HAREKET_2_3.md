# Pico Camera Auto 2.3 — akıcı çizim ve kaydırma

Bu sürüm PC yazılımı ve yeni Pico firmware'i ile birlikte çalışır. Çalışan 1.7 kaynakları korunur. Önceki 2.2 kaynak yedeği ana klasörde `PicoCamera_Auto_2_2_FirmwareOncesi.zip` dosyasıdır.

## Ne değişti?

PC, yakın noktaları birleştirip küçük köşeleri mevcut sapma/yarıçap ayarlarıyla yuvarlar. Pico bir kaydırmanın yolunu başlamadan alır; ara çizgilerde her defasında sıfır hıza düşmez. İlerideki dönüşlere bakarak hızını ayarlar. Keskin köşeler daha yavaş, düz ve yumuşak bölümler daha akıcı yürütülür. Tam geri dönüş gerektiğinde durur. Dairesel yaylar küçük doğrusal parçalarla yaklaşılır; firmware bu parçalar arasında ortak hız planlar.

Manuel serbest kaydırma, çizim sayfası ve otomatik testin sensör/baloncuk yolları bu akışı kullanır. Tek tıklama, ABS, Jog, Z iniş/kalkış, bekleme ve X=0 dönüşü ayrı hareketlerdir. Kalibrasyon ve kayıtlı hedefler değiştirilmez.

**Hız girişine yeni bir üst sınır eklenmedi.** Girilen yol hızı düz kısımların hedef hızıdır; kısa yol, dönüş ve seçilmiş rampalar nedeniyle gerçek hız daha düşük olabilir. Bu, eski SPEED_RANGE engeli değildir. Mevcut kalkış/duruş rampa düğmeleri geçerlidir. Bu rampaları kapatmak viraj planlamasını kapatmaz. Bir yol içindeki hareketli eksenlerden herhangi birinde ilgili rampa kapalıysa o yolun ilgili uç rampası kapalıdır; diğerlerinde daha uzun süre kullanılır. Yol boyunca ortak hızın sürekliliği için bu seçim yolun tamamında uygulanır.

PC şekil filtresi kapalıyken de tamponlu hareket aktiftir. İnce ve gürültülü yollar için filtreyi açık tutun. Başlangıç önerisi: sapma **0,25 mm**, yarıçap **1 mm**, yakın nokta eşiği **1 mm**.

## Pico'ya bir kez yükleme

1. PC kontrol programındaki bağlantıyı kapatın ve programdan çıkın. Aynı COM portunu iki uygulama kullanamaz.
2. Pico'nun USB bağlantısını kesin. **GP15 (fiziksel pin 20) ile GND** arasına geçici köprü takıp USB'yi yeniden bağlayın. Bu bakım köprüsü motor programının başlamasını önler; BOOTSEL ile karıştırmayın.
3. Thonny'de Raspberry Pi Pico / MicroPython bağlantısını seçin. Bu paketin `firmware` klasöründen **önce `controller.py` ve `path_motion.py`, en son `main.py`** dosyalarını Pico'nun köküne aynı adlarla kaydedin. Üç dosya da gereklidir. Mevcut MicroPython kurulumu korunur; UF2 kurulumu gerekmez.
4. Thonny bağlantısını kapatın; USB'yi kesin, GP15–GND köprüsünü çıkarın ve yeniden bağlayın.
5. `Baslat_Auto_2_3.cmd` dosyasını açın. Başlık **Pico Camera Auto 2.3** olmalı. Bağlantı günlüğünde **Pico Camera 2.3 firmware doğrulandı** mesajını görün. X/Y/Z sıfırlarını yeniden tanımlayın; sonra hareket iznini açın.

“Device is busy” görülürse PC kontrol bağlantısını ve diğer seri port uygulamalarını kapatın; bakım köprüsüyle yeniden başlatın. Çalışan 1.7 veya 2.2 PC yazılımı yeni firmware ile eşleşmez. Geri dönmek için o sürümün firmware dosyalarını ve PC programını birlikte kullanın; 1.7 arşivi korunmuştur.

## İlk deneme

1. Önce havada ve düşük hızda aynı yolda düz çizgi, yuvarlak, S şekli ve ileri–geri hareket deneyin. Z geçişi ile yaklaşmanın ayrı kaldığını kontrol edin.
2. Son konumu işaretli bir noktaya dönerek karşılaştırın. Sayılan pulslar gerçek konum sensörü değildir; önceden adım kaçmışsa sıfırı fiziksel olarak tekrar doğrulayın.
3. Yol sırasında **Yumuşak duruş** deneyin: henüz başlamamış yol parçaları iptal edilir; mevcut parçanın sınırları içinde frenlenir. Çok kısa kalan parçada fren süresi küçülebilir. Otomatik Z kaldırma veya yeniden başlama yapılmaz.
4. **Acil STOP / Esc** tüm darbeleri keser ve kesilen XY sıfırlarını geçersiz kılar. PC bağlantısı kesildiğinde firmware en geç 800 ms komut sessizliğinde durur. Watchdog ayrıca korunur.
5. Havada kontrol tamamlandıktan sonra ekranda dokunma/kaydırma deneyin. Hız ve mekanik yükteki fiziksel davranış bu bilgisayardaki simülasyon testlerinin kapsamı dışındadır.

## Tampon sınırı

Bir tampon en fazla **512 hedef noktası** alır. PC sekizer noktalı küçük iletiler gönderir; tüm tampon doğrulanmadan hareket başlamaz. 512'den uzun bir çizgi kayıp nokta olmadan ardışık tamponlara bölünür; bu sınırda duruş olabilir. Filtre bu sayıyı genellikle çok düşürür. Bu sınır hız/puls limiti değil, Pico belleği için kapasite sınırıdır.

PIO, her çerçevede üç ekseni birlikte başlatır ve tam darbe sayısını korur. DIR değişimi önceki çerçeveden sonra yapılır; sonraki darbeye kadar en az 20 µs hazırlık vardır. Yaklaşık 5 ms'lik hız blokları kullanılır. Çok yüksek hızda veya çok küçük parçalarda PC/Python besleme ve donanım saat sınırları hâlâ geçerlidir; bu sürüm fiziksel olarak sıfır titreşim veya sıfır adım kaybı garantisi vermez.
