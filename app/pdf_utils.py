from pdf2image import convert_from_path

def pdf_to_images(pdf_path):
    """
    Converts PDF pages to PIL images
    """
    return convert_from_path(pdf_path)
