import fitz  # PyMuPDF
from PIL import Image
from io import BytesIO

def pdf_to_images(pdf_bytes: bytes):
    images = []
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")

    for page in doc:
        pix = page.get_pixmap(dpi=200)
        img = Image.open(BytesIO(pix.tobytes("png"))).convert("RGB")
        images.append(img)

    return images
