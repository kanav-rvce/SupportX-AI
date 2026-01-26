// Vercel-optimized JavaScript for RVCE Campus Store
// Uses REST API instead of Socket.IO for serverless compatibility

class ChatInterface {
    constructor() {
        this.sessionId = this.generateSessionId();
        this.isTyping = false;
        this.initializeElements();
        this.bindEvents();
        this.showWelcomeMessage();
    }

    generateSessionId() {
        return 'session_' + Math.random().toString(36).substr(2, 9) + '_' + Date.now();
    }

    initializeElements() {
        this.chatMessages = document.getElementById('chat-messages');
        this.messageInput = document.getElementById('message-input');
        this.sendButton = document.getElementById('send-button');
        this.clearButton = document.getElementById('clear-chat');
        this.chatWidget = document.getElementById('chat-widget');
        this.chatToggle = document.getElementById('chat-toggle');
        this.closeChat = document.getElementById('close-chat');
        this.typingIndicator = document.getElementById('typing-indicator');
    }

    bindEvents() {
        // Send message events
        this.sendButton?.addEventListener('click', () => this.sendMessage());
        this.messageInput?.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        // Chat widget toggle
        this.chatToggle?.addEventListener('click', () => this.toggleChat());
        this.closeChat?.addEventListener('click', () => this.toggleChat());

        // Clear chat
        this.clearButton?.addEventListener('click', () => this.clearChat());

        // Auto-resize textarea
        this.messageInput?.addEventListener('input', () => this.autoResizeTextarea());
    }

    toggleChat() {
        if (this.chatWidget) {
            this.chatWidget.classList.toggle('hidden');
            
            // Focus on input when opening
            if (!this.chatWidget.classList.contains('hidden')) {
                setTimeout(() => {
                    this.messageInput?.focus();
                }, 100);
            }
        }
    }

    autoResizeTextarea() {
        if (this.messageInput) {
            this.messageInput.style.height = 'auto';
            this.messageInput.style.height = Math.min(this.messageInput.scrollHeight, 120) + 'px';
        }
    }

    showWelcomeMessage() {
        const welcomeMessage = "Hello! I'm SupportX AI, your RVCE Campus Store assistant! 🎯\n\nI can help you with:\n📦 Order tracking\n👤 Customer details\n🔧 Technical support\n💰 Billing questions\n\nWhat can I assist you with today?";
        this.addMessage(welcomeMessage, 'bot');
    }

    async sendMessage() {
        const message = this.messageInput?.value.trim();
        if (!message || this.isTyping) return;

        // Add user message to chat
        this.addMessage(message, 'user');
        
        // Clear input and reset height
        if (this.messageInput) {
            this.messageInput.value = '';
            this.messageInput.style.height = 'auto';
        }

        // Show typing indicator
        this.showTypingIndicator();

        try {
            // Send message to API
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    message: message,
                    session_id: this.sessionId
                })
            });

            const data = await response.json();

            // Hide typing indicator
            this.hideTypingIndicator();

            if (response.ok) {
                // Add bot response
                this.addMessage(data.message, 'bot', data.sentiment_detected);
            } else {
                // Handle error
                this.addMessage(data.message || "I'm sorry, I encountered an issue. Could you please try again?", 'bot', null, true);
            }

        } catch (error) {
            console.error('Chat error:', error);
            this.hideTypingIndicator();
            this.addMessage("I'm sorry, I'm having trouble connecting. Please check your internet connection and try again.", 'bot', null, true);
        }
    }

    addMessage(message, sender, sentimentData = null, isError = false) {
        if (!this.chatMessages) return;

        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}-message`;
        
        if (isError) {
            messageDiv.classList.add('error-message');
        }

        // Format message content
        const formattedMessage = this.formatMessage(message);
        
        let sentimentIndicator = '';
        if (sentimentData && sender === 'bot') {
            const sentiment = sentimentData.sentiment;
            const confidence = sentimentData.confidence;
            const shouldEscalate = sentimentData.should_escalate;
            
            let sentimentEmoji = '😐';
            let sentimentColor = '#6b7280';
            
            if (sentiment === 'POSITIVE') {
                sentimentEmoji = '😊';
                sentimentColor = '#10b981';
            } else if (sentiment === 'NEGATIVE') {
                sentimentEmoji = '😞';
                sentimentColor = '#ef4444';
            } else if (sentiment === 'MIXED') {
                sentimentEmoji = '🤔';
                sentimentColor = '#f59e0b';
            }
            
            sentimentIndicator = `
                <div class="sentiment-indicator" style="color: ${sentimentColor}; font-size: 0.8em; margin-top: 4px;">
                    ${sentimentEmoji} Sentiment: ${sentiment} ${shouldEscalate ? '🚨' : ''}
                </div>
            `;
        }

        messageDiv.innerHTML = `
            <div class="message-content">
                ${formattedMessage}
                ${sentimentIndicator}
            </div>
            <div class="message-time">${this.getCurrentTime()}</div>
        `;

        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    formatMessage(message) {
        // Convert markdown-like formatting to HTML
        return message
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            .replace(/\n/g, '<br>')
            .replace(/(\d+\.\s)/g, '<br>$1')
            .replace(/(•\s)/g, '<br>$1');
    }

    showTypingIndicator() {
        this.isTyping = true;
        if (this.typingIndicator) {
            this.typingIndicator.style.display = 'flex';
        }
        
        // Disable send button
        if (this.sendButton) {
            this.sendButton.disabled = true;
            this.sendButton.textContent = '...';
        }
        
        this.scrollToBottom();
    }

    hideTypingIndicator() {
        this.isTyping = false;
        if (this.typingIndicator) {
            this.typingIndicator.style.display = 'none';
        }
        
        // Re-enable send button
        if (this.sendButton) {
            this.sendButton.disabled = false;
            this.sendButton.textContent = 'Send';
        }
    }

    async clearChat() {
        if (!confirm('Are you sure you want to clear the chat history?')) {
            return;
        }

        try {
            // Clear session on server
            await fetch(`/api/session/${this.sessionId}/clear`, {
                method: 'POST'
            });

            // Clear local chat
            if (this.chatMessages) {
                this.chatMessages.innerHTML = '';
            }

            // Generate new session ID
            this.sessionId = this.generateSessionId();

            // Show welcome message
            this.showWelcomeMessage();

        } catch (error) {
            console.error('Clear chat error:', error);
            // Clear locally even if server request fails
            if (this.chatMessages) {
                this.chatMessages.innerHTML = '';
            }
            this.showWelcomeMessage();
        }
    }

    scrollToBottom() {
        if (this.chatMessages) {
            setTimeout(() => {
                this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
            }, 100);
        }
    }

    getCurrentTime() {
        return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }
}

// Initialize chat when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new ChatInterface();
});

// Health check function
async function checkHealth() {
    try {
        const response = await fetch('/health');
        const data = await response.json();
        console.log('Health check:', data);
        return data.status === 'healthy';
    } catch (error) {
        console.error('Health check failed:', error);
        return false;
    }
}

// Check health on load
checkHealth();