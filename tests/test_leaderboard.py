"""Unit tests for Arcade Score, Rank, Leaderboard persistence, and Name Entry."""

import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.leaderboard import LeaderboardManager, calculate_arcade_score, calculate_rank
from src.game import DoodleBladeGame
from src.config import STATE_VICTORY, STATE_TITLE, STATE_FORGE


def test_arcade_score_and_ranks():
    assert calculate_rank(25500) == "SSS"
    assert calculate_rank(25000) == "SSS"
    assert calculate_rank(20000) == "S"
    assert calculate_rank(15000) == "A"
    assert calculate_rank(10000) == "B"
    assert calculate_rank(5000) == "C"
    assert calculate_rank(4999) == "D"
    assert calculate_rank(0) == "D"

    d_loss = calculate_arcade_score(
        total_damage=800, max_combo=2, clear_time_sec=25.0,
        player_hp=0, player_max_hp=100, victory=False, stage_reached=1,
    )
    assert d_loss["rank"] == "D"
    assert d_loss["speed_pts"] == 0
    assert d_loss["hp_pts"] == 0


def test_leaderboard_persistence_and_sorting():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "scores.json")
        lb = LeaderboardManager(path=db_path)
        lb.add_entry("ALICE", 7200, "A", "ICE", 2, 95.0)
        lb.add_entry("BOB", 11500, "S+", "THUNDER", 2, 62.5)
        lb.add_entry("CHARLIE", 9100, "S", "FIRE", 2, 80.0)

        # Reload from disk
        lb2 = LeaderboardManager(path=db_path)
        top = lb2.get_top(5)
        assert [e["name"] for e in top] == ["BOB", "CHARLIE", "ALICE"]
        assert top[0]["score"] == 11500


def test_game_name_entry_and_submit():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "scores.json")
        game = DoodleBladeGame(sound_enabled=False, leaderboard_path=db_path)
        game.reset_run()
        game.activate_weapon_and_stats()
        game.total_damage_dealt = 5600
        game.max_combo = 15
        game.battle_time = 65.0
        game._enter_end_screen(victory=True)
        assert game.state == STATE_VICTORY
        assert not game.score_submitted

        # Typing 'Q' during name entry should type 'Q', NOT quit!
        for ch in "QUEEN":
            assert game.handle_key(ord(ch)) is True
        assert game.player_name_input == "QUEEN"

        # Backspace removes 'N'
        game.handle_key(8)
        assert game.player_name_input == "QUEE"

        # Enter submits score
        game.handle_key(13)
        assert game.score_submitted is True
        assert game.last_submitted_pos == 1
        assert game.leaderboard.get_top(1)[0]["name"] == "QUEE"

        # After submitting, SPACE returns to TITLE screen first (to pick mode), then SPACE -> FORGE
        game.handle_key(ord(" "))
        assert game.state == STATE_TITLE
        game.handle_key(ord(" "))
        assert game.state == STATE_FORGE


def test_hardcore_multiplier_and_bonus_score():
    normal = calculate_arcade_score(
        total_damage=4000, max_combo=10, clear_time_sec=90.0,
        player_hp=100, player_max_hp=100, victory=True, stage_reached=2,
        bonus_score=600, difficulty="NORMAL",
    )
    hardcore = calculate_arcade_score(
        total_damage=4000, max_combo=10, clear_time_sec=90.0,
        player_hp=100, player_max_hp=100, victory=True, stage_reached=2,
        bonus_score=600, difficulty="HARDCORE",
    )
    assert hardcore["difficulty_mult"] == 1.5
    assert hardcore["total"] == int(round(normal["total"] * 1.5))
    assert normal["bonus_pts"] == 600


def test_admin_update_hide_and_delete():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "scores.json")
        lb = LeaderboardManager(path=db_path)
        lb.add_entry("ALICE", 12000, "B", "ICE", 2, 95.0, weapon_img="w1.png", photo_img="p1.png")
        lb.add_entry("BOB", 8000, "C", "FIRE", 1, 110.0, weapon_img="w2.png", photo_img="p2.png")

        # Update BOB (index 1) -> boost score to 26000 (auto SSS -> moves to index 0), hide photo & weapon
        ok = lb.update_entry(
            1,
            name="SUPER_BOB",
            score=26000,
            element="THUNDER",
            stage=2,
            time_sec=48.5,
            hide_photo=True,
            hide_weapon=True,
        )
        assert ok is True
        assert lb.update_entry(99, name="X", score=0, element="FIRE", stage=1, time_sec=0.0) is False

        # Reload from disk and verify all fields persisted
        lb2 = LeaderboardManager(path=db_path)
        assert len(lb2.entries) == 2
        top0 = lb2.entries[0]
        assert top0["name"] == "SUPER_BOB"
        assert top0["score"] == 26000
        assert top0["rank"] == "SSS"
        assert top0["element"] == "THUNDER"
        assert top0["stage"] == 2
        assert top0["time_sec"] == 48.5
        assert top0["hide_photo"] is True
        assert top0["hide_weapon"] is True

        # Delete ALICE (now index 1)
        assert lb2.delete_entry(1) is True
        lb3 = LeaderboardManager(path=db_path)
        assert len(lb3.entries) == 1
        assert lb3.entries[0]["name"] == "SUPER_BOB"
        assert lb3.delete_entry(99) is False
