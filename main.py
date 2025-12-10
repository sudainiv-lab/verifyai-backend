import os
import base64
from typing import List

from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google.cloud import vision


# ---------- הגדרת קלאסים לפיידנטיק ----------

class TextCheckRequest(BaseModel):
    text: str


class TextCheckResponse(BaseModel):
    is_ai_suspected: bool
    confidence: float
    reasons: List[str]


class ImageCheckResponse(BaseModel):
    is_ai_suspected: bool
    confidence: float
    reasons: List[str]


# ---------- הכנת קרדנשיילס של גוגל מ-ENV ----------

def setup_gcp_credentials():
    """
    אם יש משתנה סביבה GOOGLE_APPLICATION_CREDENTIALS_BASE64
    נפרוס אותו לקובץ JSON זמני ונגדיר אותו כ-GOOGLE_APPLICATION_CREDENTIALS.
    """
    if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        # כבר מוגדר – לא נוגעים
        return

    b64_key = os.getenv("GOOGLE_APPLICATION_CREDENTIALS_BASE64")
    if not b64_key:
        # אין מפתח – ה-API ייכשל אבל לא נקריס את השרת
        print("WARNING: GOOGLE_APPLICATION_CREDENTIALS_BASE64 not set")
        return

    try:
        key_bytes = base64.b64decode(b64_key)
        key_path = "/tmp/gcp-key.json"
        with open(key_path, "wb") as f:
            f.write(key_bytes)
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = key_path
        print("GCP credentials written to /tmp/gcp-key.json")
    except Exception as e:
        print(f"ERROR setting up GCP credentials: {e}")


setup_gcp_credentials()

# ---------- יצירת אפליקציית FastAPI ----------

app = FastAPI(
    title="VerifyAI Backend",
    description="Real backend using Google Cloud Vision to detect spoofed / fake images.",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # בדמו אפשר הכל; בפרודקשן תצמצם לדומיינים שלך.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# לקוח גוגל ויז'ן – ישתמש בקרדנשיילס מה־ENV
vision_client = vision.ImageAnnotatorClient()


@app.get("/")
def healthcheck():
    return {"status": "ok", "message": "VerifyAI backend is live"}


# ---------- ניתוח טקסט (כרגע לוגיקה פשוטה, בלי מודל גוגל) ----------

@app.post("/analyze-text", response_model=TextCheckResponse)
async def analyze_text(payload: TextCheckRequest):
    """
    כרגע: לוגיקה פשוטה כדי לתת תשובה.
    בשלב הבא נוכל לחבר מודל טקסט (למשל Gemini) אם תפתח לזה API Key.
    """
    text = payload.text.strip()
    reasons: List[str] = []
    score = 0.3  # ברירת מחדל – נראה אנושי

    if len(text) > 800:
        score += 0.3
        reasons.append("הטקסט מאוד ארוך ומובנה, מה שמזכיר טקסט AI.")

    lowered = text.lower()
    if "as an ai language model" in lowered:
        score = 0.99
        reasons.append("הטקסט מכיל ביטוי קלאסי של מודלי AI ('as an AI language model').")

    formal_markers = ["in conclusion", "overall", "moreover", "furthermore"]
    if any(w in lowered for w in formal_markers):
        score += 0.2
        reasons.append("השפה פורמלית מאוד, אופיינית לתגובות AI.")

    is_ai = score >= 0.6
    score = max(0.0, min(score, 0.99))

    if not reasons:
        reasons.append("לא נמצאו סימנים חזקים ל-AI, אבל הבדיקה כאן בסיסית בלבד.")

    return TextCheckResponse(
        is_ai_suspected=is_ai,
        confidence=round(score, 2),
        reasons=reasons,
    )


# ---------- ניתוח תמונה – חיבור אמיתי ל-Google Cloud Vision ----------

LIKELIHOOD_SCORES = {
    vision.Likelihood.UNKNOWN: 0.5,
    vision.Likelihood.VERY_UNLIKELY: 0.0,
    vision.Likelihood.UNLIKELY: 0.1,
    vision.Likelihood.POSSIBLE: 0.4,
    vision.Likelihood.LIKELY: 0.7,
    vision.Likelihood.VERY_LIKELY: 0.9,
}


@app.post("/analyze-image", response_model=ImageCheckResponse)
async def analyze_image(
    file: UploadFile = File(...),
    context: str = Form("", description="optional context like 'food_damage' or 'receipt'"),
):
    """
    זו כבר בדיקה אמיתית:
    - קורא את התמונה
    - שולח ל-Google Cloud Vision עם SAFE_SEARCH_DETECTION
    - משתמש בשדה spoof כדי להבין אם התמונה נראית מזויפת / מונפלת.
    """

    content = await file.read()
    image = vision.Image(content=content)

    try:
        response = vision_client.safe_search_detection(image=image)
    except Exception as e:
        # אם יש בעיה בקרדנשיילס או ב-API – נחזיר שגיאה רכה במקום להפיל את השרת
        return ImageCheckResponse(
            is_ai_suspected=False,
            confidence=0.0,
            reasons=[
                "קריאה ל-Google Cloud Vision נכשלה.",
                f"שגיאה: {e}",
                "בדוק שה-Service Account וה-ENV ב-Render מוגדרים נכון.",
            ],
        )

    if response.error.message:
        return ImageCheckResponse(
            is_ai_suspected=False,
            confidence=0.0,
            reasons=[
                "Google Vision החזיר שגיאה.",
                response.error.message,
            ],
        )

    safe = response.safe_search_annotation

    spoof_score = LIKELIHOOD_SCORES.get(safe.spoof, 0.3)

    reasons: List[str] = []

    if safe.spoof in (vision.Likelihood.LIKELY, vision.Likelihood.VERY_LIKELY):
        reasons.append("Google Cloud Vision מסמן את התמונה כ-LIKELY / VERY_LIKELY spoof (מניפולציה/בובה).")
    elif safe.spoof == vision.Likelihood.POSSIBLE:
        reasons.append("Google Cloud Vision נותן רמת POSSIBLE spoof – ייתכן שמדובר בתמונה לא טבעית.")
    else:
        reasons.append("Google Cloud Vision לא מזהה אינדיקציה חזקה לתמונה מזויפת (spoof נמוך).")

    # נוסיף גם מידע קצת על שאר המדדים – זה עוזר לפיינוח ידני אם צריך
    reasons.append(
        f"safe_search summary – adult: {vision.Likelihood.Name(safe.adult)}, "
        f"violence: {vision.Likelihood.Name(safe.violence)}, "
        f"racy: {vision.Likelihood.Name(safe.racy)}, "
        f"spoof: {vision.Likelihood.Name(safe.spoof)}."
    )

    if context:
        reasons.append(f"Context שסופק לבודק: {context}")

    is_ai_suspected = spoof_score >= 0.6

    return ImageCheckResponse(
        is_ai_suspected=is_ai_suspected,
        confidence=round(spoof_score, 2),
        reasons=reasons,
    )
