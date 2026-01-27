"""
Text-to-Speech Engine for Chatbot
Uses pyttsx3 for cross-platform voice generation (Python 3.13 compatible)
"""

import os
import threading
import time
from pathlib import Path
from typing import Optional
import uuid

# Global TTS engine instance (loaded once at startup)
_tts_engine = None
_engine_loaded = False
_engine_lock = threading.Lock()

def initialize_tts():
    """
    Initialize TTS engine once at application startup.
    CRITICAL: This should be called only once when the app starts.
    """
    global _tts_engine, _engine_loaded
    
    if _engine_loaded:
        print("✅ TTS already initialized")
        return True
    
    try:
        print("🎤 Initializing TTS engine...")
        
        # Try to import pyttsx3
        try:
            import pyttsx3
        except ImportError:
            print("❌ pyttsx3 not installed")
            print("💡 Install with: pip install pyttsx3")
            return False
        
        with _engine_lock:
            if not _engine_loaded:  # Double-check inside lock
                # Initialize pyttsx3 engine
                print("📥 Loading pyttsx3 TTS engine...")
                
                _tts_engine = pyttsx3.init()
                
                # Configure voice settings for better quality
                voices = _tts_engine.getProperty('voices')
                
                # Try to find a female voice (prioritize calm, natural voices)
                female_voice = None
                preferred_voices = ['samantha', 'karen', 'zira', 'hazel', 'victoria']
                
                for voice in voices:
                    voice_name = voice.name.lower()
                    # Check for preferred female voices
                    for preferred in preferred_voices:
                        if preferred in voice_name:
                            female_voice = voice
                            break
                    if female_voice:
                        break
                
                # If no preferred voice found, try to find any female voice
                if not female_voice:
                    for voice in voices:
                        if 'female' in voice.name.lower() or voice.gender == 'female':
                            female_voice = voice
                            break
                
                # Set voice (female if available, otherwise default)
                if female_voice:
                    _tts_engine.setProperty('voice', female_voice.id)
                    print(f"🎤 Using voice: {female_voice.name}")
                else:
                    print("🎤 Using default system voice")
                
                # Set speech rate (words per minute) - slower for clarity
                _tts_engine.setProperty('rate', 180)  # Default is usually 200
                
                # Set volume (0.0 to 1.0)
                _tts_engine.setProperty('volume', 0.8)
                
                _engine_loaded = True
                print("✅ TTS engine initialized successfully")
                return True
        
    except Exception as e:
        print(f"❌ Failed to initialize TTS: {e}")
        print("💡 Running in text-only mode.")
        return False

def is_tts_available() -> bool:
    """Check if TTS is available and initialized"""
    return _engine_loaded and _tts_engine is not None

def should_speak_text(text: str) -> bool:
    """
    Determine if text should be spoken based on length and content.
    RULE: Only speak short responses (1-2 sentences)
    """
    if not text or len(text.strip()) == 0:
        return False
    
    # Count sentences (rough estimation)
    sentence_count = text.count('.') + text.count('!') + text.count('?')
    
    # Don't speak very long responses
    if len(text) > 200:
        return False
    
    # Don't speak if too many sentences
    if sentence_count > 3:
        return False
    
    # Don't speak lists or structured content
    if text.count('\n') > 2 or text.count('•') > 0:
        return False
    
    return True

def clean_text_for_speech(text: str) -> str:
    """
    Clean text for better speech synthesis.
    Remove special characters, format numbers, etc.
    """
    if not text:
        return ""
    
    # Remove markdown formatting
    cleaned = text.replace('**', '').replace('*', '')
    
    # Replace common symbols with words
    cleaned = cleaned.replace('&', ' and ')
    cleaned = cleaned.replace('@', ' at ')
    cleaned = cleaned.replace('#', ' number ')
    cleaned = cleaned.replace('₹', ' rupees ')
    cleaned = cleaned.replace('$', ' dollars ')
    
    # Remove extra whitespace
    cleaned = ' '.join(cleaned.split())
    
    # Limit length for speech
    if len(cleaned) > 150:
        # Find a good breaking point
        sentences = cleaned.split('.')
        if len(sentences) > 1:
            cleaned = sentences[0] + '.'
    
    return cleaned.strip()

def speak(text: str, output_path: Optional[str] = None) -> Optional[str]:
    """
    Generate speech from text using the pre-loaded TTS engine.
    
    Args:
        text: Text to convert to speech
        output_path: Optional path to save audio file (pyttsx3 doesn't support file output directly)
        
    Returns:
        Success status message, or None if failed
    """
    if not is_tts_available():
        print("⚠️ TTS not available")
        return None
    
    if not should_speak_text(text):
        print(f"⚠️ Text not suitable for speech: {len(text)} chars")
        return None
    
    try:
        # Clean text for speech
        clean_text = clean_text_for_speech(text)
        if not clean_text:
            return None
        
        print(f"🎤 Speaking: '{clean_text[:50]}...'")
        
        # Generate speech using pyttsx3 (plays directly, doesn't save to file)
        with _engine_lock:
            _tts_engine.say(clean_text)
            _tts_engine.runAndWait()
        
        print("✅ Speech completed")
        return "Speech completed successfully"
        
    except Exception as e:
        print(f"❌ Speech generation failed: {e}")
        return None

def speak_async(text: str, callback=None) -> threading.Thread:
    """
    Generate speech asynchronously to avoid blocking the main thread.
    
    Args:
        text: Text to convert to speech
        callback: Optional callback function to call when done
        
    Returns:
        Thread object
    """
    def _async_speak():
        try:
            result = speak(text)
            if callback and result:
                callback(result)
        except Exception as e:
            print(f"❌ Async speech generation failed: {e}")
    
    thread = threading.Thread(target=_async_speak, daemon=True)
    thread.start()
    return thread

def get_available_voices():
    """
    Get list of available voices on the system.
    """
    if not is_tts_available():
        return []
    
    try:
        with _engine_lock:
            voices = _tts_engine.getProperty('voices')
            voice_list = []
            for voice in voices:
                voice_info = {
                    'id': voice.id,
                    'name': voice.name,
                    'languages': getattr(voice, 'languages', []),
                    'gender': getattr(voice, 'gender', 'unknown'),
                    'age': getattr(voice, 'age', 'unknown')
                }
                voice_list.append(voice_info)
            return voice_list
    except Exception as e:
        print(f"❌ Error getting voices: {e}")
        return []

def set_voice_properties(rate: int = 180, volume: float = 0.8, voice_id: str = None):
    """
    Set TTS engine properties.
    
    Args:
        rate: Speech rate (words per minute)
        volume: Volume level (0.0 to 1.0)
        voice_id: Specific voice ID to use
    """
    if not is_tts_available():
        return False
    
    try:
        with _engine_lock:
            if rate:
                _tts_engine.setProperty('rate', rate)
            if volume is not None:
                _tts_engine.setProperty('volume', volume)
            if voice_id:
                _tts_engine.setProperty('voice', voice_id)
        
        print(f"✅ Voice properties updated: rate={rate}, volume={volume}")
        return True
        
    except Exception as e:
        print(f"❌ Error setting voice properties: {e}")
        return False

def cleanup_old_audio_files(max_age_minutes: int = 30):
    """
    Clean up old audio files to prevent disk space issues.
    Note: pyttsx3 doesn't create audio files, so this is mainly for compatibility.
    
    Args:
        max_age_minutes: Delete files older than this many minutes
    """
    try:
        audio_dir = Path("static/audio")
        if not audio_dir.exists():
            return
        
        current_time = time.time()
        max_age_seconds = max_age_minutes * 60
        
        deleted_count = 0
        for audio_file in audio_dir.glob("speech_*.wav"):
            try:
                file_age = current_time - audio_file.stat().st_mtime
                if file_age > max_age_seconds:
                    audio_file.unlink()
                    deleted_count += 1
            except Exception as e:
                print(f"⚠️ Error deleting {audio_file}: {e}")
        
        if deleted_count > 0:
            print(f"🧹 Cleaned up {deleted_count} old audio files")
            
    except Exception as e:
        print(f"⚠️ Audio cleanup failed: {e}")

# Test function for development
def test_tts():
    """Test TTS functionality"""
    if not initialize_tts():
        print("❌ TTS initialization failed")
        return False
    
    test_text = "Hello! I can help you with orders, returns, and billing issues."
    result = speak(test_text)
    
    if result:
        print(f"✅ TTS test successful")
        return True
    else:
        print("❌ TTS test failed")
        return False

def get_voice_info():
    """Get current voice information"""
    if not is_tts_available():
        return {"status": "TTS not available"}
    
    try:
        with _engine_lock:
            current_voice = _tts_engine.getProperty('voice')
            rate = _tts_engine.getProperty('rate')
            volume = _tts_engine.getProperty('volume')
            
            # Find voice details
            voices = _tts_engine.getProperty('voices')
            voice_name = "Unknown"
            for voice in voices:
                if voice.id == current_voice:
                    voice_name = voice.name
                    break
            
            return {
                "status": "Available",
                "voice_name": voice_name,
                "voice_id": current_voice,
                "rate": rate,
                "volume": volume,
                "total_voices": len(voices)
            }
    except Exception as e:
        return {"status": f"Error: {e}"}

if __name__ == "__main__":
    # Test TTS when run directly
    print("🧪 Testing TTS Engine...")
    
    # Initialize
    if initialize_tts():
        print("\n📊 Voice Information:")
        info = get_voice_info()
        for key, value in info.items():
            print(f"  {key}: {value}")
        
        print("\n🎤 Available Voices:")
        voices = get_available_voices()
        for i, voice in enumerate(voices[:5], 1):  # Show first 5 voices
            print(f"  {i}. {voice['name']} ({voice.get('gender', 'unknown')})")
        
        print(f"\n📝 Total voices available: {len(voices)}")
        
        # Test speech
        print("\n🗣️ Testing speech...")
        test_tts()
    else:
        print("❌ TTS not available")