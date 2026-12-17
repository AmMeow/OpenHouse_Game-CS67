"""Headless Automated Visual QA Runner for Pygame-CE Pixel-Art Edition.

Runs Pygame-CE with SDL_VIDEODRIVER=dummy, drives all states via MockScriptedTracker,
saves crisp PNG screenshots into qa_runs/latest/screenshots/, and logs telemetry.json.
"""

import json
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import pygame
from src.config import STATE_BATTLE, STATE_PHOTO, STATE_VICTORY, STATE_GAMEOVER
from src.pygame_game import PygameDoodleBlade
from src.tracking.mock_tracker import MockScriptedTracker


def run_qa():
    out_dir = os.path.join(ROOT, "qa_runs", "latest")
    shot_dir = os.path.join(out_dir, "screenshots")
    os.makedirs(shot_dir, exist_ok=True)
    qa_scores_path = os.path.join(out_dir, "qa_scores.json")
    if os.path.exists(qa_scores_path):
        os.remove(qa_scores_path)

    tracker = MockScriptedTracker()
    app = PygameDoodleBlade(sound_enabled=False, leaderboard_path=qa_scores_path, headless=True)
    app.bg_mode = 0
    g = app.game

    # Simulated room webcam frame so QA verifies clear camera visibility + winter blend!
    import numpy as np
    mock_cam = np.full((720, 1280, 3), (62, 56, 52), dtype=np.uint8)
    for y in range(720):
        mock_cam[y, :, 0] = min(255, 50 + y // 12)
        mock_cam[y, :, 1] = min(255, 48 + y // 14)
        mock_cam[y, :, 2] = min(255, 45 + y // 16)

    g.leaderboard.add_entry("SANTA_SLAY", 26450, "SSS", "THUNDER", 2, 52.0)
    g.leaderboard.add_entry("FROST_KING", 21820, "S", "ICE", 2, 68.0)
    g.leaderboard.add_entry("FIRE_BLADE", 16600, "A", "FIRE", 2, 85.0)
    g.leaderboard.add_entry("TOXIC_ELF", 11200, "B", "TOXIC", 2, 102.0)
    g.leaderboard.add_entry("SNOW_HERO", 7400, "C", "ICE", 2, 128.0)
    g.leaderboard.add_entry("ELF_ROOKIE", 3200, "D", "FIRE", 1, 95.0)

    dt = 1.0 / 30.0
    telemetry = {"renderer": "pygame-ce", "states_visited": [], "screenshots": [], "errors": []}

    def save_shot(name: str, surface):
        pygame.image.save(surface, os.path.join(shot_dir, name))
        telemetry["screenshots"].append(name)

    def tick(n=1):
        surf = None
        for _ in range(n):
            tf = tracker.process(None, dt)
            surf = app.update_and_render(mock_cam, tf, dt)
            if g.state not in telemetry["states_visited"]:
                telemetry["states_visited"].append(g.state)
        return surf

    # 1. TITLE
    surf = tick(5)
    save_shot("01_title.png", surf)

    # 2. FORGE
    g.handle_key(ord(" "))
    g.handle_key(ord("3"))  # THUNDER
    draw_pts = [(640, 500), (640, 420), (640, 320), (640, 200), (640, 145), (585, 430), (695, 430)]
    for idx, pt in enumerate(draw_pts):
        if idx == 5:
            tracker.set_state(True, pt, is_pinching=False)
            tick(1)
        tracker.set_state(True, pt, is_pinching=True)
        surf = tick(2)
    save_shot("02_forge_drawing.png", surf)

    # 2b. GRIP PICKER (pick grip on sword handle!)
    g.handle_key(ord(" "))  # FORGE -> GRIP
    tracker.set_state(True, (640, 445), is_pinching=True)
    surf = tick(3)
    save_shot("02b_grip_picker.png", surf)

    # 3. AWAKEN
    tracker.set_state(True, (640, 445), is_pinching=False)
    g.handle_key(ord(" "))  # GRIP -> AWAKEN
    surf = tick(12)
    save_shot("03_awaken.png", surf)

    # Advance to BATTLE Stage 1
    surf = tick(80)
    assert g.state == STATE_BATTLE, f"Expected BATTLE, got {g.state}"

    # 4. BATTLE Stage 1 (Dark Santa + Bonus Green Gift!)
    from src.entities.boss import BonusGift
    bgift = BonusGift()
    bgift.x, bgift.y, bgift.base_y = 320.0, 410.0, 410.0
    g.bonus_gifts.append(bgift)
    g.boss.shoot_spread(640, 520)
    g.boss.shoot_homing(640, 520)
    for i in range(18):
        hx = int(g.boss.cx + (-120 if i % 2 == 0 else 120))
        hy = int(g.boss.cy + 40)
        tracker.set_state(True, (hx, hy), hand_angle=-25 if i % 2 == 0 else 25)
        surf = tick(1)
    save_shot("04_battle_stage1.png", surf)

    # 4b. BATTLE Stage 1 with [H] Hitbox Debug Overlay ON!
    app.show_hitboxes = True
    surf = tick(1)
    save_shot("05_hitbox_debug.png", surf)
    app.show_hitboxes = False

    # 5. BATTLE Stage 2 (Krampus Santa Overlord + Frost Barrier + Gift Rain!)
    g.boss.hp = 0
    tick(2)
    assert g.boss.form == 2, f"Expected Stage 2, got form {g.boss.form}"
    g.boss.shoot_meteor_rain()
    g.boss.shoot_spiral_nova()
    g.boss.charge_laser(target_x=640)
    tracker.set_state(True, (420, 510), hand_angle=15)
    surf = tick(8)
    save_shot("06_battle_stage2.png", surf)

    # 6. VICTORY PHOTO BOOTH -> VICTORY (SSS Rainbow Rank + Photo & Weapon on Leaderboard!)
    g.boss.shield_active = False
    g.boss.hp = 0
    g.difficulty = "HARDCORE"
    g.total_damage_dealt = 6200
    g.bonus_score = 1500
    g.max_combo = 22
    g.battle_time = 54.0
    tracker.set_state(True, (640, 460), hand_angle=-15)
    surf = tick(2)
    assert g.state == STATE_PHOTO, f"Expected PHOTO, got {g.state}"
    save_shot("06b_victory_photo.png", surf)

    # Trigger instant snap -> enters STATE_VICTORY with saved photo & weapon!
    app._snap_requested = True
    surf = tick(2)
    assert g.state == STATE_VICTORY, f"Expected VICTORY, got {g.state}"
    for ch in "AMMEOW":
        g.handle_key(ord(ch))
    g.handle_key(13)
    surf = tick(2)
    save_shot("07b_victory_submitted.png", surf)

    telemetry["victory_rank"] = g.final_score_info["rank"]
    telemetry["victory_score"] = g.final_score_info["total"]
    telemetry["submitted_position"] = g.last_submitted_pos

    # 7. Outside TOP 5 test (#7 rank D shown below Top 5 divider!)
    g.handle_key(ord(" "))  # VICTORY -> TITLE
    g.handle_key(ord(" "))  # TITLE -> FORGE
    g.difficulty = "NORMAL"
    g.activate_weapon_and_stats()
    g.state = STATE_BATTLE
    g.total_damage_dealt = 2200
    g.max_combo = 4
    g.player_hp = 0
    surf = tick(2)
    assert g.state == STATE_PHOTO, f"Expected PHOTO on gameover, got {g.state}"
    app._snap_requested = True
    surf = tick(2)
    assert g.state == STATE_GAMEOVER
    for ch in "NEWBIE":
        g.handle_key(ord(ch))
    g.handle_key(13)
    surf = tick(2)
    save_shot("08_outside_top5.png", surf)
    telemetry["outside_top5_pos"] = g.last_submitted_pos

    # 8. Admin F3 Leaderboard Manager (edit fields + toggle hide_photo/hide_weapon + delete confirm modal)
    app._open_admin_lb()
    assert app.admin_selected_idx == 0
    app.admin_form["hide_photo"] = True
    app._admin_save_form()
    surf = tick(2)
    save_shot("09_admin_leaderboard.png", surf)

    # Open Delete Confirmation Modal and screenshot
    app.admin_confirm_delete = True
    surf = tick(1)
    save_shot("09b_admin_delete_confirm.png", surf)
    app.admin_confirm_delete = False

    with open(os.path.join(out_dir, "telemetry.json"), "w", encoding="utf-8") as f:
        json.dump(telemetry, f, ensure_ascii=False, indent=2)

    pygame.quit()
    print("Pygame Visual QA complete:", json.dumps(telemetry, ensure_ascii=False))


if __name__ == "__main__":
    run_qa()
