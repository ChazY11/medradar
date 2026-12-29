<p align="center">
  <a href="https://medradar.icu/">
    <img src="docs/assets/brand/banner-dark.png" alt="MedRadar — tıbbi teknoloji değişimi üzerine kamuya açık kanıt araştırması. Altı ücretsiz kamuya açık kaynaktan 375.378 olay, olay tarihi kapsamı 1966–2026, anlık görüntü 2026-10-31." width="100%">
  </a>
</p>

<p align="center">
  <a href="CHANGELOG.md"><img src="docs/assets/badges/version.svg" alt="paket sürümü 0.5.0"></a>
  <a href="https://github.com/ChazY11/medradar/actions/workflows/ci.yml"><img src="docs/assets/badges/tests.svg" alt="1.157 çevrimdışı test geçiyor, 1.160 toplandı"></a>
  <a href="docs/DATA.md"><img src="docs/assets/badges/data.svg" alt="375.378 olay içeren 2026-10-31 veri anlık görüntüsü"></a>
  <a href="pyproject.toml"><img src="docs/assets/badges/python.svg" alt="Python 3.10 ile 3.12 arası"></a>
  <a href="LICENSE"><img src="docs/assets/badges/license.svg" alt="Kaynak görünürlüğü lisansı (Anthropic şirketi hariç)"></a>
</p>

<p align="center">
  <a href="https://medradar.icu/"><b>Web Sitesi</b></a> &nbsp;·&nbsp;
  <a href="#tek-resimde-platform">Platform</a> &nbsp;·&nbsp;
  <a href="#bulamadıkları-dahil-araştırma">Araştırma</a> &nbsp;·&nbsp;
  <a href="#start">Başlangıç</a> &nbsp;·&nbsp;
  <a href="docs/INDEX.md">Dokümantasyon</a> &nbsp;·&nbsp;
  <a href="README.md">English</a> &nbsp;·&nbsp;
  <a href="README.zh-CN.md">中文</a>
</p>

## Canlı radar: bugün ne geldi (RADAR-001)

İkinci bir yüzey kamuya açık düzenleyici ve araştırma kaynaklarını izler ve günde tek bir soruyu yanıtlar:
**bakmaya değer ne geldi?**

* **Nehir değil, kabul.** Her kayıt ayrı boyutlarda değerlendirilir (kaynak, alan,
  alaka düzeyi, güven, tarih kesinliği). Ölçülen bir günde 1.660 kayıt geldi ve 17'si
  okumaya değerdi; akış 1.660 satır göstermek yerine bunu söyler.
* **Ön sayfada günlük bir özet:** ne geldiği, her biri tek satırlık ilk beş, güvenlik
  ve geri çağırmalar, bir insanı bekleyenler ve uyarılar (gelecek tarihli kayıtlar, neredeyse
  kopyalar, politika tarafından engellenen kaynaklar). İçindeki hiçbir şey model tarafından
  üretilmemiştir; her satır açıp kontrol edebileceğiniz bir kayda işaret eder.
* **İzleme listeleri** baktığınız filtreyi canlı bir sayımla kaydeder.
* **Şirket sayfaları** "kaç satır var" sorusunu değil, "son zamanlarda Philips'te ne oldu" sorusunu yanıtlar.
* **Bir inceleme iş akışı** (NEW / REVIEWING / CONFIRMED / DISMISSED + denetim iziyle not).
  İnsan kararları kendi `human.db` veritabanlarında yaşar; kanıt defteri yalnızca eklenebilir
  kalır ve her web isteği tarafından salt okunur açılır, böylece hiçbir düğme onu bozamaz.
* **Dışa aktarma:** filtrelediğiniz her şeyi inceleme kararlarınız dahil CSV veya JSON olarak aktarın.
* **Teslimat:** webhook veya SMTP ile (`radar digest --webhook/--smtp-*`), varsayılan olarak prova çalıştırması (dry run).
* **Bir MCP sunucusu** (`python -m medradar.mcp_server`), bir ajanın aynı soruları sorabilmesi için
  beş salt okunur araç sunar. İçindeki hiçbir şey yazamaz.

API için [docs/features/001/CAPABILITIES.md](docs/features/001/CAPABILITIES.md),
istemci yapılandırması için [MCP.md](docs/features/001/MCP.md) ve
zamanlayıcı örneği için [DELIVERY.md](docs/features/001/DELIVERY.md) dosyalarına bakın.
Bu seçimlerin arkasındaki yetenek taraması
[docs/research/001/TOOL_CAPABILITY_SCAN.md](docs/research/001/TOOL_CAPABILITY_SCAN.md) içindedir.

## Ürün çalışma tezgahı (PRODUCT-001)

Depo artık yalnızca araştırma programını değil, **çalışan bir analist çalışma tezgahını** da sunuyor:
bir tıbbi teknoloji şirketini arayın, FDA düzenleyici kaydını okuyun, resmi kanıtı açın,
iki şirketi tek bir açık sayım kuralıyla karşılaştırın ve kaynaklı bir rapor dışa aktarın.

![MedRadar çalışma tezgahı genel görünümü](docs/product/screenshots/01-overview.png)

* **Veri**: 59 izlenen kuruluş için 2026-11-14/15 tarihinde openFDA'dan toplanan ve karma adresli
  anlık görüntü olarak işlenen 91.457 FDA cihaz kaydı (510(k), PMA asılları ve ekleri,
  geri çağırmalar) (anlık görüntü `2026-11-14T22:09:22Z-openfda`).
* **Kanıt**: her kayıt resmi FDA tanımlayıcısını ve URL'sini korur; kanıt çekmecesi
  dört ayrı zaman alanını ve ilişkilendirme için kullanılan birebir başvuru sahibi dizesini gösterir.
* **Dürüstlük**: ilişkilendirilmemiş başvuru sahibi dizeleri, açıkça reddedilen benzer adlar,
  geçici ilişkilendirmeler (1.590 yazımın 1.410'u), kaynak kapsamı farklılıkları ve kapsam dışı
  kaynakların tümü gizlenmez, üründe görünür.
* **Yığın**: React 19 + TypeScript + Vite derlemesi sunan FastAPI; tek bir Python süreci,
  veritabanı sunucusu yok ve ücretli altyapı yok.

### İstihbarat özeti çalışma tezgahı (PRODUCT-004)

Ürün artık yalnızca bir sorguyu değil, bir araştırma sorusunu yanıtlıyor. **Brief** (`/brief`),
bir şirketi, bir karşılaştırma kümesini veya bir PMA/K numarasını 3, 5 veya 10 tam takvim yılı
üzerinden kaynaklı bir özete dönüştürür:

* **Önce tanım** — soru, pencere, olay türleri, sayım kuralı, anlık görüntü ve sahiplik temeli
  özet üzerinde belirtilir ve URL'de kodlanır.
* **Kanıt destekli bulgular** — küçük, belirlenimci (deterministik) bir kural kümesi (yol
  yoğunlaşması, yıl kayması, PMA ailesi ölçeği, geri çağırma baskınlığı, uzmanlık kapsamı,
  geçici ilişkilendirme). Her bulgu kuralını, girdilerini, alıntılanan resmi kayıtları,
  "bunun ne anlama gelmediği" maddesini ve kayıtları yeniden üreten bir bağlantıyı listeler.
* **Çalışan teknoloji alanları** — uzmanlık tablosunun yanında resmi sınıflandırma adıyla
  birlikte resmi FDA ürün kodu aileleri. FDA'nın kendisi birçok sınıf III kodu için uzmanlık
  olarak "Unknown" belirtir (Medtronic'in 3.426 pencere kaydının 2.520'si), bu nedenle tek başına
  uzmanlık tablosu bir teknoloji görünümü değildir.
* **Bu farkı açıkla** — her karşılaştırma ölçütü tanımını, payını, paydasını, filtrelerini ve
  arkasındaki kayıtları açar.
* **Teslimatlar** — şirket/karşılaştırma/cihaz Markdown özetleri, her destekleyici kayıt ve resmi
  URL'si için bir satır içeren Kanıt Eki CSV'si ve tarayıcı PDF'si için yazdırma stil sayfası.
* **Dürüst değişiklik durumu** — DATA-001 defteri olmayan bir dağıtım bunu belirtir; asla eski bir
  kaydı "yeni" olarak sunmaz.

Bu sürüm için kabul (gerçek Chromium, gerçek anlık görüntü, ekran görüntüleri ve indirmeler)
[docs/product/product_004/ACCEPTANCE.md](docs/product/product_004/ACCEPTANCE.md) içindedir;
buna yol açan denetim ise [PRODUCT_AUDIT.md](docs/product/product_004/PRODUCT_AUDIT.md) dosyasındadır.

### Çalışma tezgahı hızlı başlangıç

```bash
pip install -e '.[product]'          # fastapi + uvicorn
python -m medradar web --port 8787   # API'yi ve işlenmiş UI derlemesini sunar
# http://127.0.0.1:8787 adresini açın
```

İşlenmiş anlık görüntü ve işlenmiş `web/dist`, ürünün Node olmadan ve yeniden toplama
yapmadan çevrimdışı çalışmasını sağlar. Verileri yenilemek veya arayüzü yeniden derlemek için
[docs/product/ARCHITECTURE.md](docs/product/ARCHITECTURE.md) `8'e bakın.

Daha fazlasını okuyun:

* [Ürün vizyonu](docs/product/PRODUCT_VISION.md) · [Mimari](docs/product/ARCHITECTURE.md)
* [Veri sözleşmesi](docs/product/DATA_CONTRACT.md) · [API sözleşmesi](docs/product/API_CONTRACT.md)
* [Kullanıcı yolculukları](docs/product/USER_JOURNEYS.md) · [Kabul kaydı](docs/product/ACCEPTANCE.md)
* [Bilinen sınırlamalar](docs/product/KNOWN_LIMITATIONS.md) · [Sonraki adımlar](docs/product/NEXT_STEPS.md)
* [Eski kod yeniden kullanım değerlendirmesi](docs/product/LEGACY_REUSE.md)

> Ürün bilinçli olarak **anlık görüntü tabanlıdır**: asla canlı veya gerçek zamanlı veri iddiasında
> bulunmaz ve hiçbir öngörücü iddiada bulunmaz. Aşağıdaki araştırma programı değişmemiştir ve hala çalışmaktadır.

---

## Kamuya açık kanıtlar tıbbi teknoloji değişiminin geldiğini görebilir mi?

MedRadar; tıbbi cihaz ve ilaç üreticileri hakkında ücretsiz düzenleyici, klinik çalışma ve kurumsal
dosyalama kanıtlarını tek bir denetlenebilir olay deposunda toplar, ardından — dondurulmuş deneyler,
adlandırılmış temel çizgiler ve yayımlanmış negatif sonuçlarla — bu kanıtların piyasa fark etmeden
*önce* sinyal taşıyıp taşımadığını test eder.

> **Doğrulanmış bir öngörücü ürün değil, araştırma altyapısı.** Bu depodaki hiçbir yöntem örneklem
> dışı öngörü yeteneği göstermemiştir ve gönderilen anlık görüntü gerçek zaman noktası (point-in-time)
> iddialarını destekleyemez. Mühendislik ve negatif sonuçlar teslimatın kendisidir.
> → [Sınırlamalar](#sınırlamalar) · [Yöntem sözleşmesi](docs/METHODS.md)

<p align="center">
  <sub><b>375.378</b> olay · <b>6</b> ücretsiz kamuya açık kaynak · olay tarihleri <b>1966–2026</b> · anlık görüntü <b>2026-10-31</b> · <b>1.160</b> çevrimdışı test · paket <b>v0.5.0</b> · Kaynak görünürlüğü</sub>
</p>

---

## Tek resimde platform

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/architecture/architecture-en-dark.svg">
  <img src="docs/assets/architecture/architecture-en-light.svg" alt="MedRadar platform mimarisi: kamuya açık kaynaklar bir kanıt altyapısını besler, bu altyapı bir araştırma motorunu besler, o da istihbarat ve uygulamalar yayımlar. Satırlar uygulandı, sınırlı veya taslak olarak işaretlenmiştir." width="100%">
</picture>

<p align="center"><sub>Kaynak: <a href="tools/homepage/build_architecture.py"><code>tools/homepage/build_architecture.py</code></a> — bir maket olarak çizilmemiş, depo ağacından oluşturulmuştur. Açık ve koyu varyantlar birlikte gelir; araştırma motoru ve uygulamalar satırları onları uygulayan depo yoluyla eşleştirilir.</sub></p>

**Diyagram nasıl okunur.** Düz olan her şey `main` dalında mevcuttur ve çevrimdışı paket
tarafından çalıştırılır. **limited** olarak işaretlenen satırlar çalışır ancak adlandırılmış,
ölçülmüş bir boşluk taşır. Sağdaki kesikli şerit **draft** olarak etiketlenmiştir: `main` dalında
**olmayan** ve canlı siteye **bağlı olmayan** açık PR'lar ve dallar.

- **Implemented** — `main` üzerinde, 1.160 testlik çevrimdışı paket tarafından çalıştırılır.
- **Limited** — adlandırılmış ve ölçülmüş bir boşlukla çalışır (örneğin %35,2 / %52,4 varlık çözümleme).
- **Draft** — açık bir PR veya dal; gönderilmedi, sunulmadı, iddia edilmedi.

Platform detayı, kaynak envanteri ve kapsam: **[Platform sayfası ↗](https://chazy11.github.io/medradar/platform/)**
· depo gezinmesi: [`docs/INDEX.md`](docs/INDEX.md).

---

## Neler uygulandı ve ne kadar doğrulandı

Sözlük: **working** = `main` üzerinde ve çevrimdışı paket tarafından çalıştırılıyor; **partial** =
ölçülmüş, adlandırılmış bir boşlukla çalışıyor; **mechanism only** = mekanizma doğru ancak girdileri
sağlayacağı iddiayı destekleyemiyor.

| Yetenek | Ne yapar | Doğrulama durumu | Giriş |
|---|---|---|---|
| **Çoklu kaynak alımı** | openFDA cihaz 510(k)/PMA/geri çağırma/sınıflandırma, openFDA ilaç onayları, ClinicalTrials.gov v2, SEC EDGAR 8-K → tek olay şeması; sayımlar canlı kaynaklardan yeniden üretilir | **working** | [`medradar/collect_device.py`](medradar/collect_device.py) · [`collect_drug.py`](medradar/collect_drug.py) · [`clinical.py`](medradar/clinical.py) |
| **Çift zamanlı olay deposu** | Her satırda `event_date` / `available_at` / `timestamp_quality`, ayrıca `events` arkasında yalnızca eklenebilir bir revizyon defteri — açıkça kurcalamaya karşı korumalı **değildir** | **working** | [`medradar/db.py`](medradar/db.py) · [`medradar/evidence_core/`](medradar/evidence_core/) |
| **Varlık çözümleme** | Şirket/bağlı ortaklık ve teknoloji izi anahtarları artı ürün kodları; olayların %35,2'si bir şirket anahtarı ve %52,4'ü bir teknoloji izi taşır. Eşleşmeyen olaylar sayılır ve raporlanır, asla tahmin edilmez | **partial** | [`config/`](config/) · [`docs/DATA.md`](docs/DATA.md) |
| **Tanımlayıcı analitik** | İz ısısı (büzülme ayarlı oran), karışım kayması (Jensen–Shannon), yenilik (ilk oluşum) — tanımlayıcı, örneklem içi puanlar, doğrulanmış sinyaller değil | **descriptive only** | [`medradar/analyze.py`](medradar/analyze.py) |
| **Olay çalışması, yeniden oynatma, simüle edilmiş defter** | Yön hizalı anormal getiriler, blok önyükleme (bootstrap), Holm düzeltmesi, örneklem içi yalnızca uzun pozisyon simüle edilmiş defter — örneklem dışı iddia yok | **working, simulation** | [`medradar/eventstudy.py`](medradar/eventstudy.py) · [`replay.py`](medradar/replay.py) |
| **Raporlar ve sıfır bağımlılıklı pano** | Tek bir `metrics.json` dosyasından oluşturulan Çince bir rapor, İngilizce tek sayfalık özet, CSV ve bağımsız HTML panosu — canlı bir hizmet değil, oluşturulmuş çıktılar | **working** | [`medradar/report.py`](medradar/report.py) · [`docs/dashboard.html`](docs/dashboard.html) |

Ayrıca `main` üzerinde, daha düşük bir doğrulama düzeyinde: çift zamanlı bilgi deposu
([`medradar/tkg/`](medradar/tkg/), **mechanism only**) ve yalnızca eklenebilir tahmin kayıt defteri
([`medradar/forecast_registry.py`](medradar/forecast_registry.py), **mechanism only** — 25 kayıtlı
tahmin, 0 olgunlaşmış, kalibrasyon durumu `insufficient_matured_forecasts`).

**`main` üzerinde değil, iddia edilmiyor:** MedRadar 2.0 (#12), Live Observatory (#13/#14), S-028 / S-029
(#15/#16), PHOENIX (#23–#26), DATA-EXPANSION / ATLAS / HORIZON / CONVERGENCE (#27–#30). Her biri
etiketli bir taslaktır; hiçbiri canlı site tarafından sunulmaz. Bkz. [Yol Haritası](#yol-haritası).

---

## Bulamadıkları dahil araştırma

### Gerçek boyutunda pozitif sonuç

Simüle edilmiş olay çalışması üzerinde yön hizalı anormal getiriler (blok önyükleme, tam kategori × ufuk
ailesi üzerinde Holm düzeltmeli). Yalnızca 60 günlük ufuk ayakta kalır:

| Ufuk | n | Ortalama anormal getiri | t | %95 GA |
|---|---:|---:|---:|---|
| +1 g | 122 | +0.15 % | 0.57 | [−0.33 %, +0.65 %] |
| +5 g | 109 | −0.37 % | −0.92 | [−1.17 %, +0.42 %] |
| +20 g | 89 | +1.14 % | 1.17 | [−0.65 %, +3.13 %] |
| **+60 g** | **61** | **+5.65 %** | **2.45** | **[+1.35 %, +10.32 %]** |

<p align="center">
  <img src="docs/assets/figures/event-study-en.svg" alt="Ufka göre yön hizalı anormal getirinin orman grafiği: %95 güven aralıklarıyla +1g +0.15%, +5g −0.37%, +20g +1.14%, +60g +5.65%; yalnızca +60g Holm düzeltmesinden sağ çıkar. Örneklem içi simülasyon, zaman noktası değil." width="100%">
</p>

<p align="center"><sub>Kaynak: <code>docs/metrics.json</code> → <code>trading.event_study</code>, oluşturulma 2026-10-30 · pencere 2025-11-21 → 2026-10-30 · şekil: <a href="tools/site/make_figures.py"><code>tools/site/make_figures.py</code></a> (işlenmiş veriyi ayrıştırır; çizim kayarsa test başarısız olur).</sub></p>

**Her getiri sayısıyla taşınan zaman-veri uyarısı.** Anlık görüntünün bağımsız bir kamuya açık zamanı
yoktur — 375.378 satırın tümünde `published_at = available_at = event_date` vardır — bu nedenle bu
sonuç aynı gün kamuya açık zaman varsayımına dayanır ve **bir zaman noktası (point-in-time) sonucu değildir**.
~11 ay boyunca 38 simüle edilmiş işlemle örneklem içi bir simülasyondur, yalnızca uzun pozisyonludur ve yatırım tavsiyesi değildir.

### Daha önemli olan negatif sonuçlar

- **Piyasadan Ar-Ge'ye (12 aylık ufuk).** Eklenen hiçbir kaynak saptanabilir bir sıralama kazancı üretmez:
  marjinal PR-AUC finansal −0.0013, piyasa −0.0015, yayın −0.0001, tüm kaynaklar −0.0068. Model çift başına
  temel oranı zar zor geçer — AP 0.7935'e karşı 0.7913, Δ +0.0022, %95 GA [−0.032, +0.037]. Daha fazla veri
  sıralamayı değil kalibrasyonu iyileştirir (ECE 0.0811 → 0.0628). Dondurulmuş çıktılar:
  [`experiments/reverse_rd_v1/`](experiments/reverse_rd_v1/) · [`experiments/reverse_rd_v2/`](experiments/reverse_rd_v2/).
- **Erken sinyal çalışması (beş firma).** Faz 0 **CONDITIONAL-GO** döndürdü, ancak öncü süre kapısı —
  *değişiklik daha önce saptanabilir miydi?* — **NO-GO** döndürdü.
  → [`research/studies/early_signal_5firms/PHASE0_REPORT.md`](research/studies/early_signal_5firms/PHASE0_REPORT.md)
- **S-028 / S-029 ilişki çalışmaları.** Her ikisi de **NO-GO**: kanıta dayalı ilişki ağı dışarıda bırakılan
  verilerde sıfır hipotezini geçemedi. Taslak dallarda (PR #15/#16) yaşarlar ve yayımlanmış bir yetenek
  olarak **sunulmazlar**.

### Eksik kamuya açık zaman damgası kurtarılabilir mi? (E1b)

| Kaynak | Geriye dönük kamuya açık zaman | Karar |
|---|---|---|
| SEC EDGAR | **evet** — `acceptanceDateTime`, değişmez arşiv, yeni kabuller olarak değişiklikler | STRONG |
| ClinicalTrials.gov | **kısmen** — yalnızca ilk yayın tarihi, tarih ayrıntı düzeyi, yalnızca `ACTUAL` kayıtlar | MEDIUM |
| openFDA 510(k)/PMA | **hayır** — kamuya açık yayın alanı yoktur; `decision_date` olay tarihidir | yalnızca ileriye dönük gözlem |

Tam rapor: [`docs/refoundation/phase2/E1B_SOURCE_RECOVERY.md`](docs/refoundation/phase2/E1B_SOURCE_RECOVERY.md)
(28 istek, kaynak başına 5 kayıt — bir popülasyon tahmini değil, bir şekil testi).

Daha fazlası: **[Araştırma sayfası ↗](https://medradar.icu/research/)** · [`docs/RESEARCH.md`](docs/RESEARCH.md)
· [`docs/CASES.md`](docs/CASES.md) · [`docs/CALIBRATION.md`](docs/CALIBRATION.md).

---

## Canlı bir hizmet değil, oluşturulmuş çıktılar

Aşağıdaki her görsel, deponun işlenmiş anlık görüntüden oluşturduğu bir sayfanın ekran görüntüsüdür.
Hiçbiri bir maket değildir; hiçbiri `main` üzerinde olmayan bir özelliği göstermez.

<p align="center">
  <img src="docs/assets/screenshots/dashboard-desktop.png" alt="1440×900 çözünürlükte MedRadar etkileşimli panosu: 375.378 toplam olay, 24 iz, 2.384'lük bir vaka kütüphanesi, 400 yeniden oynatma adımı, simüle edilmiş defter +%19,2, 281 sinyal, 4/5 veri kaynağı kullanılabilir ve yıllara göre olaylar grafiğiyle genel görünüm." width="100%">
</p>

<p align="center"><sub><b>Sayfa:</b> <code>docs/dashboard.html</code> (etkileşimli pano, sıfır bağımlılıklı tek dosya) · <b>anlık görüntü:</b> 2026-10-31 (<code>docs/metrics.json</code>) · <b>paket:</b> v0.5.0 · <b>çevrimdışı çıktı:</b> evet — tüm veriler satır içi, sunucu olmadan açılır · <b>main üzerinde:</b> evet · <b>yakalama:</b> Chromium, 1440×900, gerçek oluşturulmuş sayfa, verilerde veya arayüzde düzenleme yok.</sub></p>

<p align="center">
  <img src="docs/assets/screenshots/report-desktop.png" alt="1440×900 çözünürlükte MedRadar oluşturulmuş Çince raporu: veri durumu afişi, 375.378 olaylı KPI ızgarası, en sıcak iz, 24 iz, simüle edilmiş defter +%19,2 ve mevcut dönem sonuçları listesi." width="100%">
</p>

<p align="center"><sub><b>Sayfa:</b> <code>docs/report.html</code> (oluşturulmuş Çince rapor, on dokuz bölüm) · <b>anlık görüntü:</b> 2026-10-31 · <b>paket:</b> v0.5.0 · <b>çevrimdışı çıktı:</b> evet — bağımsız HTML · <b>main üzerinde:</b> evet · <b>not:</b> rapor bugün Çince önceliklidir; site ve bu README İngilizcedir.</sub></p>

Her çıktıyı — pano, rapor, yeniden oynatma, şekiller ve veri denetimi —
**[Keşfet sayfasında ↗](https://chazy11.github.io/medradar/explore/)** keşfedin.

---

## Başlangıç

```bash
git clone https://github.com/ChazY11/medradar.git && cd medradar
pip install -e .                      # yalnızca standart kütüphane; API anahtarı yok

python -m pytest -q -o addopts=""     # doğrulanmış temel çizgide 1.160 çevrimdışı test, ağ yok
medradar demo                         # çevrimdışı, işlenmiş anlık görüntü, < 60 sn → out/demo/index.html
```

Canlı bir radar çalıştırması ağ gerektirir (hala API anahtarı yok), yaklaşık üç dakika:

```bash
medradar run --months 24 --with-trade --with-dashboard
# → out/index.html · out/report_zh.md · docs/dashboard.html · docs/report.html · out/summary.csv
```

1,3 GiB SQLite anlık görüntüsü bilinçli olarak **commit edilmemiştir**, bu nedenle temiz bir klon
tam sayıları değil **prosedürü** yeniden üretir. Dondurulmuş çalışmalar kaydedilen komutlardan yeniden oluşturulur:

```bash
python -m medradar.intelligence.pipeline collect --source fda --months 120   # `.[bulk]` gerektirir
python experiments/reverse_rd_v2/run_v2.py --db data/medradar.sqlite --holdouts 3
```

<div id="start"></div>

- **İlk çalıştırma:** [`medradar/onboarding.py`](medradar/onboarding.py) · `medradar --help`
- **Veri sözleşmesi:** [`docs/SCHEMA.md`](docs/SCHEMA.md) · **veri envanteri:** [`docs/DATA.md`](docs/DATA.md)
- **Yöntem sözleşmesi:** [`docs/METHODS.md`](docs/METHODS.md) · **varsayım kayıt defteri:** [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md)
- **Yeniden üretme kılavuzu:** **[Dokümantasyon sayfası ↗](https://chazy11.github.io/medradar/documentation/)** · [`docs/INDEX.md`](docs/INDEX.md)

---

## Sınırlamalar

1. **Yalnızca olay zamanı.** İşlenmiş anlık görüntüdeki her satırda
   `published_at = available_at = event_date` (375.378 / 375.378) ve `timestamp_quality = 'date'` bulunur.
   **Bağımsız kamuya açık zaman = 0 satır.** Getiri çalışmaları aynı gün kamuya açık zaman varsayımına dayanır.
2. **Gerçek zaman noktası (point-in-time) iddiaları desteklenmez**, ta ki kaynak yayın zaman damgaları
   yeniden edinilene kadar — EDGAR için kurtarılabilir, ClinicalTrials.gov için yalnızca tarih ve openFDA için
   yalnızca bundan sonra gözlemleyerek elde edilebilir.
3. **Varlık çözümleme kısmidir.** Olayların %35,2'si bir şirket anahtarı ve %52,4'ü bir teknoloji izi taşır.
   Eşleşmeyen olaylar eşleşmemiş kalır ve sayılır; asla tahmin edilmezler.
4. **Revizyon defteri kurcalamaya karşı korumalı değildir.** Uygulama yazma yolunu kaydeder; bir veritabanı
   sahibi yine de ana tabloyu değiştirebilir veya dosyayı yenisiyle değiştirebilir.
5. **510(k)/PMA satırları kamuya açık zaman damgası taşımaz**, bu nedenle sektör sayımlarına girerler ancak
   asla getiri çalışmalarına girmezler — bilinçli olarak üzeri örtülmeyen gerçek bir örneklem kaybı.
6. **AdCom toplayıcısı sıfır satır ayrıştırır** (FDA takvimi istemci tarafında işler) ve deneysel olarak
   işaretlenmiştir; asla sessiz bir `ok` değil, `empty`/`source_changed` döndürür.
7. **Simüle edilmiş defter örneklem içi, yalnızca uzun pozisyonlu, ~11 ay boyunca 38 işlemdir.** Açığa satışlar
   uyarılır, asla işlem görmez; ücretler, sıkıştırmalar ve borsa kotundan çıkarma modellenmemiştir.
8. **Nedensellik iddiası yoktur.** Farkların farkı ve sentetik kontrol sonuç değil, yol haritası öğeleridir.
9. **NMPA bilinçli olarak kazınmaz** (WAF). Kullanıcı tarafından sağlanan bir CSV olmadan her Çin değeri
   sıfır değil `null` olur.

Tam argüman ve sayı başına köken: [`docs/METHODS.md`](docs/METHODS.md) ·
[`docs/CALIBRATION.md`](docs/CALIBRATION.md) · [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md).

---

## Yol Haritası

Gönderilenler: `v0.3.0` araştırma temeli (çift zamanlı TKG + değişmez tahmin kayıt defteri), `v0.4.0` daha zor
hedef + temizlenmiş çoklu pencere değerlendirmesi, `v0.5.0` sürekli tahmin döngüsü ve alıntılanan araştırma
ajanı. Tam kayıt: [`ROADMAP.md`](ROADMAP.md).

Sırada ve açıkça **yapılmamış** olanlar:

1. **Bağımsız kamuya açık zaman damgalarını yeniden edinme** — önce EDGAR; bugün gerçek bir kamuya açık anı taşıyabilir.
   Bu olmadan hiçbir zaman noktası iddiası mümkün değildir.
2. Herhangi bir kalibrasyon iddiasında bulunabilmek için **yeterince olgunlaşmış tahmin pencereleri**.
3. **Grafik özelliklerini yalnızca geri getirme ajanına değil, modellere besleme.**
4. **Bir USPTO Open Data Portal anahtarı olduğunda patent özellikleri**; sürüm denetimli tarihsel iz taksonomisi.
5. **NMPA CSV içe aktarıcısı, AdCom ayrıştırma** ve PR #12–#30'da izlenen taslak şeritler.

---

## Proje durumu

<!-- BEGIN GENERATED: status -->
<!-- generated: do not edit by hand; regenerate with tools/governance/gen_views.py -->
<!-- source-sha256: 15f5a2466519f41c586481d038b895c8e9d328a054905f4a8e83422b3e51b989 -->
<!-- payload-sha256: fd63aa6432b7f9a863e7b9bb6810f0bc9c6f67a96370aa1d391742b00a3276a7 -->
**Proje durumu** — `2026-11-13T04:50:58+08:00` tarihinde `python tools/governance/gen_views.py` tarafından [`PROJECT_STATE.yaml`](PROJECT_STATE.yaml) dosyasından oluşturuldu; durum dosyasını düzenleyin, asla bu bloğu değil.

| Öğe | Değer |
| --- | --- |
| Gözlemlenen main başı | [`b2a14c0`](https://github.com/ChazY11/medradar/commit/b2a14c0a92332c004445de686daee97754cf94cb) — 2026-11-03 (main'in gerisinde kalabilir; tasarım gereği bayatlık bir uyarıdır) |
| Doğrulanmış temel çizgi | `b2a14c0` (1.157 geçti, 1.160 toplandı) |
| Sürüm | 0.5.0 (yayımlanmamış) |
| Testler | 1.157 geçti, 3 atlandı, 0 başarısız (1.160 toplandı, çevrimdışı) |
| Yetenekler | 7 working · 6 draft · 1 retired |
| Araştırma çalışmaları | 1 (kamuya açık iddiası olan 0) |
| Veri anlık görüntüsü | 2026-10-31 — 375.378 olay (yerel derleme; `data/` gitignore içindedir) |
| Açık PR'lar | 28 açık (27 taslak), 10 birleştirilmiş |
| Dal koruması | uygulanmadı |

Kapılar için [`docs/governance/GOVERNANCE.md`](docs/governance/GOVERNANCE.md) ve oluşturulan araştırma dizini için [`docs/RESEARCH_INDEX.md`](docs/RESEARCH_INDEX.md) dosyalarına bakın.
<!-- END GENERATED: status -->

---

## Katkıda bulunma, atıf ve lisans

En yüksek değerli katkılar kod değil, özenle hazırlanmış bilgi dosyalarıdır: şirket ve bağlı ortaklık
takma adları, iz sözlükleri, ürün kodu eşlemeleri. Çekirdek paket yalnızca standart kütüphaneyle kalır ve
her yeni ölçüt önce [`docs/METHODS.md`](docs/METHODS.md) ve [`docs/SCHEMA.md`](docs/SCHEMA.md) dosyalarını
günceller. [CONTRIBUTING.md](CONTRIBUTING.md) ve [`docs/GOOD_FIRST_ISSUES.md`](docs/GOOD_FIRST_ISSUES.md)
ile başlayın.

Bu depoya atıfta bulunursanız, onu bir araştırma altyapısı olarak alıntılayın ve öngörücü bir iddia
olarak değil, belirli bir etiketlenmiş çıktıya (bir rapor, bir çalışma dizini, dondurulmuş bir deney) atıfta bulunun.

MIT koşullarına dayalı **kaynak görünürlüğü lisansı (Anthropic şirketi istisnasıyla)** — bkz. [LICENSE](LICENSE). Aşağıdakiler dışında herkes yazılımı MIT koşullarıyla ücretsiz kullanabilir, değiştirebilir ve dağıtabilir: Anthropic PBC’nin kendisi ve bağlı kurumları/temsilcileri; kodu Anthropic adına toplayanlar; ve kodu Anthropic modellerini eğitmek veya geliştirmek için kullananlar. Bireysel geliştiricilerin kendi işlerinde Claude veya Claude Code kullanması tek başına lisansı kısıtlamaz. Standart dışı şirket/kullanım kısıtlaması nedeniyle GitHub lisansı `Other` olarak gösterir. Kaynak veriler yayıncılarına aittir: openFDA kamu malıdır;
ClinicalTrials.gov ve SEC EDGAR'ın kendi koşulları vardır. Buradaki hiçbir şey yatırım tavsiyesi değildir. Bu bir
araştırma ve eğitim projesidir.

<p align="center"><sub>Veri anlık görüntüsü 2026-10-31 · paket v0.5.0 · Kaynak görünürlüğü · <a href="README.md">English</a> · <a href="README.zh-CN.md">中文版</a> · <a href="docs/INDEX.md">dokümantasyon dizini</a></sub></p>
