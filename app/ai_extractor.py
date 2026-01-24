import os
from openai import OpenAI
from dotenv import load_dotenv
from PIL import Image
from io import BytesIO
import base64
import json

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def extract_from_image(img: Image.Image, doc_type="generic"):
    """
    Extract structured JSON from an image using GPT-4o Vision.
    """
    # Convert image to base64
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    img_b64 = base64.b64encode(buffered.getvalue()).decode("utf-8")

    prompt = f"""
You are an education certificate verification AI.

Extract the following fields from the document image and return JSON ONLY.

Required JSON format:
{{
  "qualification": {{ "value": "", "confidence": 0.0 }},
  "degree_name": {{ "value": "", "confidence": 0.0 }},
  "board_university": {{ "value": "", "confidence": 0.0 }},
  "year_of_passing": {{ "value": 0, "confidence": 0.0 }},
  "percentage": {{ "value": 0.0, "confidence": 0.0 }},
  "document_type": "Education Certificate",
  "tampered": false
}}

Rules:
- confidence must be between 0 and 1
- detect percentage even if CGPA is present
- set tampered=true if text alignment, fonts, or values look edited
"""
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{img_b64}"
                    }
                }
            ]
        }
    ]

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        response_format={"type": "json_object"}  # Force JSON output
    )

    content = response.choices[0].message.content
    
    # Parse and return as dict
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return {"error": "Failed to parse JSON", "raw_content": content}