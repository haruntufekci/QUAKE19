# QUAKE19 — Open Seismic Science (Türkçe Dokümantasyon)

**Açık kaynaklı, gerçek zamanlı sismik gözlem, fiziksel sinyal analizi ve tekrarlanabilir bilimsel araştırma platformu.**

[English Documentation (README.md)](README.md) · [Mimari (ARCHITECTURE.md)](ARCHITECTURE.md) · [Hızlı Başlangıç (QUICKSTART.md)](QUICKSTART.md) · [Veri Kaynakları ve Lisanslar (DATA_SOURCES.md)](DATA_SOURCES.md)

---

> [!IMPORTANT]
> **Bilimsel Sınır ve Güvenlik Bildirimi**
> QUAKE19 bir açık kaynak sismik gözlem ve bilimsel araştırma platformudur. **Kesin deprem tahmin sistemi değildir**, **resmî deprem erken uyarı sistemi değildir** ve **can güvenliği / acil durum karar garantisi vermez**. Pencere bazlı yer hareketi ölçümleri tamamlanmış bir depremin resmî nihai değerleri değildir.

## Genel Bakış

QUAKE19; çok protokollü sismik veri alımını, StationXML tepki (response) epoch doğrulamalı fiziksel kalibrasyonu, gerçek zamanlı sinyal kalite denetimini, yerel SDS miniSEED arşivlemesini ve senkron çoklu istasyon tarihsel olay yeniden oynatımını (replay) tek süreçli Python + FastAPI + MapLibre GL JS kokpitinde birleştirir.

![QUAKE19 Canlı Sismik Gözlem Kokpiti](docs/screenshots/cockpit_live_map.png)

## Özgün Teknik Katkılar

1. **Kesin Veri Kökeni İzolasyonu:** Her akış ve türetilmiş ölçüm açık bir köken etiketi taşır (`LIVE_OBSERVED`, `ARCHIVE_OBSERVED`, `CALIBRATED_DERIVED`, `REPLAY_OBSERVED`, `SYNTHETIC_TEST`, `METADATA_ONLY`, `UNKNOWN`). Sentetik veya gecikmeli veriler hiçbir zaman canlı fiziksel gözlem gibi gösterilmez.
2. **Hibrit Çok Protokollü Veri Alımı:**
   - **GEOFON (`GE`) TCP SeedLink** (`geofon.gfz.de:18000`)
   - **EarthScope (`IU`) WebSocket SeedLink** (`wss://rtserve.earthscope.org/seedlink`, TCP 18000 engelli ağlar için)
   - **KOERI / EIDA (`KO`) Gecikmeli FDSN Dataselect Poller** (ölçülmüş 7,3–7,9 dk gecikmeye göre 8 dk emniyet payı)
3. **Fiziksel Kalibrasyon ve Kalite Denetimi:** `m/s`, `m/s²`, `m` birimlerine tepki eğrisi doğrulamalı dönüşüm; boşluk (gap), çakışma (overlap), mükerrer paket, sıra dışı paket, kırpma (clipping), düz çizgi (flatline), spike ve DC kayması tespiti.
4. **Tekrarlanabilir Sentetik Demo ve Tarihsel Replay:** İnternet bağlantısı olmadan çalışan sentetik dalga/kalibrasyon doğrulaması ve 2023-02-06 Pazarcık M7.8 gibi tarihsel olaylar için ortak UTC çizgisinde çoklu istasyon replay.

## Hızlı Kurulum (Doğrulanmış Ortam: Windows CPU, Python 3.12)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Çevrimdışı sentetik demo ve kalibrasyon doğrulaması
.\.venv\Scripts\python.exe scripts\generate_synthetic_demo.py

# İsteğe bağlı: Sağlayıcılardan kendi kullanım koşullarınızla StationXML indirme
.\.venv\Scripts\python.exe scripts\fetch_provider_data.py --metadata-only

# Yerel başlatma (http://127.0.0.1:8719/ — pencere/sunucu kapatıldığında tamamen durur)
.\.venv\Scripts\python.exe launcher.py
```

Ticari ortamlarda Open-Meteo ücretsiz hava durumu API'sini kapatmak için ortam değişkeni olarak `QUAKE19_ENABLE_WEATHER=0` ayarlayın.

## Lisans ve Atıf

- **Özgün QUAKE19 kaynak kodu:** [Apache-2.0](LICENSE) lisanslıdır.
- **Üçüncü taraf kütüphaneler, harita katmanları, yazı tipleri ve sismik veri sağlayıcıları:** Kendi lisans ve kullanım koşullarına tabidir ([NOTICE](NOTICE), [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md), [DATA_SOURCES.md](DATA_SOURCES.md)). Ham üçüncü taraf miniSEED dalga formları bu depoda yeniden dağıtılmaz.
- **Kurucu ve Birincil Yönetici:** Harun Tüfekci · ORCID: [0009-0001-9729-7861](https://orcid.org/0009-0001-9729-7861) · **HT Technology** (tescilli şirket veya üçüncü taraf veri mülkiyeti iddiası değildir).
