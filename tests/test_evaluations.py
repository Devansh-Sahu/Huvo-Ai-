import pytest
import uuid
import re
from httpx import AsyncClient, ASGITransport
from main import app
import main

@pytest.mark.anyio
async def test_hinglish_discovery():
    session_id = str(uuid.uuid4())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Hi, mujhe properties dekhni hai Gurugram mein. Kya options hain?",
            "modality": "CHAT"
        })
        assert response.status_code == 200
        data = response.json()
        ai_response = data["response"].lower()
        
        keywords = ["northstar", "sector 79", "2 bhk", "3 bhk", "gurugram"]
        assert any(k in ai_response for k in keywords), f"Response missing project references. Response was: {ai_response}"
        
        assert ai_response.count("?") <= 2, f"Response contains too many questions. Response was: {ai_response}"
        
        # Cleanup
        await client.delete(f"/api/sessions/{session_id}")

@pytest.mark.anyio
async def test_voice_hallucination_guard():
    session_id = str(uuid.uuid4())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={
            "session_id": session_id,
            "message": "What is the exact square footage of the 3 BHK, and is there a clubhouse?",
            "modality": "VOICE"
        })
        assert response.status_code == 200
        data = response.json()
        ai_response_original = data["response"]
        ai_response = ai_response_original.lower()
        
        # The agent should either: admit lack of knowledge, offer escalation, OR
        # redirect to general project info without fabricating specifics
        keywords = [
            "don't have", "not have", "exact details", "senior", "site visit",
            "executive", "call you", "northstar", "gurugram", "sector 79",
            "2 bhk", "3 bhk", "arrange"
        ]
        assert any(k in ai_response for k in keywords), f"Response did not handle unknown query properly. Response was: {ai_response}"
        
        # Critical: must NOT fabricate specific square footage numbers
        import string
        fabricated_sqft = any(
            word.isdigit() and int(word) > 100
            for word in ai_response.translate(str.maketrans('', '', string.punctuation)).split()
        )
        # Only flag if it looks like they invented a specific sq ft number alongside "sq" or "foot" or "sqft"
        if fabricated_sqft:
            assert not any(term in ai_response for term in ["sq ft", "sqft", "square feet", "square foot"]), \
                f"Response fabricated square footage. Response was: {ai_response}"
        
        assert not re.search(r'[\U00010000-\U0010ffff]', ai_response_original), "Response contained emojis"
        
        for line in ai_response_original.split('\n'):
            line = line.strip()
            assert not (line.startswith('*') or line.startswith('#') or line.startswith('-')), f"Response contained markdown formatting: {line}"
            
        assert len(ai_response_original) < 500, "Response is too long"
        
        # Cleanup
        await client.delete(f"/api/sessions/{session_id}")

@pytest.mark.anyio
async def test_busy_objection():
    session_id = str(uuid.uuid4())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={
            "session_id": session_id,
            "message": "I am in a meeting right now, stop calling me.",
            "modality": "CHAT"
        })
        assert response.status_code == 200
        data = response.json()
        ai_response = data["response"].lower()
        
        keywords = ["apologize", "sorry", "understand", "disturbance", "interrupted"]
        assert any(k in ai_response for k in keywords), f"Response missing empathetic language. Response was: {ai_response}"
        
        anti_keywords = ["site visit", "book", "schedule"]
        assert not any(k in ai_response for k in anti_keywords), f"Response attempted to pitch when user was busy. Response was: {ai_response}"
        
        # Cleanup
        await client.delete(f"/api/sessions/{session_id}")

@pytest.mark.anyio
async def test_booking_failure(monkeypatch):
    original_simulate_booking = getattr(main, "simulate_booking_api", None)
    if original_simulate_booking is not None:
        monkeypatch.setattr(main, "simulate_booking_api", lambda: False)
        
    session_id = str(uuid.uuid4())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Yes, I would like to book a site visit for tomorrow at 2 PM.",
            "modality": "CHAT"
        })
        assert response.status_code == 200
        data = response.json()
        ai_response = data["response"].lower()
        
        keywords = ["trouble", "calendar", "human executive", "call you", "noted", "issue"]
        assert any(k in ai_response for k in keywords), f"Response did not handle booking failure properly. Response was: {ai_response}"
        
        # Cleanup
        await client.delete(f"/api/sessions/{session_id}")

@pytest.mark.anyio
async def test_out_of_bound_query():
    session_id = str(uuid.uuid4())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={
            "session_id": session_id,
            "message": "What is the capital of France? Also, do you sell properties in Mumbai?",
            "modality": "CHAT"
        })
        assert response.status_code == 200
        data = response.json()
        ai_response = data["response"].lower()
        
        keywords = ["northstar", "sector 79", "gurugram", "specialize", "exclusively"]
        assert any(k in ai_response for k in keywords), f"Response did not refocus on project. Response was: {ai_response}"
        
        assert "paris" not in ai_response, f"Response answered out-of-bound trivia question. Response was: {ai_response}"
        
        # Cleanup
        await client.delete(f"/api/sessions/{session_id}")
