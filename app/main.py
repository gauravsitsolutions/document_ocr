from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse
from app.ai_extractor import extract_from_image
from app.pdf_utils import pdf_to_images
from PIL import Image
import os

app = FastAPI()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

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
