# Pico XYZ V3 — Kâğıda çizim

V2 ayrı klasörde korunmuştur. V3, çizim alanı ve koordineli XY hareketi ekler; S eğrisi kalkış/duruş, jog, ABS ve kalibrasyon sürer. Gerçek makineye otomatik bağlanmaz veya kendiliğinden çizim başlatmaz.

## Mekanik ve koordinatlar

- **X motoru tablayı/kâğıdı hareket ettirir**, kafayı hareket ettirmez. Motor aralığı **0–235 mm**.
- **Y motoru kafayı soldan sağa** hareket ettirir: **0–217 mm**.
- **Z=0 üstte**, aşağı indikçe artar; aralık **0–110 mm**.
- Kâğıdın dış kenarı kafa altında **makine X=170 mm** konumunda olur.
- Doğruladığınız tabla derinliği **155 mm**; çizim alanı **155 × 217 mm** olarak hazırlanmıştır. Ekrandaki Kâğıt X boyu ve Dış kenar hizası alanları farklı kâğıt yerleşimi için değiştirilebilir.
- Çizim yüzeyi **Z=100 mm**, çizgiler arası geçiş **Z=70 mm** olarak ayarlanmıştır.

Çizim alanı kâğıdı üstten gösterir: **yatay Y sağa, dikey kâğıt X içeri/üste** artar. Sol alt kâğıdın dış-sol köşesidir. Tabla hareketinin ters etkisi ve kafa hizası birlikte uygulanır:

`makine X = dış kenar hizası − kâğıt X` (varsayılan `170 − kâğıt X`)

`makine Y = kâğıt Y`

| Kâğıtta X | Tablanın makine X hedefi |
|---:|---:|
| 0 mm — dış kenar | 170 mm |
| 50 mm | 120 mm |
| 100 mm | 70 mm |
| 155 mm — iç kenar | 15 mm |

Böylece 155 mm kâğıt alanı makinede X=15–170 mm arasında çizilir. Motorun 235 mm hareketi, kâğıt boyu değildir. **Kâğıt X boyu** ve **Dış kenar hizası** ayrı alanlardır. İmleçte hem kâğıt hem motor koordinatı gösterilir. Motor DIR tersleme ayarı bu dönüşümden ayrıdır ve V2 kalibrasyonundan taşınır. Başlangıçta kafa kâğıt dışında kalıyorsa kırmızı konum işareti alanda görünmeyebilir; işaret son tamamlanmış hareket sayacına dayanır.

## Başlatma

1. **Demo_V3.cmd**: Pico olmadan arayüz ve hareket simülasyonu.
2. **Baslat_V3.cmd**: Gerçek Pico bağlantısı; program açıldıktan sonra COM portunu seçip Bağlan düğmesine basın.
3. Yeni bilgisayarda Python 3.10+ (Tcl/Tk ve Python Launcher dahil) gerekir. Başlatıcı ilk kullanımda Kurulum.ps1 üzerinden sanal ortamı ve pyserial'ı kurar. Bu bilgisayarda ortam hazırlanmıştır.
4. Elle kurulum/test:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Kurulum.ps1
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Kurulum için ilk bağımlılık indirmesinde internet gerekir. Çalışmada internet gerekmez. V3 ayarları `%LOCALAPPDATA%\PicoXYZ_V3\settings.json` içinde saklanır. İlk açılışta V2'nin kalibrasyonu varsa salt okunur biçimde alınır; yeni makine sınırları uygulanır. V2 dosyaları/ayarları değiştirilmez. Konum/sıfır durumu saklanmaz.

## Pico'ya V3 yükleme — iki dosya

V3, yeni çok eksenli firmware gerektirir. Yalnız PC programını değiştirmek yeterli değildir. Pico'ya **firmware/main.py ve firmware/controller.py** dosyalarının ikisini de kök dizine yükleyin.

Mevcut V2 firmware'i Ctrl+C'yi kapattığından Thonny cihazı meşgul görebilir. Bakım modu:

1. Motor programını ve Thonny'yi kapatın. Motor sürücülerinin enerjisini kesin, Pico USB'sini çıkarın.
2. **GP15 (fiziksel bacak 20)** ile **GND (örneğin bacak 18)** arasına geçici köprü takın.
3. USB'yi takın, Thonny'yi açıp Pico portunu seçin. Bakım modunda hareket/heartbeat döngüsü çalışmaz.
4. Önce **controller.py**, sonra **main.py** dosyasını **Raspberry Pi Pico'ya** kaydedin.
5. USB'yi çıkarın, köprüyü kaldırın, USB'yi yeniden takın. Thonny'yi kapatın ve Baslat_V3.cmd açın.
6. Bağlanınca **V3 çizim firmware doğrulandı** mesajını görün. Eski firmware kabul edilmez.

Yeni karta önce [Pico 2 için resmî MicroPython ARM UF2](https://micropython.org/download/RPI_PICO2/) yüklenmelidir. Kod v1.26+ API'lerini kullanır. BOOTSEL/yeniden firmware yükleme motor komutu değildir. Kartta başka değerli dosyalar varsa yüklemeden önce yedekleyin.

GPIO bağlantıları değişmedi: X STEP=2 DIR=3; Y STEP=4 DIR=5; Z STEP=6 DIR=7. Bunlar GPIO numarasıdır. Pico motor sürücüsüne lojik sinyal verir; motoru doğrudan beslemez. 24 V sensörler bağlı değildir ve GPIO'ya doğrudan bağlanmamalıdır. ENA/güç kesme çıkışı yoktur. Sürücü giriş seviyesi ve minimum darbe genişliği kendi veri sayfasıyla doğrulanmalıdır.

## İlk referans ve kalibrasyon

Home sensörü yoktur. Fiziksel referans noktaları kullanıcı tarafından belirlenir. Motor arayüzündeki Home yapıldı varsay / Sıfırla, mevcut konumu 0 kabul eder; ekseni hareket ettirmez.

- X'i önceki makine sıfırınız olan tablanın en dış konumunda, Y'yi sol referansta, Z'yi üst referansta sıfırlayın.
- Her bağlantıda/firmware yüklemesinde yeniden sıfır gerekir. Yanlış noktada sıfır tanımlamak çizim yerini de kaydırır.
- `pulse/rev`: mikrostep dahil bir motor turundaki darbe sayısı. `mm/rev`: bir motor turundaki doğrusal mesafe. V2 hesabı korunmuştur.
- Kalibrasyon Uygula işlemi o eksenin sıfırını siler. Sonrasında tekrar sıfırlayın.
- V3'te çalışma sınırları açıktır; sıfırsız jog/tam tur dahil hareket yapılmaz. Sürücü yönünü önce güvenli küçük hareketle doğrulayın. X/Y/Z hareketleri tanımlanan fiziksel aralıkları aşamaz. Daha dar üst sınır girilebilir, fiziksel üst sınır büyütülemez.

## Çizim

1. Çizim sekmesinde **Çizgi** seçip kâğıt alanında basılı tutarak sürükleyin; bırakınca bir düz çizgi eklenir. Tekrarlayarak birden fazla çizgi çizin.
2. **Serbest çizim**, sürüklenen yolu yaklaşık 1 mm aralıkla noktalar. Her parça ayrı S eğrisiyle başlar/biter; V3 kesintisiz CNC köşe geçişi yapmaz. Çok noktalı çizimler bu nedenle daha yavaştır.
3. Son çizgiyi sil, Temizle, Kaydet ve Aç seçenekleri vardır. JSON çizim dosyası kâğıt boyunu ve hizasını da saklar. `ornek_cizim.json` örneği yüklenebilir.
4. Z alanları **70 geçiş / 100 çizim** olarak hazırdır; yüzey değişirse ölçüp güncelleyin. Z hızı ile XY çizim/geçiş hızları ayrıdır; birim mm/s.
5. X/Y/Z sıfırları tanımlı ve hareket izni açıkken önce **Havada dene** kullanın. Bu modda Z hiçbir aşamada çizim konumuna inmez; bütün XY yolu geçiş Z değerinde izlenir.
6. Yön ve hizalama doğruysa **Çizimi çalıştır** seçin. Her çizgi için sıra: Z70'e git → XY başlangıcına git → Z100'e in → çizgiyi koordineli XY ile izle → Z70'e dön. Son durumda Z geçiş konumunda kalır; X/Y kendiliğinden sıfıra dönmez.

Hareket sırasında çizim, ayarlar ve manuel komutlar kilitlenir. Yalnız bir iş/komut hareket bitimini bekler; sonraki hareket ancak doğru `done` mesajıyla gönderilir. Sıfır mesafeler de doğru biçimde atlanır. Bir çizimde en fazla 10000 nokta kabul edilir.

## Duruş ve kesinti

- **Yumuşak duruş**: çalışan hareketi S eğrisiyle bitirir, kalan çizim kuyruğunu iptal eder. Sayılan koordinat korunur; hareket izni kapanır. Çizim otomatik sürmez.
- **ACİL STOP / Esc**: darbe üretimi hemen kesilir, etkilenen eksenlerin konumu belirsiz olur. Çizim kuyruğu iptal edilir.
- USB kopması, uygulamanın kapanması veya heartbeat kaybında hareket durur. Yeniden bağlanınca çizim devam ettirilmez. Z otomatik kaldırılmaz; kesintiden sonra hangi konumda kaldığını operatör kontrol etmelidir.
- Yazılım STOP motor gücünü/torkunu kesmez. Bağımsız fiziksel acil durdurma gerekir.

Kalkış/duruş S eğrisi varsayılan 150/150 ms'dir. Her eksende değiştirilebilir. XY çiziminde iki eksenin daha uzun rampa süresi kullanılır. Kısa çizgilerde tepe hız düşer. Önceki yazılımsal hız sınırları eklenmedi; gerçek hız sürücü, mekanik ve PIO zamanlamasıyla sınırlıdır.

## Firmware'in çalışma biçimi ve sınırları

X/Y, önce birini sonra diğerini çalıştırmak yerine ortak yol profiliyle ilerler. Tam sayı darbe paylaştırması blok sonlarında doğru eksen konumlarını verir. PIO0 SM0/1/2 STEP üretir; SM3 ortak donanımsal bariyerdir. Her blokta eksenlerin darbe sayısı farklı olsa da toplam saat çevrimi aynıdır. Veri geç gelirse tek eksen öne kaçmak yerine birlikte beklerler. PIO0'ın dört SM'i ve 27 komutluk program belleği bu firmware'e ayrılmıştır; ek PIO0 kullanıcılarıyla birleştirmeyin. Ek GPIO/sensör eklenmemiştir.

Yol yaklaşık 5 ms'lik sabit-periyot darbe bloklarıyla uygulanır. Blok uçları tam sayılı adımlara yuvarlanır; blok içinde periyot yuvarlaması ve uçta bekleme çok küçük yol/hız hataları oluşturabilir. Endüstriyel CNC hassasiyeti veya fiziksel tam konum garantisi verilmez. Mekanik boşluk/adım kaçırma ölçülmez. Gerçek çizgi düzgünlüğü ve ölçüler motor üzerinde doğrulanmalıdır.

STEP yüksekliği 5 PIO çevrimi, DIR setup/hold en az 20 µs'dir. Yüksek hızda PIO saati artınca STEP süresi kısalır; sürücü uyumu kontrol edilmelidir. Heartbeat 200 ms, firmware timeout 800 ms, blokaj watchdog'u 2000 ms'dir. USB tamponları ve zamanlayıcı gecikmesi ek süre doğurabilir. PIO bariyerinde veri beklemek de hız profilini geciktirebilir. 10 milyon darbe/komut sayacı ve fiziksel çalışma sınırları devam eder; bunlar hız limiti değildir.

## Donanım kabul testi

Önce sürücü enerjisizken veya mekanik güvenli halde test edin:

1. Açılış/bağlantı/izin işlemleri hareket üretmemeli.
2. Küçük manuel hareketlerde X yalnız tablayı, Y kafayı sağa/sola, Z aşağı/yukarı oynatmalı. Birimleri ve yönü doğrulayın.
3. Kafa dış kenar üstündeyken X göstergesi 170 olmalı. Kâğıt X0 ve X155 noktaları havada sırasıyla makine X170 ve X15'e gitmeli. Gerekirse hizalama ve kâğıt boyunu düzeltin.
4. Z70'te tam örneği havada izleyin; tüm yol tabla üstünde ve uç yüzeyden uzakta kalmalı.
5. Mantık analizörüyle farklı eğimli XY çizgilerinde eksen darbe sayılarını, blok başlangıç/bitiş senkronunu ve sürücü minimum darbe genişliğini doğrulayın. Çok yüksek hızları ancak bu ölçümlerden sonra değerlendirin.
6. Çizimin her aşamasında yumuşak duruş, acil STOP ve ayrı denemede USB kopmasını kontrol edin. Sonraki komut gönderilmemeli; yeniden bağlanınca otomatik çizim olmamalı.
7. Sonra düşük hızla Z100'de küçük ve asimetrik bir L çizip yönü, ölçüyü ve hizayı ölçün. Uygun kalem baskısını operatör ayarlamalıdır; temas/kuvvet sensörü yoktur.

**Gerçek Pico/motor/kalem üzerinde V3 çizimi yapılmadı.** Otomatik test, PIO döngü modeli ve resmî MicroPython assembler kontrolü hakkında `TEST_RAPORU.md` dosyasına bakın. Protokol: `PROTOKOL.md`.
