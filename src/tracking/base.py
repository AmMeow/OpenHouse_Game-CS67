"""Pluggable tracking abstraction layer.

Decouples the game loop from MediaPipe so future upgrades (RTMLib WholeBody,
Depth Camera Z-axis, or Scripted QA Bot) drop in without changing game logic.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Tuple
import math


@dataclass
class TrackingFrame:
    hand_detected: bool = False
    pointer_pos: Optional[Tuple[int, int]] = None
    wrist_pos: Optional[Tuple[int, int]] = None
    is_pinching: bool = False
    hand_angle: float = 0.0
    # Future-proofing for Phase 2 (Half-body) & Phase 3 (Depth Camera)
    depth_m: Optional[float] = None
    body_center: Optional[Tuple[int, int]] = None


class LowPassFilter:
    def __init__(self, alpha: float = 0.5):
        self.alpha = alpha
        self.s: Optional[float] = None

    def apply(self, value: float, alpha: Optional[float] = None) -> float:
        a = self.alpha if alpha is None else alpha
        if self.s is None:
            self.s = value
        else:
            self.s = a * value + (1.0 - a) * self.s
        return self.s

    def reset(self):
        self.s = None


class OneEuroFilter:
    """Adaptive low-pass filter: smooth when still, responsive when slashing fast."""

    def __init__(self, min_cutoff: float = 1.5, beta: float = 0.02, d_cutoff: float = 1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.x_filter = LowPassFilter()
        self.dx_filter = LowPassFilter()
        self.prev_x: Optional[float] = None

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        tau = 1.0 / (2.0 * math.pi * max(cutoff, 1e-4))
        return 1.0 / (1.0 + tau / max(dt, 1e-4))

    def filter(self, x: float, dt: float) -> float:
        if self.prev_x is None:
            self.prev_x = x
            return self.x_filter.apply(x, 1.0)
        dx = (x - self.prev_x) / max(dt, 1e-4)
        self.prev_x = x
        edx = self.dx_filter.apply(dx, self._alpha(self.d_cutoff, dt))
        cutoff = self.min_cutoff + self.beta * abs(edx)
        return self.x_filter.apply(x, self._alpha(cutoff, dt))

    def reset(self):
        self.x_filter.reset()
        self.dx_filter.reset()
        self.prev_x = None


class BaseTracker(ABC):
    @abstractmethod
    def process(self, rgb_frame, dt: float) -> TrackingFrame:
        """Extract normalized hand/pose tracking data from an RGB frame."""

    def close(self):
        pass
