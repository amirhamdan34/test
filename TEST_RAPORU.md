# Pico Camera doğrulama kaydı

## Auto 2.8.1 — Zigzag yerine iki seviyeli dikdörtgen

Ek çentik altı zigzag noktaları kaldırıldı. Birinci kapalı tur (%8–92 genişlik, %5–9,5 yükseklik), ardından aynı yandan biraz daha aşağı kaydırılmış ikinci kapalı tur (%8–92, %8–12,5) yürütülür. Her tur yalnız dört kenar/beş nokta içerir. Ana desen, merkez başlangıcı/400 ms temas, son noktada Z kaldırma ve X=0 dönüşü korunur. İki tur arasında Z kaldırılmaz.

42 görüntü/akış testi, filtre açık dikdörtgen rotasının tek Z temasıyla tamamlanması ve merkezden kalan nokta tekrarına ilişkin iki arayüz/hareket testi geçti. İki turun kapalı/dört kenarlı olduğu, ikinci turun aşağıda kaldığı, sınırlar, merkez başlangıcı ve dikdörtgen ucunda bitiş doğrulandı. Simülasyon son durumu X=0 / Z=70 ve bir tamamlanan iştir. `compileall` ve ZIP/CRC/hash kontrolü geçti. Gerçek kamera/COM/motor kullanılmadı; firmware değiştirilmedi. 2.7'nin 146 kaynak dosyası ve arşivi aynı hash'lerle korunur. Dağıtım `PicoCamera_Auto_2_8_1.zip`.

## Auto 2.8 — Sıra bağımsız ekran hizmeti / 2.7 koruma

**243 testlik tam çalıştırma geçti** (78,093 saniye). Son eklenen/düzenlenen ekran modu kontrolleriyle 10 ilgili arayüz testi ayrıca geçti (10,806 saniye); 15 bağımsız ekran hizmeti/ayar taşıma testi geçti. `compileall`, ZIP/CRC ve paket içeriği hash kontrolü geçti. Gerçek referansları LCD → flaş → Begin → kamera bekleme → Proximity → Glass → üçlü kamera → ses → beyaz → titreşim → dokunmatik gibi karışık sırada işleyen çevrimdışı demo geçti. Simülatörde gerçek PC iş kuyruğu/Controller ile LCD işi ve X=0/yenileme tamamlandıktan sonra sıradaki eski aşamaları beklemeden flaş işi başladı.

ScreenFlow sabit bir sonraki aşama beklemez. Beş güncel, art arda tanınan kareden görünen sayfanın işlemini seçer. Aynı sayfa değişmeden kalırsa tekrar tıklamaz; kayıt döngüsü/düğme durumu değişimi veya manuel yeniden işlem izni yeni işe izin verir. Üçlü kamera tek iş, değişmiş kalan aktif onaylar, merkezden dokunmatik/tek zigzag/yerinde Z kaldırma korunur. Dokunmatik tekrar sınırı dolunca bütün hizmet kapanmaz; başka sayfalar izlenir. Fiziksel buton/fotoğraf/Please Wait sayfalarında beklenir. Ses onay sayısından sonra hizmet otomatik kapanmaz. Tanınmayan sayfada global sıra zaman aşımı yoktur; hareket zaman aşımı, bağlantı/izin kaybı, STOP ve kullanıcı sonlandırması korunur.

Parlaklık testinin yerel kararma/beyazlaşma gözlemi sırasında yanlışlıkla siyah LCD dokunuşu gönderilmez. Başka bilinen sayfa görünürse bu yerel gözlem bırakılıp görünen sayfa işlenir. Hedef/öğretim eksikliği halinde hiçbir hareket başlatılmadan uyarı ve kontrollü yeniden deneme yapılır; sonraki farklı sayfa çalışabilir. Proximity çizgisi/Z eksikliği, LCD gibi ilgisiz sayfalardan başlamayı engellemez. Kamera sayfasındaki isteğe bağlı düğme durum bilgisinin alınamaması tüm hizmeti kapatmaz. Ham/kararsız/eski/meşgul kareler iş başlatamaz. Tekrarlama, skip, pause ve hareket sırasında geçiş engelleri test edildi.

2.7 ayrı orijinal klasörde, aynı SHA-256 değerli arşivi ve koruma kaydıyla korunur. Çalışan sürüm kaynak/ayar arşivi `PicoCamera_2_7_CALISAN_SURUM_2026-11-26.zip`, ayrı JSON ayar yedeği de oluşturuldu. 146 kaynak dosyası orijinal manifest ile doğrulandı. 1.7'nin 45 dosyası/arşivi de değişmedi. 2.8 ilk açılışta yalnız eksik ayar dosyalarını kendi PicoCameraAuto_2_8 klasörüne kopyalar; mevcut yeni dosyaları veya 2.7 dosyalarını değiştirmediği test edildi. Sıralı (2.7) seçeneği yeni klasörde de korunur; varsayılan Ekrana göre modudur.

Firmware dosyaları aynıdır; yükleme gerekmez. Gerçek COM/kamera/motor çalıştırılmadı. Kalite değerlendirmesi eklenmedi; görüntü tanıma ve fiziksel temas başarısı garanti edilmez.

## Auto 2.7 — Konumdan bağımsız Proximity eli / otomatik siyah ekran geçişi

**42 görüntü/akış testi ve ilgili Proximity arayüz/hareket testi geçti.** Çevrimdışı tam akış demosu DONE sonucuna ulaştı; `compileall`, ZIP/CRC ve dosya hash doğrulaması geçti.

Proximity başlığı, yönerge ve el şekli ayrı değerlendirilir. El, telefon çiziminin içinde geniş arama alanında normal/aynalanmış şablonlarla aranır; sabit sağ/sol konumuna bağlı beden karşılaştırması kaldırıldı. Kullanıcının son alıntısında başlık yaklaşık 0,927, el 0,933, toplam 0,920 oldu. Elin üç farklı konuma taşındığı örnekler ve gerçek alıntı tanındı; el veya başlık yokken Proximity kabul edilmedi.

Begin bitiminden sonra Proximity beklenirken beş ardışık güncel siyah kare doğrulandığında sensör hareketi yapılmadan black adımı yürür. Sensör satırı Oto geçti, sonuç AUTO_ADVANCED/quality_evaluated=false olur. Tek kare, eski zaman damgası, Begin öncesindeki siyah ekran, araya başka sayfa girmesi ve duraklatma kontrolleri test edildi. Dört Proximity karesi arasına giren siyah karenin eski Proximity sayacını temizlemesi de doğrulandı. Siyah ekran kanıtı korunup normal siyah → beyaz hareketi çalışır; sensörün fiziksel kalite ölçümü iddia edilmez.

Gerçek kamera/COM/motor kullanılmadı. Firmware değiştirilmedi. Önceki 2.6.3 ZIP'i ve korunan 1.7 kaynakları korunur. Dağıtım `PicoCamera_Auto_2_7.zip`.

## Auto 2.6.3 — Tek zigzag ve son noktada Z kaldırma

Çentik altındaki ek geçiş sayısı iki yerine bir oldu. Zigzag sonundaki ekran merkezine dönüş noktası hem tam hem kalan-nokta rotasından kaldırıldı. Komut sırası son XY zigzag noktası → aynı XY'de Z geçiş yüksekliği → X=0'dır. İlk temasın merkezde olması ve 400 ms bekleme korunur.

36 görüntü/akış testi ve iki ilgili arayüz/hareket testi geçti. Tek zigzag, iki yönlü tekrar olmaması, merkez yerine zigzag ucunda bitiş ve Z kalkmadan X=0 dönüşü başlamaması kontrol edildi. Filtre açık simülasyonda bir temas/iş tamamlandı; son konum X=0 / Z=70 oldu. `compileall` geçti. Gerçek motor/COM kullanılmadı; firmware değiştirilmedi. Önceki sürüm arşivleri ve 1.7 korunur. Dağıtım `PicoCamera_Auto_2_6_3.zip`.

## Auto 2.6.2 — Merkez rotası ve çentik altında iki ek zigzag

Tam dokunmatik yürüyüşü merkez yakınındaki baloncuktan başlayacak şekilde döndürülür; ilk temas tam merkezde 400 ms bekler. Ana çerçeve/çapraz yürüyüşünden sonra aynı Z temasında, ekranın üst %5–17 bandına iki ek zigzag eklenir. İkinci geçiş ters yöndedir. Bu bantta algılanan baloncuk merkezleri iki geçişin de gerçek yol noktalarıdır; boşluklara 13 ek diş dağıtılır. Sonunda merkezde bitip Z kaldırılır ve X=0'a dönülür. Artık yalnız merkeze temas edip köşedeki ilk baloncuğa gitme/önizlemenin köşeden başlaması ayrımı yoktur. Kalan nokta tekrarları da merkezden ve en yakın kalan noktadan başlar, iki ek geçişi içerir.

**36 görüntü/akış testi ve 7 dokunmatik arayüz/hareket testi geçti.** İlgili sürekli Z teması ve filtreli çift zigzag simülasyonları ayrıca tekrar geçti. Filtre açıkken ana desen ve ek geçişler tek temasta tamamlandı, yalnız tek completed_jobs oluştu ve son durum X=0 / Z=70 oldu. İki zigzagda her seçilmiş üst baloncuğa gidildiği, yönlerin ters olduğu, çentik altı sınırlarının ve merkez başlangıcının korunduğu kontrol edildi. Köşe yayları bazı zigzaglarda ek örnekler ürettiğinden eski 'filtre her zaman nokta sayısını azaltır' varsayımı yerine merkez/uçlar ve Z sırası doğrulanır. `compileall` ve ZIP/hash doğrulaması geçti.

Firmware değiştirilmedi; gerçek motor, kamera veya COM açılmadı. 1.7 arşivi ve 45 kaynak dosyası korunur. Dağıtım: `PicoCamera_Auto_2_6_2.zip`. Bu paket, önceki merkez başlangıcı düzeltmesini de içerir; açık eski pencere kapatılıp başlığında 2.6.2 görülen program başlatılmalıdır.

## Auto 2.6 — Ekran dış sınırı, siyah çentik ve düşük benzerlik gösterimi

**215 testin tamamı geçti**, 114,029 saniye. `compileall` ve paket ZIP/CRC/dosya hash kontrolleri geçti.

Önceki bulucu yalnız ORB metin/ayrıntı eşleşmesine dayanıyordu. Parlaklık eşiği, telefon en-boy/alan kontrolü, parlak dikdörtgen dış sınırı ve kısa kenardaki koyu çentik eklendi. İlk kullanıcının beyaz ekran alıntısında ekran yaklaşık x=222–1048, y=199–596 bulundu; çentik çizgisi yaklaşık (1027,295)–(1030,468) olarak çıktı. Sağdaki küçük yanlış alan kabul edilmedi. Son Begin alıntısındaki eski yeşil çerçeve analizden dışlandı; gerçek ekran yeniden kırpılınca Begin eşleşmesi yaklaşık %91,4 oldu. Bu alıntılar ham kamera değil kullanıcı arayüz çizgilerini içeren ekran görüntüleridir.

Otomatik sekmesinde geçersiz/eksik alan varsa veya Begin beklerken görüntü tanınmıyorsa X=0 ve geçerli kalibrasyonda arka planda arama istenir. Bulunan sensör çizgisi çentiği kapsar; siyah cam altındaki sensörün tam yeri veya Z yüksekliği görüntüden ölçülmez. Z ve motor referansları korunur. Manuel öğretim sırasında otomatik arama durur. Eski belirteç/kamera/kalibrasyondan gelen sonuç uygulanmaz; hareket sırasında alan değiştirilmez.

Eklenen hedefli kontroller: iki kullanıcı alıntısında ekran/çentik/Begin hedefi; düz beyaz kâğıtta çentik uydurmama; küçük yanlış alanı reddetme; otomatik yeniden aramada motor komutu olmaması; Z/motor referanslarını koruyup sensör çizgisini alma; eski arama sonucunu atma; düşük %22 kamera tahminini gösterip kullanıcıyı yanıltmama. Tanınmayan sayfa artık sadece doğrulanmadı olarak gösterilir ve hareket başlatılmaz.

Firmware'in üç dosyası 2.5 ZIP'iyle SHA-256 olarak aynı. Yeniden firmware yüklenmez. Korunan 1.7 arşivi/45 dosya ve önceki 2.5 ZIP'i değişmedi. Gerçek kamera/COM/motor çalıştırılmadı. Dağıtım: `PicoCamera_Auto_2_6.zip`.

## Auto 2.5 — Üçlü kamera işi, açık mavi düğmeler, merkezden dokunmatik

**208 test geçti**, 125,084 saniye. Son merkez önizleme düzeltmesinden sonra ilgili merkez/tekrar testi ayrıca geçti (2,390 saniye). `compileall` geçti. Parlaklığı değişen ve sabit kalan çevrimdışı tam akış demoları DONE sonucuna ulaştı. Gerçek kamera, COM veya motor çalıştırılmadı.

Üç kamera onayı artık tek `camera_good_all` işi olur. Üç düğme alanı aynı karede tespit edilir ve aktif hedeflerin tamamı hareket başlamadan doğrulanır. Ardışık üç Z dokunuşu, arada Z kaldırma ve tek son X=0 dönüşü simülatörde tamamlandı; tek completed_jobs olayı oluştu. Üçüncü hedef geçersiz olduğunda hiçbir hareket gönderilmediği test edildi. Her temas 120 ms, temaslar arası Z yukarıda 200 ms PC beklemesi içerir; heartbeat akışı beklemede devam eder. Akış ancak tam iş ve yeni X=0 görüntüsü tamamlandığında flaşa geçer. Kamera onay kayıtları bu bitimden sonra yazılır; kalite değerlendirilmez.

Kamera sayfasındaki aktif düğmeler için sınırlı bölgelerde parlaklığa göre V eşiği ve açık camgöbeğini de içeren renk aralığı kullanılır. Önceden onaylanan kararmış/yazılı düğme yeniden basılmadan kalanlar tamamlanır. Kullanıcının iki ayrı son görüntüsünde [onaylı, aktif, aktif] ayrımı doğrulandı; orijinal sayfada ve %55/%80/%115 pozlamada üç aktif düğme bulundu. Alıntılar ham kamera değil arayüz çizgileri içeren test verileridir; kaynak/kırpma kaydı `assets/system_references/camera_batch_regressions.json` içindedir.

Dokunmatik ilk tarama ve kalan nokta tekrarı telefon ekranının geometrik merkezinden başlar. Z merkezde iner, 150 ms bekler, kalkmadan kalan yolu yürütür. İlk hedef ve önizleme merkez noktası kalibrasyon dönüşümüyle test edildi; köşede kalan noktalar olsa da başlangıç merkezde kaldı.

Firmware dosyaları önceki 2.4.2 ZIP'iyle SHA-256 olarak aynı; yeniden yükleme gerekmez. 1.7 arşivi/45 kaynak dosyası korunur; 2.4.2 arşivi korunur. Yeni dağıtım `PicoCamera_Auto_2_5.zip` dosyasıdır.

## Auto 2.4.2 — DroidCam ve siyah sonuç sayfası

**202 testin tamamı geçti**, 101,749 saniye. `compileall`, ZIP/CRC ve bütün dağıtım dosyalarının SHA-256 kontrolleri geçti. Üç firmware dosyasının hash'i 2.4.1 ile aynı; korunan 1.7 arşivi ve 45 kaynak dosyası değişmedi.

Kullanıcının 1902×731 arayüz ekran görüntüsündeki telefon alanı işaretlenip kırpılarak hata yeniden üretildi: siyah sonuç sayfası 21 yanlış Hough dairesiyle touch olarak sınıflanıyordu. Düzeltme sonrasında aynı kırpma glass olarak tanındı; Looks Good ve No ayrı çerçeveli düğme merkezlerinden alındı. Test kırpması arayüz çizgilerini de içerir; ham kamera verisi olarak değerlendirilmez. Kaynak hash'i/kırpma koordinatları `assets/system_references/glass_live_regression.json` içindedir.

Uzun dar parlak yazı gruplarının konumuna göre maskeleme, koyu sayfadaki iki geniş sonuç çerçevesi ve dokunmatik dairelerinin dört kenara dağılımı birlikte kullanılır. Tek bir daire sayısı artık dokunmatik sayfası için yeterli değildir. Canlı kamera görüntüsü değiştirilmez; yalnız analiz kopyası maskelenir. 27 görüntü/akış testi hedefli çalıştırmada geçti; eklenen dört kontrol canlı alıntı, farklı DroidCam sütunları, düz siyah üzerindeki yazı ve gerçek baloncuk deseninin korunmasıdır. Orijinal 21 sayfa, düşük çözünürlük/parlaklık, Please Wait ayrımı ve Begin yönü de bu testlerdedir.

Firmware değiştirilmedi. Gerçek motor veya COM portu çalıştırılmadı. Kalite değerlendirmesi eklenmedi. Önceki 2.4.1 ZIP'i ve korunan 1.7 kaynakları korunur.

## Auto 2.4.1 — Aşama atlama/seçme

Doğrulama: 198 testlik tam çalıştırmada 197 test geçti; eski arayüz testindeki 14 satır beklentisi yeni ses kayıt satırı nedeniyle 15 olarak güncellendi ve ilgili test yeniden çalıştırılarak geçti. Çalışan PC/firmware kodunda bu kontrol sonrasında değişiklik yapılmadı. `compileall` ve dağıtım ZIP/hash kontrolleri geçti.

Bu aşamayı atla ve sağ tık/Buraya atla eklendi. İleri/geri geçişler `results.navigation` içinde tutulur; atlanan satırlar Atlandı görünür. Seçim motor hareketi göndermez; yeni aşama güncel ekranda doğrulanınca işlem yapılır. Motor/iş kuyruğu, dönüş veya yenileme meşgulken geçiş reddedilir. Başlamamış akışta sağ tık seçimi normal başlangıç doğrulamalarından sonra seçilen aşamayı açar. Eski analiz belirteci/kare birikimi iptal edilir; yeniden girilen kamera/ses aşamalarının sayaçları sıfırlanır. Son kayıt aşamasını atlamak akışı bitirir.

Yeni hedefli testler geçti: aşama atlama ve kayıt, yanlış sayfada hareket göndermeden bekleme, kamera onayını ilk satırdan tekrar etme, geri geçiş, son aşamayı atlama, hareket sırasında geçiş reddi, kalan baloncuk aşamasını atlama, doğru sağ tık satırını kullanma, kapalı akıştan geçerli aşamada başlama, çalışan kuyruğu koruma. Firmware dosyaları 2.4 ZIP'iyle SHA-256 olarak aynı; fiziksel makine çalıştırılmadı. Önceki 2.4 arşivi korunur.

## Auto 2.4 — 26 Kasım 2026

**189 test geçti**, 85,442 saniye (`python -m unittest discover -s tests -q`). `compileall` geçti. Parlaklığı değişen ve sabit kalan iki çevrimdışı tam akış demosu DONE sonucuna ulaştı. COM portu/kamera/motor açılmadı.

Begin hatası gerçek kaynak üzerinde yeniden üretildi: köşe sırası 90/180/270 derece kaydığında menü beyaz ekran sanılabiliyordu. Dört köşe sırası arka planda denenir; menü referanslarıyla doğrulanan sıra hem ekran okuması hem `crop_to_raw` hedef dönüşümünde kullanılır. Dört sırada Begin hedefi aynı ham görüntü noktasına geldi: yaklaşık (824,5; 359,3). Mavi düğme taşıyan menü beyaz ekran kabul edilmez. Sabit doku/maskeler önbelleğe alınarak ölçülen tek-kare analiz süresi yaklaşık 0,13 saniyeden 0,06 saniyeye indi; bu süre makine yüküne bağlıdır.

Kullanıcının 21 orijinal kaynağı paketle SHA-256 üzerinden 21/21 eşleşti. Referans kırpmaları yeniden üretildi; hepsi doğru sınıflandırıldı. 640 piksel genişlik ve %80 parlaklıkta 21 sayfanın tamamı doğru tanındı. Bu denemede bulunan Please Wait / Both Sound Good karışması, düğme yazısının gri tonlu ve kenar eşleşmesi birlikte kullanılarak giderildi. Kalite değerlendirmesi eklenmedi. Tekrarlanabilir kaynak hash'leri ve sınıflandırma kaydı: `assets/system_references/validation_2_4.json`; araç: `tools/check_screen_recognition.py`.

Akışı sonlandır: beklerken hareket komutu göndermez; hareket sırasında iş kuyruğunu temizleyip mevcut firmware'in soft_stop komutunu kullanır. Gelecek otomatik adımlar ve eski analiz sonuçları iptal edilir. Sonrasında başlayan manuel işlerin yanlışlıkla otomatik STOP alması da engellendi. Mevcut Acil STOP/Esc korunur. Görülen sayfa artık genişleyen kameranın üstünde görünür.

Firmware'in üç dosyası önceki 2.3.1 ZIP'iyle SHA-256 olarak aynı kaldı; yükleme gerekmez. 1.7 arşivi ve korunan 45 kaynak dosyası değişmedi. Önceki 2.3.1 ZIP'i korunur. Yeni dağıtım: `PicoCamera_Auto_2_4.zip`. Gerçek makinede temas/son konum doğruluğu bu hazırlık sırasında ölçülmedi.

## Auto 2.3.1 — Başlatma uyarısı

Ekran görüntüsü ve yerel kayıt incelemesinde sensör Z=1 mm, geçiş Z=30 mm bulundu. Bu kombinasyon mevcut doğrulamada reddedilir; hata metni büyüyen görüntünün altında görünmez kalabiliyordu. Durum metni artık genişleyen kameradan önce ayrılan üst satırdadır; başlatma hatası iki Z değerini, düzeltilecek bölümü ve ana günlüğü kullanır. Kayıtlı makine/sensör değerleri değiştirilmedi.

43 kamera/arayüz testi geçti (69,340 saniye). Üç yeni başlangıç testi: hatalı Z ile hiç komut gönderilmemesi/değerin korunması; kamera hatasının günlükte görünmesi; geçerli başlangıcın hareket göndermeden algılama akışına geçmesi. Son renk/satır kaydırma değişiminden sonra bu üç test ayrıca tekrar geçti. `compileall` geçti. Üç firmware dosyasının SHA-256 değerleri 2.3 ZIP'iyle aynı: yeniden firmware yüklemek gerekmiyor. 2.3 arşivi korunur; dağıtım 2.3.1 olarak hazırlanır.

## Auto 2.3 — 23 Kasım 2026

**179 test geçti** — `python -m unittest discover -s tests -q`, 71,458 saniye. `compileall` kontrolü geçti. Dağıtım ZIP'i CRC ve bütün paket dosyalarının SHA-256 değerleriyle doğrulandı. 1.7 arşivinin SHA-256 değeri ve koruma kaydındaki 45 kaynak dosyasının hash'leri aynı kaldı. Önceki 2.2 ZIP yedeğine mevcut Auto PC JSON ayarlarının kopyaları da eklendi.

Yeni `firmware/path_motion.py`: tamponlu XY yol, quintic hız geçişleri, ileri/geri hız erişilebilirliği, viraj yavaşlatma, kesin puls uçları ve işaretli konum sayaçları. PC çizim/kaydırma işlerini begin/chunk/run olarak yükler; Z ve yaklaşma sınırları korunur. Firmware kimliği 2.3-PATH, protokol 5. Kaynak yedeği `PicoCamera_Auto_2_2_FirmwareOncesi.zip`.

Yeni testler: sık düz yolda sıfırlanmayan ara hız; köşe yavaşlaması/geri dönüş duruşu; monoton konum/ivme sınırı; farklı kalibrasyon ve kapalı yolda tam işaretli darbeler; gerçek PIOEngine sınıfının taklit FIFO'larda ters yönler ve soft-stop sayaçları; eksik/geçersiz yüklemeyi silme; hareket öncesi bütün yolu doğrulama; heartbeat kopması; ACK ile yükleme, done ile hareket bitimi; 512 nokta tampon/8 nokta ileti ve 1024 bayt sınırı; 1e300 hız isteğinin yazılımsal hız engeli oluşturmadan donanım saatine uyarlanması.

PIO çevrim modeli DIR değişiminin önceki son STEP düşüşünden sonra ve sonraki yükselişten en az 20 µs önce olduğunu kontrol eder. MicroPython **v1.27.0 resmî rp2.py assembler** ile iki PIO programı ayrıca derlendi: eksen **25**, bariyer **6**, toplam **31/32** komut. [Assembler kaynağı](https://github.com/micropython/micropython/blob/v1.27.0/ports/rp2/modules/rp2.py). İsteğe bağlı tekrar: `python tools/verify_pio_assembler.py indirilen_rp2.py`.

Firmware derleme kontrolü donanım sürüşü değildir. Gerçek Pico'ya dosya yüklenmedi; COM, motor, kamera veya temas denemesi yapılmadı. Mekanik titreşim/adım kaybının bittiği doğrulanmadı. İlk fiziksel deneme `AKICI_HAREKET_2_3.md` içindedir. Aşağıdaki eski raporlar kendi sürümlerinin tarihsel kayıtlarıdır.

20 Kasım 2026. Windows, CPython 3.10, NumPy 2.2.6, OpenCV 4.14.0.94, Pillow 12.3.0, pyserial 3.5.

**71 otomatik test geçti.** Simülatörde elle öğretilen referansların da demo olarak işaretlenmesi ve yeni fotoğrafın gerçek referansları koruyup görüntü işaretlerini temizlemesi ayrıca doğrulandı.

Kamera/geometri testleri: dört kenarı birbirine eşit olmayan gerçek referans verisi; farklı perspektif, görüntü çözünürlüğü ve yansıma; X'in ikinci kez terslenmemesi; Z70→XY→Z100→Z70 sırası; havada deneme; açık alan dışı izin; fiziksel motor sınırı; çakışan/çapraz referanslar; nominal mesafe farkının yalnız bilgi olarak raporlanması; dosyada kalıcı motor/kamera/Z ayarları; geçersiz kaydın eski dosyayı bozmaması; değişen motor kalibrasyonu ve geçersiz sayılar.

Kamera sürücü testleri gerçek Windows kamerasını açmadan VideoCapture taklidiyle yapıldı: arka planda okuma, BGR→RGB, kamera kapanışı, açılma hatası bildirimi. Gerçek DroidCam ve Windows izin akışı test edilmedi.

Tk paneli ve gerçek kontrol/simülasyon sınıfları birlikte çalıştırıldı. Tıkla ve dokun modunda tam bir işin XY hedefi doğru hesaplayıp Z ile iniş/çıkışı tamamlaması, meşgulken ikinci tıklamanın kuyruğa alınmaması, STOP sonrası XY/inişin gönderilmemesi, yeni görüntünün kalibrasyonu geçersiz kılması ve demo verilerinin gerçek bağlantıya ulaşamaması kontrol edildi. Gerçek COM portu açılmadı.

V3'ün 52 motor/çizim/seri/PIO testi de yeni klasörde çalıştırıldı. Firmware dosyaları V3 ile aynıdır. Önceki V3 raporu V3_TEST_RAPORU.md dosyasında korunmuştur.

**Son masaüstü görsel kontrolü tamamlanmadı: Windows kilitliydi.** Ekran kilidini aşma girişimi yapılmadı. Arayüz nesneleri/geri çağrıları Tk otomatik testlerinde çalıştı; bu, görsel yerleşimin bütün ekran ölçeklerinde doğrulandığı anlamına gelmez.

**Gerçek motor/kamera/fikstür/temas doğruluğu ölçülmedi.** Dört noktanın tam eşleşmesi, lens bozulması veya farklı yükseklikteki hedefler için doğruluk kanıtı değildir. İlk fiziksel işte ayrı bir kontrol noktası ve havada deneme gerekir. 3B/mercek bozulması telafisi ve kuvvet sensörü bu sürümde yoktur.

## 1.1: Öğretilen noktaların kabulü

Nominal uzunluklardan 20 mm üzerinde fark içeren dört noktanın kaydedilip yeniden yüklenmesi, bu gerçek koordinatlarla homografi kurulması ve hedef hareketinin oluşturulması doğrulandı. Tk panelinde büyük mesafe farkına rağmen eşleştirme başarılıdır; tolerans alanı yoktur. Eski profil tolerance alanı yok sayılır. Toplam 71 test geçti. Firmware değiştirilmedi.

## 1.2 — 23 Kasım 2026

**81 otomatik test geçti** (`.venv\Scripts\python.exe -m unittest discover -s tests -q`). Önceki 71 test korunmuştur.

Ek doğrulamalar: dokunma sonrası Z kaldırılmadan X=0 dönüşünün başlamaması; kaydırmada başlangıçtan bitişe temasın sürmesi; havada kaydırma; geçersiz bitişin hareket öncesi reddi; eski profillere yeni varsayılanların eklenmesi; Tk fare sürüklemesinden tam kaydırma işi; son X=0/Y bitiş/Z geçiş konumları; bekleme süresinden eski karenin reddi ve yeni kareyle eşleştirmenin korunması; eski kare zaman aşımında hareketin engellenmesi; dönüş sırasında STOP sonrası otomatik devam olmaması; X=0 dışında kurulmuş eşleştirmenin yeni karede yeniden kullanılmaması.

Kamera testlerinde sanal kare/zaman kaynağı ve motor simülatörü kullanıldı. Gerçek kamera, COM portu ve motorlar çalıştırılmadı. Firmware V3 ile aynıdır. Gerçek cihazdaki DroidCam gecikmesi, temas ve kaydırma doğruluğu fiziksel denemeyle kontrol edilmelidir.

## 1.3 — 23 Kasım 2026

**88 otomatik test geçti** (`.venv\Scripts\python.exe -m unittest discover -s tests -q`).

Yeni kontroller: 0/0, 0/150 ve 150/0 profillerinde son konum, monoton yol, sonlu hız/türevler ve kesin darbe adedi; gerçek PIOEngine sınıfının FIFO/register benzetiminde aynı seçeneklerle koordineli 1600 X / 937 Y darbesi; planlı duruş rampası kapalıyken soft-stop fren profili; sabit eksenin kapalı rampasının hareket eden diğer ekseni etkilememesi; çapraz harekette kapalı rampanın ortak profile uygulanması; kamera X rampası kapalıyken yaklaşma rampsız/Z rampalı/son X=0 dönüşü rampalı; normal kalkış/duruşun bağımsız anahtarları ve süreyi koruyarak yeniden açılması; kalıcı kamera anahtarları ve eski profillerin uyumlu varsayılanları.

Komut rampa ayarlarının kalibrasyon varsayılanlarını değiştirmediği kontrol edildi. Sıfır artık geçerli rampa süresidir; negatif ve 60000 üstü değerler reddedilir. Yeni firmware kimliği PicoCamera-1.3-RAMPS; eski firmware açıklamalı reddedilir. Önceki sürümlerdeki “firmware aynı” bilgisi 1.3 için geçerli değildir.

Gerçek Pico yüklemesi, motor ve kamera ile fiziksel doğrulama yapılmadı. Donanıma otomatik bağlanılmadı ve hareket komutu gönderilmedi.

## 1.4 — 23 Kasım 2026

**100 otomatik test geçti.** Önceki testler korunarak tıklama testi fare bırakma akışına uyarlandı.

Yeni kapsam: fare basıldığında motorun başlamaması, aynı otomatik modda küçük titreşimli tek tıklama ve sürükleme ayrımı, kıvrımlı/kapalı yolun bütün köşelerinin korunması, yolun görüntüden çıkıp geri gelmesinin hareket başlatmaması, bütün yol noktalarının önceden sınır kontrolü, Z'nin yol boyunca aşağıda kalması, ekran ince ayarının nominal/gerçek XY öğretimi, doğrusal ve doğrusal olmayan çok noktalı düzeltme ve kalıcı kaydı, tek çizgideki geçersiz ince ayar geometrisi, 170 mm lens mesafesi ve 8 mm yüksekliğin merkez sabit %95,51 oranı, telafi kapatıldığında orijinal hedefe dönülmesi, Z değerlerinin yükseklik telafisinden etkilenmemesi, yükseklik değişiminde eski ince ayarın kullanılmaması.

1.3 firmware değiştirilmedi. Testler simülatör/Tk/sanal kamera ile çalıştı; gerçek motor, telefon, kamera veya fiziksel kenar hatası ölçülmedi. %95,51 düzeltme yakın dik kamera ve paralel yüzey varsayımına dayalı yaklaşık modeldir. Çok noktalı ince ayarın gerçek doğruluğu bağımsız kontrol noktalarıyla ölçülmelidir.

Ek test: 100 doğrusal fare olayı uç noktalarına indirgenirken köşeli kapalı halkanın köşe ve kapanışı korunur. Yol sadeleştirme toleransı 0,35 ekran pikselidir. Kamera işi sırasında PC komut takibi 10 ms aralıkla sürdürülür.

## 1.5 — 23 Kasım 2026

**106 otomatik test geçti.**

Ek kapsam: köşe/çevre sırası olmadan ve D iç bölgede olacak şekilde dört yüzey noktasından doğru dönüşüm; ortadaki E dahil beş noktanın hesaba katılması; E gerçek koordinatı değiştiğinde sonuç dönüşümünün değişmesi; E dahil kalıcı profil gidiş-dönüşü; E'nin yalnız görüntü veya yalnız makine tarafında eksik eşleşmesinin açıklanması; tek çizgideki çözülemeyen geometri; Tk panelinde E'nin gerçek XY kaydı → görüntü işareti → beşli eşleştirme → yalnız E'yi kaldırıp dörtlüye dönüş; referans noktalarının dışında fakat motor sınırları içindeki hedefin arayüzden kabulü. Önceki 100 test korundu.

Beş referans birlikte normalize DLT homografisine katılır; çakışan/tek çizgide olan veya yüzey içinde sonsuza giden dönüşüm oluşturan veriler matematiksel gerekçeyle reddedilir, uzunluk/hata toleransı uygulanmaz. Referanslar köşe varsayılmaz. PC'deki eski ABCD alanı kısıtı kaldırıldı; motor sınırları korunur. Firmware değişmedi. Fiziksel doğruluk ölçülmedi.

## 1.6 — 23 Kasım 2026

**114 otomatik test geçti.** Önceki canlı görünüm testi, kamera olmadan fotoğrafın kendiliğinden canlıya dönüşemeyeceğini doğrulayacak şekilde uyarlandı.

Ek kapsam: X=0 dönüşünden sonra farklı içerikte art arda üç yeni karenin başka tetikleme olmadan görüntülenmesi; X=0 dışında canlı videonun yenilenirken hedef göndermemesi ve X=0'a dönüşte cache'in yeniden kullanılması; hareket sürerken Canlı görüntüye dön düğmesinin işi/komut kuyruğunu değiştirmemesi; fare seçimi sırasında kareyi tutup hareket başladığında canlıya geçiş; görüntüyü durdurup devam ettirirken eşleştirmeyi koruma; ekranda etkin matris geçici kapalıyken sıfır değişiminin cache'i de temizlemesi; motor bağlantısı yokken kameranın görüntülenmesi; canlı akışta çözünürlük değişiminde eski eşleştirmenin kullanılmaması.

Kamera görüntü döngüsü 33 ms aralıkla çalışır. Yeni kareler zaman damgası üzerinden izlenir; gerçek kamera FPS'i, USB/DroidCam gecikmesi ve Windows'taki performans ölçülmedi. Fiziksel kamera, telefon ve motorlar açılmadı/çalıştırılmadı. Firmware aynı kaldı.

## 1.7 — 23 Kasım 2026

**116 otomatik test geçti.**

İki yeni arayüz testi: tam ekran görüntü tuvaline geçiş, 1800×950 görüntü alanında ekran → ham piksel → gerçek XY hedefinin korunması, normal tuvale geri dönüş ve matrisin değişmemesi; ayar panelini gizle/göster ile tam ekran geçişinin motor komutu göndermemesi ve yarım sürüklemenin çalıştırılmaması. Tam ekran test penceresi gösterilmeden Tk nesneleriyle kontrol edildi. Bu test fiziksel Windows tam ekran görünümünün görsel onayı değildir.

Program girişinde Windows zoomed pencere durumu kullanılır. Tam ekranda canlı görüntü/etkileşim aynı CameraPanel'e bağlıdır; Esc ve kırmızı düğme Acil STOP olarak kalır. Fiziksel kamera/motor çalıştırılmadı; firmware değiştirilmedi.

## Auto V2 — 23 Kasım 2026

**131 otomatik test geçti.** Önceki 1.7'nin 116 testi ve 15 yeni otomatik/görüntü/bekleme testi.

Kullanıcının gerçek Test_Baslangic / Proxsimity / LCD_Test / Glass .paint görüntüleri unci/defl rasterından PNG'ye aktarıldı; kaynaklar değiştirilmedi. Aktarım SHA kayıtları assets/auto_references/import_record.json içindedir. Kırmızı işaretler referanstan OpenCV inpaint ile çıkarılır. Siyah/beyaz JPEG sayfaları da doğrudan testte kullanıldı.

Yeni doğrulamalar: dört gerçek sayfanın birbirinden, siyah ve beyazdan ayrılması (Glass'ın siyah veya LCD sayılmaması dahil); Begin/Looks Good/No düğme merkezleri; gerçek başlangıç referansının yapay perspektifli kamera sahnesinde ORB+RANSAC ile bulunması ve kamera pikseline geri izdüşüm; boş görüntüde hedef üretilmemesi; siyah/beyaz tek renk referansları; kalıcı parlak/koyu/renkli kusur ve zamansal belirsizlik; beş güncel kare koşulu; sıralı akış; kusurda No ve belirsizlikte durma/isteğe bağlı No; yanlış sayfa/eski kare/meşgul hareket sırasında işlem gönderilmemesi; timeout ve iptal; Z yaklaşma/bekle/çekil/X=0 komut planı; gerçek düğme pikselinin makine homografisine aktarılması; hareket sürerken otomatik zaman aşımının kuyruğu ve motor simülatörünü durdurması; bekleme sırasında STOP olayının kuyruğu hemen iptal etmesi.

Çevrimdışı tools/demo_auto.py ve --kusur gösterimleri başarılı: GOOD akışı Looks Good, yapay kırmızı kusur No seçimiyle Glass sayfasında biter. Bu gösterimler COM veya kamera açmaz.

1.7 kaynakları çalışan-sürüm manifestine göre SHA256 ile yeniden karşılaştırıldı; değişmemiştir. Auto V2 firmware'i 1.7 ile aynı kalmıştır. Auto'nun ayarları ayrı klasördedir.

Gerçek telefon/kamera/Pico ile otomatik hareket doğrulanmadı. İlk fiziksel kullanım için telefon ekranı/sensör öğretimi ve sağlam kamera referansları gerekir. Görsel inceleme kamerada çözülebilen farklarla sınırlıdır; tek fiziksel ölü piksel sertifikası verilmez. Eşikler gerçek cihaz/ışık/fokus koşullarında doğrulanmalıdır. Fiziksel Windows yerleşimi gözle kontrol edilmedi; Tk nesneleri ve koordinat geri çağrıları otomatik test edildi.

## Auto 2.1 — 23 Kasım 2026

**152 otomatik test geçti.** Yeni 21 sistem kamera görüntüsü assets/system_references içinde aynen korunur; source_hashes.json kaynak hashlerini, manifest.json perspektif kırpmalarını içerir. A/B/C/D/E çizimleri çalışma alanı sınırı sayılmaz.

Yeni akış: Begin; gerçek sensör üzerinden sürekli çizgi; siyah/beyaz merkez tıklamaları; LCD ve siyah sonuçlarında değerlendirmesiz Looks Good; parlaklık artış/azalış kontrolü; fiziksel butonlarda pasif bekleme; Yes I feel it; fotoğraf çekiminde pasif bekleme; üç ayrı kamera Looks Good; Yes it's on; çerçeve ve X baloncuklarının Z aşağıda sürekli sürüklenmesi; Yes/Both Sound Good ve Please Wait beklemesi. Ses kayıtlarında aynı hazır kareye tekrar basılması yeni bekleme döngüsü/mikrofon durum değişimiyle engellenir.

21 gerçek referansın tamamı doğru tanındı; gerçek yatay Start görüntüsünde perspektif ve düğme izdüşümü test edildi. Brightness farklı pozlamalarda tanındı; artış+azalış/sabit parlaklık, fikstürle ortak pozlama telafisi ve tamamen kararma fazının kaydı test edildi. Gerçek baloncuk görüntüsünde 100'ün üzerinde aday ve çerçeve/X yolu oluşturuldu; touch_plan.png görsel planı içerir. Please Wait görüntüsünden olumlu düğme üretilmedi.

Otomatik ekranı büyük canlı tuval, telefon kırpma/büyütme, Akış/Öğretim/Hareket ayarları, doğrudan referans ve sensör çizgisi öğretimiyle yenilendi. Büyütülmüş/kırpılmış görüntünün ham piksel/makine eşleştirmesi, yanlışlıkla tıklamada motor başlatılmaması, Z/hızların test başındaki değerlerini koruması ve ayarların kamera/ramplarla kaydedilip yüklenmesi kontrol edildi. F11 tam ekran dönüşü aktif sekmenin tuvaline döner. Esc STOP olarak kalır.

İki çevrimdışı tam tablo gösterimi başarılı: değişen yapay parlaklıkta Brightness Looks Good, sabit seride No. İkisinde de siyah/beyaz kalite sonucu SKIPPED, diğer istenen onaylarda quality_evaluated:false yazılır; harici AI veya kalite sınıflandırması çağrılmaz.

GUI nesneleri ve çağrıları otomatik test edildi; gerçek Windows yerleşiminin gözle son onayı yapılmadı. Gerçek kamera/Pico/telefon üzerinde bu 14 adımlı otomatik hareket çalıştırılmadı. İlk fiziksel kullanımda sensör çizgisi/Z, pozlama koşulları ve baloncukların tamamının temizlenmesi doğrulanmalıdır. DONE yalnız hareket akışını belirtir; telefonun test başarısı/kalitesi olarak yorumlanmaz.

1.7 kaynağı çalışan-sürüm manifestindeki bütün hashlerle tekrar doğrulandı; değiştirilmedi. Firmware byte düzeyinde aynı kaldı.

## Auto 2.2 — PC yol filtresi — 23 Kasım 2026

**165 otomatik test geçti.** Önceki 152 test ve 13 yeni filtre/entegrasyon testi. Firmware ve onaylı 1.7 kaynakları hash ile yeniden karşılaştırıldı; değişmedi.

PC yolu önce gerçek makine mm koordinatına çevrilir, sonra yakın noktalar azaltılıp sık örneklenmiş keskin dönüşlere sınırlı dairesel fillet uygulanır. Uçlar, kapalı çizgi ve belirgin ileri–geri dönüşler korunur. Fare-piksel sadeleştirmesi de kollinear ileri–geri hareketi silmeyecek şekilde düzeltildi. XY hız alanları, Z/Wait adımları, ilk yaklaşma ve son X=0 aynıdır. Rampa anahtarları yeniden açılmadı ve hız üst sınırı eklenmedi.

Ölçülen geometri örnekleri: 1001 gürültülü düz çizgi noktası → 2; 1001 dairesel nokta → 33; 201 köşe örneği → 5. Gerçek baloncuk yolu ölçekli örneğinde 125 → 82 nokta. Yazılımsal 0,25 mm sapma testleri, ayna/sağ dönüş, çok küçük kapalı çizgi, yoğun kollinear ileri–geri hareket, kapalı daire, filtre kapalı özdeşlik, parametre/NaN doğrulaması, çizim Z kaldırmaları, kaydırma uçları, 1000 mm/s hız komutunun korunması ve eski profil varsayılanları test edildi. GUI kaydırmasında parça azaltımı ve X kamera rampası kapalı kalırken X=0 dönüşünün normal rampası korunması doğrulandı. Çalışma yükü zor yollarda sınırlandırılır; detay yanlış silinmek yerine korunur.

Filtre kapatılabilir. Varsayılan sapma 0,25 mm, istenen radius 1 mm, yakın nokta eşiği 1 mm. Kamera / çizim / Auto Hareket ortak ayarları path_filter.json dosyasında saklanır; profil ve Auto kaydı da bunu günceller. Eski programın çizim/hareket dosyaları ve firmware değiştirilmedi.

Önemli fiziksel sınır: mevcut firmware her line parçasında ayrı dur-kalk yapar. Bu çalışma gereksiz segmentleri azaltır ve geometriyi yuvarlar; kesintisiz junction hız planlaması sağlamaz. Bu nedenle gerçek titreşim veya adım kaçırmanın tamamen giderildiği iddia edilmez. Gerçek motorda filtreli yol denenmedi; gerçek sıfır, düşük hız/havada doğrulama ve ihtiyaca göre rampa ayarı gerekir. Sürekli hızla gerçek eğri interpolasyonu ayrıca firmware değişikliği gerektirir.
