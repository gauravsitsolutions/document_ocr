from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError
from io import BytesIO
import os
from difflib import SequenceMatcher

from app.ai_extractor import extract_from_image
from app.pdf_utils import pdf_to_images

app = FastAPI()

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
    """
    Returns (matched: bool, similarity_score: float)
    """
    a = str(a).lower().strip()
    b = str(b).lower().strip()
    ratio = SequenceMatcher(None, a, b).ratio()
    return ratio >= threshold, round(ratio, 2)


# -------------------- VERIFY API --------------------

@app.post("/verify-education-certificate")
async def verify_education_certificate(
    qualification: str = Form(...),
    degree_name: str = Form(...),
    board_university: str = Form(...),
    year_of_passing: int = Form(...),
    percentage: float = Form(...),
    certificate_image: UploadFile = File(...)
):
    file_bytes = await certificate_image.read()
    extracted_results = []

    try:
        # Detect file type
        if certificate_image.content_type in ["image/jpeg", "image/png"]:
            image = Image.open(BytesIO(file_bytes))
            image.verify()
            image = Image.open(BytesIO(file_bytes)).convert("RGB")
            extracted_results.append(
                extract_from_image(image, doc_type="education")
            )

        elif certificate_image.content_type == "application/pdf":
            images = pdf_to_images(file_bytes)
            if not images:
                raise HTTPException(400, "PDF contains no pages")

            for img in images:
                extracted_results.append(
                    extract_from_image(img, doc_type="education")
                )

        else:
            raise HTTPException(400, "Unsupported file type")

    except UnidentifiedImageError:
        raise HTTPException(400, "Invalid or corrupted file")

    # -------------------- MERGE BEST CONFIDENCE --------------------

    fields = [
        "qualification",
        "degree_name",
        "board_university",
        "year_of_passing",
        "percentage"
    ]

    extracted = {}
    for field in fields:
        best = max(
            extracted_results,
            key=lambda x: x.get(field, {}).get("confidence", 0)
        )
        extracted[field] = best[field]

    mismatches = []
    confidence_sum = 0
    text_matches = 0
    total_text_fields = 3  # qualification, degree_name, board_university

    # -------------------- VALIDATION --------------------

    for field in fields:
        detected_value = extracted[field]["value"]
        confidence = extracted[field]["confidence"]
        confidence_sum += confidence

        # STRICT CHECKS
        if field == "year_of_passing":
            match = strict_year_match(year_of_passing, detected_value)

        elif field == "percentage":
            match = strict_number_match(percentage, detected_value)

        # FUZZY CHECKS
        else:
            expected_value = locals()[field]
            match, similarity = fuzzy_text_match(expected_value, detected_value)

            if match:
                text_matches += 1

        if not match:
            mismatches.append({
                "field": field,
                "expected": locals()[field],
                "detected": detected_value
            })

    confidence_score = round(confidence_sum / len(fields), 2)

    # -------------------- FINAL DECISION --------------------

    strict_failed = any(
        m["field"] in ["year_of_passing", "percentage"]
        for m in mismatches
    )

    if strict_failed:
        verification_result = "NOT_MATCHED"

    elif text_matches >= 2:  # MOST text content matched
        verification_result = "MATCHED"

    else:
        verification_result = "PARTIAL_MATCH"

    return JSONResponse({
        "status": "success",
        "verification_result": verification_result,
        "confidence_score": confidence_score,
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
