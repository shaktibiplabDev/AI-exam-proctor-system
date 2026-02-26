import cv2
import mediapipe as mp
import numpy as np
import time
from collections import deque
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FaceMonitor:
    def __init__(self, min_detection_confidence=0.5, min_tracking_confidence=0.5):
        """
        Initialize Face Monitor with MediaPipe Face Mesh
        """
        self.min_detection_confidence = min_detection_confidence
        self.min_tracking_confidence = min_tracking_confidence
        
        # Initialize MediaPipe Face Mesh
        try:
            self.mp_face_mesh = mp.solutions.face_mesh
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=2,
                refine_landmarks=True,  # Important for iris and lips
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=min_tracking_confidence
            )
            logger.info("MediaPipe Face Mesh initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize MediaPipe Face Mesh: {e}")
            raise
        
        # CORRECTED LANDMARK INDICES for MediaPipe Face Mesh
        # Nose tip indices
        self.NOSE_TIP = 4  # Tip of the nose
        self.NOSE_BRIDGE = 5  # Nose bridge
        
        # Lip indices (MediaPipe specific)
        # Upper lip outer landmarks
        self.UPPER_LIP_OUTER = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291]
        # Upper lip inner landmarks
        self.UPPER_LIP_INNER = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
        # Lower lip outer landmarks
        self.LOWER_LIP_OUTER = [146, 91, 181, 84, 17, 314, 405, 321, 375, 291]
        # Lower lip inner landmarks
        self.LOWER_LIP_INNER = [95, 88, 178, 87, 14, 317, 402, 318, 324, 308]
        
        # Key lip landmarks for mouth opening detection
        self.MOUTH_CENTER_TOP = 13  # Upper lip center
        self.MOUTH_CENTER_BOTTOM = 14  # Lower lip center
        self.MOUTH_LEFT_CORNER = 61  # Left mouth corner
        self.MOUTH_RIGHT_CORNER = 291  # Right mouth corner
        
        # Eye landmarks
        self.LEFT_EYE_INDICES = [33, 133, 157, 158, 159, 160, 161, 173]
        self.RIGHT_EYE_INDICES = [362, 263, 387, 386, 385, 384, 398, 466]
        
        # Talking detection parameters
        self.talking_threshold = 0.015  # Lowered threshold for lip distance ratio
        self.talking_history = deque(maxlen=10)
        self.lip_distances = deque(maxlen=5)
        
        # Look direction smoothing
        self.direction_history = deque(maxlen=5)
        
        # Face presence tracking
        self.face_present = False
        self.face_last_seen = 0
        
        # Store last valid result
        self.last_result = {
            "face_detected": False,
            "look_direction": "CENTER",
            "talking": False,
            "face_count": 0,
            "timestamp": time.time()
        }
        
        # Colors for drawing
        self.colors = {
            'face_oval': (0, 255, 0),      # Green
            'eyes': (255, 255, 255),        # White
            'lips': (0, 200, 255),          # Orange
            'nose': (255, 0, 0)              # Blue
        }
    
    def analyze(self, frame, draw_hud=True):
        """
        Analyze frame for face detection, look direction, and talking
        
        Args:
            frame: BGR image frame
            draw_hud: Whether to draw visual elements on frame
            
        Returns:
            Dictionary containing face analysis results
        """
        if frame is None or frame.size == 0:
            return self.last_result
        
        h, w = frame.shape[:2]
        
        # Initialize response
        response = {
            "face_detected": False,
            "look_direction": "CENTER",
            "talking": False,
            "face_count": 0,
            "gaze_point": (w // 2, h // 2),
            "timestamp": time.time()
        }
        
        try:
            # Convert BGR to RGB for MediaPipe
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Process face mesh
            results = self.face_mesh.process(rgb)
            
            if results and results.multi_face_landmarks:
                response["face_count"] = len(results.multi_face_landmarks)
                
                # Process first face
                face_landmarks = results.multi_face_landmarks[0]
                
                # Draw face features ONLY if HUD is enabled
                if draw_hud:
                    self._draw_face_features(frame, face_landmarks, w, h)
                
                # Get face detection status
                response["face_detected"] = True
                
                # ===============================
                # HEAD DIRECTION DETECTION
                # ===============================
                direction = self._detect_look_direction(face_landmarks, w, h)
                response["look_direction"] = direction
                
                # ===============================
                # TALKING DETECTION - FIXED
                # ===============================
                talking = self._detect_talking_fixed(face_landmarks, h)
                response["talking"] = talking
                
                # Update face presence
                self.face_present = True
                self.face_last_seen = time.time()
                
                
            else:
                response["face_detected"] = False
                response["look_direction"] = "UNKNOWN"
                response["talking"] = False
        
        except Exception as e:
            logger.error(f"Error in face analysis: {e}")
            response = self.last_result.copy()
        
        # Store last result
        self.last_result = response.copy()
        
        return response
    
    def _detect_talking_fixed(self, face_landmarks, h):
        """
        FIXED: Detect if person is talking based on lip movement
        """
        try:
            # Get lip landmarks
            upper_lip = face_landmarks.landmark[self.MOUTH_CENTER_TOP]
            lower_lip = face_landmarks.landmark[self.MOUTH_CENTER_BOTTOM]
            
            # Calculate vertical lip distance
            lip_distance = abs(upper_lip.y - lower_lip.y) * h
            
            # Get mouth corners for additional check
            left_corner = face_landmarks.landmark[self.MOUTH_LEFT_CORNER]
            right_corner = face_landmarks.landmark[self.MOUTH_RIGHT_CORNER]
            
            # Calculate mouth width
            mouth_width = abs(right_corner.x - left_corner.x)
            
            # Store lip distance for smoothing
            self.lip_distances.append(lip_distance)
            
            if len(self.lip_distances) < 3:
                return False
            
            # Calculate average lip distance
            avg_lip_distance = np.mean(self.lip_distances)
            
            # Calculate dynamic threshold based on face size
            # Get face height from landmarks
            ys = [lm.y for lm in face_landmarks.landmark]
            face_height = (max(ys) - min(ys)) * h
            dynamic_threshold = face_height * 0.02  # 2% of face height
            
            # Combine thresholds
            threshold = max(self.talking_threshold * h, dynamic_threshold)
            
            # Determine talking
            is_talking = avg_lip_distance > threshold
            
            # Update history
            self.talking_history.append(is_talking)
            
            # Smooth talking detection
            if len(self.talking_history) > 5:
                smooth_talking = sum(self.talking_history) / len(self.talking_history) > 0.3
            else:
                smooth_talking = is_talking
            
            return smooth_talking
            
        except Exception as e:
            logger.debug(f"Talking detection error: {e}")
            return False
    
    def _detect_look_direction(self, face_landmarks, w, h):
        """
        Detect look direction based on nose position
        """
        try:
            # Get nose tip and bridge
            nose_tip = face_landmarks.landmark[self.NOSE_TIP]
            
            # Get face center from all landmarks
            xs = [lm.x for lm in face_landmarks.landmark]
            ys = [lm.y for lm in face_landmarks.landmark]
            
            face_center_x = (min(xs) + max(xs)) / 2 * w
            face_center_y = (min(ys) + max(ys)) / 2 * h
            
            # Nose position
            nose_x = nose_tip.x * w
            nose_y = nose_tip.y * h
            
            # Calculate offsets
            dx = nose_x - face_center_x
            dy = nose_y - face_center_y
            
            # Calculate thresholds based on face size
            face_width = (max(xs) - min(xs)) * w
            face_height = (max(ys) - min(ys)) * h
            
            threshold_x = face_width * 0.05  # 5% of face width
            threshold_y = face_height * 0.05  # 5% of face height
            
            # Determine direction
            if abs(dx) > abs(dy):
                # Horizontal movement dominant
                if dx > threshold_x:
                    direction = "RIGHT"
                elif dx < -threshold_x:
                    direction = "LEFT"
                else:
                    direction = "CENTER"
            else:
                # Vertical movement dominant
                if dy > threshold_y:
                    direction = "DOWN"
                elif dy < -threshold_y:
                    direction = "UP"
                else:
                    direction = "CENTER"
            
            # Smooth direction
            self.direction_history.append(direction)
            if len(self.direction_history) > 3:
                from collections import Counter
                direction = Counter(self.direction_history).most_common(1)[0][0]
            
            return direction
            
        except Exception as e:
            logger.debug(f"Direction detection error: {e}")
            return "CENTER"
    
    def _draw_face_features(self, frame, landmarks, w, h):
        """Draw face features on frame"""
        try:
            # Draw face mesh connections
            # Face oval
            for connection in self.mp_face_mesh.FACEMESH_FACE_OVAL:
                start_idx = connection[0]
                end_idx = connection[1]
                
                if start_idx < len(landmarks.landmark) and end_idx < len(landmarks.landmark):
                    x1 = int(landmarks.landmark[start_idx].x * w)
                    y1 = int(landmarks.landmark[start_idx].y * h)
                    x2 = int(landmarks.landmark[end_idx].x * w)
                    y2 = int(landmarks.landmark[end_idx].y * h)
                    
                    cv2.line(frame, (x1, y1), (x2, y2), self.colors['face_oval'], 1)
            
            # Draw lips with thicker lines
            lip_connections = (self.mp_face_mesh.FACEMESH_LIPS)
            for connection in lip_connections:
                start_idx = connection[0]
                end_idx = connection[1]
                
                if start_idx < len(landmarks.landmark) and end_idx < len(landmarks.landmark):
                    x1 = int(landmarks.landmark[start_idx].x * w)
                    y1 = int(landmarks.landmark[start_idx].y * h)
                    x2 = int(landmarks.landmark[end_idx].x * w)
                    y2 = int(landmarks.landmark[end_idx].y * h)
                    
                    cv2.line(frame, (x1, y1), (x2, y2), self.colors['lips'], 2)
            
            # Draw nose tip
            nose_x = int(landmarks.landmark[self.NOSE_TIP].x * w)
            nose_y = int(landmarks.landmark[self.NOSE_TIP].y * h)
            cv2.circle(frame, (nose_x, nose_y), 3, self.colors['nose'], -1)
            
        except Exception as e:
            logger.debug(f"Error drawing face features: {e}")
    
    
    def __del__(self):
        """Cleanup resources"""
        if hasattr(self, 'face_mesh') and self.face_mesh:
            self.face_mesh.close()