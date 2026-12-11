# Pico Camera 2.3 rampaları

2.3'te çok noktalı bir kaydırmanın bütün parçaları ortak yol planını kullanır. Aşağıdaki anahtarlar yolun kalkış/duruş uçlarını belirler; viraj planlaması ayrıca aktiftir. Aynı yol boyunca hareket eden bir eksenin anahtarı kapalıysa o yolun ilgili uç rampası kapanır; diğerlerinde daha uzun süre kullanılır. Z ve kamera X=0 dönüşü ayrı hareketlerdir. Ayrıntı: `AKICI_HAREKET_2_3.md`.

Hareket sekmesindeki X/Y/Z kalkış ve duruş anahtarları normal hareketler içindir. Kamera sekmesinde dokunma/kaydırma için bağımsız altı anahtar bulunur; süreler Hareket sekmesinden alınır. Kapalı = 0 ms; açık = girilen süre. Kamera ayarlarını Kaydet ile saklayın. Normal anahtarlar bilgisayarda otomatik saklanır. Mevcut süre değerleri anahtarı kapatınca silinmez.

X'te yalnız dokunma/kaydırma rampalarını kapatmak için kamera bölümündeki iki X işaretini kaldırın. Son X=0 dönüşü ve kamera konumuna git normal rampaları kullanır. Z ayarları bağımsızdır.

XY tek koordineli hız profili kullanır. Hareket eden eksenlerden birinde rampa kapalıysa ortak ilgili rampa kapanır; sabit eksenler dikkate alınmaz. Açık eksenlerde uzun süre kullanılır. Bu, çapraz hareketin yolunu korur.

Kalkış ve duruş ayrı ayrı 0–60000 ms olabilir. Sıfır rampada sabit hız doğrudan başlar/biter. Yumuşak duruş düğmesi planlı rampa kapalı olsa da 150 ms frenleme hedefler; kalan mesafeye göre kısa frenleme/orijinal hareketin tamamlanması gerekebilir. Acil STOP/Esc ve bağlantı kopması rampayı beklemez. Hiçbir iptal sonrası otomatik Z kaldırma veya X=0 dönüşü yapılmaz.

**Bu sürümde Pico güncellenmelidir:** firmware/main.py ve firmware/controller.py birlikte yüklenir. Ayrıntılar README.md ve V3_KULLANIMI.md dosyalarındadır. Önceki 1.2 yedeği PicoCamera_1_2_RampaOncesi.zip arşivindedir.
