"""MediaPipe Hands tracker implementation with One-Euro Filter smoothing."""

import math
import mediapipe as mp
from src.config import CANVAS_WIDTH, CANVAS_HEIGHT
from .base import BaseTracker, TrackingFrame, OneEuroFilter


class MediaPipeHandTracker(BaseTracker):
    def __init__(self, max_num_hands=1, min_detection_confidence=0.7, min_tracking_confidence=0.7):
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            max_num_hands=max_num_hands,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self.fx = OneEuroFilter(min_cutoff=1.8, beta=0.03)
        self.fy = OneEuroFilter(min_cutoff=1.8, beta=0.03)

    def process(self, rgb_frame, dt: float) -> TrackingFrame:
        results = self.hands.process(rgb_frame)
        if not results.multi_hand_landmarks:
            self.fx.reset()
            self.fy.reset()
            return TrackingFrame(hand_detected=False)

        hand_lms = results.multi_hand_landmarks[0]
        lm = hand_lms.landmark
        wrist = (int(lm[0].x * CANVAS_WIDTH), int(lm[0].y * CANVAS_HEIGHT))
        thumb_tip = (int(lm[4].x * CANVAS_WIDTH), int(lm[4].y * CANVAS_HEIGHT))
        raw_ix = lm[8].x * CANVAS_WIDTH
        raw_iy = lm[8].y * CANVAS_HEIGHT

        smooth_ix = int(self.fx.filter(raw_ix, dt))
        smooth_iy = int(self.fy.filter(raw_iy, dt))
        pointer = (smooth_ix, smooth_iy)

        pinch_dist = math.hypot(thumb_tip[0] - raw_ix, thumb_tip[1] - raw_iy)
        is_pinching = pinch_dist < 46

        dx = pointer[0] - wrist[0]
        dy = pointer[1] - wrist[1]
        hand_angle = -math.degrees(math.atan2(dy, dx)) - 90

        return TrackingFrame(
            hand_detected=True,
            pointer_pos=pointer,
            wrist_pos=wrist,
            is_pinching=is_pinching,
            hand_angle=hand_angle,
        )

    def close(self):
        if self.hands:
            self.hands.close()
