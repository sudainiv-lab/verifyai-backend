
import os
import io
from typing import List, Optional

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# הערה:
# המפתח שיקח את הפרויקט הזה יצטרך להתקין את ספריות גוגל הרשמיות:
# google-cloud-vision, google-generativeai (או vertexai), ועוד.
#
# התקנות לדוגמה:
#   pip install fastapi uvicorn[standard] python-multipart pydantic
#   pip install google-cloud-vision google-generativeai
#
# קובץ זה נותן שלד מלא, עם TODO למימוש בפועל.

app = FastAPI(
    title="VerifyAI Backend (Google-powered)",
    version="0.1.0",
    description="שרת API שמנתח תמונות וטקסטים באמצעות Google Cloud Vision + Gemini, ומחזיר ציון סיכון."
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # production: לצמצם לדומיינים ספציפיים
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BreakdownItem(BaseModel):
    label: str
    detail: str


class AnalysisResponse(BaseModel):
    verdict: str
    risk_label: str   # HIGH_RISK / MEDIUM_RISK / LOW_RISK / REVIEW
    confidence: int   # 0-100
    breakdown: List[BreakdownItem]


class TextRequest(BaseModel):
    text: str
    context: Optional[str] = None  # למשל סוג התלונה: משלוחים, ביטוח וכו'


class ImageFromUrlRequest(BaseModel):
    url: str
    context: Optional[str] = None


# --------- TODO: חיבור ל-Google Cloud Vision ---------

def analyze_image_with_google_vision(image_bytes: bytes) -> List[BreakdownItem]:
    """ניתוח בסיסי של התמונה בעזרת Google Cloud Vision (מטא, לייבלים, OCR).
    כאן המפתח מחבר את קריאות ה-API האמיתיות.
    """
    items: List[BreakdownItem] = []

    # דוגמה למידע שתוכלו להחזיר אחרי שימוש ב-Vision:
    # - מה מופיע בתמונה
    # - זיהוי טקסט
    # - מאפייני תמונה
    #
    # from google.cloud import vision
    # client = vision.ImageAnnotatorClient()
    # image = vision.Image(content=image_bytes)
    # response = client.label_detection(image=image)
    # for label in response.label_annotations:
    #     ...

    size_kb = len(image_bytes) / 1024.0
    items.append(BreakdownItem(
        label="גודל קובץ",
        detail=f"גודל התמונה ~{size_kb:.1f}KB (נבדק לצורך הערכת דחיסה/איכות)."
    ))

    # כאן המפתח יוסיף:
    # - תיאור אובייקטים (labels)
    # - OCR (text detection)
    # - תובנות נוספות

    return items


# --------- TODO: חיבור ל-Gemini / Vertex AI ---------

def analyze_with_gemini(prompt: str) -> BreakdownItem:
    """שימוש ב-Gemini (מודל טקסט) כדי לנתח האם יש חשד להונאה.
    כאן המפתח יחבר את google-generativeai / vertexai.
    """
    # דוגמת שימוש (למפתח):
    # import google.generativeai as genai
    # genai.configure(api_key=os.environ["GEMINI_API_KEY"])
    # model = genai.GenerativeModel("gemini-1.5-flash")
    # resp = model.generate_content(prompt)
    #
    # ואז לפענח את resp.text כטקסט מפורמט (למשל JSON / bullet points).
    #
    # לצורך skeleton נחזיר טקסט placeholder.

    return BreakdownItem(
        label="ניתוח מודל שפה",
        detail="התוצאה כאן אמורה להגיע מ-Gemini לאחר ניתוח הטקסט והתיאור."
    )


def aggregate_risk_score(vision_items: List[BreakdownItem], extra_item: BreakdownItem) -> AnalysisResponse:
    """בונה ציון סיכון מילולי ומספרי בהתאם לפלט שמגיע מגוגל (MVP).
    כאן אפשר להתחיל מחוקים פשוטים ובהמשך לשפר.
    """
    # לוגיקת MVP:
    # כרגע ניתן ציון קבוע בינוני + REVIEW, רק כדי שיהיה מוצר חי;
    # המפתח יכול לשנות ולהגביר את החוכמה בהמשך.
    verdict = "דורש בדיקה ידנית – יש אינדיקציה אפשרית לחוסר התאמה."
    risk_label = "REVIEW"
    confidence = 70

    breakdown = list(vision_items) + [extra_item]

    return AnalysisResponse(
        verdict=verdict,
        risk_label=risk_label,
        confidence=confidence,
        breakdown=breakdown
    )


# --------- Endpoints ---------

@app.post("/analyze/image", response_model=AnalysisResponse)
async def analyze_image(file: UploadFile = File(...)):
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty file")

    # 1) Vision
    vision_items = analyze_image_with_google_vision(raw)

    # 2) Gemini – אפשר להעביר סיכום תיאור התמונה + הקשר עסקי
    gemini_prompt = (
        "You are analyzing an image related to a delivery complaint. "
        "The previous step extracted some signals (size, labels, OCR). "
        "Based on these signals and assuming a customer claims that the order was damaged or spoiled, "
        "explain briefly (in Hebrew) whether this image could be suspicious or not, and why."
    )
    gemini_item = analyze_with_gemini(gemini_prompt)

    # 3) Aggregation
    response = aggregate_risk_score(vision_items, gemini_item)
    return response


@app.post("/analyze/image-from-url", response_model=AnalysisResponse)
async def analyze_image_from_url(req: ImageFromUrlRequest):
    # כאן המפתח יוריד את התמונה מה-URL, ואז יריץ את אותה לוגיקה של analyze_image
    raise HTTPException(status_code=501, detail="Not implemented in this skeleton. The developer should implement URL fetching.")


@app.post("/analyze/text", response_model=AnalysisResponse)
async def analyze_text(req: TextRequest):
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")

    # פרומפט טיפוסי לג'מיני עבור טקסט תלונה:
    prompt = f"""You are analyzing a customer's complaint related to delivery service.
    The text is in Hebrew or English. Your goal is to evaluate if the complaint looks:
    - authentic and specific, or
    - templated / AI-generated / exaggerated,
    and provide a short explanation in Hebrew.

    Complaint text:
    """{text}"""

    Respond with a short risk assessment (HIGH/MEDIUM/LOW) and a one-sentence explanation in Hebrew.
    """

    gemini_item = analyze_with_gemini(prompt)

    # MVP: נניח שבלי חוקים מתקדמים, הכל REVIEW בינוני.
    verdict = "תלונה דורשת בדיקה – ניתוח ראשוני ממודל השפה."
    risk_label = "REVIEW"
    confidence = 65

    breakdown = [gemini_item]

    return AnalysisResponse(
        verdict=verdict,
        risk_label=risk_label,
        confidence=confidence,
        breakdown=breakdown
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
