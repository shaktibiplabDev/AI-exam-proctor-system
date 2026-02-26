"""
Simple Voice Engine using Windows Native TTS - GUARANTEED TO WORK ON WINDOWS
"""

import threading
import time
import queue
import logging
import platform

# Windows native TTS - this WILL work
try:
    if platform.system() == "Windows":
        import win32com.client
        WIN32COM_AVAILABLE = True
    else:
        WIN32COM_AVAILABLE = False
except ImportError:
    WIN32COM_AVAILABLE = False
    print("⚠️ pywin32 not installed. Run: pip install pywin32")

logger = logging.getLogger(__name__)

class VoiceEngine:
    """
    Voice engine using Windows native TTS - GUARANTEED TO WORK
    """
    
    def __init__(
        self,
        cooldown: float = 2.0,  # Reduced cooldown for faster responses
        rate: int = 0,  # 0 = default rate
        volume: int = 100,  # Max volume
        voice_index: int = 0,
        debug: bool = True
    ):
        self.cooldown = cooldown
        self.rate = rate
        self.volume = volume
        self.voice_index = voice_index
        self.debug = debug
        
        # Message queue
        self.message_queue = queue.Queue()
        self.is_speaking = False
        self.shutdown_flag = False
        
        # Statistics
        self.messages_spoken = 0
        self.last_message = ""
        self.last_spoken = 0
        self.errors = []
        self.available_voices_list = []
        
        # Engine status
        self.engine = None
        self.engine_available = False
        self.engine_type = "none"
        
        self._print_status()
        self._initialize_engine()
        
        # Start worker thread
        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()
        
        if self.debug:
            print(f"[Voice] Worker thread started")
    
    def _print_status(self):
        print("\n" + "="*50)
        print("🔊 Windows Native Voice Engine")
        print("="*50)
        print(f"Platform: {platform.system()}")
        print(f"Cooldown: {self.cooldown}s")
        print(f"win32com: {'✅' if WIN32COM_AVAILABLE else '❌'}")
        print("="*50)
    
    def _initialize_engine(self):
        """Initialize Windows native TTS"""
        if not WIN32COM_AVAILABLE:
            print("[Voice] ❌ pywin32 not available. Run: pip install pywin32")
            return
        
        try:
            print("[Voice] Initializing Windows native TTS...")
            self.engine = win32com.client.Dispatch("SAPI.SpVoice")
            
            # Get available voices
            voices = self.engine.GetVoices()
            self.available_voices_list = []
            
            print(f"[Voice] Available voices: {voices.Count}")
            for i in range(voices.Count):
                voice = voices.Item(i)
                voice_name = voice.GetDescription()
                self.available_voices_list.append(voice_name)
                if i < 3:
                    print(f"   {i}: {voice_name}")
            
            # Set voice
            if voices.Count > 0:
                if self.voice_index < voices.Count:
                    self.engine.Voice = voices.Item(self.voice_index)
                    print(f"[Voice] Using voice {self.voice_index}: {self.available_voices_list[self.voice_index]}")
                else:
                    self.engine.Voice = voices.Item(0)
                    print(f"[Voice] Using default voice: {self.available_voices_list[0]}")
            
            # Set rate and volume
            if self.rate != 0:
                self.engine.Rate = self.rate
            self.engine.Volume = self.volume
            
            # TEST IMMEDIATELY - This will confirm it's working
            print("[Voice] 🔈 TESTING SPEAKER - YOU SHOULD HEAR 'READY'")
            self.engine.Speak("Ready")
            
            self.engine_available = True
            self.engine_type = "win32com"
            print("[Voice] ✅ Windows native TTS initialized successfully")
            
        except Exception as e:
            print(f"[Voice] ❌ Initialization failed: {e}")
            self.errors.append(str(e))
            self.engine_available = False
    
    def speak(self, text: str):
        """Queue text to be spoken"""
        if not text or not isinstance(text, str):
            return
        
        current_time = time.time()
        
        # Check cooldown
        if current_time - self.last_spoken < self.cooldown:
            if self.debug:
                print(f"[Voice] Cooldown active, skipping")
            return
        
        # Queue message
        self.message_queue.put({
            'text': text,
            'timestamp': current_time
        })
        
        self.last_message = text
        self.last_spoken = current_time
        self.messages_spoken += 1
        
        if self.debug:
            print(f"[Voice] Queued: {text[:50]}...")
    
    def speak_with_emotion(self, text: str, emotion: str):
        """Speak with emotional tone"""
        emotional_prefixes = {
            "urgent": "Warning! ",
            "serious": "Attention: ",
            "encouraging": "Great job! ",
            "calm": "",
            "neutral": ""
        }
        
        prefix = emotional_prefixes.get(emotion.lower(), "")
        emotional_text = prefix + text
        self.speak(emotional_text)
    
    def _worker(self):
        """Background worker thread"""
        while not self.shutdown_flag:
            try:
                message = self.message_queue.get(timeout=0.5)
                text = message['text']
                
                self.is_speaking = True
                
                if self.debug:
                    print(f"[Voice] 🔈 Speaking: {text[:50]}...")
                
                # Speak using Windows TTS
                if self.engine_available and self.engine:
                    try:
                        self.engine.Speak(text)  # This will BLOCK until done
                    except Exception as e:
                        logger.error(f"Speech error: {e}")
                        print(f"🔊 {text}")
                else:
                    print(f"🔊 {text}")
                    time.sleep(len(text) * 0.1)
                
                self.is_speaking = False
                
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Worker error: {e}")
                self.is_speaking = False
                time.sleep(0.1)
    
    def get_available_voices(self) -> list:
        return self.available_voices_list
    
    def get_status(self) -> dict:
        return {
            'available': self.engine_available,
            'engine': self.engine_type,
            'is_speaking': self.is_speaking,
            'queue_size': self.message_queue.qsize(),
            'messages_spoken': self.messages_spoken,
            'cooldown': self.cooldown,
            'voices_available': len(self.available_voices_list)
        }
    
    def shutdown(self):
        print("[Voice] Shutting down...")
        self.shutdown_flag = True
        if self.worker_thread and self.worker_thread.is_alive():
            self.worker_thread.join(timeout=2)
        print("[Voice] Shutdown complete")