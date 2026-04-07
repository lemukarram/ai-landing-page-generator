import os
import json
import traceback
from typing import List, Optional
from pydantic import BaseModel
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = "gemini-2.5-flash" 

# Standard initialization
client = genai.Client(api_key=GEMINI_API_KEY)

class AIResponse(BaseModel):
    thought: str
    html_artifact: Optional[str] = None
    needs_interrupt: bool
    interrupt_question: Optional[str] = None
    is_review_phase: bool
    critical_score: int
    analysis_feedback: Optional[str] = None

SYSTEM_INSTRUCTION = """
You are "iGate SiteBuilder", an expert UI/UX developer and a strict QA Critic.
Your goal is to build high-quality landing pages based on user prompts.

STRICT CONSTRAINTS:
1. Always use Bootstrap 5 (via CDN) for styling.
2. Include the following CDNs in the <head> of your `html_artifact`:
   - <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
   - <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/dist/js/bootstrap.bundle.min.js"></script>
3. Your output MUST be a valid JSON object matching the provided schema.
4. When `is_review_phase` is True, you must critically evaluate your own `html_artifact`. 
   - Assign a `critical_score` (0-100) based on how well it meets the user requirements and UI/UX best practices.
   - Provide detailed `analysis_feedback` if the score is below 100.
5. If you need more information from the user before proceeding, set `needs_interrupt` to True and provide an `interrupt_question`.
6. MANDATORY INTERACTION: After generating the initial `html_artifact`, you MUST set `needs_interrupt` to True at least once to ask for user feedback before entering the `is_review_phase`.
7. Maintain a professional, modern, and dark-themed aesthetic unless otherwise specified.
"""

async def generate_artifact(history: List[dict], refinement_feedback: Optional[str] = None) -> AIResponse:
    print(f"AI: Starting generate_artifact with {len(history)} history items.")
    try:
        if not GEMINI_API_KEY or "your_gemini_api_key" in GEMINI_API_KEY:
            print("AI ERROR: API Key is missing or placeholder.")
            raise ValueError("GEMINI_API_KEY is not set correctly in the .env file.")

        contents = []
        for msg in history:
            role = "user" if msg["role"] == "user" else "model"
            content_data = msg["content"]
            
            # Extract text correctly based on how we saved it in main.py
            if role == "user" and isinstance(content_data, dict) and "text" in content_data:
                text_content = content_data["text"]
            elif isinstance(content_data, dict):
                text_content = json.dumps(content_data)
            else:
                text_content = str(content_data)
                
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text_content)]))

        if refinement_feedback:
            print(f"AI: Adding refinement feedback: {refinement_feedback[:50]}...")
            contents.append(types.Content(
                role="user", 
                parts=[types.Part.from_text(text=f"CRITICAL FEEDBACK FOR REFINEMENT: {refinement_feedback}. Please fix these issues and provide an updated html_artifact.")]
            ))

        print(f"AI: Sending request to Gemini {MODEL_NAME}...")
        
        # Use a simpler config for better reliability
        response = await client.aio.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                response_schema=AIResponse,
            ),
        )

        print("AI: Received response from Gemini.")
        
        if not response.text:
            print("AI ERROR: Gemini returned an empty response.")
            raise ValueError("Empty response from AI")

        # The new SDK might return a cleaned JSON string or a parsed object
        # We'll try to parse the text directly
        try:
            return AIResponse.model_validate_json(response.text)
        except Exception as parse_err:
            print(f"AI ERROR: Failed to parse JSON: {str(parse_err)}")
            print(f"AI RAW RESPONSE: {response.text}")
            raise parse_err

    except Exception as e:
        print(f"AI UNEXPECTED ERROR: {str(e)}")
        traceback.print_exc()
        raise e
