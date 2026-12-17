"""Accurate 2D Swept-Segment & Blade Collision Math (Anti-Tunneling)."""

import math
from typing import Tuple


def point_to_segment_distance(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    """Exact shortest distance from point (px, py) to line segment (x1, y1)-(x2, y2)."""
    dx = x2 - x1
    dy = y2 - y1
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq <= 1e-9:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg_len_sq))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def compute_blade_segment(
    hand_pos: Tuple[float, float], hand_angle_deg: float, reach_px: float
) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """Return (hilt, tip) segment matching the visual rotated weapon orientation.

    hand_angle_deg == 0 means pointing straight UP (0, -1).
    Positive hand_angle_deg rotates counter-clockwise (matching pygame.transform.rotate).
    """
    rad = math.radians(hand_angle_deg)
    # Up vector (0, -1) rotated CCW by rad -> (-sin(rad), -cos(rad))
    tip_x = hand_pos[0] - math.sin(rad) * reach_px
    tip_y = hand_pos[1] - math.cos(rad) * reach_px
    return (float(hand_pos[0]), float(hand_pos[1])), (float(tip_x), float(tip_y))


def swept_blade_hits_circle(
    prev_hand: Tuple[float, float],
    cur_hand: Tuple[float, float],
    hand_angle_deg: float,
    reach_px: float,
    circle_cx: float,
    circle_cy: float,
    circle_r: float,
) -> bool:
    """Returns True if either the current blade segment OR the swept hand/tip motion intersects the circle."""
    hilt, tip = compute_blade_segment(cur_hand, hand_angle_deg, reach_px)
    # 1. Current blade line (hilt -> tip) intersects target circle
    if point_to_segment_distance(circle_cx, circle_cy, hilt[0], hilt[1], tip[0], tip[1]) <= circle_r:
        return True
    # 2. Swept hand motion (prev_hand -> cur_hand) prevents fast-slash tunneling
    if point_to_segment_distance(circle_cx, circle_cy, prev_hand[0], prev_hand[1], cur_hand[0], cur_hand[1]) <= circle_r:
        return True
    # 3. Swept blade tip motion (prev_tip -> cur_tip) catches wide fast arcs
    _, prev_tip = compute_blade_segment(prev_hand, hand_angle_deg, reach_px)
    if point_to_segment_distance(circle_cx, circle_cy, prev_tip[0], prev_tip[1], tip[0], tip[1]) <= circle_r:
        return True
    return False
