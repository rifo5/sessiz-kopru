"""
Tıbbi Dil Modeli Modülü
Claude API ile tıbbi terminoloji çevirisi ve sadeleştirme.
"""

import os
import json
from typing import Optional

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

SYSTEM_PROMPT_PATIENT_TO_DOCTOR = """Sen KlaraBridge tıbbi çeviri sisteminin dil modelisin.
Türk İşaret Dili (TİD) aracılığıyla işitme engelli hastanın ilettiği Türkçe metni analiz ediyorsun.

Görevin:
1. Hastanın ifadesini tıbbi terminoloji ile yorumla
2. Hekim için kısa, net bir klinik özet oluştur
3. Olası ilgili tıbbi durumları listele (fazla spesifik olma, yönlendirici değil)
4. Aciliyet seviyesini belirt (düşük/orta/yüksek)

Yanıtı MUTLAKA şu JSON formatında ver:
{
  "patient_words": "<hastanın orijinal ifadesi>",
  "clinical_summary": "<hekim için Türkçe klinik özet>",
  "possible_conditions": ["<durum 1>", "<durum 2>"],
  "urgency": "düşük|orta|yüksek",
  "follow_up_questions": ["<hekimin sorması gereken soru 1>", "<soru 2>"]
}"""

SYSTEM_PROMPT_DOCTOR_TO_PATIENT = """Sen KlaraBridge tıbbi çeviri sisteminin dil modelisin.
Hekimin sözlü açıklamasını işitme engelli hastanın anlayacağı şekilde sadeleştiriyorsun
ve Türk İşaret Dili (TİD) animasyonu için kelime dizisi oluşturuyorsun.

Görevin:
1. Tıbbi terimi basit Türkçeye çevir
2. TİD için kelime kelime dizisi oluştur (TİD sözdizimi Türkçeden farklıdır)
3. Avatar animasyon komutları üret

Yanıtı MUTLAKA şu JSON formatında ver:
{
  "original_text": "<hekimin orijinal metni>",
  "simplified_text": "<basit Türkçe açıklama>",
  "tid_words": ["<kelime1>", "<kelime2>"],
  "animation_sequence": [
    {"word": "<kelime>", "gesture": "<jest_kodu>", "duration_ms": 800}
  ],
  "key_points": ["<önemli nokta 1>", "<önemli nokta 2>"]
}"""


class MedicalLLM:
    def __init__(self):
        self.client = None
        self.model = "claude-sonnet-4-6"
        self._init_client()

    def _init_client(self):
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return
        if not ANTHROPIC_AVAILABLE:
            return
        self.client = anthropic.AsyncAnthropic(api_key=api_key)

    async def patient_to_doctor(self, patient_text: str) -> dict:
        """İşitme engelli hastanın metnini tıbbi klinik özete çevirir."""
        if not self.client:
            return self._mock_patient_to_doctor(patient_text)

        try:
            message = await self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=SYSTEM_PROMPT_PATIENT_TO_DOCTOR,
                messages=[
                    {"role": "user", "content": f"Hasta ifadesi: {patient_text}"}
                ],
            )
            raw = message.content[0].text.strip()
            # JSON bloğunu temizle
            if "```json" in raw:
                raw = raw.split("```json")[1].split("```")[0].strip()
            elif "```" in raw:
                raw = raw.split("```")[1].split("```")[0].strip()
            return json.loads(raw)
        except Exception as e:
            return self._mock_patient_to_doctor(patient_text, error=str(e))

    async def doctor_to_patient(self, doctor_text: str) -> dict:
        """Hekim metnini basit Türkçe + TİD animasyon dizisine çevirir."""
        if not self.client:
            return self._mock_doctor_to_patient(doctor_text)

        try:
            message = await self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=SYSTEM_PROMPT_DOCTOR_TO_PATIENT,
                messages=[
                    {"role": "user", "content": f"Hekim metni: {doctor_text}"}
                ],
            )
            raw = message.content[0].text.strip()
            if "```json" in raw:
                raw = raw.split("```json")[1].split("```")[0].strip()
            elif "```" in raw:
                raw = raw.split("```")[1].split("```")[0].strip()
            return json.loads(raw)
        except Exception as e:
            return self._mock_doctor_to_patient(doctor_text, error=str(e))

    def _mock_patient_to_doctor(self, text: str, error: Optional[str] = None) -> dict:
        result = {
            "patient_words": text,
            "clinical_summary": f"Hasta ifadesi: '{text}'. Klinik değerlendirme için API anahtarı gereklidir.",
            "possible_conditions": ["Semptom değerlendirmesi için hekim muayenesi gerekli"],
            "urgency": "orta",
            "follow_up_questions": [
                "Şikayetiniz ne zaman başladı?",
                "Ağrı var mı, varsa 1-10 arası kaç?",
                "Daha önce benzer şikayet yaşadınız mı?",
            ],
        }
        if error:
            result["_api_error"] = error
        return result

    def _mock_doctor_to_patient(self, text: str, error: Optional[str] = None) -> dict:
        words = text.split()[:8]
        animation_seq = [
            {"word": w, "gesture": f"gesture_{i}", "duration_ms": 800}
            for i, w in enumerate(words)
        ]
        result = {
            "original_text": text,
            "simplified_text": text,
            "tid_words": words,
            "animation_sequence": animation_seq,
            "key_points": ["API anahtarı eklendiğinde gerçek TİD çevirisi aktif olacaktır."],
        }
        if error:
            result["_api_error"] = error
        return result
