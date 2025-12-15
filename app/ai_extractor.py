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

    prompt = f"Extract structured JSON from this {doc_type} document."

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