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


def transform_shape_points(
    local_points,
    center_x: float,
    center_y: float,
    hand_angle_deg: float,
    scale: float = 0.72,
):
    """Rotate and scale local drawn weapon points to match pygame.transform.rotate(surf, hand_angle)."""
    # pygame.transform.rotate rotates CCW in screen coords (y-down):
    # x' =  x*cos(a) + y*sin(a)
    # y' = -x*sin(a) + y*cos(a)
    rad = math.radians(hand_angle_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    world = []
    for lx, ly in local_points:
        sx = lx * scale
        sy = ly * scale
        wx = center_x + (sx * cos_a + sy * sin_a)
        wy = center_y + (-sx * sin_a + sy * cos_a)
        world.append((wx, wy))
    return world


def swept_shape_hits_circle(
    prev_world_pts,
    cur_world_pts,
    circle_cx: float,
    circle_cy: float,
    circle_r: float,
    point_pad: float = 10.0,
) -> bool:
    """True if any drawn shape point OR its swept path from previous frame intersects the target circle."""
    hit_r = circle_r + point_pad
    for wx, wy in cur_world_pts:
        if math.hypot(wx - circle_cx, wy - circle_cy) <= hit_r:
            return True
    if prev_world_pts and len(prev_world_pts) == len(cur_world_pts):
        for (px, py), (cx, cy) in zip(prev_world_pts, cur_world_pts):
            if point_to_segment_distance(circle_cx, circle_cy, px, py, cx, cy) <= hit_r:
                return True
    return False


def compute_weapon_center_for_grip(
    hand_pos: Tuple[float, float],
    grip_local: Tuple[float, float],
    hand_angle_deg: float,
    scale: float = 0.72,
) -> Tuple[float, float]:
    """Compute sprite center (cx, cy) so that grip_local lands exactly on hand_pos after rotation."""
    rad = math.radians(hand_angle_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    gx = grip_local[0] * scale
    gy = grip_local[1] * scale
    rot_gx = gx * cos_a + gy * sin_a
    rot_gy = -gx * sin_a + gy * cos_a
    return (hand_pos[0] - rot_gx, hand_pos[1] - rot_gy)
