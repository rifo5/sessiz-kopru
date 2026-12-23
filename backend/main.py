import os
import base64
import json
import asyncio
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from models.tid_recognizer import TIDRecognizer, get_gesture_guide
from models.medical_llm import MedicalLLM
from models.asr import ASRProcessor

app = FastAPI(title="KlaraBridge API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files (frontend)
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
app.mount("/static", StaticFiles(directory=frontend_path), name="static")

try:
    tid_recognizer = TIDRecognizer()
except Exception as e:
    print(f"[UYARI] TIDRecognizer baslatılamadı: {e} — kamera modu devre dışı")
    class _FallbackTID:
        def process_frame(self, _): return {"gesture": "none", "text": "", "landmarks": [], "confidence": 0}
    tid_recognizer = _FallbackTID()

medical_llm = MedicalLLM()
asr_processor = ASRProcessor()


class TextRequest(BaseModel):
    text: str
    role: str = "patient"  # "patient" veya "doctor"


class AudioRequest(BaseModel):
    audio_base64: str
    sample_rate: int = 16000


@app.get("/")
async def root():
    index_path = os.path.join(frontend_path, "index.html")
    return FileResponse(index_path)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "KlaraBridge"}


@app.get("/api/gesture-guide")
async def gesture_guide():
    """Tüm tanınabilir TİD jestlerini ve açıklamalarını döner."""
    return {"gestures": get_gesture_guide()}


@app.post("/api/translate/text")
async def translate_text(req: TextRequest):
    """
    Metin çevirisi:
    - role=patient: Türkçe metin → tıbbi yorumlama + hekim için özet
    - role=doctor: Hekim metni → TİD animasyon komutları + hasta için sadeleştirme
    """
    if req.role == "patient":
        result = await medical_llm.patient_to_doctor(req.text)
    else:
        result = await medical_llm.doctor_to_patient(req.text)
    return result


@app.post("/api/asr")
async def speech_to_text(req: AudioRequest):
    """Ses kaydını metne çevirir (hekim konuşması)."""
    audio_bytes = base64.b64decode(req.audio_base64)
    text = await asr_processor.transcribe(audio_bytes, req.sample_rate)
    return {"text": text}


@app.websocket("/ws/gesture")
async def gesture_websocket(websocket: WebSocket):
    """
    Gerçek zamanlı TİD tanıma WebSocket.
    Client: base64 JPEG frame gönderir.
    Server: tanınan jest + çeviri gönderir.
    """
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)

            if msg.get("type") == "frame":
                image_b64 = msg["image"]
                image_bytes = base64.b64decode(image_b64)

                gesture_result = tid_recognizer.process_frame(image_bytes)

                if gesture_result["gesture"] != "none":
                    translation = await medical_llm.patient_to_doctor(
                        gesture_result["text"]
                    )
                    response = {
                        "type": "gesture_result",
                        "gesture": gesture_result["gesture"],
                        "tid_text": gesture_result["text"],
                        "landmarks": gesture_result.get("landmarks", []),
                        "confidence": gesture_result.get("confidence", 0),
                        "translation": translation,
                    }
                else:
                    response = {
                        "type": "tracking",
                        "gesture": "none",
                        "landmarks": gesture_result.get("landmarks", []),
                    }

                await websocket.send_text(json.dumps(response))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        await websocket.send_text(json.dumps({"type": "error", "message": str(e)}))


@app.websocket("/ws/avatar")
async def avatar_websocket(websocket: WebSocket):
    """
    Hekim konuşmasını TİD avatar animasyonuna çevirir.
    Client: metin veya ses gönderir.
    Server: avatar animasyon frame'leri + TİD kelimeleri gönderir.
    """
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)

            if msg.get("type") == "doctor_text":
                text = msg["text"]
                result = await medical_llm.doctor_to_patient(text)
                animation_seq = result.get("animation_sequence", [])

                await websocket.send_text(json.dumps({
                    "type": "avatar_sequence",
                    "simplified_text": result.get("simplified_text", text),
                    "tid_words": result.get("tid_words", []),
                    "animation_sequence": animation_seq,
                }))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        await websocket.send_text(json.dumps({"type": "error", "message": str(e)}))
