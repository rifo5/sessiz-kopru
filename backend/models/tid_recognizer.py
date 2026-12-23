"""
TİD (Türk İşaret Dili) Tanıma Modülü
MediaPipe hand landmarks + açı/mesafe tabanlı gelişmiş jest analizi.
"""

import math
import numpy as np
from collections import Counter
from typing import Optional

try:
    import mediapipe as mp
    import cv2
    if not hasattr(mp, 'solutions'):
        MEDIAPIPE_AVAILABLE = False
    else:
        MEDIAPIPE_AVAILABLE = True
except ImportError:
    MEDIAPIPE_AVAILABLE = False
    mp = None
    cv2 = None


# ─── TİD JESTLERİ SÖZLÜĞÜ ────────────────────────────────────────────────────
# Her jest için: (Türkçe metin, kategori, açıklama)
TID_GESTURES = {
    # Temel karşılıklar
    "evet":           ("Evet",                         "temel",    "Baş parmak yukarı"),
    "hayir":          ("Hayır",                        "temel",    "Baş parmak aşağı"),
    "iyi":            ("İyiyim",                       "temel",    "OK işareti"),
    "tesekkur":       ("Teşekkür ederim",              "temel",    "İki el açık, yukarı"),
    "anlamadim":      ("Anlamadım, tekrar söyler misiniz?", "temel", "El sallama"),
    "lutfen":         ("Lütfen",                       "temel",    "Açık el göğse doğru"),

    # Semptomlar
    "agri":           ("Ağrım var",                   "semptom",  "Yumruk, sallanma"),
    "bas_agrisi":     ("Baş ağrım var",               "semptom",  "İşaret parmağı şakağa"),
    "karin_agrisi":   ("Karın ağrım var",             "semptom",  "Karın bölgesinde yumruk"),
    "gogus_agrisi":   ("Göğüs ağrım var",             "semptom",  "El göğse baskı"),
    "sirt_agrisi":    ("Sırt ağrım var",              "semptom",  "El arkaya"),
    "boyun_agrisi":   ("Boyun ağrım var",             "semptom",  "El boyuna"),
    "nefes_darligi":  ("Nefes darlığım var",          "semptom",  "İki el göğüste"),
    "ates":           ("Ateşim var",                  "semptom",  "El alna"),
    "bulanti":        ("Bulantım var",                "semptom",  "El ağza, dışa"),
    "bas_donmesi":    ("Başım dönüyor",               "semptom",  "İşaret parmağı baş çevresinde"),
    "yorgunluk":      ("Çok yorgunum",                "semptom",  "İki el aşağı, sarkık"),
    "uyku":           ("Uyku sorunum var",            "semptom",  "El yana, baş eğik"),

    # Acil
    "acil":           ("Acil yardım lazım!",          "acil",     "İki yumruk yukarı"),
    "yardim":         ("Yardıma ihtiyacım var",       "acil",     "Tek işaret parmağı yukarı"),
    "dusme":          ("Düştüm / Kendimi tutamıyorum","acil",     "El aşağı kaydırma"),

    # Sorular / Bilgi
    "nerede":         ("Tuvalet nerede?",             "soru",     "İki el açık, sorgulayıcı"),
    "ne_zaman":       ("Ne zaman?",                   "soru",     "El bileğe"),
    "nasil":          ("Nasıl?",                      "soru",     "Açık el, öne doğru"),

    # İhtiyaçlar
    "ilac":           ("İlaç almam gerekiyor",        "ihtiyac",  "El ağza, yutma hareketi"),
    "su":             ("Su istiyorum",                "ihtiyac",  "V işareti ağza doğru"),
    "tuvalete":       ("Tuvalete gitmem lazım",       "ihtiyac",  "T harfi"),
    "oturmak":        ("Oturmak istiyorum",           "ihtiyac",  "İki el aşağı, oturma"),
}

CATEGORY_COLORS = {
    "temel":   "#2563eb",
    "semptom": "#dc2626",
    "acil":    "#7c3aed",
    "soru":    "#d97706",
    "ihtiyac": "#16a34a",
}


# ─── LANDMARK ANALİZİ ─────────────────────────────────────────────────────────

def dist(a, b):
    return math.sqrt((a.x - b.x)**2 + (a.y - b.y)**2 + (a.z - b.z)**2)

def angle_3pts(a, b, c):
    """b merkez olmak üzere a-b-c açısı (derece)."""
    ba = (a.x - b.x, a.y - b.y)
    bc = (c.x - b.x, c.y - b.y)
    dot = ba[0]*bc[0] + ba[1]*bc[1]
    mag = math.sqrt(ba[0]**2+ba[1]**2) * math.sqrt(bc[0]**2+bc[1]**2)
    if mag < 1e-6:
        return 0.0
    return math.degrees(math.acos(max(-1, min(1, dot/mag))))

def finger_up(lm, tip, pip):
    return lm[tip].y < lm[pip].y - 0.02

def finger_curl(lm, tip, pip, mcp):
    """Parmak kıvrılma oranı 0..1"""
    straight = dist(lm[mcp], lm[tip])
    bent = dist(lm[mcp], lm[pip]) + dist(lm[pip], lm[tip])
    if bent < 1e-6:
        return 0
    return 1 - (straight / bent)

def extended_count(lm):
    fingers = [(8,6,5), (12,10,9), (16,14,13), (20,18,17)]
    c = sum(1 for tip,pip,mcp in fingers if finger_up(lm, tip, pip))
    # baş parmak
    if abs(lm[4].x - lm[3].x) > 0.04:
        c += 1
    return c

def thumb_up_check(lm):
    return (lm[4].y < lm[3].y - 0.04 and
            not finger_up(lm, 8, 6) and
            not finger_up(lm, 12, 10))

def thumb_down_check(lm):
    return (lm[4].y > lm[3].y + 0.04 and
            not finger_up(lm, 8, 6) and
            not finger_up(lm, 12, 10))

def ok_sign(lm):
    d = dist(lm[4], lm[8])
    return d < 0.06 and finger_up(lm, 12, 10)

def v_sign(lm):
    return (finger_up(lm, 8, 6) and finger_up(lm, 12, 10) and
            not finger_up(lm, 16, 14) and not finger_up(lm, 20, 18))

def pointing_index(lm):
    return (finger_up(lm, 8, 6) and
            not finger_up(lm, 12, 10) and
            not finger_up(lm, 16, 14) and
            not finger_up(lm, 20, 18))

def open_hand(lm):
    return extended_count(lm) >= 4

def closed_fist(lm):
    return extended_count(lm) == 0

def three_fingers(lm):
    return (finger_up(lm,8,6) and finger_up(lm,12,10) and
            finger_up(lm,16,14) and not finger_up(lm,20,18))

def pinch(lm):
    return dist(lm[4], lm[8]) < 0.05

def wrist_y(lm):   return lm[0].y
def wrist_x(lm):   return lm[0].x
def hand_cx(lm):   return lm[9].x
def hand_cy(lm):   return lm[9].y
def index_tip_y(lm): return lm[8].y
def middle_tip_y(lm): return lm[12].y


# ─── SINIFLANDIRICI ───────────────────────────────────────────────────────────

def classify_single_hand(lm, hand_label="Right") -> tuple[str, float]:
    """Tek elden jest sınıflandırması. (jest_kodu, güven) döner."""

    ext = extended_count(lm)
    wy = wrist_y(lm)
    cx = hand_cx(lm)
    cy = hand_cy(lm)

    # ── Baş parmak jestleri ──
    if thumb_up_check(lm):
        return ("evet", 0.88)
    if thumb_down_check(lm):
        return ("hayir", 0.88)

    # ── OK işareti ──
    if ok_sign(lm):
        return ("iyi", 0.90)

    # ── V işareti (iki parmak) ──
    if v_sign(lm):
        return ("su", 0.75)

    # ── Tek işaret parmağı yukarı ──
    if pointing_index(lm):
        tip_y = index_tip_y(lm)
        if tip_y < 0.35:
            return ("yardim", 0.83)
        if tip_y < 0.55:
            # işaret parmağı şakağa yakınsa → baş ağrısı
            if cx > 0.6 or cx < 0.4:
                return ("bas_agrisi", 0.78)
            return ("yardim", 0.75)

    # ── Açık el ──
    if open_hand(lm):
        if cy < 0.35:
            return ("tesekkur", 0.75)
        if wy < 0.40:
            return ("ates", 0.72)
        return ("lutfen", 0.70)

    # ── Yumruk ──
    if closed_fist(lm):
        if wy < 0.35:
            return ("acil", 0.85)
        return ("agri", 0.78)

    # ── 3 parmak ──
    if three_fingers(lm):
        return ("ilac", 0.74)

    # ── Çimdik / pinch ──
    if pinch(lm):
        return ("ne_zaman", 0.72)

    return ("none", 0.0)


def classify_two_hands(lm1, lm2) -> tuple[str, float]:
    """İki elle yapılan jestler."""
    both_fist = closed_fist(lm1) and closed_fist(lm2)
    both_open = open_hand(lm1) and open_hand(lm2)
    both_up   = lm1[0].y < 0.40 and lm2[0].y < 0.40

    if both_fist and both_up:
        return ("acil", 0.92)
    if both_fist:
        return ("nefes_darligi", 0.83)
    if both_open and lm1[9].y < 0.40 and lm2[9].y < 0.40:
        return ("tesekkur", 0.87)
    if both_open:
        return ("yorgunluk", 0.72)

    # Bir el yumruk, diğer açık → karın ağrısı
    if (closed_fist(lm1) and open_hand(lm2)) or (open_hand(lm1) and closed_fist(lm2)):
        return ("karin_agrisi", 0.76)

    return ("none", 0.0)


# ─── ANA SINIF ────────────────────────────────────────────────────────────────

class TIDRecognizer:
    def __init__(self):
        self.mp_hands = None
        self.hands = None
        self._buffer: list[str] = []
        self._buf_size = 6
        self._last_sent = "none"
        self._hold_count = 0
        self._HOLD_LIMIT = 15   # aynı jesti bu kadar frame'den fazla gösterme
        self._init_mediapipe()

    def _init_mediapipe(self):
        if not MEDIAPIPE_AVAILABLE:
            return
        try:
            self.mp_hands = mp.solutions.hands
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=2,
                min_detection_confidence=0.65,
                min_tracking_confidence=0.55,
            )
        except Exception as e:
            print(f"[MediaPipe] başlatılamadı: {e}")
            self.hands = None

    def process_frame(self, image_bytes: bytes) -> dict:
        if not MEDIAPIPE_AVAILABLE or not self.hands:
            return self._empty()

        try:
            nparr = np.frombuffer(image_bytes, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if frame is None:
                return self._empty()

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.hands.process(rgb)

            if not results.multi_hand_landmarks:
                self._buffer.clear()
                self._last_sent = "none"
                self._hold_count = 0
                return self._empty()

            lm_lists = [h.landmark for h in results.multi_hand_landmarks]
            all_lm_data = [
                [{"x": l.x, "y": l.y, "z": l.z} for l in lm]
                for lm in lm_lists
            ]
            flat_landmarks = [pt for hand in all_lm_data for pt in hand]

            # Sınıflandır
            if len(lm_lists) >= 2:
                gesture, conf = classify_two_hands(lm_lists[0], lm_lists[1])
                if gesture == "none":
                    gesture, conf = classify_single_hand(lm_lists[0])
            else:
                gesture, conf = classify_single_hand(lm_lists[0])

            # Yumuşatma / kararlılık filtresi
            stable = self._stabilize(gesture)

            if stable != "none":
                text = TID_GESTURES[stable][0] if stable in TID_GESTURES else stable
                return {
                    "gesture": stable,
                    "text": text,
                    "confidence": conf,
                    "landmarks": flat_landmarks,
                    "category": TID_GESTURES[stable][1] if stable in TID_GESTURES else "",
                }

            return {
                "gesture": "none",
                "text": "",
                "confidence": 0,
                "landmarks": flat_landmarks,
            }

        except Exception as e:
            return {**self._empty(), "error": str(e)}

    def _stabilize(self, gesture: str) -> str:
        self._buffer.append(gesture)
        if len(self._buffer) > self._buf_size:
            self._buffer.pop(0)

        non_none = [g for g in self._buffer if g != "none"]
        if len(non_none) < 4:
            return "none"

        most_common = Counter(non_none).most_common(1)[0][0]
        if non_none.count(most_common) < 4:
            return "none"

        # Aynı jesti çok uzun süre bastırma
        if most_common == self._last_sent:
            self._hold_count += 1
            if self._hold_count > self._HOLD_LIMIT:
                return "none"
        else:
            self._hold_count = 0
            self._last_sent = most_common

        return most_common

    def _empty(self):
        return {"gesture": "none", "text": "", "confidence": 0, "landmarks": []}


def get_gesture_guide():
    """Frontend için jest rehberi listesi döner."""
    guide = []
    for code, (text, cat, desc) in TID_GESTURES.items():
        guide.append({
            "code": code,
            "text": text,
            "category": cat,
            "description": desc,
            "color": CATEGORY_COLORS.get(cat, "#64748b"),
        })
    return guide
