"""Arcade scoring, rank calculation, and persistent TOP 5 Leaderboard."""

import json
import os
from datetime import datetime
from typing import List, Dict, Any, Tuple

DEFAULT_SCORES_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "scores.json")
)


def calculate_arcade_score(
    total_damage: int,
    max_combo: int,
    clear_time_sec: float,
    player_hp: int,
    player_max_hp: int,
    victory: bool,
    stage_reached: int,
    bonus_score: int = 0,
    difficulty: str = "NORMAL",
) -> Dict[str, Any]:
    """Compute transparent arcade score breakdown and letter rank."""
    dmg_pts = max(0, int(total_damage))
    combo_pts = max(0, int(max_combo)) * 120
    stage_pts = 2000 if victory else (500 if stage_reached >= 2 else 0)
    speed_pts = max(0, int((180.0 - max(0.0, clear_time_sec)) * 25)) if victory else 0
    hp_ratio = max(0.0, min(1.0, player_hp / max(1, player_max_hp)))
    hp_pts = int(hp_ratio * 1500) if victory else 0
    extra_pts = max(0, int(bonus_score))

    subtotal = dmg_pts + combo_pts + stage_pts + speed_pts + hp_pts + extra_pts
    mult = 1.5 if str(difficulty).upper() == "HARDCORE" else 1.0
    total = int(round(subtotal * mult))
    rank = calculate_rank(total, victory)

    return {
        "total": total,
        "rank": rank,
        "damage_pts": dmg_pts,
        "combo_pts": combo_pts,
        "stage_pts": stage_pts,
        "speed_pts": speed_pts,
        "hp_pts": hp_pts,
        "bonus_pts": extra_pts,
        "difficulty_mult": mult,
    }


def calculate_rank(score: int, victory: bool = True) -> str:
    if score >= 25000:
        return "SSS"
    if score >= 20000:
        return "S"
    if score >= 15000:
        return "A"
    if score >= 10000:
        return "B"
    if score >= 5000:
        return "C"
    return "D"


class LeaderboardManager:
    def __init__(self, path: str = DEFAULT_SCORES_PATH, max_entries: int = 200):
        self.path = path
        self.max_entries = max_entries
        self.entries: List[Dict[str, Any]] = []
        self.load()

    def load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    self.entries = data
                    self._sort_and_trim()
                    return
            except Exception:
                pass
        self.entries = []

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.entries, f, ensure_ascii=False, indent=2)

    def _sort_and_trim(self):
        self.entries.sort(key=lambda e: (-int(e.get("score", 0)), float(e.get("time_sec", 9999.0))))
        self.entries = self.entries[: self.max_entries]

    def get_top(self, n: int = 5) -> List[Dict[str, Any]]:
        return self.entries[:n]

    def add_entry(
        self,
        name: str,
        score: int,
        rank: str,
        element: str,
        stage: int,
        time_sec: float,
        weapon_img: str = "",
        photo_img: str = "",
    ) -> Tuple[int, Dict[str, Any]]:
        clean_name = "".join(ch for ch in name.strip().upper() if ch.isalnum() or ch in (" ", "_", "-"))[:10]
        if not clean_name:
            clean_name = "PLAYER"
        entry = {
            "name": clean_name,
            "score": int(score),
            "rank": str(rank),
            "element": str(element),
            "stage": int(stage),
            "time_sec": round(float(time_sec), 1),
            "weapon_img": str(weapon_img or ""),
            "photo_img": str(photo_img or ""),
            "hide_weapon": False,
            "hide_photo": False,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        self.entries.append(entry)
        self._sort_and_trim()
        self.save()
        position = next((i + 1 for i, e in enumerate(self.entries) if e is entry), len(self.entries))
        return position, entry

    def update_entry(
        self,
        index: int,
        name: str,
        score: int,
        element: str,
        stage: int,
        time_sec: float,
        hide_photo: bool = False,
        hide_weapon: bool = False,
    ) -> bool:
        if not (0 <= index < len(self.entries)):
            return False
        e = self.entries[index]
        clean_name = "".join(ch for ch in str(name).strip().upper() if ch.isalnum() or ch in (" ", "_", "-"))[:10]
        e["name"] = clean_name or "PLAYER"
        e["score"] = max(0, int(score))
        e["rank"] = calculate_rank(e["score"])
        e["element"] = str(element) if element in ("FIRE", "ICE", "THUNDER", "TOXIC") else "FIRE"
        e["stage"] = 2 if int(stage) >= 2 else 1
        e["time_sec"] = round(max(0.0, float(time_sec)), 1)
        e["hide_photo"] = bool(hide_photo)
        e["hide_weapon"] = bool(hide_weapon)
        self._sort_and_trim()
        self.save()
        return True

    def delete_entry(self, index: int) -> bool:
        if not (0 <= index < len(self.entries)):
            return False
        self.entries.pop(index)
        self.save()
        return True
