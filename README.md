# AI Proctor System - Complete Project Documentation

## 📋 Project Overview

**AI Proctor System** is an intelligent exam monitoring solution that uses computer vision and audio analysis to detect suspicious behavior during online exams. The system runs completely locally, ensuring privacy and no dependency on cloud services.

### 🎯 Target Statement
To create a privacy-focused, locally-run AI proctoring system that:
- Detects exam violations in real-time
- Provides voice feedback only when necessary
- Respects human behavior with intelligent buffering
- Runs completely offline with no data sent to cloud
- Gives test-takers privacy with HUD toggle

---

## ✅ What Worked (Successfully Implemented)

### 1. **Core Detection Modules**

| Module | Function | Status |
|--------|----------|--------|
| **FaceMonitor** | Face detection, look direction, talking detection | ✅ WORKING |
| **ObjectMonitor** | Person count, phone detection, posture analysis | ✅ WORKING |
| **ViolationEngine** | Rule evaluation with human-friendly timing | ✅ WORKING |
| **AIReasoning** | Natural language responses (no warnings) | ✅ WORKING |
| **VoiceEngine** | Windows native TTS using SAPI | ✅ WORKING |
| **AudioMonitor** | Background noise, multiple voice detection | ✅ WORKING |

### 2. **Human-Friendly Features**

| Feature | Implementation | Why |
|---------|---------------|-----|
| **3-second buffer** | `human_buffer=3` | Allows natural movement before warning |
| **8-second look away** | `look_away_threshold=8` | Doesn't punish quick glances |
| **15-second severe** | `severe_threshold=15` | Only warns after prolonged absence |
| **10-second cooldown** | `cooldown_period=10` | Prevents nagging |
| **Per-violation cooldowns** | 15-30 seconds per type | Each violation type has its own timer |

### 3. **Prohibited Items Detected**

- ✅ Mobile phones
- ✅ Multiple persons in frame
- ✅ Headphones/earbuds
- ✅ Additional laptops
- ✅ Suspicious posture (slouching/leaning)
- ✅ Talking during exam
- ✅ Background noise
- ✅ Multiple voices

### 4. **UI Features**

| Feature | Description |
|---------|-------------|
| **Modern HUD** | 5 information panels (GAZE, OBJECTS, AUDIO, WARNINGS, VOICE) |
| **HUD Toggle [H]** | Press H to hide ALL visual elements (privacy mode) |
| **Dark/Light Mode [D]** | Toggle between themes |
| **Performance Mode [P]** | Minimal UI for older hardware |
| **Debug Mode [`]** | Show technical details |
| **Screenshot [S]** | Save current frame |
| **Voice Test [V]** | Manual voice test |

### 5. **Voice System** (Windows Native)

```python
# Uses SAPI.SpVoice - GUARANTEED to work on Windows
engine = win32com.client.Dispatch("SAPI.SpVoice")
engine.Speak("Natural voice, no warnings")
```

- ✅ Crystal clear Windows TTS
- ✅ Multiple voice options
- ✅ Volume control
- ✅ Rate adjustment
- ✅ No ML models needed

---

## ❌ What Didn't Work (And How We Fixed It)

### 1. **Qwen3-TTS Model**
**Problem**: Model compatibility issues, required specific Transformers version
```python
# ❌ Failed with:
# "The checkpoint has model type `qwen3_tts` but Transformers does not recognize this"
```
**Solution**: Switched to Windows native TTS (SAPI) - 100% reliable

### 2. **Coqui TTS Installation**
**Problem**: Build failures on Windows
```python
# ❌ Error:
# Failed to build wheel for TTS
```
**Solution**: Removed dependency, used system TTS

### 3. **pyttsx3 Voice Issues**
**Problem**: Voice would work in tests but not during main loop
**Solution**: Implemented proper queue system with worker thread

### 4. **Face/pose lines showing when HUD off**
**Problem**: Detection drawing was happening inside monitor classes
**Solution**: Added `draw_hud` parameter to all `analyze()` methods

### 5. **Too many voice warnings**
**Problem**: System was annoying with constant "Warning!" messages
**Solution**: 
- Removed all "Warning" prefixes
- Added 10-second cooldowns
- Only speaks on actual violations
- Natural language responses

---

## 📊 Project Statistics

| Metric | Value |
|--------|-------|
| **Lines of Code** | ~2500 |
| **Python Files** | 6 modules + main |
| **Detection Types** | 11 violation types |
| **Average FPS** | 15-25 (depending on hardware) |
| **Memory Usage** | ~500MB |
| **Response Time** | <100ms detection |

---

## 🚀 Installation Guide

### Prerequisites
```bash
# Windows 10/11
Python 3.8+
Webcam
Microphone (optional for audio monitoring)
```

### Step 1: Clone and Setup
```bash
git clone https://github.com/shaktibiplabDev/AI-exam-proctor-system AI_Proctor_System
cd AI_Proctor_System
python -m venv venv
venv\Scripts\activate
```

### Step 2: Install Dependencies
```bash
# Core requirements
pip install -r requirements.txt
# For YOLO model (auto-downloads on first run)
# Model: yolov8n.pt (~6MB)
```

### Step 3: Project Structure
```
AI_Proctor_System/
├── main.py
├── modules/
│   ├── __init__.py
│   ├── face_monitor.py
│   ├── object_monitor.py
│   ├── violation_engine.py
│   ├── ai_reasoning.py
│   ├── voice_engine.py
│   └── audio_monitor.py
├── README.md
└── proctor_system.log
```

---

## 🎮 Usage Guide

### Keyboard Controls

| Key | Function |
|-----|----------|
| **H** | Toggle HUD (hide ALL visual elements) |
| **M** | Toggle metrics overlay |
| **D** | Toggle dark/light mode |
| **P** | Toggle performance mode |
| **E** | Cycle emotion mode |
| **S** | Take screenshot |
| **V** | Test voice |
| **`** | Toggle debug info |
| **Q** | Quit |

### What Each Panel Shows

1. **GAZE Panel**
   - Direction (LEFT/RIGHT/CENTER/UP/DOWN)
   - Look duration

2. **OBJECTS Panel**
   - Person count
   - Phone detection
   - Posture status

3. **AUDIO Panel**
   - Background noise
   - Voice count

4. **WARNINGS Panel**
   - Warning level (0-3)
   - Violation count

5. **VOICE Panel**
   - Current emotion mode

---

## ⚙️ Configuration Options

### ViolationEngine Settings
```python
violation_engine = ViolationEngine(
    look_away_threshold=8,      # Seconds before warning
    severe_threshold=15,         # Seconds for severe warning
    cooldown_period=10,          # Seconds between warnings
    human_buffer=3               # Buffer for natural movement
)
```

### VoiceEngine Settings
```python
voice_engine = VoiceEngine(
    cooldown=3,                   # Seconds between messages
    rate=0,                       # Speaking rate (0=default)
    volume=100,                    # Volume 0-100
    voice_index=0                  # Which voice to use
)
```

### AudioMonitor Settings
```python
audio_monitor = AudioMonitor(
    noise_threshold=500,          # Background noise threshold
    voice_threshold=1000,          # Voice detection threshold
    debug=True
)
```

---

## 🔍 Detection Types & Thresholds

| Violation Type | Cooldown | Threshold |
|----------------|----------|-----------|
| Face not visible | 15s | Immediate |
| Looking away | 12s | 8s duration |
| Multiple persons | 20s | >1 person |
| Phone detected | 30s | Any phone |
| Headphones | 30s | Any headphones |
| Earbuds | 30s | Any earbuds |
| Laptop | 30s | Extra laptop |
| Posture issues | 15s | Slouching/leaning |
| Talking | 20s | Voice + lip movement |
| Background noise | 15s | > threshold |
| Multiple voices | 20s | >1 voice detected |

---

## 🧪 Testing

### Manual Voice Test
```bash
# Press 'V' in the application
# Should hear "This is a voice test"
```

### Command Line Test
```python
python -c "import win32com.client; engine = win32com.client.Dispatch('SAPI.SpVoice'); engine.Speak('Test successful')"
```

### Audio Test
```python
python -c "import pyaudio; p = pyaudio.PyAudio(); print(f'Devices: {p.get_device_count()}'); p.terminate()"
```

---

## 📈 Performance Optimization

### For Older Hardware
- Enable Performance Mode [P]
- Reduce camera resolution in main.py:
```python
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
```

### For Better FPS
- Use smaller YOLO model (`yolov8n.pt` is already smallest)
- Disable audio monitoring if not needed
- Turn off metrics overlay [M]

---

## 🐛 Known Issues & Solutions

| Issue | Solution |
|-------|----------|
| No voice output | Install pywin32: `pip install pywin32` |
| PyAudio install fails | Use pipwin: `pip install pipwin && pipwin install pyaudio` |
| Low FPS | Enable Performance Mode or lower resolution |
| Face mesh not showing | Check HUD is ON (press H) |
| Audio not detecting | Adjust thresholds in AudioMonitor |

---

## 📝 To-Do List / Future Improvements

### 🔜 Short Term
- [ ] Add more prohibited objects (books, papers)
- [ ] Improve multi-voice detection accuracy
- [ ] Add recording capability for review
- [ ] Export violation logs to CSV
- [ ] Add customizable response templates

### 📅 Medium Term
- [ ] Face recognition for identity verification
- [ ] Eye tracking for more accurate gaze detection
- [ ] Network mode for multiple test-takers
- [ ] Admin dashboard for monitoring
- [ ] Mobile app companion

### 🚀 Long Term
- [ ] AI-powered behavior prediction
- [ ] Integration with popular exam platforms
- [ ] Cloud backup option (opt-in)
- [ ] Machine learning model fine-tuning
- [ ] Cross-platform support (Linux/Mac)

---

## 📊 Project Report Summary

**Project Name:** AI Proctor System  
**Duration:** Development complete  
**Current Version:** 1.0.0  
**Platform:** Windows (with potential for cross-platform)  
**Language:** Python 3.8+  
**License:** Private/Educational Use  

### Achievements
✅ 100% local processing - no cloud dependency  
✅ 11 different violation types detected  
✅ Human-friendly timing (no annoying alerts)  
✅ Privacy mode (HUD toggle)  
✅ Multi-modal detection (visual + audio)  
✅ Professional modern UI  
✅ Reliable Windows native TTS  

### Challenges Overcome
1. TTS library compatibility issues → Windows native SAPI
2. ML model download failures → Lightweight YOLO + MediaPipe
3. Voice spam → Cooldown systems and natural language
4. Drawing when HUD off → `draw_hud` parameter pattern

---

## 📞 Support

For issues:
1. Check `proctor_system.log` for errors
2. Ensure all dependencies installed
3. Verify webcam and microphone working
4. Try lower resolution if FPS is low
5. Toggle HUD off/on to reset UI

---

## 🙏 Acknowledgments

- MediaPipe for face/pose detection
- Ultralytics YOLO for object detection
- Microsoft SAPI for Windows TTS
- OpenCV community for computer vision tools

---

**© 2026 AI Proctor System - Complete Documentation**  
*Last Updated: February 2026*
