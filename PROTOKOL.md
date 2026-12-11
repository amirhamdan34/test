# Pico Camera 2.3 USB protokolü — sürüm 5

Firmware kimliği `PicoCamera-2.3-PATH`, protokol **5**. Aşağıdaki tek hareket örneklerinde de hello için protocol=5 kullanılır. Önceki protokol 4 istemcileri kabul edilmez.

## Tamponlu XY yolu

`path_begin {count:1..512,speed:pozitif_mm_s,ramp_up_ms:0..60000,ramp_down_ms:0..60000}` tamponu açar. `path_chunk {points:[[makineX,makineY],...]}` her iletide 1..8 nokta ekler. `path_run` ancak beyan edilen bütün noktalar gelmişse ve makine izinli/sıfırlıysa başlatır. Her komut session ve yeni id ister. Yükleme sırasında hiçbir hareket yapılmaz. Üç eksenin sıfırı gerekir. Her nokta mevcut eksen sınırlarında olmalıdır; seri satırı 1024 bayt sınırı korunur.

Begin/chunk için ok yanıtı sonraki yükleme adımına geçiştir. Run için ok hareketin kabulüdür; bitim `done.move_id=path_run.id` ile gelir. Sıfır uzunlukta bütün yol DONE_ZERO_DISTANCE verir. Hatalı/eksik yükleme, STOP, soft_stop, yeni hello, timeout veya başka hareket/config/zero komutu tamponu siler. Ping/status tamponu korur. Busy sırasında yeni yol başlatılmaz.

Yolun tamamına ileri/geri erişilebilir hız planı uygulanır. Düz ara noktalarda sıfır hıza dönülmez; köşelerde eğrilik ve ivme ölçeğiyle yavaşlanır. Geri dönüşte sıfır hız gerekir. Parçalar quintic hız geçişi ve tam sayılı darbe paylaştırmasıyla yürütülür. Uç rampaları ayrı kapatılabilir; köşe planlaması aktiftir. Darbe frekansı için yeni yazılımsal üst sınır yoktur.

Aktif yol: `path:true,axes:[X,Y],starts,targets,target_x,target_y,requested_speed,id,phase`. Yumuşak duruş henüz tamponlanmamış parçaları iptal eder; yürütülmekte olan/beslenmiş blokların ardından mevcut parçanın sınırları içinde frenlenir. İmzalı tamamlanan XY darbeleri konuma eklenir. STOP sıfırı geçersiz kılar; otomatik devam yoktur.

PIO çerçevesi dört 32 bit sözcüktür: `DIR ve 20µs hazırlık sayacı`, `darbe sayısı`, `darbe gecikmesi`, `eşit süreli kuyruk`. STEP side-set, DIR out pinidir (SHIFT_RIGHT). Ortak PIO0 programları toplam 31/32 komut yeridir. Üç eksen ortak bariyerden çıkar; DIR yalnız önceki çerçeve bitince değişir. Boşalan tamponda bütün eksenler ortak bekler. PIO talimatları [MicroPython rp2 tanımına](https://docs.micropython.org/en/latest/library/rp2.html) göre derlenir.

## Tek hareket komutları

UTF-8 JSON nesnesi / LF satır sonu, USB CDC, PC tarafında 115200. Gelen satır en fazla 1024 bayt. Her oturumda artan tamsayı id; eski id STALE_ID alır ve komut yinelenmez. STOP oturum/id olmadan her zaman kabul edilir. Diğer komutlar session ister. 200 ms ping önerilir; 800 ms geçerli oturum komutu yoksa oturum kapanır.

```json
{"cmd":"hello","protocol":5,"session":"unique-session-123","id":1}
{"cmd":"config","session":"unique-session-123","id":2,"axis":"X","config":{"pulse_rev":1600,"mm_rev":8,"min_mm":0,"max_mm":235,"soft_limits":true,"invert_dir":false,"ramp_up_ms":150,"ramp_down_ms":150}}
{"cmd":"zero","session":"unique-session-123","id":3,"axis":"X"}
```

Y ve Z için de config/zero uygulanır. Fiziksel sınırlar X=0–235, Y=0–217, Z=0–110'dur. Her hareket öncesi ilgili eksen sıfırı tanımlı olmalıdır. Çizimde XYZ üçü de gerekir. config o eksenin sayacını/sıfırını siler. soft_limits her zaman true uygulanır. max_rate eski istemciden gelirse kullanılmaz; hızda yazılımsal sayısal üst sınır yoktur.

```json
{"cmd":"arm","session":"unique-session-123","id":8}
{"cmd":"abs","session":"unique-session-123","id":9,"axis":"Z","position":70,"speed":5}
{"cmd":"line","session":"unique-session-123","id":10,"x":150,"y":20,"speed":10,"ramp_up_ms":150,"ramp_down_ms":150}
```

`line.x/y` **makine motor koordinatıdır**, kâğıt koordinatı değildir. PC önce `makineX=dışKenarHizası−kâğıtX` dönüşümünü yapar. line hızı XY vektör boyunca mm/s'dir. Vektör uzunluğu gerçek kuantalanmış motor hedeflerinden hesaplanır. Hedefler ayrı eksenlerde sırayla uygulanmaz. Tam sayı darbe paylaştırması ortak S eğrisiyle yürütülür.

Komutlar:

| cmd | Alanlar | Etki |
|---|---|---|
| hello | protocol=5, session | Hareket durur, bütün sıfırlar silinir, izin kapanır |
| config | axis, config | Darbe/mm/yön/rampa/alt-üst sınırlar |
| zero | axis | Mevcut konumu 0 kabul eder |
| arm | — | Hareket izni |
| abs | axis, position, speed | Mutlak motor hedefi |
| jog | axis, distance, speed | İşaretli göreli mm |
| turn | axis, direction=±1, speed | Tam pulse/rev kadar darbe |
| line | x, y, speed | Koordineli mutlak XY |
| soft_stop | — | S eğrisiyle fren; izin kapanır |
| stop | — | Ani duruş; kesilen eksenlerin sıfırı geçersiz |
| ping/status | — | Durum/heartbeat |

Hareketler BUSY sırasında kuyruğa alınmaz; PC yalnız bir komut gönderip bitimi bekler. abs/jog/turn ve line isteğe bağlı ramp_up_ms/ramp_down_ms alır (0–60000 ms; 0 ilgili rampayı kapatır). Varsayılan 150. XY için aksi belirtilmezse iki eksenin daha uzun rampa süresi seçilir. Sıfır mesafe: ok:true, active:null, reason:DONE_ZERO_DISTANCE; ayrı done olayı yoktur.

Normal kabul yanıtı: `{id,ok:true,state}`. Bu bitim değildir. Bitim: `{event:"done",move_id,axis,state,reason:"DONE"}`. line için axis="XY" olur. Yumuşak bitim stopped/SOFT_STOPPED olayını verir; koordinatlar sayılan darbelerden güncellenir, homed korunur ve armed=false olur. Timeout session=null yapar, bütün sıfırları siler. STOP veya bağlantı kaybından sonra otomatik yeniden hareket yoktur.

State: `protocol:5`, `firmware:"PicoCamera-2.3-PATH"`, session, armed, reason, active ve axes. active line için vector:true, axes:[X,Y], starts/targets/signs, target_x/target_y, id ve phase içerir. Diğer hareketlerin target_mm alanı vardır. phase ACCEL/CRUISE/DECEL/BRAKING olabilir. Axis steps/mm sayaçları hareket tamamlanınca güncellenir; canlı fiziksel ölçüm değildir.

Başlıca hatalar: NO_SESSION, STALE_ID, PROTOCOL_MISMATCH, ZERO_REQUIRED, DISARMED, BUSY, NOT_CONFIGURED, SOFT_LIMIT, NUMBER_RANGE, POSITIVE_SPEED_REQUIRED, MOVE_TOO_LARGE. Komut reddedilince PC çizim kuyruğunu iptal etmelidir. Hata/STOP sonrası otomatik Z kaldırma eklenmemelidir.

Bütün hareket bitimi olayları seri isteğin hemen öncesinde oluşsa da gönderilir; PC aynı işin doğru move_id değerini bekler. Bir done olayının tekrarı sonraki adımı ilerletmez. Seri protokol kimlik doğrulama sağlamaz; COM port erişimi işletim sistemine dayanır.

PIO kaynakları: [RP2350 veri sayfası](https://pip-assets.raspberrypi.com/categories/1214-rp2350/documents/RP-008373-DS-2-rp2350-datasheet.pdf), [MicroPython StateMachine](https://docs.micropython.org/en/v1.26.0/library/rp2.StateMachine.html). PIO0 CTRL/IRQ ve SM0–3 V3'e ayrılmıştır. Bariyer, eksen programlarını her blokta ortak IRQ ile bırakır; eşit toplam çevrimli darbe/boş bekleme çerçeveleri eksenlerin blok sonunu eşit tutar. Python yetişmezse bariyerde ortak bekleme olabilir; hareket hassasiyeti gerçek kartta ölçülmelidir.

Komut içindeki rampa değerleri yalnız o hareket için geçerlidir; config varsayılanlarını değiştirmez. Firmware kimliği eski sürümlerden farklıdır; PC 2.3 eski firmware ile hareket başlatmaz.
