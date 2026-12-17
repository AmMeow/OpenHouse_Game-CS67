"""Mock scripted tracker for automated headless QA and unit tests."""

from typing import Optional
from .base import BaseTracker, TrackingFrame


class MockScriptedTracker(BaseTracker):
    def __init__(self, initial_frame: Optional[TrackingFrame] = None):
        self.current_frame = initial_frame or TrackingFrame(hand_detected=False)

    def set_state(
        self,
        hand_detected: bool = True,
        pointer_pos=(640, 480),
        is_pinching: bool = False,
        hand_angle: float = 0.0,
    ):
        self.current_frame = TrackingFrame(
            hand_detected=hand_detected,
            pointer_pos=pointer_pos if hand_detected else None,
            wrist_pos=(pointer_pos[0], pointer_pos[1] + 90) if (hand_detected and pointer_pos) else None,
            is_pinching=is_pinching,
            hand_angle=hand_angle,
        )

    def process(self, rgb_frame, dt: float) -> TrackingFrame:
        return self.current_frame
