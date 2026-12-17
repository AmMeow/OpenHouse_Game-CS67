"""Unit tests for Swept Blade Hitbox (anti-tunneling), 0.8s i-frames, and Master Volume."""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.physics import point_to_segment_distance, compute_blade_segment, swept_blade_hits_circle
from src.game import DoodleBladeGame
from src.config import STATE_BATTLE


def test_swept_blade_anti_tunneling():
    # Boss at (640, 255), radius 100.
    # Hand teleports in a single fast slash from left (400, 255) to right (880, 255):
    # Neither endpoint is inside the boss, yet the swept path passes straight through!
    hit = swept_blade_hits_circle(
        prev_hand=(400, 255),
        cur_hand=(880, 255),
        hand_angle_deg=0.0,
        reach_px=140.0,
        circle_cx=640.0,
        circle_cy=255.0,
        circle_r=100.0,
    )
    assert hit is True


def test_blade_orientation_accuracy():
    # Target is directly ABOVE hand at (500, 260), radius 40. Hand is at (500, 420), reach 150.
    # Pointing UP (angle=0) reaches (500, 270) -> distance 10 <= 40 -> HIT!
    assert swept_blade_hits_circle((500, 420), (500, 420), 0.0, 150.0, 500.0, 260.0, 40.0) is True
    # Pointing DOWN (angle=180) reaches (500, 570) -> away from target -> MISS!
    assert swept_blade_hits_circle((500, 420), (500, 420), 180.0, 150.0, 500.0, 260.0, 40.0) is False


def test_iframes_prevent_multi_hit_burst():
    game = DoodleBladeGame(sound_enabled=False)
    game.reset_run()
    game.activate_weapon_and_stats()
    game.state = STATE_BATTLE
    start_hp = game.player_hp

    # First hit applies 15 dmg and starts 0.8s i-frames
    game._apply_player_damage(15, (640, 500), now=1.0, label="-15")
    assert game.player_hp == start_hp - 15
    assert game.invuln_timer == 0.80

    # Second hit in the same frame is blocked by i-frames!
    game._apply_player_damage(15, (640, 500), now=1.05, label="-15")
    assert game.player_hp == start_hp - 15


def test_point_to_segment_distance_math():
    assert abs(point_to_segment_distance(5, 3, 0, 0, 10, 0) - 3.0) < 1e-6
    assert abs(point_to_segment_distance(-4, 3, 0, 0, 10, 0) - 5.0) < 1e-6


def test_drawn_shape_hitbox_and_30pct_size_penalty_cap():
    import cv2
    import numpy as np
    from src.entities.weapon import extract_weapon_from_canvas
    from src.physics import transform_shape_points, swept_shape_hits_circle

    # 1. Small compact dagger (length <= 220) -> 0% penalty
    c_small = np.zeros((720, 1280, 3), dtype=np.uint8)
    cv2.line(c_small, (640, 420), (640, 260), (0, 235, 255), 14)
    w_small = extract_weapon_from_canvas(c_small, "FIRE")
    assert w_small.size_penalty == 0.0
    assert len(w_small.shape_points) >= 4
    assert len(w_small.contour_poly) >= 3

    # 2. Giant full-canvas scythe (length > 700) -> capped strictly at 30% max penalty!
    c_huge = np.zeros((720, 1280, 3), dtype=np.uint8)
    cv2.line(c_huge, (200, 580), (900, 120), (0, 235, 255), 14)
    w_huge = extract_weapon_from_canvas(c_huge, "FIRE")
    assert abs(w_huge.size_penalty - 0.30) < 1e-6
    assert w_huge.size_penalty_pct == 30

    # 3. Shape points accurately hit where drawn and miss far away
    world_pts = transform_shape_points(w_small.shape_points, 500, 300, 0.0, scale=0.72)
    assert swept_shape_hits_circle(None, world_pts, 500, 300, 30.0) is True
    assert swept_shape_hits_circle(None, world_pts, 900, 600, 30.0) is False


def test_custom_grip_pivot_alignment():
    from src.physics import compute_weapon_center_for_grip, transform_shape_points

    hand = (640.0, 500.0)
    grip_local = (25.0, 80.0)
    for angle in (0.0, 35.0, -70.0, 145.0):
        w_cx, w_cy = compute_weapon_center_for_grip(hand, grip_local, angle, scale=0.72)
        # Transforming the grip point itself must land EXACTLY on the hand position!
        world_grip = transform_shape_points([grip_local], w_cx, w_cy, angle, scale=0.72)[0]
        assert abs(world_grip[0] - hand[0]) < 1e-5
        assert abs(world_grip[1] - hand[1]) < 1e-5
