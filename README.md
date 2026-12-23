# 🤝 Sessiz Köprü (KlaraBridge)

İşitme engelli hastalar ile hekimler arasındaki iletişimi kolaylaştırmayı amaçlayan web prototipi. Hastanın el hareketlerini kameradan tanıyıp Türkçe metne çevirir, hekimin mesajını da sadeleştirip basit bir avatarla gösterir.

> Bu bir öğrenci prototipidir. Tıbbi cihaz değildir, teşhis veya tedavi kararı için kullanılmamalıdır.

<p align="center">
  <img src="docs/jest-rehberi.png" alt="Sessiz Köprü jest rehberi ekranı" width="640">
</p>

## Özellikler

**Hasta → Hekim**
- Kameradan gerçek zamanlı el takibi ve 16 jest için kural tabanlı tanıma
- Hasta ifadesinden klinik özet, aciliyet seviyesi ve hekim için soru önerileri
- Özeti sesli okuma

**Hekim → Hasta**
- Hekim mesajını günlük Türkçeye sadeleştirme
- Türk İşaret Dili (TİD) için kelime dizisi ve avatar animasyonu

Kamera olmadan denemek için hazır ifade düğmeleri ve metin girişi de vardır.

## Teknolojiler

| Katman | Teknoloji |
|---|---|
| Arka uç | Python, FastAPI, WebSocket |
| El takibi | MediaPipe, OpenCV |
| Dil modeli | Claude API |
| Arayüz | HTML, CSS, JavaScript |

## Kurulum

Python 3.11 ile geliştirildi.

```bash
git clone https://github.com/rifo5/sessiz-kopru.git
cd sessiz-kopru/backend
pip install -r requirements.txt
uvicorn main:app --port 8000
```

Tarayıcıda `http://localhost:8000` adresini aç. Windows'ta bunun yerine `baslat.bat` da kullanılabilir, ancak bu dosya sunucuyu aynı ağdaki diğer cihazlara da açar.

**Claude API anahtarı (isteğe bağlı):** `.env.example` dosyasını proje klasöründe `.env` adıyla kopyala, anahtarını yaz ve sunucuyu `backend` klasöründen şöyle başlat:

```bash
uvicorn main:app --port 8000 --env-file ../.env
```

Anahtar olmadan jest tanıma çalışır, klinik özet ve sadeleştirme yerine örnek yanıtlar gösterilir.

## Nasıl çalışır?

```text
Kamera → MediaPipe el noktaları → jest kuralları → Türkçe metin → Claude → klinik özet
Hekim metni → Claude → sade Türkçe + TİD kelimeleri → avatar
```

## Bilinen eksikler

- Rehberde 28 jest var, kamera şu an bunların 16'sını tanıyor.
- Jestler elin şekline ve konumuna göre belirlenen basitleştirilmiş hareketlerdir. TİD'in tamamını karşılamaz ve TİD uzmanlarınca doğrulanmamıştır.
- Avatar yalnızca temel kol hareketleri yapar, gerçek TİD işaretlerini göstermez.
- Mikrofon kaydı tarayıcının ses biçimi sunucuyla uyuşmadığı için henüz güvenilir çalışmaz. Hekim mesajı yazılarak girilmelidir.

## Gizlilik

Kamera görüntüsü çalışan sunucuda işlenir ve kaydedilmez. API anahtarı girilirse hasta ve hekim metinleri Anthropic'e gönderilir. Mikrofon kaydı Google'ın konuşma tanıma servisini kullanır. Gerçek hasta bilgisiyle kullanılmamalıdır.

## Ekip

Prompt FC takımının 4 kişilik ortak projesidir.

GitHub: [@rifo5](https://github.com/rifo5)
