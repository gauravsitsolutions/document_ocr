import fitz
import docx
import pytesseract
from PIL import Image
import re

def extract_text(file_path):
    if file_path.endswith(".pdf"):
        return extract_pdf(file_path)
    elif file_path.endswith(".docx"):
        return extract_docx(file_path)
    elif file_path.lower().endswith((".png", ".jpg", ".jpeg")):
        return extract_image(file_path)
    else:
        return open(file_path, "r").read()

def extract_pdf(path):
    doc = fitz.open(path)
    text = ""
    for page in doc:
        text += page.get_text()
    return text

def extract_docx(path):
    d = docx.Document(path)
    return "\n".join(p.text for p in d.paragraphs)

def extract_image(path):
    return pytesseract.image_to_string(Image.open(path))

def extract_structured_data(text):
    return {
        "emails": find_emails(text),
        "phones": find_phones(text),
        "dates": find_dates(text)
    }

def find_emails(text):
    return re.findall(r"\S+@\S+\.\S+", text)

def find_phones(text):
    return re.findall(r"\+?\d[\d -]{8,12}\d", text)

def find_dates(text):
    return re.findall(r"\d{2}[/-]\d{2}[/-]\d{4}", text)
