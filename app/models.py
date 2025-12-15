from pydantic import BaseModel
from typing import Optional, List, Dict

class ExtractRequest(BaseModel):
    doc_type: str = "generic"

class ExtractResponse(BaseModel):
    extracted_data: Dict
