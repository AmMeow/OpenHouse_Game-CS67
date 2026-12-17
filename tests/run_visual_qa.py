"""Headless Automated Visual QA Runner (with Arcade Leaderboard & Name Entry)."""

import json
import os
import sys
import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from src.config import CANVAS_WIDTH, CANVAS_HEIGHT, STATE_BATTLE, STATE_VICTORY, STATE_GAMEOVER
from src.game import DoodleBladeGame
from src.tracking.mock_tracker import MockScriptedTracker


def make_mock_camera_bg():
    bg = np.zeros((CANVAS_HEIGHT, CANVAS_WIDTH, 3), dtype=np.uint8)
    for y in range(CANVAS_HEIGHT):
        val = int(28 + 38 * (y / CANVAS_HEIGHT))
        bg[y, :] = (val + 18, val + 6, val)
    return bg


def run_qa():
    out_dir = os.path.join(ROOT, "qa_runs", "latest")
    shot_dir = os.path.join(out_dir, "screenshots")
    os.makedirs(shot_dir, exist_ok=True)
    qa_scores_path = os.path.join(out_dir, "qa_scores.json")
    if os.path.exists(qa_scores_path):
        os.remove(qa_scores_path)

    bg = make_mock_camera_bg()
    tracker = MockScriptedTracker()
    game = DoodleBladeGame(sound_enabled=False, leaderboard_path=qa_scores_path)

    # Seed realistic booth demo scores so TITLE TOP 5 is visually tested!
    game.leaderboard.add_entry("SANTA_SLAY", 11420, "S+", "THUNDER", 2, 58.2)
    game.leaderboard.add_entry("FROST_KING", 9350, "S", "ICE", 2, 74.0)
    game.leaderboard.add_entry("FIRE_BLADE", 7180, "A", "FIRE", 2, 96.5)

    dt = 1.0 / 30.0
    telemetry = {"states_visited": [], "screenshots": [], "errors": []}

    def save_shot(name: str, frame):
        cv2.imwrite(os.path.join(shot_dir, name), frame)
        telemetry["screenshots"].append(name)

    def tick(n=1):
        img = None
        for _ in range(n):
            tf = tracker.process(None, dt)
            img = game.step(bg, tf, dt)
            if game.state not in telemetry["states_visited"]:
                telemetry["states_visited"].append(game.state)
        return img

    # 1. TITLE screen (with TOP 5 Leaderboard)
    img = tick(5)
    save_shot("01_title.png", img)

    # 2. FORGE screen
    game.handle_key(ord(" "))
    game.handle_key(ord("3"))  # THUNDER
    draw_pts = [(640, 500), (640, 420), (640, 320), (640, 200), (640, 145), (585, 430), (695, 430)]
    for idx, pt in enumerate(draw_pts):
        if idx == 5:
            tracker.set_state(True, pt, is_pinching=False)
            tick(1)
        tracker.set_state(True, pt, is_pinching=True)
        img = tick(2)
    save_shot("02_forge_drawing.png", img)

    # 3. AWAKEN screen
    game.handle_key(ord(" "))
    img = tick(12)
    save_shot("03_awaken.png", img)

    # Advance into BATTLE Stage 1
    img = tick(80)
    assert game.state == STATE_BATTLE, f"Expected BATTLE, got {game.state}"

    # 4. BATTLE Stage 1
    game.boss.shoot_spread(640, 520)
    game.boss.shoot_homing(640, 520)
    for i in range(18):
        hx = int(game.boss.cx + (-120 if i % 2 == 0 else 120))
        hy = int(game.boss.cy + 40)
        tracker.set_state(True, (hx, hy), hand_angle=-25 if i % 2 == 0 else 25)
        img = tick(1)
    save_shot("04_battle_stage1.png", img)

    # 5. BATTLE Laser Telegraph
    game.boss.laser_state = "IDLE"
    game.boss.charge_laser(target_x=640)
    tracker.set_state(True, (360, 520), hand_angle=10)
    img = tick(6)
    save_shot("05_battle_laser_charge.png", img)

    # 6. BATTLE Stage 2
    game.boss.hp = 1
    tracker.set_state(True, (int(game.boss.cx - 80), int(game.boss.cy)), hand_angle=-20)
    tick(1)
    tracker.set_state(True, (int(game.boss.cx + 80), int(game.boss.cy)), hand_angle=20)
    tick(6)
    game.boss.shoot_meteor_rain()
    game.boss.shoot_spiral_nova()
    tracker.set_state(True, (420, 510), hand_angle=15)
    img = tick(10)
    save_shot("06_battle_stage2.png", img)

    telemetry["stage2_reached"] = game.boss.form == 2
    telemetry["stage2_shield_active"] = bool(game.boss.shield_active)
    telemetry["total_damage_dealt"] = game.total_damage_dealt

    # 7. VICTORY screen (Name Entry + Submit to TOP 5)
    game.boss.shield_active = False
    game.boss.hp = 0
    game.total_damage_dealt = 5600
    game.max_combo = 18
    game.battle_time = 64.0
    img = tick(2)
    assert game.state == STATE_VICTORY
    for ch in "AMMEOW":
        game.handle_key(ord(ch))
    img = tick(2)
    save_shot("07a_victory_name_entry.png", img)

    game.handle_key(13)  # Submit score!
    img = tick(2)
    save_shot("07b_victory_submitted.png", img)
    telemetry["victory_rank"] = game.final_score_info["rank"]
    telemetry["victory_score"] = game.final_score_info["total"]
    telemetry["submitted_position"] = game.last_submitted_pos

    # 8. GAMEOVER screen
    game.handle_key(ord(" "))
    game.activate_weapon_and_stats()
    game.state = STATE_BATTLE
    game.player_hp = 0
    img = tick(2)
    assert game.state == STATE_GAMEOVER
    save_shot("08_gameover.png", img)

    with open(os.path.join(out_dir, "telemetry.json"), "w", encoding="utf-8") as f:
        json.dump(telemetry, f, ensure_ascii=False, indent=2)

    print("Visual QA run complete:", json.dumps(telemetry, ensure_ascii=False))


if __name__ == "__main__":
    run_qa()
