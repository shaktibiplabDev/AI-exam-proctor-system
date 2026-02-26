"""
Audio Monitor module for detecting background noise, voices, and suspicious sounds
"""

import threading
import time
import queue
import logging
import numpy as np
from collections import deque

try:
    import pyaudio
    import wave
    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False
    print("⚠️ pyaudio not installed. Run: pip install pyaudio")

logger = logging.getLogger(__name__)

class AudioMonitor:
    """
    Monitors microphone for background noise, multiple voices, and suspicious sounds
    """
    
    def __init__(
        self,
        chunk_size: int = 1024,
        sample_rate: int = 16000,
        noise_threshold: float = 500,  # Adjust based on testing
        voice_threshold: float = 1000,  # Threshold for voice detection
        history_seconds: int = 5,  # Keep 5 seconds of history
        debug: bool = True
    ):
        """
        Initialize Audio Monitor
        
        Args:
            chunk_size: Size of audio chunks to process
            sample_rate: Sample rate for audio capture
            noise_threshold: Threshold for background noise detection
            voice_threshold: Threshold for voice detection
            history_seconds: Seconds of audio history to keep
            debug: Enable debug output
        """
        self.chunk_size = chunk_size
        self.sample_rate = sample_rate
        self.noise_threshold = noise_threshold
        self.voice_threshold = voice_threshold
        self.debug = debug
        
        # Audio stream
        self.audio = None
        self.stream = None
        self.is_recording = False
        self.audio_available = PYAUDIO_AVAILABLE
        
        # History buffers
        self.audio_history = deque(maxlen=int(sample_rate / chunk_size * history_seconds))
        self.energy_history = deque(maxlen=50)
        self.voice_activity_history = deque(maxlen=10)
        
        # Detection state
        self.background_noise_detected = False
        self.multiple_voices_detected = False
        self.suspicious_sound_detected = False
        self.last_voice_time = 0
        self.voice_count = 0
        self.unique_voices = set()
        
        # Statistics
        self.total_sound_events = 0
        self.last_update = time.time()
        
        # Threading
        self.audio_thread = None
        self.shutdown_flag = False
        self.audio_queue = queue.Queue(maxsize=100)
        
        # Print status
        self._print_status()
        
        if self.audio_available:
            self._initialize_audio()
    
    def _print_status(self):
        """Print initialization status"""
        print("\n" + "="*50)
        print("🎤 Audio Monitor")
        print("="*50)
        print(f"PyAudio: {'✅' if PYAUDIO_AVAILABLE else '❌'}")
        print(f"Sample Rate: {self.sample_rate} Hz")
        print(f"Chunk Size: {self.chunk_size}")
        print(f"Noise Threshold: {self.noise_threshold}")
        print(f"Voice Threshold: {self.voice_threshold}")
        print("="*50)
    
    def _initialize_audio(self):
        """Initialize PyAudio and start stream"""
        try:
            self.audio = pyaudio.PyAudio()
            
            # List available devices
            if self.debug:
                print("\n🎤 Available Audio Devices:")
                for i in range(self.audio.get_device_count()):
                    dev = self.audio.get_device_info_by_index(i)
                    if dev['maxInputChannels'] > 0:
                        print(f"   {i}: {dev['name']}")
            
            # Open stream
            self.stream = self.audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk_size,
                stream_callback=self._audio_callback
            )
            
            self.is_recording = True
            print("🎤 Audio monitor initialized successfully")
            
            # Start stream
            self.stream.start_stream()
            
        except Exception as e:
            logger.error(f"Failed to initialize audio: {e}")
            self.audio_available = False
    
    def _audio_callback(self, in_data, frame_count, time_info, status):
        """Callback for audio stream"""
        if not self.shutdown_flag:
            try:
                # Convert to numpy array
                audio_data = np.frombuffer(in_data, dtype=np.int16)
                
                # Calculate energy
                energy = np.sqrt(np.mean(audio_data.astype(np.float32) ** 2))
                
                # Add to queue for processing
                self.audio_queue.put({
                    'data': audio_data,
                    'energy': energy,
                    'timestamp': time.time()
                })
                
            except Exception as e:
                logger.error(f"Audio callback error: {e}")
        
        return (None, pyaudio.paContinue)
    
    def analyze(self):
        """
        Analyze audio for suspicious activity
        
        Returns:
            Dictionary containing audio analysis results
        """
        if not self.audio_available or self.shutdown_flag:
            return {
                'background_noise': False,
                'multiple_voices': False,
                'suspicious_sound': False,
                'energy_level': 0,
                'voice_count': 0
            }
        
        # Process audio queue
        while not self.audio_queue.empty():
            try:
                audio_data = self.audio_queue.get_nowait()
                self._process_audio(audio_data)
            except queue.Empty:
                break
        
        # Update detection states
        current_time = time.time()
        
        # Background noise detection
        if len(self.energy_history) > 10:
            avg_energy = np.mean(list(self.energy_history)[-10:])
            self.background_noise_detected = avg_energy > self.noise_threshold
        
        # Multiple voices detection (simplified - based on energy variations)
        if len(self.energy_history) > 20:
            energy_variance = np.var(list(self.energy_history)[-20:])
            # High variance might indicate multiple speakers
            self.multiple_voices_detected = energy_variance > 5000 and avg_energy > self.voice_threshold
        
        # Reset counters periodically
        if current_time - self.last_update > 5:  # Every 5 seconds
            self.voice_count = len(self.unique_voices)
            self.unique_voices.clear()
            self.last_update = current_time
        
        return {
            'background_noise': self.background_noise_detected,
            'multiple_voices': self.multiple_voices_detected,
            'suspicious_sound': self.suspicious_sound_detected,
            'energy_level': float(np.mean(list(self.energy_history)[-5:])) if len(self.energy_history) > 5 else 0,
            'voice_count': self.voice_count
        }
    
    def _process_audio(self, audio_data):
        """Process audio chunk for analysis"""
        try:
            energy = audio_data['energy']
            
            # Add to history
            self.energy_history.append(energy)
            
            # Voice detection
            if energy > self.voice_threshold:
                self.voice_activity_history.append(True)
                self.last_voice_time = time.time()
                
                # Simple voice fingerprint (just using energy for now)
                voice_fingerprint = int(energy / 100)
                self.unique_voices.add(voice_fingerprint)
            else:
                self.voice_activity_history.append(False)
            
            # Suspicious sound detection (rapid energy changes)
            if len(self.energy_history) > 5:
                recent = list(self.energy_history)[-5:]
                if max(recent) > min(recent) * 10:  # 10x change
                    self.suspicious_sound_detected = True
                    self.total_sound_events += 1
                else:
                    self.suspicious_sound_detected = False
            
        except Exception as e:
            logger.error(f"Audio processing error: {e}")
    
    def get_prohibited_items(self):
        """Get detected prohibited audio items"""
        items = []
        
        if self.background_noise_detected:
            items.append("background_noise")
        
        if self.multiple_voices_detected:
            items.append("multiple_voices")
        
        if self.suspicious_sound_detected:
            items.append("suspicious_sound")
        
        return items
    
    def get_statistics(self):
        """Get audio statistics"""
        return {
            'total_sound_events': self.total_sound_events,
            'background_noise': self.background_noise_detected,
            'multiple_voices': self.multiple_voices_detected,
            'avg_energy': float(np.mean(list(self.energy_history))) if self.energy_history else 0
        }
    
    def shutdown(self):
        """Clean shutdown of audio monitor"""
        print("🎤 Shutting down audio monitor...")
        self.shutdown_flag = True
        
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
        
        if self.audio:
            self.audio.terminate()
        
        print("🎤 Audio monitor shutdown complete")
    
    def __del__(self):
        """Destructor"""
        self.shutdown()