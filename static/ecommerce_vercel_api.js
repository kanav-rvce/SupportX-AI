// Vercel-compatible Chat Widget - Uses REST API instead of Socket.IO
class SimpleChatWidget {
  constructor() {
    console.log("🚀 Initializing Simple Chat Widget for Vercel...");

    // Basic state
    this.isOpen = false;
    this.isRecording = false;
    this.isSending = false;
    this.ttsEnabled = true;
    this.hasSpokenWithBrowser = false;
    this.sessionId = this.generateSessionId();
    this.recognition = null;
    this.synthesis = window.speechSynthesis;

    // Initialize step by step
    this.initializeElements();
    this.initializeEventListeners();
    this.initializeQuickActions();
    this.initializeSpeechRecognition();
    this.initializeTTS();

    // Set welcome time
    this.updateWelcomeTime();

    console.log("✅ Simple Chat Widget initialized successfully");
  }

  generateSessionId() {
    return 'session_' + Math.random().toString(36).substr(2, 9) + '_' + Date.now();
  }

  initializeElements() {
    console.log("🔧 Getting DOM elements...");

    this.elements = {
      chatButton: document.getElementById("chatButton"),
      chatPanel: document.getElementById("chatPanel"),
      chatMessages: document.getElementById("chatMessages"),
      chatInput: document.getElementById("chatInput"),
      chatSendBtn: document.getElementById("chatSendBtn"),
      chatVoiceBtn: document.getElementById("chatVoiceBtn"),
      chatTtsBtn: document.getElementById("chatTtsBtn"),
      chatMinimizeBtn: document.getElementById("chatMinimizeBtn"),
      chatCloseBtn: document.getElementById("chatCloseBtn"),
      chatNotification: document.getElementById("chatNotification"),
      typingIndicator: document.getElementById("typingIndicator"),
      connectionStatus: document.getElementById("connectionStatus"),
      ttsStatus: document.getElementById("ttsStatus"),
      welcomeTime: document.getElementById("welcomeTime"),
      quickActions: document.getElementById("quickActions"),
    };

    // Check critical elements
    if (!this.elements.chatButton || !this.elements.chatPanel) {
      console.error("❌ Critical chat elements missing!");
      return false;
    }

    console.log("✅ All elements found");
    return true;
  }

  initializeEventListeners() {
    console.log("🎧 Setting up event listeners...");

    // Chat toggle
    this.elements.chatButton?.addEventListener("click", () => {
      this.toggleChat();
    });

    this.elements.chatCloseBtn?.addEventListener("click", () => {
      this.closeChat();
    });

    this.elements.chatMinimizeBtn?.addEventListener("click", () => {
      this.closeChat();
    });

    // Send message
    this.elements.chatSendBtn?.addEventListener("click", () => {
      this.sendMessage();
    });

    // Enter key to send
    this.elements.chatInput?.addEventListener("keypress", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        this.sendMessage();
      }
    });

    // Input change handling
    this.elements.chatInput?.addEventListener("input", () => {
      this.handleInputChange();
      this.autoResizeTextarea();
    });

    // Voice button
    this.elements.chatVoiceBtn?.addEventListener("click", () => {
      this.toggleVoiceRecording();
    });

    // TTS button
    this.elements.chatTtsBtn?.addEventListener("click", () => {
      this.toggleTTS();
    });

    console.log("✅ Event listeners set up");
  }

  initializeSpeechRecognition() {
    console.log("🎤 Initializing speech recognition...");

    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      this.recognition = new SpeechRecognition();
      
      this.recognition.continuous = false;
      this.recognition.interimResults = false;
      this.recognition.lang = 'en-US';

      this.recognition.onstart = () => {
        console.log("🎤 Voice recognition started");
        this.isRecording = true;
        this.updateVoiceButton();
      };

      this.recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        console.log("🎤 Voice input:", transcript);
        
        this.elements.chatInput.value = transcript;
        this.handleInputChange();
        this.sendMessage();
      };

      this.recognition.onerror = (event) => {
        console.error("🎤 Voice recognition error:", event.error);
        this.isRecording = false;
        this.updateVoiceButton();
      };

      this.recognition.onend = () => {
        console.log("🎤 Voice recognition ended");
        this.isRecording = false;
        this.updateVoiceButton();
      };

      console.log("✅ Speech recognition initialized");
    } else {
      console.log("⚠️ Speech recognition not supported");
    }
  }

  initializeTTS() {
    console.log("🔊 Initializing text-to-speech...");

    if ('speechSynthesis' in window) {
      this.synthesis = window.speechSynthesis;
      console.log("✅ Text-to-speech initialized");
      
      // Update TTS button state
      this.updateTTSButton();
    } else {
      console.log("⚠️ Text-to-speech not supported");
      this.ttsEnabled = false;
    }
  }

  initializeQuickActions() {
    console.log("⚡ Setting up quick actions...");

    const quickActionBtns = document.querySelectorAll(".quick-action-btn");
    quickActionBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const message = btn.getAttribute("data-message");
        if (message) {
          this.elements.chatInput.value = message;
          this.handleInputChange();
          this.sendMessage();
        }
      });
    });

    console.log("✅ Quick actions initialized");
  }

  toggleChat() {
    this.isOpen = !this.isOpen;

    if (this.isOpen) {
      this.elements.chatPanel?.classList.add("open");
      setTimeout(() => {
        this.elements.chatInput?.focus();
      }, 300);
      
      // Hide notification
      if (this.elements.chatNotification) {
        this.elements.chatNotification.style.display = "none";
      }
    } else {
      this.elements.chatPanel?.classList.remove("open");
    }

    console.log(`Chat ${this.isOpen ? "opened" : "closed"}`);
  }

  closeChat() {
    this.isOpen = false;
    this.elements.chatPanel?.classList.remove("open");
    console.log("Chat closed");
  }

  toggleVoiceRecording() {
    if (!this.recognition) {
      alert("Voice recognition is not supported in your browser. Please use Chrome, Edge, or Safari.");
      return;
    }

    if (this.isRecording) {
      this.recognition.stop();
    } else {
      this.recognition.start();
    }
  }

  toggleTTS() {
    this.ttsEnabled = !this.ttsEnabled;
    this.updateTTSButton();
    console.log(`TTS ${this.ttsEnabled ? "enabled" : "disabled"}`);
  }

  updateVoiceButton() {
    if (this.elements.chatVoiceBtn) {
      const icon = this.elements.chatVoiceBtn.querySelector('i');
      if (this.isRecording) {
        icon.className = 'fas fa-stop';
        this.elements.chatVoiceBtn.style.background = '#ff4757';
        this.elements.chatVoiceBtn.title = 'Stop Recording';
      } else {
        icon.className = 'fas fa-microphone';
        this.elements.chatVoiceBtn.style.background = '#f0f0f0';
        this.elements.chatVoiceBtn.title = 'Voice Input';
      }
    }
  }

  updateTTSButton() {
    if (this.elements.chatTtsBtn) {
      const icon = this.elements.chatTtsBtn.querySelector('i');
      if (this.ttsEnabled) {
        icon.className = 'fas fa-volume-up';
        this.elements.chatTtsBtn.style.background = 'rgba(255, 255, 255, 0.1)';
        this.elements.chatTtsBtn.title = 'Disable Voice';
      } else {
        icon.className = 'fas fa-volume-mute';
        this.elements.chatTtsBtn.style.background = 'rgba(255, 255, 255, 0.3)';
        this.elements.chatTtsBtn.title = 'Enable Voice';
      }
    }
  }

  handleInputChange() {
    const hasText = this.elements.chatInput?.value.trim().length > 0;
    if (this.elements.chatSendBtn) {
      this.elements.chatSendBtn.disabled = !hasText || this.isSending;
    }
  }

  autoResizeTextarea() {
    if (this.elements.chatInput) {
      this.elements.chatInput.style.height = "auto";
      this.elements.chatInput.style.height = Math.min(this.elements.chatInput.scrollHeight, 100) + "px";
    }
  }

  async sendMessage() {
    const message = this.elements.chatInput?.value.trim();
    if (!message || this.isSending) return;

    console.log("📤 Sending message:", message);

    this.isSending = true;
    this.handleInputChange();

    // Add user message to chat
    this.addMessage(message, "user");

    // Clear input
    this.elements.chatInput.value = "";
    this.autoResizeTextarea();

    // Show typing indicator
    this.showTypingIndicator();

    try {
      // Send to Vercel API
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
        this.addMessage(data.message, "bot", data.sentiment_detected);
        
        // Speak the response if TTS is enabled
        if (this.ttsEnabled && data.message) {
          this.speakMessage(data.message);
        }
        
        console.log("✅ Message sent successfully");
      } else {
        // Handle error
        this.addMessage(data.message || "I'm sorry, I encountered an issue. Could you please try again?", "bot");
        console.error("❌ API error:", data);
      }

    } catch (error) {
      console.error("❌ Network error:", error);
      this.hideTypingIndicator();
      this.addMessage("I'm sorry, I'm having trouble connecting. Please check your internet connection and try again.", "bot");
    }

    this.isSending = false;
    this.handleInputChange();
  }

  speakMessage(message) {
    if (!this.ttsEnabled || !this.synthesis) return;

    // Stop any current speech
    this.synthesis.cancel();

    // Clean message for speech (remove markdown and emojis)
    const cleanMessage = message
      .replace(/\*\*(.*?)\*\*/g, '$1')
      .replace(/\*(.*?)\*/g, '$1')
      .replace(/[📦👤💰🔧🎥💻📚🎓↩️🚨😊😞🤔😐]/g, '')
      .replace(/\n/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();

    if (cleanMessage.length > 0) {
      const utterance = new SpeechSynthesisUtterance(cleanMessage);
      utterance.rate = 0.9;
      utterance.pitch = 1;
      utterance.volume = 0.8;

      utterance.onstart = () => {
        console.log("🔊 Speaking:", cleanMessage.substring(0, 50) + "...");
        this.showTTSStatus();
      };

      utterance.onend = () => {
        console.log("🔊 Speech ended");
        this.hideTTSStatus();
      };

      utterance.onerror = (event) => {
        console.error("🔊 Speech error:", event.error);
        this.hideTTSStatus();
      };

      this.synthesis.speak(utterance);
    }
  }

  showTTSStatus() {
    if (this.elements.ttsStatus) {
      this.elements.ttsStatus.style.display = 'block';
    }
  }

  hideTTSStatus() {
    if (this.elements.ttsStatus) {
      this.elements.ttsStatus.style.display = 'none';
    }
  }

  addMessage(message, sender, sentimentData = null) {
    console.log(`💬 Adding ${sender} message:`, message);

    const messageDiv = document.createElement("div");
    messageDiv.className = `chat-message ${sender}-message`;

    // Add sentiment class if available
    if (sentimentData && sender === "bot") {
      const sentiment = sentimentData.sentiment?.toLowerCase();
      if (sentiment) {
        messageDiv.classList.add(`sentiment-${sentiment}`);
      }
    }

    const avatarDiv = document.createElement("div");
    avatarDiv.className = "message-avatar";
    avatarDiv.innerHTML = sender === "user" ? '<i class="fas fa-user"></i>' : '<i class="fas fa-robot"></i>';

    const contentDiv = document.createElement("div");
    contentDiv.className = "message-content";

    const bubbleDiv = document.createElement("div");
    bubbleDiv.className = "message-bubble";

    const messageP = document.createElement("p");
    messageP.innerHTML = this.formatMessage(message);
    bubbleDiv.appendChild(messageP);

    // Add sentiment indicator if available
    if (sentimentData && sender === "bot") {
      const sentimentDiv = document.createElement("div");
      sentimentDiv.className = "sentiment-indicator";
      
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
      
      if (shouldEscalate) {
        sentimentDiv.classList.add('escalation-flag');
      }
      
      sentimentDiv.style.color = sentimentColor;
      sentimentDiv.innerHTML = `
        <span class="sentiment-emoji">${sentimentEmoji}</span>
        <span class="sentiment-label">Sentiment: ${sentiment}</span>
        ${shouldEscalate ? '<span class="escalation-icon">🚨</span>' : ''}
      `;
      
      bubbleDiv.appendChild(sentimentDiv);
    }

    const timeDiv = document.createElement("div");
    timeDiv.className = "message-time";
    timeDiv.textContent = this.getCurrentTime();

    contentDiv.appendChild(bubbleDiv);
    contentDiv.appendChild(timeDiv);

    messageDiv.appendChild(avatarDiv);
    messageDiv.appendChild(contentDiv);

    this.elements.chatMessages?.appendChild(messageDiv);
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
    if (this.elements.typingIndicator) {
      this.elements.typingIndicator.style.display = "flex";
    }
    this.scrollToBottom();
  }

  hideTypingIndicator() {
    if (this.elements.typingIndicator) {
      this.elements.typingIndicator.style.display = "none";
    }
  }

  scrollToBottom() {
    if (this.elements.chatMessages) {
      setTimeout(() => {
        this.elements.chatMessages.scrollTop = this.elements.chatMessages.scrollHeight;
      }, 100);
    }
  }

  getCurrentTime() {
    return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  updateWelcomeTime() {
    if (this.elements.welcomeTime) {
      this.elements.welcomeTime.textContent = this.getCurrentTime();
    }
  }

  updateConnectionStatus(connected) {
    const statusIndicator = document.querySelector('.status-indicator');
    const statusLabel = document.querySelector('.status-label');
    
    if (statusIndicator && statusLabel) {
      if (connected) {
        statusIndicator.classList.remove('disconnected');
        statusLabel.textContent = 'Connected';
      } else {
        statusIndicator.classList.add('disconnected');
        statusLabel.textContent = 'Disconnected';
      }
    }
  }
}

// Initialize when DOM is loaded
document.addEventListener("DOMContentLoaded", () => {
  console.log("🌐 DOM loaded, initializing chat widget...");
  new SimpleChatWidget();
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