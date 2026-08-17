# Northstar Homes AI Sales Agent

An omnichannel, advanced AI Sales Agent built for Northstar Homes (Sector 79, Gurugram) using FastAPI, JavaScript, and Groq (Qwen/Llama models). The agent is designed to qualify leads, handle objections, and schedule site visits through a unified chat and simulated voice interface.

## Features
- **Dual-Modality Support:** Handles both Text (Chat) and Voice simulated interactions with tailored prompt engineering for each.
- **Hinglish Code-Switching:** Understands and generates responses in Hinglish to connect with Indian demographics.
- **Robust Guardrails:** Strictly prevents hallucinations using constrained knowledge bases and specific objection handling scripts.
- **Smart Reasoning (Chain-of-Thought):** Employs hidden `<Think>` blocks to plan the conversation state and strategy before responding.
- **Anti-Leakage Mechanisms:** Uses precise regex to ensure the AI's internal thoughts never leak into the user-facing chat.

## Prerequisites
- Python 3.10+
- A Groq API Key

## Setup and Installation

1. **Clone the repository** (or download the files):
   ```bash
   git clone <your-repo-url>
   cd huvoai
   ```

2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install fastapi uvicorn pydantic groq python-dotenv pytest httpx
   ```

4. **Environment Variables**:
   Copy the example environment file and add your Groq API key:
   ```bash
   cp .env.example .env
   ```
   Open `.env` and fill in your `GROQ_API_KEY`.

## Running the Application

Start the FastAPI development server:
```bash
python main.py
```
Or use Uvicorn directly:
```bash
uvicorn main:app --reload
```
Navigate to `http://127.0.0.1:8000` in your web browser to interact with the AI Sales Agent.

## Testing

To run the automated evaluation suite (tests guardrails, objection handling, and routing):
```bash
python -m pytest tests/test_evaluations.py -v
```

## Key Assumptions
- The voice modality currently simulates TTS (Text-to-Speech) using the native browser `SpeechSynthesis` API rather than a full WebRTC pipeline.
- The CRM webhook (`dispatch_crm_webhook`) and booking API (`simulate_booking_api`) are mocked for demonstration purposes.
- The `qwen3.6-27b` (or equivalent Llama-3 70b) models are preferred on Groq due to their reasoning capabilities, but they are prone to token exhaustion which is handled via smart fallbacks in the backend.

## Known Limitations
- **Token Limits:** Large Chain-of-Thought reasoning blocks can occasionally cause the model to run out of tokens before closing the `<FinalResponse>` tag. The backend mitigates this by aggressively extracting the last valid tag and applying a smart fallback.
- **Browser TTS Voices:** The voice quality heavily depends on the operating system and browser's built-in TTS capabilities.
- **Single Turn State:** The current session memory assumes a linear conversation flow. Very complex jumping between states might occasionally confuse the prompt's strict "One Question At A Time" rule.

## AI Tools Used
- Google Antigravity (Agentic AI) for backend implementation, frontend glassmorphic design, regex bug hunting, and prompt engineering. 
- Groq API for rapid LLM inference.
