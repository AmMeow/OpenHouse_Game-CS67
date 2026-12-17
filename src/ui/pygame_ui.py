"""Authentic 8-Bit Retro NES/Arcade UI helpers for Pygame-CE (zero rounded corners)."""

import os
import pygame
from src.config import (
    RGB_WHITE,
    RGB_GOLD,
    RGB_YELLOW,
    RGB_CYAN,
    RGB_GREEN,
    RGB_ORANGE,
    RGB_PURPLE,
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
    "SSS": RGB_GOLD,   # Rendered with per-character rainbow via draw_rainbow_text!
    "S": RGB_GOLD,     # ทอง
    "A": RGB_PURPLE,   # ม่วง
    "B": RGB_CYAN,     # ฟ้า
    "C": RGB_GREEN,    # เขียว
    "D": RGB_GRAY,     # เทา
}

RAINBOW_PALETTE = [
    (255, 70, 85),    # Red
    (255, 165, 45),   # Orange
    (255, 235, 55),   # Yellow
    (80, 245, 115),   # Green
    (85, 225, 255),   # Cyan
    (215, 115, 255),  # Purple
]

_font_cache = {}
_thumb_cache = {}

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def load_cached_thumb(rel_path: str, max_w: int, max_h: int):
    if not rel_path:
        return None
    key = (rel_path, max_w, max_h)
    if key in _thumb_cache:
        return _thumb_cache[key]
    full = rel_path if os.path.isabs(rel_path) else os.path.join(PROJECT_ROOT, rel_path.replace("/", os.sep))
    if not os.path.exists(full):
        _thumb_cache[key] = None
        return None
    try:
        img = pygame.image.load(full).convert_alpha()
        iw, ih = img.get_size()
        sc = min(max_w / max(1, iw), max_h / max(1, ih))
        nw, nh = max(4, int(iw * sc)), max(4, int(ih * sc))
        surf = pygame.transform.scale(img, (nw, nh))
        _thumb_cache[key] = surf
        return surf
    except Exception:
        _thumb_cache[key] = None
        return None


def get_pg_font(size: int) -> pygame.font.Font:
    if size not in _font_cache:
        if THAI_FONT_PATH:
            _font_cache[size] = pygame.font.Font(THAI_FONT_PATH, size)
        else:
            _font_cache[size] = pygame.font.SysFont("tahoma", size, bold=True)
    return _font_cache[size]


def draw_text(surface, text, pos, size=22, color=RGB_WHITE, align="topleft", shadow=True):
    """Crisp non-antialiased 8-bit pixel text with hard 2px black drop-shadow."""
    font = get_pg_font(size)
    txt_surf = font.render(str(text), False, color)
    rect = txt_surf.get_rect(**{align: (int(pos[0]), int(pos[1]))})
    if shadow:
        sh_surf = font.render(str(text), False, (8, 6, 14))
        surface.blit(sh_surf, (rect.x + 2, rect.y + 2))
    surface.blit(txt_surf, rect)
    return rect


def draw_arcade_panel(
    surface,
    rect_tuple,
    bg_rgba=(14, 16, 30, 228),
    border_col=(255, 209, 102),
    corner_col=(230, 57, 70),
    corner_len=14,
):
    """Chunky 8-bit NES/RPG stepped pixel dialog box with hard drop-shadow and pixel corner studs."""
    x, y, w, h = rect_tuple
    p = 4  # 4px pixel-step unit

    # Hard 8-bit black shadow offset
    sh = pygame.Surface((w, h), pygame.SRCALPHA)
    sh.fill((4, 4, 10, 175))
    surface.blit(sh, (x + p, y + p))

    # Main translucent pixel box (stepped corners)
    panel = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(panel, bg_rgba, (p, 0, w - 2 * p, h))
    pygame.draw.rect(panel, bg_rgba, (0, p, w, h - 2 * p))
    surface.blit(panel, (x, y))

    # Outer crisp 4px stepped border
    pygame.draw.rect(surface, border_col, (x + p, y, w - 2 * p, p))
    pygame.draw.rect(surface, border_col, (x + p, y + h - p, w - 2 * p, p))
    pygame.draw.rect(surface, border_col, (x, y + p, p, h - 2 * p))
    pygame.draw.rect(surface, border_col, (x + w - p, y + p, p, h - 2 * p))

    # Inner highlight pixel line
    inner_col = (min(255, border_col[0] // 2 + 40), min(255, border_col[1] // 2 + 40), min(255, border_col[2] // 2 + 40))
    pygame.draw.rect(surface, inner_col, (x + p * 2, y + p * 2, w - p * 4, h - p * 4), width=2)

    # Chunky 8x8 pixel corner studs
    stud = 8
    for sx, sy in ((x, y), (x + w - stud, y), (x, y + h - stud), (x + w - stud, y + h - stud)):
        pygame.draw.rect(surface, corner_col, (sx, sy, stud, stud))
        pygame.draw.rect(surface, RGB_WHITE, (sx + 2, sy + 2, 2, 2))


def draw_pixel_button(surface, rect_tuple, label, bg_col=(22, 163, 74), border_col=(255, 209, 102), text_col=RGB_WHITE, font_size=22):
    """Chunky 8-bit beveled arcade button."""
    x, y, w, h = rect_tuple
    pygame.draw.rect(surface, (6, 6, 12), (x + 4, y + 4, w, h))
    pygame.draw.rect(surface, bg_col, (x, y, w, h))
    # Top/left bright pixel bevel
    hi = (min(255, bg_col[0] + 55), min(255, bg_col[1] + 55), min(255, bg_col[2] + 55))
    lo = (max(0, bg_col[0] - 50), max(0, bg_col[1] - 50), max(0, bg_col[2] - 50))
    pygame.draw.rect(surface, hi, (x, y, w, 4))
    pygame.draw.rect(surface, hi, (x, y, 4, h))
    pygame.draw.rect(surface, lo, (x, y + h - 4, w, 4))
    pygame.draw.rect(surface, lo, (x + w - 4, y, 4, h))
    pygame.draw.rect(surface, border_col, (x, y, w, h), width=3)
    draw_text(surface, label, (x + w // 2, y + h // 2), size=font_size, color=text_col, align="center")


def draw_bar(surface, rect_tuple, ratio, fill_col, border_col=(255, 209, 102), bg_col=(10, 10, 18), segmented=True):
    """Authentic 8-bit segmented block HP bar (Mega Man / NES Arcade style)."""
    x, y, w, h = rect_tuple
    pygame.draw.rect(surface, (4, 4, 10), (x + 3, y + 3, w, h))
    pygame.draw.rect(surface, bg_col, (x, y, w, h))

    clamped = max(0.0, min(1.0, ratio))
    inner_x, inner_y = x + 3, y + 3
    inner_w, inner_h = max(0, w - 6), max(2, h - 6)

    if segmented and inner_w >= 40 and inner_h >= 8:
        seg_w = 14 if inner_w > 400 else 10
        gap = 3
        step = seg_w + gap
        total_segs = max(1, (inner_w + gap) // step)
        filled_segs = int(round(total_segs * clamped))
        if clamped > 0 and filled_segs == 0:
            filled_segs = 1
        hi_col = (min(255, fill_col[0] + 65), min(255, fill_col[1] + 65), min(255, fill_col[2] + 65))
        for i in range(total_segs):
            bx = inner_x + i * step
            bw = min(seg_w, inner_x + inner_w - bx)
            if bw <= 0:
                break
            if i < filled_segs:
                pygame.draw.rect(surface, fill_col, (bx, inner_y, bw, inner_h))
                pygame.draw.rect(surface, hi_col, (bx, inner_y, bw, max(2, inner_h // 4)))
            else:
                pygame.draw.rect(surface, (24, 24, 38), (bx, inner_y, bw, inner_h))
    else:
        fill_w = int(inner_w * clamped)
        if fill_w > 0:
            pygame.draw.rect(surface, fill_col, (inner_x, inner_y, fill_w, inner_h))

    pygame.draw.rect(surface, border_col, (x, y, w, h), width=3)


def format_mmss(sec: float) -> str:
    s = max(0, int(sec))
    return f"{s // 60:02d}:{s % 60:02d}"


def draw_rainbow_text(surface, text, pos, size=22, align="center", elapsed=0.0, shadow=True):
    """Crisp 8-bit per-character animated rainbow text (for SSS rank!)."""
    font = get_pg_font(size)
    s = str(text)
    full_w, full_h = font.size(s)
    dummy = pygame.Rect(0, 0, full_w, full_h)
    setattr(dummy, align, (int(pos[0]), int(pos[1])))
    cur_x = dummy.x
    shift = int(elapsed * 8.0)
    for idx, ch in enumerate(s):
        col = RAINBOW_PALETTE[(idx + shift) % len(RAINBOW_PALETTE)]
        ch_surf = font.render(ch, False, col)
        if shadow:
            sh = font.render(ch, False, (8, 6, 14))
            surface.blit(sh, (cur_x + 2, dummy.y + 2))
        surface.blit(ch_surf, (cur_x, dummy.y))
        cur_x += ch_surf.get_width()
    return dummy


def draw_rank_badge_text(surface, text, rank_str, pos, size=22, align="center", elapsed=0.0):
    if rank_str == "SSS":
        return draw_rainbow_text(surface, text, pos, size=size, align=align, elapsed=elapsed)
    return draw_text(surface, text, pos, size=size, color=RANK_COLORS.get(rank_str, RGB_GRAY), align=align)


def draw_leaderboard_panel(
    surface,
    rect_tuple,
    entries,
    highlight_entry=None,
    highlight_pos=None,
    elapsed=0.0,
    scroll_offset: int = 0,
    scrollable: bool = False,
):
    x, y, w, h = rect_tuple
    cx = x + w // 2
    title_txt = "HIGH SCORES" if scrollable else "TOP 5 HIGH SCORES"
    draw_text(surface, title_txt, (cx, y + 32), size=24, color=RGB_GOLD, align="center")
    draw_text(surface, "สถิติคะแนนสูงสุดประจำบูธ", (cx, y + 60), size=15, color=RGB_CYAN, align="center")

    if not entries:
        draw_text(surface, "NO SCORES YET", (cx, y + h // 2 - 14), size=22, color=RGB_GRAY, align="center")
        draw_text(surface, "มาเป็นคนแรกที่ทำลายสถิติ!", (cx, y + h // 2 + 22), size=17, color=RGB_WHITE, align="center")
        return

    hy = y + 86
    draw_text(surface, "RANK", (x + 26, hy), size=13, color=RGB_GRAY)
    draw_text(surface, "PLAYER", (x + 122, hy), size=13, color=RGB_GRAY)
    draw_text(surface, "SCORE", (x + w - 26, hy), size=13, color=RGB_GRAY, align="topright")

    total_n = len(entries)
    max_off = max(0, total_n - 5)
    off = max(0, min(scroll_offset, max_off)) if scrollable else 0
    show_extra = bool(not scrollable and highlight_entry is not None and highlight_pos is not None and highlight_pos > 5)
    row_h = 56 if (show_extra or (scrollable and total_n > 5)) else 62
    row_step = 64 if (show_extra or (scrollable and total_n > 5)) else 74

    def render_row(ry, pos_num, entry, is_me):
        row_bg = (18, 86, 42, 210) if is_me else (10, 12, 24, 215)
        row_border = (74, 222, 128) if is_me else ((255, 209, 102) if pos_num == 1 else (58, 68, 98))

        row_surf = pygame.Surface((w - 40, row_h), pygame.SRCALPHA)
        row_surf.fill(row_bg)
        surface.blit(row_surf, (x + 20, ry))
        pygame.draw.rect(surface, row_border, (x + 20, ry, w - 40, row_h), width=3)

        row_col = RGB_GREEN if is_me else (RGB_GOLD if pos_num == 1 else RGB_WHITE)
        r_str = entry.get("rank", "D")
        mid_y = ry + row_h // 2

        draw_text(surface, f"#{pos_num}", (x + 30, mid_y), size=18, color=row_col, align="midleft")
        draw_rank_badge_text(surface, f"[{r_str}]", r_str, (x + 68, mid_y), size=15, align="midleft", elapsed=elapsed)

        # Optional Victory Photo & Drawn Weapon mini thumbnails (respecting Admin hide flags!)
        cur_x = x + 124
        photo_surf = None if entry.get("hide_photo") else load_cached_thumb(entry.get("photo_img", ""), 48, row_h - 14)
        if photo_surf is not None:
            pr = photo_surf.get_rect(midleft=(cur_x, mid_y))
            pygame.draw.rect(surface, RGB_GOLD, (pr.x - 2, pr.y - 2, pr.w + 4, pr.h + 4), width=2)
            surface.blit(photo_surf, pr)
            cur_x += pr.w + 8

        wpn_surf = None if entry.get("hide_weapon") else load_cached_thumb(entry.get("weapon_img", ""), 32, row_h - 14)
        if wpn_surf is not None:
            wr = wpn_surf.get_rect(midleft=(cur_x, mid_y))
            pygame.draw.rect(surface, (55, 65, 95), (wr.x - 2, wr.y - 2, wr.w + 4, wr.h + 4))
            surface.blit(wpn_surf, wr)
            cur_x += wr.w + 8

        draw_text(surface, entry.get("name", "PLAYER"), (cur_x, ry + row_h // 3), size=17, color=row_col, align="midleft")
        sub = f"{entry.get('element', '')} • {format_mmss(entry.get('time_sec', 0))}"
        draw_text(surface, sub, (cur_x, ry + row_h - 14), size=12, color=RGB_GRAY, align="midleft")
        draw_text(surface, f"{int(entry.get('score', 0)):,}", (x + w - 30, mid_y), size=18, color=row_col, align="midright")

    visible = entries[off : off + 5]
    for idx, entry in enumerate(visible):
        ry = y + 112 + idx * row_step
        pos_num = off + idx + 1
        is_me = highlight_entry is not None and entry is highlight_entry
        render_row(ry, pos_num, entry, is_me)

    if scrollable and total_n > 5:
        ctrl_y = y + h - 62
        # Up & Down 8-bit scroll buttons
        draw_pixel_button(surface, (x + 24, ctrl_y, 92, 36), "<< ขึ้น", bg_col=(45, 55, 85) if off > 0 else (24, 28, 42), border_col=RGB_GOLD if off > 0 else RGB_GRAY, font_size=15)
        draw_pixel_button(surface, (x + w - 116, ctrl_y, 92, 36), "ลง >>", bg_col=(45, 55, 85) if off < max_off else (24, 28, 42), border_col=RGB_GOLD if off < max_off else RGB_GRAY, font_size=15)
        draw_text(surface, f"อันดับ {off + 1}-{min(total_n, off + 5)} / {total_n}", (cx, ctrl_y + 18), size=15, color=RGB_CYAN, align="center")
    elif show_extra:
        div_y = y + 112 + 5 * row_step + 4
        draw_text(surface, "• • •  อันดับของคุณ (YOUR RANK)  • • •", (cx, div_y + 6), size=13, color=RGB_GREEN, align="center")
        render_row(div_y + 22, highlight_pos, highlight_entry, True)
