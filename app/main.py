from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse
from app.ai_extractor import extract_from_image
from app.pdf_utils import pdf_to_images
from PIL import Image
import os
from io import BytesIO
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError
from io import BytesIO

from app.ai_extractor import extract_from_image
from app.pdf_utils import pdf_to_images


app = FastAPI()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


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

    # 🔍 Detect file type
    content_type = certificate_image.content_type

    try:
        # 🖼️ IMAGE
        if content_type in ["image/jpeg", "image/png"]:
            image = Image.open(BytesIO(file_bytes))
            image.verify()
            image = Image.open(BytesIO(file_bytes)).convert("RGB")
            extracted_results.append(extract_from_image(image, doc_type="education"))

        # 📄 PDF
        elif content_type == "application/pdf":
            images = pdf_to_images(file_bytes)
            if not images:
                raise HTTPException(400, "PDF contains no pages")

            for img in images:
                extracted_results.append(
                    extract_from_image(img, doc_type="education")
                )

        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Upload JPG, PNG, or PDF."
            )

    except UnidentifiedImageError:
        raise HTTPException(
            status_code=400,
            detail="Invalid or corrupted image file"
        )

    # 🧠 Merge multi-page results (best confidence wins)
    extracted = {}
    fields = [
        "qualification",
        "degree_name",
        "board_university",
        "year_of_passing",
        "percentage"
    ]

    for field in fields:
        best = max(
            extracted_results,
            key=lambda x: x.get(field, {}).get("confidence", 0)
        )
        extracted[field] = best[field]

    mismatches = []
    confidence_sum = 0

    def text_match(a, b):
        return str(a).strip().lower() == str(b).strip().lower()

    def number_match(a, b, tolerance=1.0):
        return abs(float(a) - float(b)) <= tolerance

    for field in fields:
        detected = extracted[field]["value"]
        confidence = extracted[field]["confidence"]
        confidence_sum += confidence

        if field == "percentage":
            match = number_match(percentage, detected)
        elif field == "year_of_passing":
            match = int(year_of_passing) == int(detected)
        else:
            match = text_match(locals()[field], detected)

        if not match:
            mismatches.append({
                "field": field,
                "expected": locals()[field],
                "detected": detected
            })

    confidence_score = round(confidence_sum / len(fields), 2)

    # ✅ MATCHED
    if not mismatches:
        return JSONResponse({
            "status": "success",
            "verification_result": "MATCHED",
            "confidence_score": confidence_score,
            "extracted_data": extracted,
            "mismatch_fields": [],
            "document_type": "Education Certificate",
            "tampered": False
        })

    # ⚠️ PARTIAL MATCH
    return JSONResponse({
        "verification_result": "PARTIAL_MATCH",
        "confidence_score": confidence_score,
        "mismatch_fields": mismatches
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
