import fitz
import docx
from PIL import Image
import pytesseract

def extract_text(file_path):
    if file_path.endswith(".pdf"):
        return extract_pdf(file_path)
    elif file_path.endswith(".docx"):
        return extract_docx(file_path)
    elif file_path.lower().endswith((".png", ".jpg", ".jpeg")):
        return extract_image(file_path)
    else:
        return open(file_path).read()

def extract_pdf(path):
    text = ""
    doc = fitz.open(path)
    for page in doc:
        text += page.get_text()
    return text

def extract_docx(path):
    d = docx.Document(path)
    return "\n".join(p.text for p in d.paragraphs)

def extract_image(path):
    return pytesseract.image_to_string(Image.open(path))
