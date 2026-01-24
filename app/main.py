from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError
from io import BytesIO
from difflib import SequenceMatcher
import os
from fastapi.middleware.cors import CORSMiddleware

from app.ai_extractor import extract_from_image
from app.pdf_utils import pdf_to_images

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
     allow_origins=[
        "http://localhost:5173",   # local frontend
        "http://localhost:5174/",
        "http://wcdchrms.in/"  # production frontend (if any)
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# -------------------- UTILS --------------------

def strict_number_match(expected, detected):
    try:
        return float(expected) == float(detected)
    except Exception:
        return False


def strict_year_match(expected, detected):
    try:
        return int(expected) == int(detected)
    except Exception:
        return False


def fuzzy_text_match(a, b, threshold=0.75):
    a = str(a).lower().strip()
    b = str(b).lower().strip()
    ratio = SequenceMatcher(None, a, b).ratio()
    return ratio >= threshold, round(ratio, 2)


# -------------------- VERIFY API --------------------

@app.post("/verify-education-certificate")
async def verify_education_certificate(
    qualification: str = Form(...),
    degreeName: str = Form(...),
    board: str = Form(...),
    yearOfPassing: int = Form(...),
    percentage: float = Form(...),
    document: UploadFile = File(...)
):
    file_bytes = await document.read()
    extracted_results = []

    try:
        # ---------- FILE TYPE HANDLING ----------
        if document.content_type in ["image/jpeg", "image/png"]:
            image = Image.open(BytesIO(file_bytes))
            image.verify()
            image = Image.open(BytesIO(file_bytes)).convert("RGB")

            extracted_results.append(
                extract_from_image(image, doc_type="education")
            )

        elif document.content_type == "application/pdf":
            images = pdf_to_images(file_bytes)

            if not images:
                raise HTTPException(status_code=400, detail="PDF contains no pages")

            for img in images:
                extracted_results.append(
                    extract_from_image(img, doc_type="education")
                )

        else:
            raise HTTPException(status_code=400, detail="Unsupported file type")

    except UnidentifiedImageError:
        raise HTTPException(status_code=400, detail="Invalid or corrupted file")

    # -------------------- INPUT → INTERNAL FIELD MAP --------------------

    input_data = {
        "qualification": qualification,
        "degree_name": degreeName,
        "board_university": board,
        "year_of_passing": yearOfPassing,
        "percentage": percentage
    }

    fields = list(input_data.keys())

    # -------------------- MERGE BEST CONFIDENCE --------------------

    extracted = {}
    for field in fields:
        best = max(
            extracted_results,
            key=lambda x: x.get(field, {}).get("confidence", 0)
        )
        extracted[field] = best[field]

    # -------------------- VALIDATION --------------------

    mismatches = []
    confidence_sum = 0
    text_matches = 0

    is_year_of_passing_valid = True
    is_percentage_valid = True

    for field in fields:
        detected_value = extracted[field]["value"]
        confidence = extracted[field]["confidence"]
        confidence_sum += confidence

        # ---------- STRICT ----------
        if field == "year_of_passing":
            match = strict_year_match(input_data[field], detected_value)
            is_year_of_passing_valid = match

        elif field == "percentage":
            match = strict_number_match(input_data[field], detected_value)
            is_percentage_valid = match

        # ---------- FUZZY ----------
        else:
            match, similarity = fuzzy_text_match(
                input_data[field], detected_value
            )
            if match:
                text_matches += 1

        if not match:
            mismatches.append({
                "field": field,
                "expected": input_data[field],
                "detected": detected_value
            })

    confidence_score = round(confidence_sum / len(fields), 2)

    # -------------------- FINAL DECISION --------------------

    if not is_year_of_passing_valid or not is_percentage_valid:
        verification_result = "NOT_MATCHED"
    elif text_matches >= 2:
        verification_result = "MATCHED"
    else:
        verification_result = "PARTIAL_MATCH"

    # -------------------- RESPONSE --------------------

    return JSONResponse({
        "status": "success",
        "verification_result": verification_result,
        "confidence_score": confidence_score,
        "is_year_of_passing_valid": is_year_of_passing_valid,
        "is_percentage_valid": is_percentage_valid,
        "extracted_data": extracted,
        "mismatch_fields": mismatches,
        "document_type": "Education Certificate",
        "tampered": False
    })

@app.post("/extract")
async def extract_document(
    file: UploadFile = File(...),
    doc_type: str = Form("generic")
):
    """
    Upload document (image/pdf) and get structured JSON
    """
    temp_path = os.path.join(UPLOAD_DIR, file.filename)

    # Save uploaded file
    with open(temp_path, "wb") as f:
        f.write(await file.read())

    extracted_results = []

    # PDF
    if file.filename.lower().endswith(".pdf"):
        images = pdf_to_images(temp_path)
        for img in images:
            result = extract_from_image(img, doc_type)
            extracted_results.append(result)
    else:  # Image
        img = Image.open(temp_path)
        result = extract_from_image(img, doc_type)
        extracted_results.append(result)

    os.remove(temp_path)
    return JSONResponse({"extracted_data": extracted_results})
