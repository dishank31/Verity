import io
import numpy as np
from PIL import Image
import easyocr
from utils.logger import get_logger

logger = get_logger(__name__)

# Global variable to hold the model in memory/GPU
_reader = None

def get_reader():
    global _reader
    if _reader is None:
        logger.info("Initializing EasyOCR model on GPU...")
        # gpu=True will automatically use your RTX 3050 if PyTorch CUDA is available
        _reader = easyocr.Reader(['en'], gpu=True)
    return _reader

def extract_text_from_image(image_bytes: bytes) -> str:
    """
    Locally extracts text from image bytes using EasyOCR.
    Returns the raw text string. Returns empty string on failure.
    """
    try:
        # Convert bytes to PIL Image, then to numpy array for EasyOCR
        img = Image.open(io.BytesIO(image_bytes))
        img_array = np.array(img)
        
        reader = get_reader()
        # detail=0 means we just want the text strings, not bounding boxes/confidence
        results = reader.readtext(img_array, detail=0)
        return " ".join(results)
    except Exception as e:
        logger.warning(f"Local OCR failed: {e}")
        return ""