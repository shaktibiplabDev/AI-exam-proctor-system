import random
import time
import logging

logger = logging.getLogger(__name__)

class AIReasoning:
    def __init__(self, response_cooldown=8, max_repeats=2):
        """
        Initialize AI Reasoning Engine - ONLY speaks on violations
        
        Args:
            response_cooldown: Seconds between similar responses
            max_repeats: Maximum times to repeat same response
        """
        self.response_cooldown = response_cooldown
        self.max_repeats = max_repeats
        
        # Response history
        self.last_response = None
        self.last_response_time = 0
        self.response_count = 0
        
        # Violation response templates (no encouraging messages)
        self.response_templates = {
            "Face not visible": [
                "Please make sure your face is visible.",
                "I can't see your face. Please adjust your position.",
                "Your face is not in frame.",
                "Camera can't detect your face."
            ],
            "Looking away": [
                "Please keep your eyes on the screen.",
                "Focus on your exam.",
                "Remember to look at your screen.",
                "Your attention should be on the exam."
            ],
            "Multiple persons detected": [
                "Please ensure you're alone in the room.",
                "I can see multiple people. Only the test taker should be visible.",
                "Multiple people detected. This is a solo exam.",
                "Please make sure no one else is in the camera frame."
            ],
            "Mobile phone detected": [
                "Please put away any mobile devices.",
                "Phones are not allowed during the exam.",
                "I see a phone. Please remove it from your desk.",
                "No mobile phones permitted."
            ],
            "Suspicious posture": [
                "Please sit up straight.",
                "Maintain proper posture during the exam.",
                "Please adjust your seating position.",
                "Remember to sit upright."
            ],
            "Talking detected": [
                "Please remain quiet.",
                "No talking allowed.",
                "Please stay quiet.",
                "Silence is required."
            ],
            "Background noise detected": [
                "Please maintain a quiet environment.",
                "I hear background noise. Please ensure silence.",
                "Please reduce background noise.",
                "A quiet environment is needed."
            ],
            "Multiple voices detected": [
                "I hear multiple voices. Please ensure you're alone.",
                "Only one person should be speaking.",
                "Multiple voices detected. This should be a solo exam.",
                "Please ensure no one else is talking."
            ],
            "Earbuds detected": [
                "Please remove any earbuds or headphones.",
                "Earbuds are not permitted.",
                "I see earbuds. Please remove them.",
                "No audio devices allowed."
            ],
            "Headphones detected": [
                "Please remove your headphones.",
                "Headphones are not allowed.",
                "I see headphones. Please take them off.",
                "Please remove any headphone devices."
            ],
            "Laptop detected": [
                "Only one device should be visible.",
                "Please ensure only your exam device is in frame.",
                "I see an additional laptop. Please move it away.",
                "Only one computer should be visible."
            ]
        }
        
        # General reminder (rarely used, only as fallback)
        self.general_reminder = "Please follow the exam rules."
        
        logger.info("AI Reasoning Engine initialized - violation-only mode")

    def generate_response(self, violations, warning_level=0):
        """
        Generate response ONLY when there are violations
        
        Args:
            violations: List of violations from ViolationEngine
            warning_level: Current warning level (0-3)
            
        Returns:
            String message or None if no violations or cooldown active
        """
        current_time = time.time()
        
        # NO VIOLATIONS - return None (no speaking)
        if not violations:
            self.response_count = 0
            return None
        
        # Check cooldown
        if current_time - self.last_response_time < self.response_cooldown:
            return None
        
        try:
            # Extract unique violation types
            violation_types = []
            for v in violations:
                if isinstance(v, dict):
                    v_type = v.get('type', '')
                    if v_type:
                        violation_types.append(v_type)
                else:
                    violation_types.append(str(v))
            
            # Remove duplicates but keep order
            seen = set()
            unique_violations = []
            for v in violation_types:
                if v not in seen:
                    seen.add(v)
                    unique_violations.append(v)
            
            # Generate response based on the most critical violation
            if unique_violations:
                response = self._generate_violation_response(unique_violations, warning_level)
            else:
                return None
            
            # Check for repeats
            if response == self.last_response:
                self.response_count += 1
                if self.response_count >= self.max_repeats:
                    # Try a different variation
                    response = self._get_alternative_response(unique_violations[0])
                    if not response:
                        return None
            else:
                self.response_count = 1
            
            self.last_response = response
            self.last_response_time = current_time
            
            logger.info(f"Violation response: {response}")
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return "Please follow the exam rules."

    def _generate_violation_response(self, violation_types, warning_level):
        """Generate response for violations - focuses on most critical issue"""
        
        # Priority order (most critical first)
        critical_order = [
            "Mobile phone detected",
            "Multiple persons detected",
            "Headphones detected",
            "Earbuds detected",
            "Laptop detected",
            "Multiple voices detected",
            "Talking detected",
            "Face not visible",
            "Looking away",
            "Background noise detected",
            "Suspicious posture"
        ]
        
        # Find the most critical violation present
        primary_violation = violation_types[0]
        for critical in critical_order:
            for v in violation_types:
                if critical.lower() in v.lower():
                    primary_violation = v
                    break
        
        # Get response for primary violation
        for key, templates in self.response_templates.items():
            if key.lower() in primary_violation.lower():
                return random.choice(templates)
        
        # Fallback
        return self.general_reminder

    def _get_alternative_response(self, violation_type):
        """Get an alternative response for repeated violations"""
        for key, templates in self.response_templates.items():
            if key.lower() in violation_type.lower():
                # Try to find a different template
                if len(templates) > 1:
                    for template in templates:
                        if template != self.last_response:
                            return template
                # If only one template, return it anyway (cooldown will prevent spam)
                return templates[0]
        
        return self.general_reminder

    def reset(self):
        """Reset the reasoning engine state"""
        self.last_response = None
        self.last_response_time = 0
        self.response_count = 0
        logger.info("AI Reasoning Engine reset")