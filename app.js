// Generate a random session ID for this instance
const sessionId = Math.floor(Math.random() * 100000);
const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const wsUrl = `${protocol}//${window.location.host}/ws/${sessionId}`;

let socket;
const logsContainer = document.getElementById('agent-logs');
const previewIframe = document.getElementById('preview-iframe');
const promptInput = document.getElementById('user-prompt');
const sendBtn = document.getElementById('send-btn');

function connect() {
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
        addLog('System', 'Connected to backend.', 'log-status');
    };

    socket.onmessage = (event) => {
        const data = JSON.parse(event.data);
        handleServerMessage(data);
    };

    socket.onclose = () => {
        addLog('System', 'Disconnected. Retrying...', 'log-feedback');
        setTimeout(connect, 3000);
    };

    socket.onerror = (err) => {
        console.error('WebSocket Error:', err);
    };
}

function handleServerMessage(data) {
    // 1. Handle errors
    if (data.error) {
        addLog('Error', data.error, 'log-feedback');
        return;
    }

    // 2. Handle refinement and processing status updates
    if (data.status === 'refining' || data.status === 'processing') {
        const logClass = data.status === 'refining' ? 'log-critic' : 'log-status';
        addLog('System', data.message, logClass);
        return;
    }

    // 3. Handle standard AI response
    if (data.thought) {
        addLog('Thought', data.thought, 'log-thought');
    }

    if (data.html_artifact) {
        updatePreview(data.html_artifact);
        addLog('System', `Artifact updated (Attempt ${data.attempt_count}/2)`, 'log-status');
    }

    if (data.is_review_phase) {
        const scoreClass = data.critical_score >= 80 ? 'bg-success' : (data.critical_score >= 50 ? 'bg-warning' : 'bg-danger');
        addLog('Critic', `Evaluation Complete. Score: ${data.critical_score}/100`, 'log-critic');
        if (data.analysis_feedback) {
            addLog('Feedback', data.analysis_feedback, 'log-feedback');
        }
    }

    if (data.needs_interrupt) {
        addLog('Question', data.interrupt_question, 'text-primary fw-bold');
    }
}

function addLog(role, message, className) {
    const entry = document.createElement('div');
    entry.className = 'log-entry';
    
    const roleSpan = document.createElement('span');
    roleSpan.className = className;
    roleSpan.textContent = `${role}: `;
    
    const textNode = document.createTextNode(message);
    
    entry.appendChild(roleSpan);
    entry.appendChild(textNode);
    logsContainer.appendChild(entry);
    
    // Auto-scroll to bottom
    logsContainer.scrollTop = logsContainer.scrollHeight;
}

function updatePreview(html) {
    const doc = previewIframe.contentWindow.document;
    doc.open();
    doc.write(html);
    doc.close();
}

function sendPrompt() {
    const prompt = promptInput.value.trim();
    if (prompt && socket.readyState === WebSocket.OPEN) {
        addLog('You', prompt, 'log-user');
        socket.send(prompt);
        promptInput.value = '';
    }
}

sendBtn.addEventListener('click', sendPrompt);

promptInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendPrompt();
    }
});

// Initialize connection
connect();
