# V3 doğrulama kaydı

Tarih: 20 Kasım 2026. Ortam: Windows, CPython 3.10, Tk, pyserial 3.5.

## Sonuç

**52 otomatik test geçti.** Çalıştırma:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- Başlangıçta hareketsizlik, oturum/id tekrar koruması, config/zero/arm, jog/ABS/tam tur, sayı doğrulama ve bütün eksenler için yüksek hız isteğinin kabulü.
- X=0–235, Y=0–217, Z=0–110 aralıklarının kapatılamaması/aşılamaması.
- Kâğıt/tabla ters dönüşümü ve hizalama: kâğıt X0→makine X170, kâğıt X155→makine X15; Y değişmez. Dönüşümün geri dönüşü kontrol edildi.
- Z70 geçiş / Z100 çizim sırası, her çizgi arasında uç kaldırılması, havada denemede Z100'e hiç inilmemesi.
- Gerçek S eğrisi matematiği ve gerçek hareket kontrol sınıfıyla sanal saatte çok çizgili işin baştan sona çalışması; son durum Z70 ve doğru dönüştürülmüş XY hedefi.
- Yalnız doğru move_id olayında ilerleme; sıfır mesafe ACK'si; komut reddi, STOP, yumuşak fren, timeout ve kuyruk iptalinde otomatik devam olmaması.
- S eğrisi hız/ivme/jerk sürekliliği, kısa hareketlerin düşük tepe hızı, tam darbe sayısı, erken fren ve çalışma zarfı.
- Gerçek PIOEngine sınıfı sınırlı FIFO/register taklitleriyle çalıştırıldı: her eksen/yön, farklı oranlı XY darbeleri, eşit blok süreleri, vektör freninde iki eksenin doğru yeni sayacı ve bütün SM'lerin acil durması.
- Gerçek firmware kaynağından PIO talimatları okunup dört SM ortak IRQ döngüsü PC'de çevrim bazında modellendi. Üç eksenin aynı çevrimde blok başlatıp bitirmesi, sıfır darbeli eksen, 5 çevrim STEP yüksekliği ve geciken FIFO verisinin eksenleri ortak bariyerde tutması doğrulandı.
- pyserial loopback: parçalı satırlar, açılış metni, komut çerçevesi ve bağlantı/okuma hatası.
- Tk çizim paneli de sanal saatle uçtan uca çalıştırıldı; panelin gerçek başlatma düğmesi akışı, XY ofseti, rampa alanları, Z70 havada deneme ve son konum doğrulandı.
- Windows arayüzünde çizim alanı, hizalama/Z alanları ve fareyle sürükleyerek çizgi oluşturma görsel olarak kontrol edildi. Bu kontrol SIMÜLATÖR portundaydı; gerçek COM portuna hareket gönderilmedi.

## Ek assembler kontrolü

Firmware'in iki PIO fonksiyonu, resmî [MicroPython v1.26.0 rp2 assembler kaynağı](https://raw.githubusercontent.com/micropython/micropython/v1.26.0/ports/rp2/modules/rp2.py) CPython'a minimal platform sabitleriyle uyarlanarak derlendi. coordinated_steps **21**, frame_barrier **6**, toplam **27** talimat; aynı PIO'nun 32 talimat belleğine sığıyor. Bu kontrol ağdan kaynağı okuyarak ayrıca yapıldı; normal test paketi ağ istemez.

PIO çerçevesi örneklerinde 2000/3000 çevrimlik planlar için release→completion aralığı sırasıyla 1999/2999 çevrim çıktı (completion son jmp'ten bir çevrim önce oluşur). Eksenler arasında bu zamanlar eşittir.

## Sınırlar

**Gerçek Pico 2, motor, kalem, USB koparma ve osiloskop testleri yapılmadı.** PC talimat modeli gerçek RP2350'deki assembler yükleme, saat bölücüsü, donanım IRQ gecikmesi, USB yükü veya GPIO elektriksel seviyesinin yerine geçmez. PIO assembler kontrolü de tam firmware'in kart üzerinde çalıştığını kanıtlamaz.

Yol kısa sabit-periyot bloklarıyla yaklaşık uygulanır; blok içinde periyot/tail yuvarlaması ve adım çözünürlüğü küçük sapmalar oluşturabilir. Mekanik boşluk, adım kaçırma, kalem basıncı ve gerçek çizgi hassasiyeti ölçülmedi. README'deki kabul testleri önce Z70'te havada, sonra düşük hızda küçük asimetrik çizimle uygulanmalıdır.

V2 kaynakları ayrı tutulur; V2_KORUMA_KAYDI.json dosyasındaki SHA-256 kayıtları son pakette karşılaştırılır. V3'ün oluşturulması V2'nin dosyalarını veya ayarlarını değiştirmez.
