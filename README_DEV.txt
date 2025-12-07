
# VerifyAI Backend (Google-powered) - Skeleton

This folder contains a FastAPI-based backend skeleton intended to be used as the "brain"
behind the VerifyAI Chrome extension or any other client (dashboard, web app, etc.).

## What the developer needs to do

1. Install dependencies:
   pip install -r requirements.txt

2. Configure Google Cloud:
   - Enable Cloud Vision API.
   - Enable Gemini / Vertex AI generative APIs.
   - Create a Service Account and download a JSON key.
   - Point GOOGLE_APPLICATION_CREDENTIALS to that JSON.
   - Set GEMINI_API_KEY if using the google-generativeai client.

3. Implement in main.py:
   - In `analyze_image_with_google_vision`, call the actual Vision client
     (ImageAnnotatorClient) and enrich the BreakdownItem list.
   - In `analyze_with_gemini`, call the Gemini model (e.g., gemini-1.5-flash)
     with the given prompt, parse the response, and return a BreakdownItem
     containing the summarized analysis in Hebrew.

4. Run locally:
   python main.py
   # then open http://localhost:8000/docs

5. Deploy:
   - Can be deployed on Render / Railway / Fly.io / Cloud Run.
   - Expose the base URL (e.g. https://verifyai-backend.onrender.com).
   - Set this base URL in the Chrome extension popup.js:
     const API_BASE = "https://verifyai-backend.onrender.com";

## API structure

- POST /analyze/image
  - multipart/form-data, field: file (image/*)
  - returns: AnalysisResponse JSON

- POST /analyze/image-from-url
  - JSON: { "url": "...", "context": "..." }
  - returns: AnalysisResponse JSON  (to be implemented)

- POST /analyze/text
  - JSON: { "text": "...", "context": "..." }
  - returns: AnalysisResponse JSON

## AnalysisResponse format

{
  "verdict": "string",
  "risk_label": "HIGH_RISK | MEDIUM_RISK | LOW_RISK | REVIEW",
  "confidence": 0-100,
  "breakdown": [
    { "label": "string", "detail": "string" },
    ...
  ]
}

With this structure, the frontend / Chrome extension can display:
- a human-readable verdict,
- a risk badge,
- confidence bar,
- a breakdown bullet list.

