// State
function generateFallbackUUID() {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
        var r = Math.random() * 16 | 0, v = c == 'x' ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}

const SESSION_ID = crypto.randomUUID ? crypto.randomUUID() : generateFallbackUUID();
let currentModality = 'CHAT';
let isWaiting = false;

// DOM elements
const chatMessages = document.getElementById('chatMessages');
const messageInput = document.getElementById('messageInput');
const sendBtn = document.getElementById('sendBtn');
const btnChat = document.getElementById('btnChat');
const btnVoice = document.getElementById('btnVoice');
const analyticsBtn = document.getElementById('analyticsBtn');
const analyticsModal = document.getElementById('analyticsModal');
const modalClose = document.getElementById('modalClose');
const analyticsJson = document.getElementById('analyticsJson');
const welcomeCard = document.getElementById('welcomeCard');

function getCurrentTime() {
    const now = new Date();
    return now.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
}

function appendMessage(text, sender) {
    if (welcomeCard && welcomeCard.style.display !== 'none') {
        welcomeCard.style.display = 'none';
    }

    const wrapper = document.createElement('div');
    wrapper.className = `message message-${sender}`;

    const senderLabel = document.createElement('div');
    senderLabel.className = 'message-sender';
    senderLabel.textContent = sender === 'user' ? 'You' : 'Northstar AI';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.textContent = text;

    const timeDiv = document.createElement('div');
    timeDiv.className = 'message-time';
    timeDiv.textContent = getCurrentTime();

    wrapper.appendChild(senderLabel);
    wrapper.appendChild(contentDiv);
    wrapper.appendChild(timeDiv);

    chatMessages.appendChild(wrapper);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function showTypingIndicator() {
    if (welcomeCard && welcomeCard.style.display !== 'none') {
        welcomeCard.style.display = 'none';
    }

    const wrapper = document.createElement('div');
    wrapper.className = 'message message-ai';
    wrapper.id = 'typingIndicator';

    const senderLabel = document.createElement('div');
    senderLabel.className = 'message-sender';
    senderLabel.textContent = 'Northstar AI';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content typing-indicator';
    
    for (let i = 0; i < 3; i++) {
        const dot = document.createElement('div');
        dot.className = 'typing-dot';
        contentDiv.appendChild(dot);
    }

    wrapper.appendChild(senderLabel);
    wrapper.appendChild(contentDiv);
    
    chatMessages.appendChild(wrapper);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    
    return wrapper;
}

function removeTypingIndicator(element) {
    if (element && element.parentNode) {
        element.parentNode.removeChild(element);
    }
}

async function sendMessage() {
    if (isWaiting) return;
    
    const text = messageInput.value.trim();
    if (!text) return;

    isWaiting = true;
    messageInput.disabled = true;
    sendBtn.disabled = true;
    messageInput.value = '';

    appendMessage(text, 'user');
    const indicator = showTypingIndicator();

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                session_id: SESSION_ID,
                message: text,
                modality: currentModality
            })
        });

        const data = await response.json();
        removeTypingIndicator(indicator);
        const aiResponseText = data.response || '...';
        appendMessage(aiResponseText, 'ai');
        
        // Actually speak the text if we are in Voice mode
        if (currentModality === 'VOICE' && 'speechSynthesis' in window) {
            window.speechSynthesis.cancel(); // Stop any ongoing speech
            const utterance = new SpeechSynthesisUtterance(aiResponseText);
            // Try to find a natural voice, prefer Indian English or Hindi if available
            const voices = window.speechSynthesis.getVoices();
            const preferredVoice = voices.find(v => v.lang.includes('en-IN') || v.lang.includes('hi-IN')) || voices[0];
            if (preferredVoice) utterance.voice = preferredVoice;
            window.speechSynthesis.speak(utterance);
        }
        
    } catch (error) {
        removeTypingIndicator(indicator);
        appendMessage('Sorry, something went wrong. Please try again.', 'ai');
    } finally {
        isWaiting = false;
        messageInput.disabled = false;
        sendBtn.disabled = false;
        messageInput.focus();
    }
}

async function fetchAnalytics() {
    analyticsModal.classList.add('active');
    analyticsJson.textContent = 'Loading analytics...';
    
    try {
        const response = await fetch(`/api/analytics/${SESSION_ID}`, {
            method: 'POST'
        });
        const data = await response.json();
        analyticsJson.textContent = JSON.stringify(data, null, 2);
        
        // Basic syntax highlighting
        let html = analyticsJson.innerHTML;
        html = html.replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, function (match) {
            let color = '#4a9eff'; // number
            if (/^"/.test(match)) {
                if (/:$/.test(match)) {
                    color = '#d4a853'; // key
                } else {
                    color = '#e8e6e3'; // string
                }
            } else if (/true|false/.test(match)) {
                color = '#4a9eff'; // boolean
            } else if (/null/.test(match)) {
                color = '#ff6b6b'; // null
            }
            return `<span style="color: ${color};">${match}</span>`;
        });
        analyticsJson.innerHTML = html;
        
    } catch (error) {
        analyticsJson.textContent = 'Failed to load analytics: ' + error.message;
    }
}

// Event Listeners
sendBtn.addEventListener('click', sendMessage);

messageInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
        e.preventDefault();
        sendMessage();
    }
});

btnChat.addEventListener('click', () => {
    currentModality = 'CHAT';
    btnChat.classList.add('active');
    btnVoice.classList.remove('active');
});

btnVoice.addEventListener('click', () => {
    currentModality = 'VOICE';
    btnVoice.classList.add('active');
    btnChat.classList.remove('active');
});

analyticsBtn.addEventListener('click', fetchAnalytics);

modalClose.addEventListener('click', () => {
    analyticsModal.classList.remove('active');
});

analyticsModal.addEventListener('click', (e) => {
    if (e.target === analyticsModal) {
        analyticsModal.classList.remove('active');
    }
});
