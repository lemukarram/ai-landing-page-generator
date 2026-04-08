// Global error handler for UI visibility
window.onerror = function(msg, url, lineNo, columnNo, error) {
    addLog('JS Error', `${msg} at ${lineNo}:${columnNo}`, 'log-feedback');
    return false;
};
window.onunhandledrejection = function(event) {
    addLog('JS Promise Error', event.reason, 'log-feedback');
};

// Generate a random session ID for this instance
const sessionId = Math.floor(Math.random() * 100000);
const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const wsUrl = `${protocol}//${window.location.host}/ws/${sessionId}`;

let socket;
const logsContainer = document.getElementById('agent-logs');
const previewIframe = document.getElementById('preview-iframe');
const promptInput = document.getElementById('user-prompt');
const sendBtn = document.getElementById('send-btn');
const iframeLoader = document.getElementById('iframe-loader');
const buildingText = iframeLoader.querySelector('.building-text');

let isDisconnected = false;
let currentSpinner = null;

function connect() {
    console.log("Attempting WebSocket connection to:", wsUrl);
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
        isDisconnected = false;
        console.log("WebSocket connected.");
        addLog('System', 'Connected to backend.', 'log-status');
    };

    socket.onmessage = (event) => {
        const data = JSON.parse(event.data);
        handleServerMessage(data);
    };

    socket.onclose = (event) => {
        console.warn("WebSocket closed:", event);
        if (!isDisconnected) {
            addLog('System', 'Disconnected. Retrying...', 'log-feedback');
            isDisconnected = true;
        }
        setTimeout(connect, 3000);
    };

    socket.onerror = (err) => {
        console.error('WebSocket Error:', err);
        if (!isDisconnected) {
            addLog('System', 'WebSocket Error. Check console.', 'log-feedback');
            isDisconnected = true;
        }
    };
}

function downloadArtifact() {
    const htmlContent = previewIframe.contentDocument.documentElement.outerHTML;
    if (!htmlContent || htmlContent === '<html><head></head><body></body></html>') {
        alert("No artifact to download yet!");
        return;
    }
    
    const blob = new Blob([htmlContent], { type: 'text/html' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `landing-page-${sessionId}.html`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    addLog('System', 'Artifact downloaded successfully.', 'log-status');
}

const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));

async function handleServerMessage(data) {
    if (data.error) {
        stopCurrentSpinner();
        addLog('Error', data.error, 'log-feedback');
        hideIframeLoader();
        return;
    }

    if (data.status === 'processing') {
        showIframeLoader('Analyzing Request...');
        stopCurrentSpinner();
        currentSpinner = addLog('System', data.message, 'log-status', true);
        return;
    }

    if (data.status === 'refining') {
        showIframeLoader('Refining Design...');
        stopCurrentSpinner();
        currentSpinner = addLog('System', data.message, 'log-critic', true);
        return;
    }

    if (data.thought) {
        stopCurrentSpinner();
        showIframeLoader('Planning Architecture...');
        currentSpinner = addLog('Thought', 'Structuring components...', 'log-thought', true);
        await sleep(1500);
        
        stopCurrentSpinner();
        currentSpinner = addLog('Thought', 'Applying styles...', 'log-thought', true);
        await sleep(1500);
        
        stopCurrentSpinner();
        addLog('Thought', data.thought, 'log-thought');
    }

    if (data.html_artifact) {
        showIframeLoader('Rendering Interface...');
        await sleep(1500);
        updatePreview(data.html_artifact);
        hideIframeLoader();
        const downloadBtn = document.getElementById('download-btn');
        if (downloadBtn) {
            downloadBtn.style.display = 'block';
        }
        addLog('System', `Artifact updated (Attempt ${data.attempt_count}/2)`, 'log-status');
    }

    if (data.is_review_phase) {
        addLog('Critic', `Evaluation Complete. Score: ${data.critical_score}/100`, 'log-critic');
        if (data.analysis_feedback) {
            addLog('Feedback', data.analysis_feedback, 'log-feedback');
        }
    }

    if (data.needs_interrupt) {
        addLog('Question', data.interrupt_question, 'text-primary fw-bold');
    }
}

function showIframeLoader(text) {
    iframeLoader.style.display = 'flex';
    buildingText.textContent = text;
}

function hideIframeLoader() {
    iframeLoader.style.display = 'none';
}

function stopCurrentSpinner() {
    if (currentSpinner) {
        const spinner = currentSpinner.querySelector('.spinner-border');
        if (spinner) spinner.remove();
        currentSpinner = null;
    }
}

function addLog(role, message, className, showSpinner = false) {
    const entry = document.createElement('div');
    entry.className = 'log-entry';
    
    if (showSpinner) {
        const spinner = document.createElement('span');
        spinner.className = 'spinner-border spinner-border-sm text-info';
        spinner.setAttribute('role', 'status');
        entry.appendChild(spinner);
    }

    const roleSpan = document.createElement('span');
    roleSpan.className = className;
    roleSpan.textContent = `${role}: `;
    
    const textNode = document.createTextNode(message);
    
    entry.appendChild(roleSpan);
    entry.appendChild(textNode);
    logsContainer.appendChild(entry);
    
    logsContainer.scrollTop = logsContainer.scrollHeight;
    return entry;
}

function updatePreview(html) {
    const doc = previewIframe.contentWindow.document;
    doc.open();
    doc.write(html);
    doc.close();
}

function sendPrompt() {
    console.log("Send button clicked.");
    const prompt = promptInput.value.trim();
    if (!prompt) {
        console.warn("Empty prompt.");
        return;
    }
    if (socket.readyState !== WebSocket.OPEN) {
        console.error("Socket not open. State:", socket.readyState);
        addLog('System', 'Connection not ready. Please wait...', 'log-feedback');
        return;
    }

    stopCurrentSpinner();
    addLog('You', prompt, 'log-user');
    socket.send(prompt);
    promptInput.value = '';
}

sendBtn.addEventListener('click', sendPrompt);
const downloadBtn = document.getElementById('download-btn');
if (downloadBtn) {
    downloadBtn.addEventListener('click', downloadArtifact);
}
promptInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendPrompt();
    }
});

connect();
