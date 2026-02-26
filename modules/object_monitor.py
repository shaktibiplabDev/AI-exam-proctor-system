import cv2
from ultralytics import YOLO
import mediapipe as mp
import time
import numpy as np
from collections import deque
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ObjectMonitor:
    def __init__(self, model_path="yolov8n.pt", conf_threshold=0.5):
        """
        Initialize Object Monitor with YOLO and MediaPipe
        """
        self.conf_threshold = conf_threshold
        
        # Initialize YOLO
        try:
            self.yolo = YOLO(model_path)
            logger.info(f"YOLO model loaded from {model_path}")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            raise
        
        # Initialize MediaPipe Pose with optimized settings
        try:
            self.mp_pose = mp.solutions.pose
            self.pose = self.mp_pose.Pose(
                static_image_mode=False,
                model_complexity=1,
                smooth_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            self.mp_draw = mp.solutions.drawing_utils
            logger.info("MediaPipe Pose initialized")
        except Exception as e:
            logger.error(f"Failed to initialize MediaPipe Pose: {e}")
            self.pose = None
        
        # Posture detection parameters
        self.posture_history = deque(maxlen=15)
        self.posture_confidence = 0.0
        
        # Time locking
        self.phone_last_seen = 0
        self.person_last_seen = 0
        self.lock_duration = 1.0
        
        # Store last result
        self.last_result = {
            "person_count": 1,
            "phone_detected": False,
            "posture": "STRAIGHT",
            "timestamp": time.time()
        }
    
    def analyze(self, frame, draw_hud=True):
        """
        Analyze frame for objects and pose
        
        Args:
            frame: BGR image frame
            draw_hud: Whether to draw visual elements on frame
            
        Returns:
            Dictionary containing detection results
        """
        if frame is None or frame.size == 0:
            return self.last_result
        
        current_time = time.time()
        h, w = frame.shape[:2]
        
        # Initialize results
        person_detected = False
        phone_detected = False
        person_count = 0
        
        # =============================
        # YOLO DETECTION
        # =============================
        try:
            results = self.yolo(frame, verbose=False)[0]
            
            if results and results.boxes:
                for box in results.boxes:
                    cls = int(box.cls[0])
                    conf = float(box.conf[0])
                    
                    if conf < self.conf_threshold:
                        continue
                    
                    label = results.names[cls]
                    
                    # Get bounding box coordinates
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    
                    if label == "person":
                        person_detected = True
                        person_count += 1
                        
                        # Draw person bounding box ONLY if HUD is enabled
                        if draw_hud:
                            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                            cv2.putText(frame, "Person", (x1, y1-5),
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
                        
                    elif label in ["cell phone", "phone"]:
                        phone_detected = True
                        
                        # Draw phone bounding box in red ONLY if HUD is enabled
                        if draw_hud:
                            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
                            cv2.putText(frame, "PHONE", (x1, y1-5),
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                        
        except Exception as e:
            logger.error(f"YOLO detection error: {e}")
        
        # =============================
        # TIME LOCKING
        # =============================
        if phone_detected:
            self.phone_last_seen = current_time
        
        if person_detected:
            self.person_last_seen = current_time
        
        stable_phone = (current_time - self.phone_last_seen) < self.lock_duration
        stable_person = max(person_count, 1 if (current_time - self.person_last_seen) < self.lock_duration else 0)
        
        # =============================
        # POSTURE DETECTION with MediaPipe
        # =============================
        posture = "STRAIGHT"
        
        if self.pose is not None and person_detected:
            try:
                # Convert BGR to RGB
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # Process pose
                pose_results = self.pose.process(rgb)
                
                if pose_results and pose_results.pose_landmarks:
                    # Draw pose landmarks ONLY if HUD is enabled
                    if draw_hud:
                        self.mp_draw.draw_landmarks(
                            frame,
                            pose_results.pose_landmarks,
                            self.mp_pose.POSE_CONNECTIONS,
                            self.mp_draw.DrawingSpec(color=(0, 255, 0), thickness=2),
                            self.mp_draw.DrawingSpec(color=(0, 0, 255), thickness=2)
                        )
                    
                    # Get key landmarks
                    landmarks = pose_results.pose_landmarks.landmark
                    
                    # Get shoulder and hip landmarks
                    left_shoulder = landmarks[self.mp_pose.PoseLandmark.LEFT_SHOULDER]
                    right_shoulder = landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER]
                    left_hip = landmarks[self.mp_pose.PoseLandmark.LEFT_HIP]
                    right_hip = landmarks[self.mp_pose.PoseLandmark.RIGHT_HIP]
                    
                    # Check visibility
                    if (left_shoulder.visibility > 0.5 and right_shoulder.visibility > 0.5 and
                        left_hip.visibility > 0.5 and right_hip.visibility > 0.5):
                        
                        # Calculate centers in normalized coordinates
                        shoulder_center_x = (left_shoulder.x + right_shoulder.x) / 2
                        hip_center_x = (left_hip.x + right_hip.x) / 2
                        
                        # Calculate shoulder slope
                        shoulder_y = (left_shoulder.y + right_shoulder.y) / 2
                        hip_y = (left_hip.y + right_hip.y) / 2
                        
                        # Calculate horizontal offset
                        dx = shoulder_center_x - hip_center_x
                        
                        # Calculate vertical alignment (slouch detection)
                        dy = shoulder_y - hip_y
                        
                        # Dynamic threshold based on confidence
                        threshold = 0.03 + (1 - min(left_shoulder.visibility, right_shoulder.visibility)) * 0.02
                        
                        # Better posture classification
                        if abs(dx) > threshold:
                            # Leaning detection
                            if dx > threshold:
                                posture = "LEANING RIGHT"
                            else:
                                posture = "LEANING LEFT"
                        elif dy < 0.1:  # Shoulders too low (slouching)
                            posture = "SLOUCHING"
                        elif dy > 0.25:  # Shoulders too high
                            posture = "TOO STRAIGHT"
                        else:
                            posture = "STRAIGHT"
                        
                        # Draw posture info on frame ONLY if HUD is enabled
                        if draw_hud:
                            posture_color = (0, 255, 0) if posture == "STRAIGHT" else (0, 255, 255)
                            cv2.putText(frame, f"Posture: {posture}", (10, 120),
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, posture_color, 2)
                            
                            # Draw shoulder line
                            sh_x = int(shoulder_center_x * w)
                            sh_y = int(shoulder_y * h)
                            hip_x = int(hip_center_x * w)
                            hip_y = int(hip_y * h)
                            
                            cv2.line(frame, (sh_x, sh_y), (hip_x, hip_y), (255, 255, 0), 2)
                        
                    else:
                        logger.debug("Pose landmarks not sufficiently visible")
                        
            except Exception as e:
                logger.error(f"Pose detection error: {e}")
        
        # Update posture history for smoothing
        self.posture_history.append(posture)
        if len(self.posture_history) > 5:
            from collections import Counter
            posture = Counter(self.posture_history).most_common(1)[0][0]
        
        # =============================
        # UPDATE RESULT
        # =============================
        self.last_result = {
            "person_count": stable_person,
            "phone_detected": stable_phone,
            "posture": posture,
            "timestamp": current_time
        }
        
        # Draw status on frame ONLY if HUD is enabled
        
        return self.last_result
    
    
    def __del__(self):
        """Cleanup resources"""
        if hasattr(self, 'pose') and self.pose:
            self.pose.close()