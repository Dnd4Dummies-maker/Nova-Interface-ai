class JarvisUI {
    constructor() {
        this.ws = null;
        this.currentMessage = null;
        this.speakEnabled = false;
        this.mediaRecorder = null;
        this.audioChunks = [];
        this.sessionId = null;
        this.pendingConfirmation = null;
        this.uploadedFile = null;
        this.theme = localStorage.getItem('nova-theme') || 'dark';
        
        this.initElements();
        this.initEventListeners();
        this.initMarkdown();
        this.loadTheme();
        this.connectWebSocket();
        this.checkStatus();
        this.loadSessions();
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
        this.modelSelect = document.getElementById('model-select');
        this.sessionSelect = document.getElementById('session-select');
        this.newSessionBtn = document.getElementById('new-session-btn');
        this.themeBtn = document.getElementById('theme-btn');
        this.fileInput = document.getElementById('file-input');
        this.uploadBtn = document.getElementById('upload-btn');
        this.filePreview = document.getElementById('file-preview');
        this.fileName = document.getElementById('file-name');
        this.removeFileBtn = document.getElementById('remove-file');
        this.confirmationModal = document.getElementById('confirmation-modal');
        this.destructiveToolsList = document.getElementById('destructive-tools-list');
        this.confirmOk = document.getElementById('confirm-ok');
        this.confirmCancel = document.getElementById('confirm-cancel');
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
        
        this.themeBtn.addEventListener('click', () => this.toggleTheme());
        
        this.modelSelect.addEventListener('change', (e) => this.switchModel(e.target.value));
        
        this.sessionSelect.addEventListener('change', (e) => this.loadSession(e.target.value));
        this.newSessionBtn.addEventListener('click', () => this.createNewSession());
        
        this.fileInput.addEventListener('change', (e) => this.handleFileUpload(e));
        this.removeFileBtn.addEventListener('click', () => this.removeFile());
        
        this.confirmOk.addEventListener('click', () => this.handleConfirmation(true));
        this.confirmCancel.addEventListener('click', () => this.handleConfirmation(false));
    }
    
    initMarkdown() {
        marked.setOptions({
            highlight: function(code, lang) {
                if (lang && hljs.getLanguage(lang)) {
                    return hljs.highlight(code, { language: lang }).value;
                }
                return hljs.highlightAuto(code).value;
            },
            breaks: true,
            gfm: true
        });
    }
    
    loadTheme() {
        document.documentElement.setAttribute('data-theme', this.theme);
    }
    
    toggleTheme() {
        this.theme = this.theme === 'dark' ? 'light' : 'dark';
        localStorage.setItem('nova-theme', this.theme);
        this.loadTheme();
    }
    
    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        
        if (!this.sessionId) {
            this.sessionId = this.generateSessionId();
        }
        
        this.ws = new WebSocket(`${protocol}//${window.location.host}/ws/chat/${this.sessionId}`);
        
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
    
    generateSessionId() {
        return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
            const r = Math.random() * 16 | 0;
            const v = c === 'x' ? r : (r & 0x3 | 0x8);
            return v.toString(16);
        });
    }
    
    async checkStatus() {
        try {
            const response = await fetch('/api/status');
            const data = await response.json();
            
            if (data.ollama_connected) {
                this.connectionStatus.classList.add('connected');
                this.connectionStatus.classList.remove('disconnected');
                this.modelName.textContent = data.model || 'Unknown';
                
                if (data.available_models && data.available_models.length > 0) {
                    this.modelSelect.innerHTML = '';
                    data.available_models.forEach(model => {
                        const option = document.createElement('option');
                        option.value = model;
                        option.textContent = model;
                        if (model === data.model) option.selected = true;
                        this.modelSelect.appendChild(option);
                    });
                }
            } else {
                this.connectionStatus.classList.remove('connected');
                this.connectionStatus.classList.add('disconnected');
                this.modelName.textContent = 'Ollama Disconnected';
            }
        } catch (error) {
            console.error('Status check failed:', error);
            this.connectionStatus.classList.remove('connected');
            this.connectionStatus.classList.add('disconnected');
            this.modelName.textContent = 'Server Error';
        }
    }
    
    async loadSessions() {
        try {
            const response = await fetch('/api/sessions');
            const data = await response.json();
            
            this.sessionSelect.innerHTML = '<option value="">New Session</option>';
            if (data.sessions && data.sessions.length > 0) {
                data.sessions.forEach(session => {
                    const option = document.createElement('option');
                    option.value = session.id;
                    option.textContent = `${session.id.substring(0, 8)}... (${new Date(session.created_at).toLocaleDateString()})`;
                    this.sessionSelect.appendChild(option);
                });
            }
        } catch (error) {
            console.error('Failed to load sessions:', error);
        }
    }
    
    async loadSession(sessionId) {
        if (!sessionId) return;
        
        try {
            const response = await fetch(`/api/sessions/${sessionId}`);
            const data = await response.json();
            
            this.sessionId = sessionId;
            this.chatMessages.innerHTML = '';
            
            if (data.messages) {
                data.messages.forEach(msg => {
                    if (msg.role === 'user' || msg.role === 'assistant') {
                        this.addMessage(msg.role === 'user' ? 'user' : 'assistant', msg.content);
                    }
                });
            }
            
            this.connectWebSocket();
        } catch (error) {
            console.error('Failed to load session:', error);
        }
    }
    
    async createNewSession() {
        try {
            const response = await fetch('/api/sessions', { method: 'POST' });
            const data = await response.json();
            
            this.sessionId = data.session_id;
            this.chatMessages.innerHTML = '';
            this.connectWebSocket();
            this.loadSessions();
            this.addWelcomeMessage();
        } catch (error) {
            console.error('Failed to create session:', error);
        }
    }
    
    async switchModel(modelName) {
        if (!modelName) return;
        
        try {
            await this.ws.send(JSON.stringify({
                message: `switch ${modelName}`
            }));
            this.modelName.textContent = modelName;
        } catch (error) {
            console.error('Failed to switch model:', error);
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
            case 'confirmation_required':
                this.showConfirmationModal(data);
                break;
        }
    }
    
    showConfirmationModal(data) {
        this.pendingConfirmation = data;
        this.destructiveToolsList.innerHTML = '';
        
        data.destructive_tools.forEach(tool => {
            const li = document.createElement('li');
            li.textContent = tool;
            this.destructiveToolsList.appendChild(li);
        });
        
        this.confirmationModal.classList.remove('hidden');
    }
    
    handleConfirmation(confirmed) {
        this.confirmationModal.classList.add('hidden');
        
        if (this.pendingConfirmation) {
            this.ws.send(JSON.stringify({
                message: '',
                pending_confirmation: {
                    confirmed: confirmed,
                    tool_calls: this.pendingConfirmation.tool_calls
                }
            }));
            this.pendingConfirmation = null;
        }
    }
    
    async handleFileUpload(event) {
        const file = event.target.files[0];
        if (!file) return;
        
        const formData = new FormData();
        formData.append('file', file);
        
        try {
            const response = await fetch('/api/upload', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();
            
            if (data.status === 'ok') {
                this.uploadedFile = data;
                this.fileName.textContent = file.name;
                this.filePreview.classList.remove('hidden');
                
                if (file.type.startsWith('image/')) {
                    const reader = new FileReader();
                    reader.onload = (e) => {
                        this.addImageMessage('user', e.target.result, file.name);
                    };
                    reader.readAsDataURL(file);
                }
            }
        } catch (error) {
            console.error('Upload failed:', error);
        }
    }
    
    removeFile() {
        this.uploadedFile = null;
        this.filePreview.classList.add('hidden');
        this.fileInput.value = '';
    }
    
    addImageMessage(role, imageData, fileName) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;
        
        const header = document.createElement('div');
        header.className = 'message-header';
        header.innerHTML = `<span>${role === 'user' ? 'You' : 'N O V A'}</span><span class="timestamp">${new Date().toLocaleTimeString()}</span>`;
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        
        const img = document.createElement('img');
        img.src = imageData;
        img.alt = fileName;
        img.className = 'uploaded-image';
        img.style.maxWidth = '300px';
        img.style.borderRadius = '8px';
        
        contentDiv.appendChild(img);
        messageDiv.appendChild(header);
        messageDiv.appendChild(contentDiv);
        this.chatMessages.appendChild(messageDiv);
        
        this.scrollToBottom();
    }
    
    sendMessage() {
        const message = this.userInput.value.trim();
        if (!message && !this.uploadedFile) return;
        
        let fullMessage = message;
        if (this.uploadedFile) {
            fullMessage = `[File: ${this.uploadedFile.filename}] ${message || 'Please analyze this file'}`;
        }
        
        this.addMessage('user', fullMessage);
        this.userInput.value = '';
        this.userInput.style.height = 'auto';
        this.removeFile();
        
        this.createAssistantMessage();
        
        this.ws.send(JSON.stringify({
            message: fullMessage,
            speak: this.speakEnabled
        }));
    }
    
    addMessage(role, content) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;
        
        const header = document.createElement('div');
        header.className = 'message-header';
        header.innerHTML = `<span>${role === 'user' ? 'You' : 'N O V A'}</span><span class="timestamp">${new Date().toLocaleTimeString()}</span>`;
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        
        if (role === 'assistant') {
            contentDiv.innerHTML = marked.parse(content);
            contentDiv.querySelectorAll('pre code').forEach(block => {
                hljs.highlightElement(block);
            });
        } else {
            contentDiv.textContent = content;
        }
        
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
        header.innerHTML = `<span>N O V A</span><span class="timestamp">${new Date().toLocaleTimeString()}</span>`;
        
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
            
            const rawText = this.currentMessage.textContent;
            this.currentMessage.innerHTML = marked.parse(rawText);
            this.currentMessage.querySelectorAll('pre code').forEach(block => {
                hljs.highlightElement(block);
            });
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
        const formData = new FormData();
        formData.append('audio', audioBlob, 'recording.webm');
        
        this.addMessage('user', '(Voice input - processing...)');
        this.createAssistantMessage();
        
        try {
            const response = await fetch('/api/transcribe', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();
            
            if (data.status === 'ok' && data.text) {
                this.currentMessage.querySelector('.typing-indicator')?.remove();
                this.addMessage('user', data.text);
                
                this.createAssistantMessage();
                this.ws.send(JSON.stringify({
                    message: data.text,
                    speak: this.speakEnabled
                }));
            } else {
                this.currentMessage.querySelector('.typing-indicator')?.remove();
                this.appendToCurrentMessage('Failed to transcribe audio. Please try again.');
            }
        } catch (error) {
            console.error('Transcription failed:', error);
            this.currentMessage.querySelector('.typing-indicator')?.remove();
            this.appendToCurrentMessage('Voice processing failed. Please try again.');
        }
    }
    
    addWelcomeMessage() {
        this.addMessage('assistant', 'Hello! I\'m Nova, your personal AI assistant. How can I help you today?');
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.jarvis = new JarvisUI();
    window.jarvis.addWelcomeMessage();
});
