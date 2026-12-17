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
