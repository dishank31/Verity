import json
import os
from typing import Dict, Any, Optional
import google.generativeai as genai
from config import settings
from .logger import get_logger

logger = get_logger(__name__)

api_key = settings.GEMINI_API_KEY

if api_key:
    try:
        genai.configure(api_key=api_key)
        logger.info("Configured Google Generative AI (Gemini)")
    except Exception as e:
        logger.error(f"Failed to initialize Gemini client: {e}")
else:
    logger.warning("No GEMINI_API_KEY provided.")

def generate_content(prompt: str, context: str, model: str = None) -> Dict[str, Any]:
    """
    Generates content using Google Gemini.
    
    Args:
        prompt: The system/instruction prompt.
        context: The user input/data context.
        model: Optional model override. Defaults to settings.LLM_MODEL.
        
    Returns:
        Parsed JSON dictionary from the LLM response.
    """
    if not api_key:
        logger.warning("Gemini client not initialized (missing API key?)")
        return {"error": "LLM client not initialized"}

    target_model = model or settings.LLM_MODEL
    
    # Flexible model fallback to handle rate limits
    fallback_models = [target_model, "gemini-2.0-flash", "gemini-flash-latest"]
    # Remove duplicates while preserving order
    models_to_try = []
    for m in fallback_models:
        if m not in models_to_try:
            models_to_try.append(m)

    last_error = None
    
    for current_model in models_to_try:
        try:
            logger.info(f"Calling Gemini model: {current_model}")
            
            gemini_model = genai.GenerativeModel(
                current_model,
                system_instruction=prompt,
            )
            
            response = gemini_model.generate_content(
                f"INPUT_DATA:\n{context}",
                generation_config=genai.GenerationConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                )
            )
            
            content = response.text.strip()
            logger.debug(f"Gemini response from {current_model}: {content}")
            
            return json.loads(content)
            
        except Exception as e:
            logger.warning(f"Gemini API error with {current_model}: {e}. Trying fallback if available...")
            last_error = e

    logger.error(f"All models failed. Last error: {last_error}")
    return {"error": str(last_error)}

def generate_content_with_image(prompt: str, image_bytes: bytes, mime_type: str, model: str = None) -> Dict[str, Any]:
    """
    Generates content using Google Gemini with an image input.
    """
    if not api_key:
        logger.warning("Gemini client not initialized (missing API key?)")
        return {"error": "LLM client not initialized"}

    target_model = model or settings.LLM_MODEL
    
    fallback_models = [target_model, "gemini-2.0-flash", "gemini-flash-latest"]
    models_to_try = []
    for m in fallback_models:
        if m not in models_to_try:
            models_to_try.append(m)

    last_error = None
    
    for current_model in models_to_try:
        try:
            logger.info(f"Calling Gemini Vision model: {current_model}")
            
            gemini_model = genai.GenerativeModel(
                current_model,
                system_instruction=prompt,
            )
            
            image_part = {
                "mime_type": mime_type,
                "data": image_bytes
            }
            
            response = gemini_model.generate_content(
                [image_part, "Extract the data according to the system instructions."],
                generation_config=genai.GenerationConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                )
            )
            
            content = response.text.strip()
            logger.debug(f"Gemini Vision response from {current_model}: {content}")
            
            return json.loads(content)
            
        except Exception as e:
            logger.warning(f"Gemini API error with {current_model}: {e}. Trying fallback if available...")
            last_error = e

    logger.error(f"All models failed. Last error: {last_error}")
    return {"error": str(last_error)}
