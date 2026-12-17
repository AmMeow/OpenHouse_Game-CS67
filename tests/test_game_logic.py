"""Unit tests verifying core game logic and regression fixes from QA_MEMORY.md."""

import sys
import os
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.config import STATE_TITLE, STATE_FORGE, STATE_AWAKEN, STATE_BATTLE, ELEMENTS
from src.game import DoodleBladeGame
from src.entities.boss import BossProjectile, SantaBoss
from src.entities.weapon import extract_weapon_from_canvas
from src.tracking.base import TrackingFrame


def test_bug001_element_keys_blocked_during_battle():
    game = DoodleBladeGame(sound_enabled=False)
    game.reset_run()
    game.handle_key(ord("1"))  # FIRE (100 HP)
    game.activate_weapon_and_stats()
    game.state = STATE_BATTLE
    game.player_hp = 35

    # Pressing '2' (ICE, 130 HP) in BATTLE must NOT switch element or heal!
    game.handle_key(ord("2"))
    assert game.current_element == "FIRE"
    assert game.player_hp == 35


def test_bug002_last_valid_hand_pos_updates():
    game = DoodleBladeGame(sound_enabled=False)
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    game.step(frame, TrackingFrame(hand_detected=True, pointer_pos=(320, 410)), dt=0.016)
    assert game.last_valid_hand_pos == (320, 410)
    # When hand disappears, last_valid_hand_pos is preserved
    game.step(frame, TrackingFrame(hand_detected=False), dt=0.016)
    assert game.last_valid_hand_pos == (320, 410)


def test_bug003_reset_run_clears_total_damage():
    game = DoodleBladeGame(sound_enabled=False)
    game.total_damage_dealt = 9999
    game.combo_count = 12
    game.reset_run()
    assert game.total_damage_dealt == 0
    assert game.combo_count == 0
    assert game.state == STATE_FORGE


def test_bug004_real_dt_projectile_independence():
    p_60fps = BossProjectile(100, 100, 700, 100, speed=300.0)
    for _ in range(60):
        p_60fps.update(dt=1.0 / 60.0)

    p_30fps = BossProjectile(100, 100, 700, 100, speed=300.0)
    for _ in range(30):
        p_30fps.update(dt=1.0 / 30.0)

    assert abs(p_60fps.x - p_30fps.x) < 1.0
    assert abs(p_60fps.x - 400.0) < 1.0


def test_bug005_ice_slows_projectiles_and_thunder_crit_is_55():
    p_normal = BossProjectile(100, 100, 700, 100, speed=300.0)
    p_normal.update(dt=0.5, slow_factor=1.0)

    p_slow = BossProjectile(100, 100, 700, 100, speed=300.0)
    p_slow.update(dt=0.5, slow_factor=0.5)

    assert abs((p_normal.x - 100) - 2.0 * (p_slow.x - 100)) < 0.5

    canvas = np.zeros((720, 1280, 3), dtype=np.uint8)
    thunder_weapon = extract_weapon_from_canvas(canvas, "THUNDER")
    assert abs(thunder_weapon.crit_chance - 0.55) < 1e-6


def test_boss_stage2_transformation_and_barrier():
    boss = SantaBoss()
    assert boss.form == 1 and boss.max_hp == 2500
    boss.transform_to_form2()
    assert boss.form == 2 and boss.max_hp == 3100
    assert boss.shield_active and boss.shield_hp == 450

    res = boss.take_damage(100, pierce_barrier=True)
    assert res == "PIERCE_HIT"
    assert boss.hp == 3100 - 70
    assert boss.shield_hp == 450 - 30
