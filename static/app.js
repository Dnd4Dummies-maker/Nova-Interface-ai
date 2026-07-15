class JarvisUI {
    constructor() {
        this.ws = null;
        this.currentMessage = null;
        this.speakEnabled = false;
        this.mediaRecorder = null;
        this.audioChunks = [];
        
        this.initElements();
        this.initEventListeners();
        this.connectWebSocket();
        this.checkStatus();
    }
    
    initElements() {
        this.chatMessages = document.getElementById('chat-messages');
        this.userInput = document.getElementById('user-input');
        this.sendBtn = document.getElementById('send-btn');
        this.voiceBtn = document.getElementById('voice-btn');
        this.speakBtn = document.getElementById('speak-btn');
        this.connectionStatus = document.getElementById('connection-status');
        this.modelName = document.getElementById('model-name');
        this.toolsPanel = document.getElementById('tools-panel');
        this.toolsContent = document.getElementById('tools-content');
        this.closeToolsBtn = document.getElementById('close-tools');
        this.recordingOverlay = document.getElementById('recording-overlay');
        this.stopRecordingBtn = document.getElementById('stop-recording');
    }
    
    initEventListeners() {
        this.sendBtn.addEventListener('click', () => this.sendMessage());
        this.userInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });
        
        this.userInput.addEventListener('input', () => {
            this.userInput.style.height = 'auto';
            this.userInput.style.height = Math.min(this.userInput.scrollHeight, 120) + 'px';
        });
        
        this.voiceBtn.addEventListener('click', () => this.toggleVoice());
        this.speakBtn.addEventListener('click', () => this.toggleSpeak());
        this.closeToolsBtn.addEventListener('click', () => this.toolsPanel.classList.add('hidden'));
        this.stopRecordingBtn.addEventListener('click', () => this.stopRecording());
    }
    
    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        this.ws = new WebSocket(`${protocol}//${window.location.host}/ws/chat`);
        
        this.ws.onopen = () => {
            console.log('Connected to N O V A.');
        };
        
        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleMessage(data);
        };
        
        this.ws.onclose = () => {
            console.log('Disconnected from N O V A.');
            setTimeout(() => this.connectWebSocket(), 3000);
        };
        
        this.ws.onerror = (error) => {
            console.error('WebSocket error:', error);
        };
    }
    
    async checkStatus() {
        try {
            const response = await fetch('/api/status');
            const data = await response.json();
            
            if (data.ollama_connected) {
                this.connectionStatus.classList.add('connected');
                this.connectionStatus.classList.remove('disconnected');
            } else {
                this.connectionStatus.classList.remove('connected');
                this.connectionStatus.classList.add('disconnected');
            }
            
            this.modelName.textContent = data.model || 'Unknown';
        } catch (error) {
            console.error('Status check failed:', error);
        }
    }
    
    handleMessage(data) {
        switch (data.type) {
            case 'stream':
                this.appendToCurrentMessage(data.content);
                break;
            case 'stream_end':
                this.finalizeMessage();
                break;
            case 'tool_start':
                this.showToolExecution(data.tools);
                break;
            case 'tool_result':
                this.showToolResult(data.content);
                break;
            case 'response_end':
                this.currentMessage = null;
                break;
            case 'audio':
                this.playAudio(data.url);
                break;
            case 'error':
                this.addMessage('assistant', `Error: ${data.content}`);
                break;
            case 'text':
                this.addMessage('assistant', data.content);
                break;
        }
    }
    
    sendMessage() {
        const message = this.userInput.value.trim();
        if (!message) return;
        
        this.addMessage('user', message);
        this.userInput.value = '';
        this.userInput.style.height = 'auto';
        
        this.createAssistantMessage();
        
        this.ws.send(JSON.stringify({
            message: message,
            speak: this.speakEnabled
        }));
    }
    
    addMessage(role, content) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;
        
        const header = document.createElement('div');
        header.className = 'message-header';
        header.textContent = role === 'user' ? 'You' : 'N O V A';
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        contentDiv.textContent = content;
        
        messageDiv.appendChild(header);
        messageDiv.appendChild(contentDiv);
        this.chatMessages.appendChild(messageDiv);
        
        this.scrollToBottom();
        return contentDiv;
    }
    
    createAssistantMessage() {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant';
        
        const header = document.createElement('div');
        header.className = 'message-header';
        header.textContent = 'N O V A';
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        
        const typing = document.createElement('div');
        typing.className = 'typing-indicator';
        typing.innerHTML = '<span></span><span></span><span></span>';
        contentDiv.appendChild(typing);
        
        messageDiv.appendChild(header);
        messageDiv.appendChild(contentDiv);
        this.chatMessages.appendChild(messageDiv);
        
        this.currentMessage = contentDiv;
        this.scrollToBottom();
    }
    
    appendToCurrentMessage(content) {
        if (!this.currentMessage) return;
        
        const typing = this.currentMessage.querySelector('.typing-indicator');
        if (typing) typing.remove();
        
        const textNode = document.createTextNode(content);
        this.currentMessage.appendChild(textNode);
        this.scrollToBottom();
    }
    
    finalizeMessage() {
        if (this.currentMessage) {
            const typing = this.currentMessage.querySelector('.typing-indicator');
            if (typing) typing.remove();
        }
    }
    
    showToolExecution(tools) {
        const toolDiv = document.createElement('div');
        toolDiv.className = 'message tool';
        
        const notification = document.createElement('div');
        notification.className = 'tool-notification';
        notification.innerHTML = `
            <div class="spinner"></div>
            <span>Executing: ${tools.join(', ')}</span>
        `;
        
        toolDiv.appendChild(notification);
        this.chatMessages.appendChild(toolDiv);
        this.scrollToBottom();
        
        this.toolsPanel.classList.remove('hidden');
        this.toolsContent.innerHTML = '';
        
        tools.forEach(tool => {
            const item = document.createElement('div');
            item.className = 'tool-item';
            item.textContent = `Running ${tool}...`;
            item.id = `tool-${tool}`;
            this.toolsContent.appendChild(item);
        });
    }
    
    showToolResult(result) {
        const items = this.toolsContent.querySelectorAll('.tool-item');
        items.forEach(item => {
            item.classList.add('success');
            item.textContent = item.textContent.replace('Running', 'Completed');
        });
        
        const resultDiv = document.createElement('div');
        resultDiv.className = 'tool-item';
        resultDiv.style.whiteSpace = 'pre-wrap';
        resultDiv.style.fontSize = '0.75rem';
        resultDiv.style.maxHeight = '200px';
        resultDiv.style.overflow = 'auto';
        resultDiv.textContent = result;
        this.toolsContent.appendChild(resultDiv);
    }
    
    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }
    
    playAudio(url) {
        const audio = new Audio(url);
        audio.play().catch(err => console.error('Audio playback failed:', err));
    }
    
    toggleSpeak() {
        this.speakEnabled = !this.speakEnabled;
        this.speakBtn.classList.toggle('active', this.speakEnabled);
    }
    
    async toggleVoice() {
        if (this.mediaRecorder && this.mediaRecorder.state === 'recording') {
            this.stopRecording();
            return;
        }
        
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            this.mediaRecorder = new MediaRecorder(stream);
            this.audioChunks = [];
            
            this.mediaRecorder.ondataavailable = (event) => {
                this.audioChunks.push(event.data);
            };
            
            this.mediaRecorder.onstop = async () => {
                stream.getTracks().forEach(track => track.stop());
                this.recordingOverlay.classList.add('hidden');
                
                const audioBlob = new Blob(this.audioChunks, { type: 'audio/webm' });
                await this.processVoiceInput(audioBlob);
            };
            
            this.mediaRecorder.start();
            this.recordingOverlay.classList.remove('hidden');
            this.voiceBtn.classList.add('active');
        } catch (error) {
            console.error('Microphone access denied:', error);
            alert('Please allow microphone access to use voice input.');
        }
    }
    
    stopRecording() {
        if (this.mediaRecorder && this.mediaRecorder.state === 'recording') {
            this.mediaRecorder.stop();
            this.voiceBtn.classList.remove('active');
        }
    }
    
    async processVoiceInput(audioBlob) {
        this.addMessage('user', '(Voice input - processing...)');
        this.createAssistantMessage();
        
        this.ws.send(JSON.stringify({
            message: '__VOICE__',
            audio: true,
            speak: this.speakEnabled
        }));
    }
    
    addWelcomeMessage() {
        this.addMessage('assistant', 'Hello! I\'m Nova, your personal AI assistant. How can I help you today?');
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.jarvis = new JarvisUI();
    window.jarvis.addWelcomeMessage();
});