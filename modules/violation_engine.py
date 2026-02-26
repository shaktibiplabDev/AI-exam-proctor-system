import time
import logging
from collections import deque
from enum import Enum

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class WarningLevel(Enum):
    """Warning levels for violations"""
    NORMAL = 0
    CAUTION = 1
    SEVERE = 2
    CRITICAL = 3

class ViolationType(Enum):
    """Types of violations"""
    FACE_NOT_VISIBLE = "Face not visible"
    LOOKING_AWAY = "Looking away"
    MULTIPLE_PERSONS = "Multiple persons detected"
    PHONE_DETECTED = "Mobile phone detected"
    SUSPICIOUS_POSTURE = "Suspicious posture"
    TALKING_DETECTED = "Talking detected"
    PROHIBITED_OBJECT = "Prohibited object detected"
    BACKGROUND_NOISE = "Background noise detected"
    MULTIPLE_VOICES = "Multiple voices detected"
    EARBUDS_DETECTED = "Earbuds detected"
    HEADPHONES_DETECTED = "Headphones detected"
    LAPTOP_DETECTED = "Laptop detected"

class ViolationEngine:
    def __init__(self, 
                 look_away_threshold=8,        # Increased from 5 to 8 seconds
                 severe_threshold=15,           # Increased from 10 to 15 seconds
                 cooldown_period=10,            # Increased from 2 to 10 seconds between warnings
                 history_size=10,
                 human_buffer=3):               # Give humans 3 seconds of buffer
        """
        Initialize Violation Engine with human-friendly timing
        
        Args:
            look_away_threshold: Seconds before looking away becomes a violation (8s)
            severe_threshold: Seconds before looking away becomes severe (15s)
            cooldown_period: Seconds between violation warnings (10s)
            history_size: Number of frames to keep in history
            human_buffer: Buffer time for natural human movement (3s)
        """
        self.look_away_threshold = look_away_threshold
        self.severe_threshold = severe_threshold
        self.human_buffer = human_buffer
        
        # Timing variables
        self.look_away_start = None
        self.last_violation_time = 0
        self.cooldown_period = cooldown_period
        
        # Per-violation cooldowns to prevent spam
        self.violation_cooldowns = {
            ViolationType.FACE_NOT_VISIBLE: 15,      # 15 seconds between face warnings
            ViolationType.LOOKING_AWAY: 12,           # 12 seconds between look away warnings
            ViolationType.MULTIPLE_PERSONS: 20,       # 20 seconds between multiple person warnings
            ViolationType.PHONE_DETECTED: 30,         # 30 seconds between phone warnings
            ViolationType.SUSPICIOUS_POSTURE: 15,     # 15 seconds between posture warnings
            ViolationType.TALKING_DETECTED: 20,       # 20 seconds between talking warnings
            ViolationType.PROHIBITED_OBJECT: 25,      # 25 seconds between object warnings
            ViolationType.BACKGROUND_NOISE: 15,       # 15 seconds between noise warnings
            ViolationType.MULTIPLE_VOICES: 20,        # 20 seconds between multiple voice warnings
            ViolationType.EARBUDS_DETECTED: 30,       # 30 seconds between earbud warnings
            ViolationType.HEADPHONES_DETECTED: 30,    # 30 seconds between headphone warnings
            ViolationType.LAPTOP_DETECTED: 30,        # 30 seconds between laptop warnings
        }
        
        self.last_violation_times = {v_type: 0 for v_type in ViolationType}
        
        # Warning level tracking
        self.warning_level = WarningLevel.NORMAL
        self.warning_level_history = deque(maxlen=history_size)
        
        # Violation history
        self.violation_history = deque(maxlen=50)
        self.recent_violations = deque(maxlen=10)
        
        # State tracking
        self.consecutive_violations = 0
        self.max_consecutive_violations = 0
        
        # Statistics
        self.total_violations = 0
        self.violation_counts = {v_type: 0 for v_type in ViolationType}
        
        # Configuration
        self.enable_posture_check = True
        self.enable_talking_check = True
        self.enable_audio_check = True
        self.strict_mode = False
        
        logger.info(f"Violation Engine initialized with human buffer: {human_buffer}s, cooldown: {cooldown_period}s")
    
    def set_audio_data(self, audio_data):
        """Set audio monitoring data"""
        self.audio_data = audio_data
    
    def evaluate(self, face_data, object_data, audio_data=None):
        """
        Evaluate potential violations from face, object and audio data
        
        Args:
            face_data: Dictionary from FaceMonitor
            object_data: Dictionary from ObjectMonitor
            audio_data: Dictionary from AudioMonitor
            
        Returns:
            Tuple of (violations list, look_duration, warning_level)
        """
        current_time = time.time()
        violations = []
        look_duration = 0
        
        try:
            # Validate input data
            if not isinstance(face_data, dict) or not isinstance(object_data, dict):
                logger.error("Invalid input data types")
                return [], 0, self.warning_level.value
            
            # =============================
            # FACE VISIBILITY CHECK (with buffer)
            # =============================
            if not face_data.get("face_detected", False):
                # Give human time to come back
                if self.look_away_start and current_time - self.look_away_start > self.human_buffer:
                    self._add_violation_with_cooldown(violations, ViolationType.FACE_NOT_VISIBLE, current_time)
                    if self.warning_level.value < WarningLevel.SEVERE.value:
                        self.warning_level = WarningLevel.SEVERE
            else:
                # Reset face timer when face detected
                if hasattr(self, 'face_away_start'):
                    self.face_away_start = None
            
            # =============================
            # LOOK AWAY DETECTION (with human buffer)
            # =============================
            if face_data.get("face_detected", False):
                look_direction = face_data.get("look_direction", "UNKNOWN")
                
                if look_direction != "CENTER":
                    # Start timing look away
                    if self.look_away_start is None:
                        self.look_away_start = current_time
                    else:
                        look_duration = current_time - self.look_away_start
                        
                        # Only warn if beyond human buffer
                        effective_duration = max(0, look_duration - self.human_buffer)
                        
                        # Progressive warnings based on duration
                        if effective_duration > self.severe_threshold:
                            self._add_violation_with_cooldown(
                                violations, 
                                ViolationType.LOOKING_AWAY, 
                                current_time,
                                details=f"for {look_duration:.1f}s"
                            )
                            if self.warning_level.value < WarningLevel.CRITICAL.value:
                                self.warning_level = WarningLevel.CRITICAL
                        elif effective_duration > self.look_away_threshold:
                            self._add_violation_with_cooldown(
                                violations, 
                                ViolationType.LOOKING_AWAY, 
                                current_time,
                                details=f"for {look_duration:.1f}s"
                            )
                            if self.warning_level.value < WarningLevel.SEVERE.value:
                                self.warning_level = WarningLevel.SEVERE
                        elif effective_duration > self.look_away_threshold * 0.5:
                            if self.warning_level.value < WarningLevel.CAUTION.value:
                                self.warning_level = WarningLevel.CAUTION
                else:
                    # Reset look away timer when looking center
                    if self.look_away_start is not None:
                        logger.debug(f"Looked away for {current_time - self.look_away_start:.1f}s")
                    self.look_away_start = None
                    
                    # Only reset warning level if no other violations
                    if not violations:
                        self.warning_level = WarningLevel.NORMAL
            
            # =============================
            # PERSON COUNT CHECK
            # =============================
            person_count = object_data.get("person_count", 1)
            if person_count > 1:
                self._add_violation_with_cooldown(
                    violations, 
                    ViolationType.MULTIPLE_PERSONS, 
                    current_time,
                    details=f"{person_count} persons"
                )
                if self.warning_level.value < WarningLevel.SEVERE.value:
                    self.warning_level = WarningLevel.SEVERE
            
            # =============================
            # PROHIBITED OBJECTS DETECTION
            # =============================
            # Phone detection
            if object_data.get("phone_detected", False):
                self._add_violation_with_cooldown(violations, ViolationType.PHONE_DETECTED, current_time)
                if self.warning_level.value < WarningLevel.CRITICAL.value:
                    self.warning_level = WarningLevel.CRITICAL
            
            # Check for other prohibited objects (you'll need to add these to object_monitor)
            detected_objects = object_data.get("detected_objects", [])
            for obj in detected_objects:
                if obj in ["earbuds", "headphones", "laptop"]:
                    violation_type = {
                        "earbuds": ViolationType.EARBUDS_DETECTED,
                        "headphones": ViolationType.HEADPHONES_DETECTED,
                        "laptop": ViolationType.LAPTOP_DETECTED
                    }.get(obj)
                    if violation_type:
                        self._add_violation_with_cooldown(violations, violation_type, current_time)
                        if self.warning_level.value < WarningLevel.CRITICAL.value:
                            self.warning_level = WarningLevel.CRITICAL
            
            # =============================
            # POSTURE CHECK (optional)
            # =============================
            if self.enable_posture_check:
                posture = object_data.get("posture", "STRAIGHT")
                if posture not in ["STRAIGHT", "CENTER", "NORMAL"]:
                    if "LEANING" in posture or "SLOUCHING" in posture:
                        self._add_violation_with_cooldown(
                            violations, 
                            ViolationType.SUSPICIOUS_POSTURE, 
                            current_time,
                            details=posture
                        )
                        if self.warning_level.value < WarningLevel.CAUTION.value:
                            self.warning_level = WarningLevel.CAUTION
            
            # =============================
            # AUDIO CHECKS
            # =============================
            if self.enable_audio_check and audio_data:
                if audio_data.get('background_noise', False):
                    self._add_violation_with_cooldown(
                        violations, 
                        ViolationType.BACKGROUND_NOISE, 
                        current_time
                    )
                    if self.warning_level.value < WarningLevel.CAUTION.value:
                        self.warning_level = WarningLevel.CAUTION
                
                if audio_data.get('multiple_voices', False):
                    self._add_violation_with_cooldown(
                        violations, 
                        ViolationType.MULTIPLE_VOICES, 
                        current_time,
                        details=f"{audio_data.get('voice_count', 0)} voices"
                    )
                    if self.warning_level.value < WarningLevel.SEVERE.value:
                        self.warning_level = WarningLevel.SEVERE
            
            # =============================
            # TALKING CHECK (optional)
            # =============================
            if self.enable_talking_check:
                if face_data.get("talking", False):
                    # Only flag talking if audio confirms it
                    if audio_data and audio_data.get('voice_count', 0) > 0:
                        self._add_violation_with_cooldown(
                            violations, 
                            ViolationType.TALKING_DETECTED, 
                            current_time
                        )
                        if self.warning_level.value < WarningLevel.CAUTION.value:
                            self.warning_level = WarningLevel.CAUTION
            
            # =============================
            # UPDATE STATISTICS AND HISTORY
            # =============================
            self._update_statistics(violations, current_time)
            
            # Track warning level history
            self.warning_level_history.append(self.warning_level.value)
            
        except Exception as e:
            logger.error(f"Error in violation evaluation: {e}")
            return [], 0, self.warning_level.value
        
        return violations, look_duration, self.warning_level.value

    def _add_violation_with_cooldown(self, violations, violation_type, timestamp, details=None):
        """Add a violation with per-type cooldown to prevent spam"""
        # Check per-violation cooldown
        cooldown = self.violation_cooldowns.get(violation_type, self.cooldown_period)
        last_time = self.last_violation_times.get(violation_type, 0)
        
        if timestamp - last_time < cooldown:
            return
        
        # Check global cooldown
        if timestamp - self.last_violation_time < self.cooldown_period:
            return
        
        violation_entry = {
            'type': violation_type.value,
            'type_enum': violation_type,
            'timestamp': timestamp,
            'details': details,
            'level': self._get_violation_level(violation_type).value
        }
        
        violations.append(violation_entry)
        self.violation_history.append(violation_entry)
        self.recent_violations.append(timestamp)
        self.last_violation_time = timestamp
        self.last_violation_times[violation_type] = timestamp
        self.consecutive_violations += 1
        
        # Update counts
        self.total_violations += 1
        if violation_type in self.violation_counts:
            self.violation_counts[violation_type] += 1
        
        # Log with string value
        log_message = f"Violation: {violation_type.value}"
        if details:
            log_message += f" ({details})"
        logger.info(log_message)

    def _get_violation_level(self, violation_type):
        """Get severity level for violation type"""
        critical_types = [
            ViolationType.PHONE_DETECTED,
            ViolationType.EARBUDS_DETECTED,
            ViolationType.HEADPHONES_DETECTED,
            ViolationType.LAPTOP_DETECTED,
            ViolationType.MULTIPLE_PERSONS,
            ViolationType.MULTIPLE_VOICES
        ]
        if violation_type in critical_types:
            return WarningLevel.CRITICAL
        return WarningLevel.SEVERE

    def _update_statistics(self, violations, current_time):
        """Update violation statistics"""
        if not violations:
            # Reset consecutive violations if no new violations
            if current_time - self.last_violation_time > self.cooldown_period * 2:
                self.consecutive_violations = 0
        else:
            self.max_consecutive_violations = max(
                self.max_consecutive_violations, 
                self.consecutive_violations
            )

    def get_statistics(self):
        """Get violation statistics"""
        return {
            'total_violations': self.total_violations,
            'consecutive_violations': self.consecutive_violations,
            'max_consecutive': self.max_consecutive_violations,
            'current_warning_level': self.warning_level.value,
            'violation_breakdown': {
                v_type.value: count 
                for v_type, count in self.violation_counts.items() 
                if count > 0
            },
            'recent_violations': len(self.recent_violations)
        }

    def reset(self):
        """Reset the engine state"""
        self.look_away_start = None
        self.warning_level = WarningLevel.NORMAL
        self.consecutive_violations = 0
        self.recent_violations.clear()
        self.last_violation_times = {v_type: 0 for v_type in ViolationType}
        logger.info("Violation Engine reset")