import cv2
import time
import numpy as np
import logging
import sys
from pathlib import Path

# Add modules path
sys.path.append(str(Path(__file__).parent))

from modules.face_monitor import FaceMonitor
from modules.object_monitor import ObjectMonitor
from modules.violation_engine import ViolationEngine
from modules.ai_reasoning import AIReasoning
from modules.voice_engine import VoiceEngine
from modules.audio_monitor import AudioMonitor

# =========================
# SETUP LOGGING
# =========================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('proctor_system.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# =========================
# INITIALIZE MODULES
# =========================
print("\n" + "="*60)
print("AI PROCTOR SYSTEM - INITIALIZING")
print("="*60)

try:
    # Initialize Face Monitor
    print("📷 Initializing Face Monitor...")
    face_monitor = FaceMonitor(
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5
    )
    print("✅ Face Monitor initialized")
    
    # Initialize Object Monitor
    print("📦 Initializing Object Monitor...")
    object_monitor = ObjectMonitor(
        model_path="yolov8n.pt",
        conf_threshold=0.5
    )
    print("✅ Object Monitor initialized")
    
    # Initialize Violation Engine with human-friendly timing
    print("⚠️ Initializing Violation Engine...")
    violation_engine = ViolationEngine(
        look_away_threshold=8,      # 8 seconds before warning
        severe_threshold=15,         # 15 seconds for severe warning
        cooldown_period=10,          # 10 seconds between warnings
        human_buffer=3               # 3 seconds buffer for natural movement
    )
    print("✅ Violation Engine initialized")
    
    # Initialize AI Reasoning (only speaks on violations)
    print("🧠 Initializing AI Reasoning...")
    ai_reasoning = AIReasoning(
        response_cooldown=8,         # Cooldown between responses
        max_repeats=2                 # Only repeat twice before changing
    )
    print("✅ AI Reasoning initialized")
    
    # Initialize Voice Engine
    print("🔊 Initializing Voice Engine...")
    voice_engine = VoiceEngine(
        cooldown=3,                   # Cooldown between voice messages
        rate=0,
        volume=100,
        voice_index=0,
        debug=True
    )
    print("✅ Voice Engine initialized")
    
    # Initialize Audio Monitor
    print("🎤 Initializing Audio Monitor...")
    audio_monitor = AudioMonitor(
        noise_threshold=500,          # Adjust based on your environment
        voice_threshold=1000,
        debug=True
    )
    print("✅ Audio Monitor initialized")
    
    # Test voice immediately
    print("\n" + "-"*40)
    print("TESTING VOICE ENGINE...")
    print("-"*40)
    
    status = voice_engine.get_status()
    if status['available']:
        print("✅ Voice engine is working!")
        voice_engine.speak("AI Proctor System is now ready.")
    else:
        print("❌ Voice engine failed - check pywin32 installation")
    
    print("\n" + "="*60 + "\n")
    
except Exception as e:
    logger.error(f"Failed to initialize modules: {e}")
    print(f"\n❌ FATAL ERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# =========================
# CAMERA INITIALIZATION
# =========================
print("📹 Initializing Camera...")
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    logger.error("Failed to open camera")
    print("❌ Failed to open camera")
    sys.exit(1)

# Set camera resolution
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
cap.set(cv2.CAP_PROP_FPS, 30)

actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
actual_fps = cap.get(cv2.CAP_PROP_FPS)
print(f"✅ Camera initialized: {actual_width}x{actual_height} @ {actual_fps:.1f}fps")

# =========================
# WINDOW SETUP
# =========================
window_name = "AI Proctor System"
cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
cv2.resizeWindow(window_name, 1280, 800)

# =========================
# UI STATE
# =========================
hud_visible = True  # Master switch - when False, hides ALL visual elements
show_metrics = True
show_debug = False
dark_mode = True
performance_mode = False
emotion_mode = "auto"
last_voice_check = time.time()

# Colors (BGR format) - Professional color scheme
COLORS = {
    'primary': (0, 187, 255),        # Amber
    'success': (0, 255, 0),           # Green
    'warning': (0, 255, 255),         # Yellow
    'danger': (0, 0, 255),            # Red
    'info': (255, 255, 255),          # White
    'dark_bg': (20, 20, 20),          # Dark Gray
    'light_bg': (240, 240, 240),      # Light Gray
    'panel_bg': (30, 30, 30),         # Dark for panels
    'debug': (255, 0, 255),            # Magenta for debug
    'face_mesh': (0, 255, 0),          # Green for face mesh
    'pose': (0, 255, 255),             # Yellow for pose
    'phone': (0, 0, 255),              # Red for phone
    'audio': (255, 255, 0),            # Cyan for audio
}

# Font constants
FONT_SMALL = cv2.FONT_HERSHEY_SIMPLEX
FONT_MEDIUM = cv2.FONT_HERSHEY_DUPLEX
FONT_LARGE = cv2.FONT_HERSHEY_COMPLEX

# =========================
# PERFORMANCE TRACKING
# =========================
fps_history = []
fps_update_time = time.time()
frame_count = 0
current_fps = 0
processing_times = []

class UIManager:
    def __init__(self):
        self.last_update = time.time()
        self.frame_count = 0
        self.fps = 0
        self.screenshot_counter = 0
        
    def draw_modern_panel(self, frame, x, y, width, height, title, data_items):
        """Draw a modern floating panel"""
        overlay = frame.copy()
        
        alpha = 0.85 if dark_mode else 0.75
        bg_color = COLORS['dark_bg'] if dark_mode else COLORS['light_bg']
        
        # Draw panel background
        cv2.rectangle(overlay, (x, y), (x + width, y + height), bg_color, -1)
        cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
        
        # Draw accent border
        cv2.rectangle(frame, (x, y), (x + width, y + height), COLORS['primary'], 1)
        
        # Draw title with underline
        title_y = y + 25
        cv2.putText(frame, title, (x + 15, title_y), 
                   FONT_MEDIUM, 0.45, COLORS['primary'], 1)
        cv2.line(frame, (x + 15, title_y + 5), (x + width - 15, title_y + 5), 
                COLORS['primary'], 1)
        
        # Draw data items
        current_y = title_y + 25
        for label, value, color in data_items:
            # Label
            cv2.putText(frame, f"{label}:", (x + 15, current_y),
                       FONT_SMALL, 0.4, COLORS['info'], 1)
            
            # Value with color coding
            if isinstance(value, (int, float)):
                value_str = f"{value:.1f}" if isinstance(value, float) else str(value)
            else:
                value_str = str(value)
                
            text_size = cv2.getTextSize(value_str, FONT_SMALL, 0.45, 1)[0]
            value_x = x + width - text_size[0] - 15
            cv2.putText(frame, value_str, (value_x, current_y),
                       FONT_SMALL, 0.45, color, 1)
            
            current_y += 20
        
        return current_y

    def draw_status_bar(self, frame, warning_level, violations, fps, voice_status, audio_data):
        """Draw status bar at the top"""
        height = 40
        overlay = frame.copy()
        
        cv2.rectangle(overlay, (0, 0), (frame.shape[1], height), COLORS['dark_bg'], -1)
        cv2.addWeighted(overlay, 0.9, frame, 0.1, 0, frame)
        
        if hasattr(warning_level, 'value'):
            warning_value = warning_level.value
        else:
            warning_value = warning_level
            
        status_colors = {
            0: COLORS['success'],
            1: COLORS['warning'],
            2: COLORS['danger'],
            3: (0, 0, 200)
        }
        status_texts = {
            0: "NORMAL",
            1: "CAUTION",
            2: "VIOLATION",
            3: "CRITICAL"
        }
        
        status_color = status_colors.get(warning_value, COLORS['info'])
        status_text = status_texts.get(warning_value, "UNKNOWN")
        
        # Draw status indicator
        cv2.circle(frame, (20, 20), 8, status_color, -1)
        cv2.putText(frame, f"STATUS: {status_text}", (35, 25),
                   FONT_MEDIUM, 0.45, status_color, 1)
        
        # Draw FPS
        cv2.putText(frame, f"FPS: {fps:.1f}", (frame.shape[1] - 450, 25),
                   FONT_SMALL, 0.4, COLORS['info'], 1)
        
        # Voice status indicator
        if voice_status.get('available'):
            voice_color = COLORS['success']
            voice_text = "🔊" if voice_status.get('is_speaking') else "🔈"
        else:
            voice_color = COLORS['warning']
            voice_text = "📝"
        
        cv2.putText(frame, f"{voice_text} Voice", (frame.shape[1] - 350, 25),
                   FONT_SMALL, 0.4, voice_color, 1)
        
        # Audio status indicator
        if audio_data.get('background_noise'):
            audio_color = COLORS['warning']
            audio_text = "🔊 Noise"
        elif audio_data.get('multiple_voices'):
            audio_color = COLORS['danger']
            audio_text = "🗣️ Multi"
        else:
            audio_color = COLORS['success']
            audio_text = "🔇 Quiet"
        
        cv2.putText(frame, audio_text, (frame.shape[1] - 250, 25),
                   FONT_SMALL, 0.4, audio_color, 1)
        
        # Draw timestamp
        current_time = time.strftime("%H:%M:%S")
        cv2.putText(frame, current_time, (frame.shape[1] - 100, 25),
                   FONT_SMALL, 0.4, COLORS['info'], 1)
        
        # Draw violation count
        if violations:
            count = len(violations) if isinstance(violations, list) else 0
            cv2.putText(frame, f"V:{count}", (frame.shape[1] - 500, 25),
                       FONT_SMALL, 0.4, COLORS['warning'], 1)

    def draw_metrics_overlay(self, frame, face_data):
        """Draw metrics overlay on the frame"""
        h, w = frame.shape[:2]
        
        # Draw center target
        center = (w // 2, h // 2)
        cv2.circle(frame, center, 5, COLORS['primary'], -1)
        cv2.circle(frame, center, 30, COLORS['primary'], 1)
        
        # Draw gaze direction indicator if available
        if face_data.get('face_detected', False):
            gaze_point = face_data.get('gaze_point', center)
            cv2.line(frame, (gaze_point[0] - 10, gaze_point[1]), 
                    (gaze_point[0] + 10, gaze_point[1]), COLORS['primary'], 1)
            cv2.line(frame, (gaze_point[0], gaze_point[1] - 10), 
                    (gaze_point[0], gaze_point[1] + 10), COLORS['primary'], 1)
            
            # Draw direction arrow
            direction = face_data.get('look_direction', 'CENTER')
            arrow_start = center
            arrow_end = center
            if direction == 'LEFT':
                arrow_end = (center[0] - 50, center[1])
            elif direction == 'RIGHT':
                arrow_end = (center[0] + 50, center[1])
            elif direction == 'UP':
                arrow_end = (center[0], center[1] - 50)
            elif direction == 'DOWN':
                arrow_end = (center[0], center[1] + 50)
            
            if arrow_end != center:
                cv2.arrowedLine(frame, arrow_start, arrow_end, COLORS['warning'], 2)

    def draw_control_hint(self, frame):
        """Draw control hints at the bottom"""
        h, w = frame.shape[:2]
        y = h - 30
        
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, y - 10), (w, h), COLORS['dark_bg'], -1)
        cv2.addWeighted(overlay, 0.9, frame, 0.1, 0, frame)
        
        hints = [
            ("H", "HUD"),
            ("M", "Metrics"),
            ("D", "Mode"),
            ("P", "Perf"),
            ("E", "Emotion"),
            ("S", "Shot"),
            ("V", "Voice"),
            ("`", "Debug"),
            ("Q", "Quit")
        ]
        
        x = 20
        for key, action in hints:
            cv2.putText(frame, f"[{key}]", (x, y),
                       FONT_MEDIUM, 0.4, COLORS['primary'], 1)
            key_size = cv2.getTextSize(f"[{key}]", FONT_MEDIUM, 0.4, 1)[0][0]
            
            cv2.putText(frame, action, (x + key_size + 8, y),
                       FONT_SMALL, 0.35, COLORS['info'], 1)
            action_size = cv2.getTextSize(action, FONT_SMALL, 0.35, 1)[0][0]
            
            x += key_size + action_size + 30

    def draw_message_banner(self, frame, message, warning_level, emotion):
        """Draw message banner at the bottom"""
        h, w = frame.shape[:2]
        
        overlay = frame.copy()
        banner_height = 60
        banner_y = h - banner_height - 60
        
        if hasattr(warning_level, 'value'):
            warning_value = warning_level.value
        else:
            warning_value = warning_level
            
        if warning_value >= 2:
            border_color = COLORS['danger']
        elif warning_value >= 1:
            border_color = COLORS['warning']
        else:
            border_color = COLORS['primary']
        
        cv2.rectangle(overlay, (w//2 - 300, banner_y), 
                     (w//2 + 300, banner_y + banner_height), 
                     COLORS['dark_bg'], -1)
        cv2.addWeighted(overlay, 0.95, frame, 0.05, 0, frame)
        cv2.rectangle(frame, (w//2 - 300, banner_y), 
                     (w//2 + 300, banner_y + banner_height), 
                     border_color, 2)
        
        # Draw emotion indicator
        emotion_icon = {
            'urgent': "⚠️",
            'serious': "⚖️",
            'encouraging': "🌟",
            'calm': "😌",
            'auto': "🤖"
        }.get(emotion, "🔊")
        
        cv2.putText(frame, f"{emotion_icon} {emotion.upper()}", 
                   (w//2 - 280, banner_y + 20),
                   FONT_SMALL, 0.4, border_color, 1)
        
        # Draw message with word wrap
        words = message.split()
        lines = []
        current_line = []
        
        for word in words:
            test_line = ' '.join(current_line + [word])
            text_size = cv2.getTextSize(test_line, FONT_SMALL, 0.45, 1)[0]
            
            if text_size[0] < 550:
                current_line.append(word)
            else:
                lines.append(' '.join(current_line))
                current_line = [word]
        
        if current_line:
            lines.append(' '.join(current_line))
        
        # Draw lines
        for i, line in enumerate(lines[:2]):
            text_y = banner_y + 40 + (i * 20)
            cv2.putText(frame, line, (w//2 - 280, text_y),
                       FONT_SMALL, 0.45, border_color, 1)

    def draw_debug_info(self, frame, processing_time, face_data, object_data, voice_status, audio_data):
        """Draw debug information"""
        if not show_debug:
            return
            
        h, w = frame.shape[:2]
        y_start = 100
        
        debug_info = [
            f"Proc: {processing_time*1000:.1f}ms",
            f"Face: {face_data.get('face_detected', False)}",
            f"Faces: {face_data.get('face_count', 0)}",
            f"Persons: {object_data.get('person_count', 0)}",
            f"Phone: {object_data.get('phone_detected', False)}",
            f"Posture: {object_data.get('posture', 'UNKNOWN')}",
            f"Voice: {voice_status.get('engine', 'none')}",
            f"Queue: {voice_status.get('queue_size', 0)}",
            f"Noise: {'🔊' if audio_data.get('background_noise') else '🔇'}",
            f"MultiVoice: {'✅' if audio_data.get('multiple_voices') else '❌'}"
        ]
        
        for i, info in enumerate(debug_info):
            cv2.putText(frame, info, (10, y_start + i*20),
                       FONT_SMALL, 0.4, COLORS['debug'], 1)

    def save_screenshot(self, frame):
        """Save a screenshot"""
        self.screenshot_counter += 1
        filename = f"screenshot_{time.strftime('%Y%m%d_%H%M%S')}_{self.screenshot_counter}.png"
        cv2.imwrite(filename, frame)
        logger.info(f"Screenshot saved: {filename}")
        return filename

# Initialize UI Manager
ui_manager = UIManager()

# =========================
# HELPER FUNCTION
# =========================
def get_emotion_for_violations(violations, warning_level):
    """Determine appropriate emotion based on violations"""
    if emotion_mode != "auto":
        return emotion_mode
        
    if warning_level >= 2:
        return "urgent"
    elif warning_level >= 1:
        return "serious"
    elif violations and len(violations) > 0:
        return "serious"
    else:
        return "calm"

# =========================
# MAIN LOOP
# =========================
print("\n" + "="*60)
print("AI PROCTOR SYSTEM STARTED")
print("="*60)
print("\n📋 CONTROLS:")
print("   [H] - Toggle HUD (hides ALL visual elements - face mesh, pose, panels)")
print("   [M] - Toggle Metrics")
print("   [D] - Toggle Dark/Light Mode")
print("   [P] - Toggle Performance Mode")
print("   [E] - Cycle Emotion Mode")
print("   [S] - Take Screenshot")
print("   [V] - Test Voice")
print("   [`] - Toggle Debug Info")
print("   [Q] - Quit")
print("\n⏱️  Human-Friendly Timing:")
print("   • Looking away: 8s before warning, 15s severe")
print("   • 3s buffer for natural movement")
print("   • 10s cooldown between warnings")
print("="*60 + "\n")

try:
    while True:
        loop_start = time.time()
        
        # Read frame
        ret, frame = cap.read()
        if not ret:
            logger.error("Failed to capture frame")
            break

        # Initialize default values
        face_data = {"face_detected": False, "look_direction": "UNKNOWN", "face_count": 0}
        object_data = {"person_count": 0, "phone_detected": False, "posture": "UNKNOWN", "detected_objects": []}
        audio_data = {"background_noise": False, "multiple_voices": False, "voice_count": 0}
        violations = []
        look_duration = 0
        warning_level = 0
        message = None
        processing_time = 0
        voice_status = voice_engine.get_status()

        # =========================
        # ANALYSIS (always runs regardless of HUD)
        # =========================
        try:
            # Run monitors - these always run in background, but only draw if HUD is on
            face_data = face_monitor.analyze(frame, draw_hud=hud_visible)
            object_data = object_monitor.analyze(frame, draw_hud=hud_visible)
            
            # Analyze audio
            audio_data = audio_monitor.analyze()

            # Evaluate violations with audio data
            violations, look_duration, warning_level = violation_engine.evaluate(
                face_data, object_data, audio_data
            )

            # Get voice status
            if time.time() - last_voice_check > 1.0:
                voice_status = voice_engine.get_status()
                last_voice_check = time.time()
            
            # Generate and speak response (only if there are violations)
            emotion = get_emotion_for_violations(violations, warning_level)
            message = ai_reasoning.generate_response(violations, warning_level)
            
            # Speak if there's a message (violations only)
            if message:
                print(f"🔊 SPEAKING: {message}")
                voice_engine.speak_with_emotion(message, emotion)

            processing_time = time.time() - loop_start
            processing_times.append(processing_time)
            if len(processing_times) > 30:
                processing_times.pop(0)

        except Exception as e:
            logger.error(f"Error: {e}")

        # =========================
        # UI RENDERING - ONLY IF HUD IS VISIBLE
        # =========================
        if hud_visible:
            try:
                # Draw status bar at the top (with audio data)
                ui_manager.draw_status_bar(frame, warning_level, violations, current_fps, voice_status, audio_data)
                
                # Prepare panel data
                gaze_direction = face_data.get('look_direction', 'UNKNOWN')
                gaze_data = [
                    ("Direction", gaze_direction, COLORS['info']),
                    ("Duration", look_duration, 
                     COLORS['warning'] if look_duration > 3 else COLORS['success']),
                ]
                
                posture = object_data.get('posture', 'NORMAL')
                object_data_items = [
                    ("Persons", object_data.get('person_count', 0), COLORS['info']),
                    ("Phone", "YES" if object_data.get('phone_detected') else "NO",
                     COLORS['danger'] if object_data.get('phone_detected') else COLORS['success']),
                    ("Posture", posture,
                     COLORS['warning'] if posture not in ['STRAIGHT', 'NORMAL'] else COLORS['success']),
                ]
                
                # Audio data items
                audio_items = [
                    ("Noise", "YES" if audio_data.get('background_noise') else "NO",
                     COLORS['warning'] if audio_data.get('background_noise') else COLORS['success']),
                    ("Voices", audio_data.get('voice_count', 0),
                     COLORS['danger'] if audio_data.get('multiple_voices') else COLORS['success']),
                ]
                
                violation_count = len(violations) if isinstance(violations, list) else 0
                warning_items = [
                    ("Level", warning_level,
                     COLORS['danger'] if warning_level > 1 else COLORS['warning'] if warning_level > 0 else COLORS['success']),
                    ("Count", violation_count,
                     COLORS['danger'] if violation_count > 0 else COLORS['success']),
                ]
                
                emotion_items = [
                    ("Emotion", emotion_mode.upper(), COLORS['primary'])
                ]
                
                # Draw all panels (adjusted layout for audio)
                ui_manager.draw_modern_panel(frame, 20, 50, 200, 110, "GAZE", gaze_data)
                ui_manager.draw_modern_panel(frame, 240, 50, 220, 110, "OBJECTS", object_data_items)
                ui_manager.draw_modern_panel(frame, 480, 50, 180, 110, "AUDIO", audio_items)
                ui_manager.draw_modern_panel(frame, 680, 50, 180, 110, "WARNINGS", warning_items)
                ui_manager.draw_modern_panel(frame, 880, 50, 160, 110, "VOICE", emotion_items)
                
                # Draw metrics overlay if enabled
                if show_metrics:
                    ui_manager.draw_metrics_overlay(frame, face_data)
                
                # Draw message banner if there's a message
                if message:
                    ui_manager.draw_message_banner(frame, message, warning_level, emotion)
                
                # Draw debug info if enabled (with audio data)
                if show_debug:
                    ui_manager.draw_debug_info(frame, processing_time, face_data, object_data, voice_status, audio_data)
                
                # Draw control hints at the bottom (unless in performance mode)
                if not performance_mode:
                    ui_manager.draw_control_hint(frame)
                    
            except Exception as e:
                logger.error(f"UI rendering error: {e}")

        # =========================
        # PERFORMANCE MODE (minimal UI)
        # =========================
        elif performance_mode and hud_visible:
            # Even in performance mode, show minimal info if HUD is on
            cv2.putText(frame, f"FPS: {current_fps:.1f}", (10, 30),
                       FONT_SMALL, 0.5, COLORS['info'], 1)
            if violations:
                cv2.putText(frame, f"Warnings: {len(violations)}", (10, 50),
                           FONT_SMALL, 0.5, COLORS['warning'], 1)

        # =========================
        # ASPECT RATIO SAFE RESIZE
        # =========================
        try:
            rect = cv2.getWindowImageRect(window_name)
            if rect and len(rect) == 4:
                _, _, window_w, window_h = rect

                if window_w > 0 and window_h > 0:
                    frame_h, frame_w = frame.shape[:2]

                    scale = min(window_w / frame_w, window_h / frame_h)
                    new_w = int(frame_w * scale)
                    new_h = int(frame_h * scale)

                    resized = cv2.resize(frame, (new_w, new_h))

                    top = (window_h - new_h) // 2
                    bottom = window_h - new_h - top
                    left = (window_w - new_w) // 2
                    right = window_w - new_w - left

                    canvas = cv2.copyMakeBorder(
                        resized,
                        top, bottom, left, right,
                        cv2.BORDER_CONSTANT,
                        value=COLORS['dark_bg'] if dark_mode else (255, 255, 255)
                    )
                else:
                    canvas = frame
            else:
                canvas = frame

        except Exception as e:
            logger.error(f"Resize error: {e}")
            canvas = frame

        # Show frame
        cv2.imshow(window_name, canvas)

        # =========================
        # FPS CALCULATION
        # =========================
        frame_count += 1
        if time.time() - fps_update_time >= 1.0:
            current_fps = frame_count / (time.time() - fps_update_time)
            fps_history.append(current_fps)
            if len(fps_history) > 10:
                fps_history.pop(0)
            frame_count = 0
            fps_update_time = time.time()

        # =========================
        # KEYBOARD CONTROLS
        # =========================
        key = cv2.waitKey(1) & 0xFF

        if key == ord('q'):
            logger.info("Quit requested")
            break
        elif key == ord('h'):
            hud_visible = not hud_visible
            print(f"\n{'='*40}")
            print(f"HUD: {'ON' if hud_visible else 'OFF'} - All visual elements {'shown' if hud_visible else 'hidden'}")
            print(f"{'='*40}\n")
        elif key == ord('m'):
            show_metrics = not show_metrics
            print(f"Metrics: {'ON' if show_metrics else 'OFF'}")
        elif key == ord('d'):
            dark_mode = not dark_mode
            print(f"Mode: {'Dark' if dark_mode else 'Light'}")
        elif key == ord('p'):
            performance_mode = not performance_mode
            print(f"Performance Mode: {'ON' if performance_mode else 'OFF'}")
        elif key == ord('e'):
            modes = ["auto", "calm", "urgent", "serious", "encouraging"]
            current_idx = modes.index(emotion_mode) if emotion_mode in modes else 0
            emotion_mode = modes[(current_idx + 1) % len(modes)]
            print(f"🎭 Emotion Mode: {emotion_mode.upper()}")
        elif key == ord('s'):
            filename = ui_manager.save_screenshot(canvas)
            print(f"📸 Screenshot saved: {filename}")
        elif key == ord('`'):
            show_debug = not show_debug
            print(f"Debug Mode: {'ON' if show_debug else 'OFF'}")
        elif key == ord('v'):
            print("🔊 Testing voice...")
            voice_engine.speak_with_emotion("This is a voice test", "calm")

except KeyboardInterrupt:
    logger.info("Interrupted by user")
    print("\n\n⚠️ Interrupted by user")
    
except Exception as e:
    logger.error(f"Unexpected error: {e}")
    print(f"\n❌ Unexpected error: {e}")
    import traceback
    traceback.print_exc()
    
finally:
    # =========================
    # CLEANUP
    # =========================
    print("\n" + "="*60)
    print("SHUTTING DOWN AI PROCTOR SYSTEM")
    print("="*60)
    
    # Release resources
    cap.release()
    cv2.destroyAllWindows()
    
    # Shutdown voice engine
    print("🔊 Shutting down voice engine...")
    voice_engine.shutdown()
    
    # Shutdown audio monitor
    print("🎤 Shutting down audio monitor...")
    audio_monitor.shutdown()
    
    # Print summary
    print("\n📊 SYSTEM STATISTICS")
    print("-"*40)
    
    # Get violation statistics
    try:
        violation_stats = violation_engine.get_statistics()
        print(f"Total Violations: {violation_stats['total_violations']}")
        print(f"Max Consecutive: {violation_stats['max_consecutive']}")
        print(f"Final Warning Level: {violation_stats['current_warning_level']}")
        
        if violation_stats['violation_breakdown']:
            print("\nViolation Breakdown:")
            for v_type, count in violation_stats['violation_breakdown'].items():
                print(f"  • {v_type}: {count}")
    except:
        print("Violation statistics unavailable")
    
    # Voice engine status
    try:
        voice_status = voice_engine.get_status()
        print(f"\nVoice Messages Spoken: {voice_status['messages_spoken']}")
        print(f"Voice Engine: {voice_status['engine']}")
        print(f"Available: {'✅' if voice_status['available'] else '❌'}")
    except:
        print("Voice statistics unavailable")
    
    # Audio monitor statistics
    try:
        audio_stats = audio_monitor.get_statistics()
        print(f"\nAudio Events: {audio_stats['total_sound_events']}")
        print(f"Background Noise: {'✅' if audio_stats['background_noise'] else '❌'}")
    except:
        print("Audio statistics unavailable")
    
    # Performance stats
    if fps_history:
        print(f"\nAverage FPS: {np.mean(fps_history):.1f}")
        print(f"Peak FPS: {max(fps_history):.1f}")
    
    print("\n" + "="*60)
    print("AI PROCTOR SYSTEM STOPPED")
    print("="*60 + "\n")