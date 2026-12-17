"""Native Pygame-CE UI helpers with crisp Thai typography and Christmas Arcade styling."""

import os
import pygame
from src.config import (
    RGB_WHITE,
    RGB_GOLD,
    RGB_YELLOW,
    RGB_CYAN,
    RGB_GREEN,
    RGB_ORANGE,
    RGB_GRAY,
)

THAI_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\leelawdb.ttf",
    r"C:\Windows\Fonts\leelawad.ttf",
    r"C:\Windows\Fonts\tahomabd.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
]
THAI_FONT_PATH = next((f for f in THAI_FONT_CANDIDATES if os.path.exists(f)), None)

RANK_COLORS = {
    "S+": RGB_GOLD,
    "S": RGB_YELLOW,
    "A": RGB_CYAN,
    "B": RGB_GREEN,
    "C": RGB_ORANGE,
}

_font_cache = {}


def get_pg_font(size: int) -> pygame.font.Font:
    if size not in _font_cache:
        if THAI_FONT_PATH:
            _font_cache[size] = pygame.font.Font(THAI_FONT_PATH, size)
        else:
            _font_cache[size] = pygame.font.SysFont("tahoma", size, bold=True)
    return _font_cache[size]


def draw_text(surface, text, pos, size=22, color=RGB_WHITE, align="topleft", shadow=True):
    font = get_pg_font(size)
    txt_surf = font.render(str(text), True, color)
    rect = txt_surf.get_rect(**{align: (int(pos[0]), int(pos[1]))})
    if shadow:
        sh_surf = font.render(str(text), True, (8, 8, 14))
        surface.blit(sh_surf, (rect.x + 2, rect.y + 2))
    surface.blit(txt_surf, rect)
    return rect


def draw_arcade_panel(surface, rect_tuple, bg_rgba=(18, 22, 38, 224), border_col=(255, 209, 102), corner_col=(230, 57, 70), corner_len=20):
    x, y, w, h = rect_tuple
    panel = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(panel, bg_rgba, (0, 0, w, h), border_radius=6)
    surface.blit(panel, (x, y))
    pygame.draw.rect(surface, border_col, (x, y, w, h), width=2, border_radius=6)

    # Festive corner brackets
    c = corner_col
    L = corner_len
    pygame.draw.line(surface, c, (x - 2, y - 2), (x - 2 + L, y - 2), 3)
    pygame.draw.line(surface, c, (x - 2, y - 2), (x - 2, y - 2 + L), 3)
    pygame.draw.line(surface, c, (x + w + 1, y - 2), (x + w + 1 - L, y - 2), 3)
    pygame.draw.line(surface, c, (x + w + 1, y - 2), (x + w + 1, y - 2 + L), 3)
    pygame.draw.line(surface, c, (x - 2, y + h + 1), (x - 2 + L, y + h + 1), 3)
    pygame.draw.line(surface, c, (x - 2, y + h + 1), (x - 2, y + h + 1 - L), 3)
    pygame.draw.line(surface, c, (x + w + 1, y + h + 1), (x + w + 1 - L, y + h + 1), 3)
    pygame.draw.line(surface, c, (x + w + 1, y + h + 1), (x + w + 1, y + h + 1 - L), 3)


def draw_bar(surface, rect_tuple, ratio, fill_col, border_col=(255, 209, 102), bg_col=(12, 14, 24)):
    x, y, w, h = rect_tuple
    pygame.draw.rect(surface, bg_col, (x, y, w, h), border_radius=4)
    fill_w = max(0, int(w * max(0.0, min(1.0, ratio))))
    if fill_w > 0:
        pygame.draw.rect(surface, fill_col, (x, y, fill_w, h), border_radius=4)
    pygame.draw.rect(surface, border_col, (x, y, w, h), width=2, border_radius=4)


def format_mmss(sec: float) -> str:
    s = max(0, int(sec))
    return f"{s // 60:02d}:{s % 60:02d}"


def draw_leaderboard_panel(surface, rect_tuple, entries, highlight_entry=None):
    x, y, w, h = rect_tuple
    cx = x + w // 2
    draw_text(surface, "TOP 5 LEADERBOARD", (cx, y + 36), size=26, color=RGB_GOLD, align="center")
    draw_text(surface, "สถิติคะแนนสูงสุดประจำบูธ", (cx, y + 68), size=16, color=RGB_CYAN, align="center")

    if not entries:
        draw_text(surface, "ยังไม่มีสถิติผู้เล่น", (cx, y + h // 2 - 14), size=22, color=RGB_GRAY, align="center")
        draw_text(surface, "มาเป็นคนแรกที่ทำลายสถิติกันเลย!", (cx, y + h // 2 + 22), size=17, color=RGB_WHITE, align="center")
        return

    hy = y + 102
    draw_text(surface, "RANK", (x + 26, hy), size=14, color=RGB_GRAY)
    draw_text(surface, "PLAYER", (x + 112, hy), size=14, color=RGB_GRAY)
    draw_text(surface, "SCORE", (x + w - 26, hy), size=14, color=RGB_GRAY, align="topright")

    for idx, entry in enumerate(entries[:5]):
        ry = y + 132 + idx * 74
        is_me = highlight_entry is not None and entry is highlight_entry
        row_bg = (22, 95, 48, 175) if is_me else (12, 16, 28, 195)
        row_border = (74, 222, 128) if is_me else ((255, 209, 102) if idx == 0 else (55, 65, 95))

        row_surf = pygame.Surface((w - 40, 62), pygame.SRCALPHA)
        pygame.draw.rect(row_surf, row_bg, (0, 0, w - 40, 62), border_radius=5)
        surface.blit(row_surf, (x + 20, ry))
        pygame.draw.rect(surface, row_border, (x + 20, ry, w - 40, 62), width=2, border_radius=5)

        row_col = RGB_GREEN if is_me else (RGB_GOLD if idx == 0 else RGB_WHITE)
        r_str = entry.get("rank", "C")
        r_col = RANK_COLORS.get(r_str, RGB_WHITE)

        draw_text(surface, f"#{idx + 1}", (x + 34, ry + 31), size=21, color=row_col, align="midleft")
        draw_text(surface, f"[{r_str}]", (x + 76, ry + 31), size=17, color=r_col, align="midleft")
        draw_text(surface, entry.get("name", "PLAYER"), (x + 132, ry + 20), size=19, color=row_col, align="midleft")
        sub = f"{entry.get('element', '')}  •  {format_mmss(entry.get('time_sec', 0))}"
        draw_text(surface, sub, (x + 132, ry + 45), size=13, color=RGB_GRAY, align="midleft")
        draw_text(surface, f"{int(entry.get('score', 0)):,}", (x + w - 34, ry + 31), size=21, color=row_col, align="midright")
