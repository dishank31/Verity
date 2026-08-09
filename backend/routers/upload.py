from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from typing import Dict, Any
import io
import pypdf
from sqlmodel import Session
from db import get_session
from agents.vision_agent import parse_receipt_image
from agents.parser_agent import parse_invoice_with_ai

router = APIRouter()

@router.post("/document")
async def upload_document(file: UploadFile = File(...), session: Session = Depends(get_session)):
    """
    Handles PDF or text document uploads.
    Extracts text and uses the text parser.
    """
    content_type = file.content_type
    
    if content_type == "application/pdf":
        try:
            pdf_bytes = await file.read()
            pdf_file = io.BytesIO(pdf_bytes)
            reader = pypdf.PdfReader(pdf_file)
            
            extracted_text = ""
            for page in reader.pages:
                extracted_text += page.extract_text() + "\n"
                
            parsed = parse_invoice_with_ai(extracted_text)
            return {"status": "success", "parsed_data": parsed}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")
            
    elif content_type in ["text/csv", "text/plain"]:
        text_bytes = await file.read()
        text = text_bytes.decode("utf-8")
        parsed = parse_invoice_with_ai(text)
        return {"status": "success", "parsed_data": parsed}
        
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported document type: {content_type}")

@router.post("/image")
async def upload_image(file: UploadFile = File(...), session: Session = Depends(get_session)):
    """
    Handles image uploads (receipts, bills) and uses Gemini Vision to parse.
    """
    content_type = file.content_type
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
        
    try:
        image_bytes = await file.read()
        parsed = parse_receipt_image(image_bytes, content_type)
        if "error" in parsed:
             raise HTTPException(status_code=500, detail=parsed["error"])
        return {"status": "success", "parsed_data": parsed}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process image: {str(e)}")

from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from models.transaction import Transaction

class ReviewedTransaction(BaseModel):
    direction: str = "outflow"
    amount: float
    date: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = "other"

class ConfirmUploadRequest(BaseModel):
    business_id: int
    transactions: List[ReviewedTransaction]

@router.post("/confirm")
async def confirm_upload(payload: ConfirmUploadRequest, session: Session = Depends(get_session)):
    """
    Saves the reviewed transactions to the database.
    """
    try:
        saved_txs = []
        for tx_data in payload.transactions:
            try:
                tx_date = datetime.strptime(tx_data.date, "%Y-%m-%d") if tx_data.date else datetime.utcnow()
            except:
                tx_date = datetime.utcnow()
                
            tx = Transaction(
                business_id=payload.business_id,
                direction=tx_data.direction,
                amount=tx_data.amount,
                date=tx_date,
                raw_text=tx_data.description,
                category=tx_data.category,
                source="upload"
            )
            session.add(tx)
            saved_txs.append(tx)
            
        session.commit()
        return {"status": "success", "saved_count": len(saved_txs)}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save data: {str(e)}")
