from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from groq import Groq
from dotenv import load_dotenv
import re
import json
import os
import random
import logging

from system_prompt import SYSTEM_PROMPT, ANALYTICS_PROMPT_TEMPLATE

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Northstar AI Sales Agent")

# Groq client initialization
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

class UserMessage(BaseModel):
    session_id: str
    message: str
    modality: str = Field(default="CHAT", description="CHAT or VOICE")

class ConversationAnalytics(BaseModel):
    budget: Optional[str] = Field(None, description="The user's stated budget")
    interest_level: str = Field(..., description="HIGH, MEDIUM, LOW, or NOT_INTERESTED")
    configuration: Optional[str] = Field(None, description="2 BHK, 3 BHK, or unknown")
    site_visit_status: str = Field(..., description="BOOKED, FAILED, PENDING, REJECTED")
    follow_up_requirement: bool = Field(..., description="True if the user asked to be contacted later")
    human_escalation: bool = Field(..., description="True if the conversation requires human intervention")
    language_used: str = Field(..., description="English, Hindi, or Hinglish")

session_memory: Dict[str, List[Dict[str, str]]] = {}

def get_session_history(session_id: str) -> List[Dict[str, str]]:
    if session_id not in session_memory:
        session_memory[session_id] = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]
    return session_memory[session_id]

def update_session(session_id: str, role: str, content: str):
    history = get_session_history(session_id)
    history.append({"role": role, "content": content})

def simulate_booking_api() -> bool:
    """Simulates a booking calendar API. Fails ~30% of the time."""
    return random.random() > 0.3

async def dispatch_crm_webhook(session_id: str, data: dict):
    """Simulates dispatching analytics to a CRM webhook."""
    logger.info(f"[CRM WEBHOOK] Session: {session_id}")
    logger.info(f"[CRM WEBHOOK] Payload: {json.dumps(data, indent=2)}")

@app.get("/")
async def serve_index():
    return FileResponse("static/index.html")

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.post("/api/chat")
async def chat_endpoint(payload: UserMessage):
    try:
        contextualized_message = f"[MODALITY: {payload.modality}] {payload.message}"
        update_session(payload.session_id, "user", contextualized_message)
        
        history = get_session_history(payload.session_id)
        
        completion = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=history,
            max_tokens=2048,
            temperature=0.3
        )
        
        response_text = completion.choices[0].message.content or ""
        with open("debug_regex.log", "a", encoding="utf-8") as f:
            f.write("RAW QWEN OUTPUT: " + repr(response_text) + "\n")
        
        # Extract content inside <FinalResponse> tag. Split and take the last part to handle nested/hallucinated tags.
        parts = re.split(r'<FinalResponse>', response_text, flags=re.IGNORECASE)
        if len(parts) > 1:
            cleaned = parts[-1]
            cleaned = re.sub(r'</FinalResponse>.*', '', cleaned, flags=re.DOTALL | re.IGNORECASE).strip()
            with open("debug_regex.log", "a", encoding="utf-8") as f:
                f.write("MATCH SUCCESS. CLEANED: " + repr(cleaned) + "\n")
        else:
            with open("debug_regex.log", "a", encoding="utf-8") as f:
                f.write("MATCH FAILED. DOING FALLBACK.\n")
            # Fallback if the model failed to output the tag, try to strip <think>
            cleaned = re.sub(r'<[Tt]hink>.*?</[Tt]hink>', '', response_text, flags=re.DOTALL | re.IGNORECASE).strip()
            cleaned = re.sub(r'<[Tt]hink>.*', '', cleaned, flags=re.DOTALL | re.IGNORECASE).strip()
            # Try removing anything before [Proceeds] if Qwen uses that pattern
            if "[Proceeds]" in cleaned:
                cleaned = cleaned.split("[Proceeds]")[-1].strip()
            with open("debug_regex.log", "a", encoding="utf-8") as f:
                f.write("FALLBACK CLEANED: " + repr(cleaned) + "\n")
        
        # Remove any repeating sentences (Qwen hallucination bug fix)
        sentences = [s.strip() for s in cleaned.split('.') if s.strip()]
        unique_sentences = []
        for s in sentences:
            if s not in unique_sentences:
                unique_sentences.append(s)
        if unique_sentences:
            cleaned = '. '.join(unique_sentences) + ('.' if cleaned.endswith('.') else '')
            
        # Clean up obvious placeholder hallucinations
        if cleaned.strip('. []') == "" or "goes here" in cleaned.lower():
            cleaned = ""
        
        # If cleaning removed everything, provide a context-aware fallback
        if not cleaned:
            user_msg_lower = payload.message.lower()
            # Careful not to trigger "busy" objection if they just want to "schedule a meeting"
            if any(w in user_msg_lower for w in ["stop calling", "in a meeting", "busy right now", "call later", "not now", "do not disturb"]):
                cleaned = "I completely understand. I apologize for the disturbance. I'll arrange a callback for a better time, or you can reach out when you're free. Have a great day!"
            else:
                cleaned = "Namaste! Welcome to Northstar Homes. I'd love to help you explore our premium Northstar One project in Sector 79, Gurugram. Are you looking for a 2 BHK or 3 BHK configuration?"
        
        user_message_lower = payload.message.lower()
        if "site visit" in user_message_lower and "book" in user_message_lower:
            if not simulate_booking_api():
                cleaned = "I'm having a little trouble connecting to our scheduling calendar right now, but I have noted your interest. A human executive will call you shortly to confirm the exact time."
        
        update_session(payload.session_id, "assistant", cleaned)
        return {"response": cleaned}
    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/analytics/{session_id}")
async def analytics_endpoint(session_id: str):
    if session_id not in session_memory:
        raise HTTPException(status_code=404, detail="Session not found")
        
    try:
        history = session_memory[session_id]
        analytics_prompt = ANALYTICS_PROMPT_TEMPLATE.format(conversation_history=json.dumps(history))
        
        completion = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": analytics_prompt}],
            max_tokens=1024,
            temperature=0.1,
            response_format={"type": "json_object"}
        )
        
        response_json = completion.choices[0].message.content or "{}"
        # Strip think blocks from analytics response too
        response_json = re.sub(r'<[Tt]hink>.*?</[Tt]hink>', '', response_json, flags=re.DOTALL).strip()
        response_json = re.sub(r'<[Tt]hink>.*', '', response_json, flags=re.DOTALL).strip()
        
        # Extract JSON object if surrounded by other text
        json_match = re.search(r'\{[^{}]*\}', response_json, flags=re.DOTALL)
        if json_match:
            response_json = json_match.group()
        
        validated_data = ConversationAnalytics.model_validate(json.loads(response_json))
        
        await dispatch_crm_webhook(session_id, validated_data.model_dump())
        
        return {"status": "success", "data": validated_data.model_dump()}
    except Exception as e:
        logger.error(f"Error in analytics endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/sessions")
async def list_sessions():
    return {session_id: len(messages) for session_id, messages in session_memory.items()}

@app.delete("/api/sessions/{session_id}")
async def clear_session(session_id: str):
    if session_id in session_memory:
        session_memory.pop(session_id)
        return {"status": "success", "message": f"Session {session_id} cleared"}
    return {"status": "not found", "message": f"Session {session_id} does not exist"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
